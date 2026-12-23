# How small can an Executive Objective-C runtime be?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[ADR 0004](../docs/adr/0004-executive-languages.md) adopts ARC for the Executive’s local Objective-C instances. [06 C2](../docs/specs/06-base-languages.md#dynamic-dispatch-and-method-replacement) requires fixed method bindings in every Executive service. Iterative destruction remains a proposal. The runtime implementation, ABI and system library remain open. A native translator must implement the ownership rules as well as message sends under [09](../docs/specs/09-native-tools.md#when-a-service-needs-objective-c23).

## What the linker can settle

An open reports its cursor. A slice overrides that method and adds its offset to the result of `[super position]`. The linker can identify the superclass implementation and pass it the original receiver. A caller receiving either kind of object still has to select the right implementation at run time.

The [C23 example](../scripts/probe-objc-dispatch.c) gives each instance a pointer to one immutable table shared by its class. Each table has one typed slot. The caller checks for a null receiver, loads the table, loads the slot and branches. The superclass call disappears into the override. The host test checks results of 0, 5 and 35 for null, an open and a slice respectively. On AArch64 the two methods and caller occupy 44 bytes of code, with 16 bytes of read-only tables and no external references.

This hand translation covers one protocol, one integer result and two known classes. It omits object creation, ownership, reflection and selectors as values. Real translation would need to preserve each supported signature, behavior on a nil receiver and any observable use of `_cmd`. Use direct calls only when the target is proven. The [GNU runtime](https://gcc.gnu.org/onlinedocs/gcc/Messaging-with-the-GNU-Objective-C-runtime.html) illustrates a more general two-step lookup and call.

## What ARC adds

The [Objective-C probe](../scripts/probe-objc-runtime.m) uses the same hierarchy. Apple Clang 21.0.0 compiled every variant for AArch64 with the GNUstep 2.0 ABI. The legacy GNU mode used in the [Readable probe](../scripts/probe-readable.m) rejects ARC. Each row includes the hierarchy and caller. Each optional feature is tested separately.

| Variant | Main .text in bytes | Additional ownership helpers referenced |
| --- | --- | --- |
| Borrowed receiver, manual or ARC | 140 | None. The section bytes match. |
| Holder with manual strong ownership | 348 | Retain, release and superclass cleanup use message sends. |
| Holder with ARC strong ownership | 200 | `objc_storeStrong` for both replacement and cleanup |
| Holder with ARC weak observation | 256 | `objc_storeWeak`, `objc_loadWeakRetained`, `objc_release`, `objc_destroyWeak` |
| ARC with an explicit autorelease pool | 224 | Pool push and pop, retain and release |
| ARC factory returning a new object at +0 | 180 | `objc_autoreleaseReturnValue` |
| Same factory transferring ownership at +1 | 164 | None |

Every Objective-C variant also references `__objc_load`, `objc_msgSend` and `objc_msg_lookup_super`. The counts exclude a separate 12-byte registration stub, metadata, the root class and all linked helpers. The manual holder sends messages where ARC can call a shared helper. These are code generation results from unlinked ELF objects. They establish neither the smaller linked implementation nor the RAM cost of a PE32+ service.

## How deep can destruction go?

For a private chain `A → B → C`, releasing the sole root can start destruction of A. When A’s strong link goes away, B can lose its last reference and so on. In [Clang’s ARC model](https://clang.llvm.org/docs/AutomaticReferenceCounting.html#dealloc), an object’s `dealloc` body runs before automatic cleanup of its fields. The order among fields is unspecified. A destructor may already have returned while runtime cleanup for that object still occupies the stack.

The [host experiment](../scripts/measure-arc.m) compares ordinary release with detaching each node in an exclusively owned chain. Keep the current node alive, transfer the head to its successor, clear the old link and let the current node go. Only two strong references are needed during the handoff. The work runs on the releasing thread without a second stack or queue. Never sever links inside a tail other owners still use.

| Nodes | Ordinary release, frame span in bytes | Detach loop, frame span in bytes |
| --- | --- | --- |
| 1 | 0 | 0 |
| 100 | 15,840 | 0 |
| 1,000 | 159,840 | 0 |
| 10,000 | 1,599,840 | 0 |

With Apple Clang 21.0.0 at `-O2` on arm64 macOS both paths destroyed every node in head-to-tail order before the count check. The span measures the distance between the lowest and highest frame addresses sampled in `dealloc`. Zero means the sampled address was reused. These figures exclude the rest of the call stack and cannot establish a bound for Mega-DOS.

### Shared and branching structures

A [single-threaded C model](../scripts/probe-release.c) tests an alternative inside the runtime. On the last release, reuse the dead node’s count field as a link in a list of pending nodes. The caller drains that list in a loop. Dropping a child reference adds work only if the child loses its last owner. The drop helper never calls the loop. There is one local list head and no allocation during release. [CPython 3.12](https://github.com/python/cpython/blob/3.12/Objects/object.c#L2306-L2352) similarly reuses existing object storage for deferred destruction.

A 10,000-node prefix drained with one node pending at a time. A separately held two-node tail kept its link until its other owner released it. Two branches converging on one child freed that child once. A deliberately skewed tree of 20,000 nodes reached 10,000 pending nodes. Storage for those nodes remains occupied while they wait, even without an extra allocation.

This model owns its headers and has no weak readers, concurrent releases, resurrection or callbacks. An ordinary Objective-C class cannot repurpose a runtime count. A general runtime would have to guarantee exclusive use of the link, define observable cleanup order and account for every possible callback. Strong cycles never reach zero on their own.

### Recommendation

Start with shallow ownership. A directory can own blocks of entries whose child links are indices. The depth of a pathname then has no bearing on destruction depth. Use a synchronous loop for private chains. Consider a runtime list only when shared structures justify it. For a selected critical service, inspect the generated cleanup paths under [06 C6](../docs/specs/06-base-languages.md#c6--recursion-and-assembly). An ordinary ARC assignment can still introduce a release call that needs proof.

Both approaches can occupy a service for a long time. Measure worst-case delay to the next request. If it matters, consider retiring a resource explicitly and reclaiming inert storage in bounded batches. Keep pending memory charged and define completion, backpressure and shutdown before allowing delayed reclamation.

## First implementation to try

- Start with a root class, allocation and initialization, typed messages, strong references and destruction. Borrow arguments during the call and transfer ownership of new results explicitly. A strong replacement must keep the incoming value alive before releasing the old value, even on self-assignment. Define synchronization for shared ownership and protect the fields themselves separately.
- [Clang’s ARC rules](https://clang.llvm.org/docs/AutomaticReferenceCounting.html) leave strong cycles to the programmer. Start with one-way ownership. For example, let an enumerator retain its view and pass the enumerator to the view only during a call. A zeroing weak reference needs coordination with the last release. Diagnose unsupported features. Never silently substitute a dangling pointer. If an API requires autorelease, account for pending releases within a bounded unit of work.
- For selected critical services, check that the actual link passes C6. The current rule rejects recursive call paths even with a known depth limit.
- Keep [grants and opens](../docs/specs/10-executive-and-dos.md#opens-and-delegation) independent of local reference counts. Destroying a wrapper can relinquish a handle. Only an explicit, authorized operation may publish a draft under [08 D12](../docs/specs/08-disk-and-recovery.md#d12--atomic-saves-by-default).

Compare runtime implementations on the same working service. Include linked code, class data, allocator overhead, reference counts, peak live objects, native translation cost and the deepest cleanup path on the 16 MiB workstation.

## Reproduce on macOS with Xcode

Run from the repository root. The first two experiments run locally with the host toolchain. The ARC chain test uses the host’s Foundation and Objective-C runtime and needs a main stack large enough for the ordinary case.

```sh
set -eu
out=$(mktemp -d)
clang -std=c23 -fobjc-arc -O2 -Wall -Wextra -Werror scripts/measure-arc.m \
    -framework Foundation -o "$out/measure-arc"
"$out/measure-arc"
clang -std=c23 -O2 -Wall -Wextra -Werror scripts/probe-release.c -o "$out/probe-release"
"$out/probe-release"
```

For the dispatch and ownership comparisons below, inspect unlinked AArch64 objects and run the C dispatch example on the host.

```sh
set -eu
out=$(mktemp -d)
probe() {
    name=$1
    shift
    clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -Oz -std=c23 \
        -fobjc-runtime=gnustep-2.0 -fno-exceptions -fno-objc-exceptions \
        -Wall -Wextra -Werror "$@" -c scripts/probe-objc-runtime.m -o "$out/$name.o"
    echo "$name"
    xcrun llvm-size -A "$out/$name.o" | grep '^\.text'
    xcrun llvm-nm -u "$out/$name.o" | grep -E ' (objc|__objc_load)'
}
probe borrowed -fno-objc-arc
probe borrowedARC -fobjc-arc
probe manual -fno-objc-arc -DHOLDER
probe strong -fobjc-arc -DHOLDER
probe weak -fobjc-arc -DHOLDER -DWEAK
probe pool -fobjc-arc -DPOOL
probe returned -fobjc-arc -DFACTORY
probe owned -fobjc-arc -DFACTORY -DOWNED

clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -Oz -std=c23 \
    -Wall -Wextra -Werror -c scripts/probe-objc-dispatch.c -o "$out/dispatch.o"
xcrun llvm-size -A "$out/dispatch.o"
xcrun llvm-nm -u "$out/dispatch.o"
xcrun llvm-objdump -dr "$out/dispatch.o"
clang -std=c23 -Wall -Wextra -Werror -DTEST scripts/probe-objc-dispatch.c -o "$out/test"
"$out/test"
```
