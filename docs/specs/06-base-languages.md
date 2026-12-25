# 06 · Base languages

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [04 Execution ABI](04-execution-abi.md) · Informs [09 Native tools](09-native-tools.md)

Mega-DOS targets C23 and admits Objective-C23 in the Executive. A compiler may translate its own recursive parser and reject that same routine when building the microkernel.

**Must** identifies a requirement. **Proposed** identifies a mechanism to test. [ADR 0002](../adr/0002-restricted-c.md) explains when a risk or resource cost justifies a restriction. See the [glossary](../../GLOSSARY.md) and [coding guide research](../../research/restricted-c-guides.md). The [C23 compiler checks](../../research/restricted-c-guides.md#how-mature-is-c23) give examples of features tested on AArch64.

## C1 · What the bootstrap must build

**Language availability.** In Stage 0 implement the C23 features needed to write the HAL, microkernel and native tools well. Add features as real sources require them. Bootstrap each addition with sources the installed tools can already translate. An unimplemented feature is a development gap under [ADR 0002](../adr/0002-restricted-c.md). Record it separately from deliberate restrictions.

Stage 1 targets the full C23 and Objective-C23 languages. Supply the translator or front end, ARC and the runtime support needed to exercise them. Test language coverage separately from the ability to compile the current sources. The extent of the hosted libraries and frameworks is a separate decision. [ADR 0004](../adr/0004-executive-languages.md) permits the Executive to use either language.

Use restricted C23 for the HAL and microkernel, with x86-64 assembly where needed. Keep privileged preprocessing simple. Prefer typed constants and functions over macros that hide control flow or evaluate arguments repeatedly. Full C23 preprocessing is available. Direct and indirect recursion are forbidden in privileged code, even if a depth limit appears obvious.

The bootstrap core starts the first isolated services and stays resident as the microkernel. Keep only the mechanisms that require independence from user processes under [07 K1](07-microkernel-and-hal.md#k1--what-stays-in-the-kernel). The bootstrap system’s editors and build tools run as ordinary programs. The kernel can reclaim retired loader storage under A3.

[ADR 0003](../adr/0003-core-and-userland.md) separates the rebuild inventory from assurance. [ADR 0004](../adr/0004-executive-languages.md) sets the language boundary. Select checks by the role of each output.

| Target | Languages and checks |
| --- | --- |
| Privileged code | Restricted C23 and assembly. Always require the C6 stack proof and explicit budgets. Include privileged startup, the HAL, the microkernel and any future nanokernel or hypervisor. |
| Executive services | Full C23 and Objective-C23 with ARC. Require the C6 proof and budgets only for services explicitly selected as critical. Service isolation, input checks and memory accounting apply to every service. |
| Selected critical user programs | The build may require the same proof and budgets for a specific program. |
| Ordinary user programs | The compiler, translator, assembler, librarian, linker, checkers, build driver and image tools run here by default. Recursion, callbacks and heap allocation are available. No static proof is required. |

A **restricted build** in 04, 06 and 09 is an output requiring a C6 proof. An Executive service can be a restricted build in either language. Apply its checks to all linked code, including imported libraries, runtime helpers and selected archive members. Declare critical targets in the build inputs. Failure to prove a bound must never silently change that designation. Designate a user-space component critical when its failure could compromise isolation, corrupt persistent data or prevent safe containment or recovery from another failure. Apply this test to each component, including drivers. Record the roster and its entry points for each stage.

At Stage 1 the native tools must rebuild the entire base system. Both native and richer production tools must enforce the required checks for each target. For ordinary userland, impose a coding restriction for memory use only after a reproducible failure of the [02 P1 workloads](02-reference-machine.md#p1--two-workloads-to-demonstrate) identifies the cause. Prefer a local fix. The 128 MiB physical limit, job accounting, protection and safe failure requirements still apply.

## C2 · C23 by default

Implement [C23 (ISO/IEC 9899:2024)](https://www.iso.org/standard/82075.html). Standard constructs retain their standard meaning. Any C23 facility is available to a target unless a rule in this specification restricts its use. An ordinary C23 compiler for the target ABI must be able to translate the C sources with the project headers. Require no Mega-DOS syntax or annotations.

| Question | Governing rule |
| --- | --- |
| What does the compiler implement? | Target full C23. Track missing features, target choices and implementation limits explicitly in 09 Native tools. |
| Which checks apply? | C3 applies to every program. Use the techniques in C4 and C5 where useful. C1 identifies outputs that must pass C6. |
| What can run at a particular stage? | Use the [freestanding and hosted environment rules](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=27). Early boot can depend only on services and runtime support available at that point. |
| What crosses a public boundary? | Follow [04 A1](04-execution-abi.md#a1--calls-between-c-and-assembly). Passing a structure by value between C functions does not change the public C and assembly interface. |

### Clang source compatibility

**Initial design goal.** Keep Mega-DOS C and Objective-C sources usable unchanged with Clang and the appropriate Mega-DOS headers. Use [Clang’s language modes](https://clang.llvm.org/docs/UsersManual.html) with `-std=c23`, selecting C for `.c` and Objective-C with ARC for `.m`. Require no Mega-DOS language extensions. ISO C23 governs C. Record gaps in [Clang’s C23 implementation](https://clang.llvm.org/c_status.html) separately from limitations of the native tools.

Follow [Objective-C’s design as a superset of C](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/ProgrammingWithObjectiveC/Introduction/Introduction.html). Build on the full C23 language and add classes, protocols, messages and ownership semantics. Objective-C has [no formal written standard](https://gcc.gnu.org/onlinedocs/gcc/Standards.html). Use Clang’s documented Objective-C behavior, including its [ARC specification](https://clang.llvm.org/docs/AutomaticReferenceCounting.html), as the initial reference for these additions. Check shared declarations in both modes. Keep Objective-C declarations behind `__OBJC__` or in separate headers.

Use Clang as a development cross-check. Record the compiler version, target, headers, language flags and Objective-C runtime mode. Compare diagnostics and observable results for equivalent inputs. Source compatibility leaves the Mega-DOS ABI, runtime and library design independent. Both [offline rebuilds](09-native-tools.md#n5--proving-independence) must remain independent of a host compiler.

### Objective-C23 in the Executive

**Objective-C23** is the project’s name for Objective-C over C23. Keep ordinary C23 translation units usable alongside Objective-C services. Follow the [Executive base library boundary](10-executive-and-dos.md#objective-c-base-library) when choosing shared interfaces.

A service can use an [Objective-C protocol](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/ProgrammingWithObjectiveC/WorkingwithProtocols/WorkingwithProtocols.html) to express a local interface. Keep the client contract independent of the service language under [10 E1](10-executive-and-dos.md#interface-definition-language). Privileged code uses restricted C23 and assembly. Executive services and ordinary user programs in the bootstrap may use Objective-C23. A C client needs no Objective-C runtime.

**Naming preference.** Prefer descriptive names such as `FileOpen`, `StreamSlice` and `Readable` without a mandatory two-letter prefix. Resolve conflicting definitions within the same service at build time. Independent processes may reuse names.

**Automatic reference counting (ARC).** Executive Objective-C23 code must use ARC for local instance ownership. Define ownership at calls and returns. Preserve the new value before releasing the old one on strong replacement, including self-assignment. Clean up on failure as well as success. Avoid or explicitly break strong cycles. No tracing collector is required. Local cleanup may drop a handle. Only an explicit, authorized operation may publish edits under [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default).

### Dynamic dispatch and method replacement

**Keep late binding.** An ordinary message must select the implementation for the receiver’s class at run time. Preserve subclass overrides, dispatch through a protocol, selector identity and the original receiver on a `super` send. For example, the same `[source position]` can return 5 for a `FileOpen` and 35 for a `StreamSlice` that adds 30 to `[super position]`. The compiler may inline or call directly only when it can prove the same observable behavior. See the [dispatch experiment](../../research/objc-runtime.md#what-the-linker-can-settle).

**Every Executive service must have fixed method bindings.** Resolve the permitted classes, methods and implementations at link time. Protect dispatch tables read-only after relocation, before service code runs. Prohibit adding, replacing or exchanging implementations (swizzling), including through linked libraries or initialization hooks. Omit mutation entry points from the Executive runtime and reject builds that require them. A lookup cache must give the same answers as the fixed tables. This rule applies even to services outside the C6 proof requirement.

**User development.** Reserve support for process-local method replacement and exchange in the full userland runtime. The bootstrap need not implement it. After an exchange, subsequent sends must observe the new binding even after earlier lookups or optimization. A saved implementation pointer still denotes the original function. Replacements must respect the calling convention and [ARC ownership of arguments and results](https://clang.llvm.org/docs/AutomaticReferenceCounting.html). Any selected critical build still has to prove all possible targets under C5–C6.

### Executive runtime and cleanup

**Proposed first runtime.** Statically link each service with the classes, protocols and library functions it uses. Start with typed sends and [local metadata queries](10-executive-and-dos.md#objective-c-base-library). A generated proxy implements each declared method directly. It works even if the bootstrap runtime omits a general fallback for unrecognized messages. Ordinary delegation to another receiver remains available.

Keep allocator, weak reference, autorelease and error-handling choices open. Measure startup, dispatch, metadata, caches, allocation and cleanup. Check the system library for implicit allocation, callbacks and re-entry into services before using it in a critical path. No framework or runtime ABI has been chosen.

**Proposed approach to destruction.** Prefer shallow ownership. A collection can own its storage directly even when it represents a deep tree. For a private chain, detach each successor before dropping its predecessor. A shared tail must remain intact for its other owners. The [Objective-C study](../../research/objc-runtime.md#how-deep-can-destruction-go) tests synchronous approaches. Measure time spent in cleanup as well as stack and storage use.

**For a selected critical service**, include all possible method implementations and runtime paths in the C6 proof. Include implicit releases, finalizers and field cleanup. Acyclic data alone cannot rule out recursive calls. A protocol describes a signature. It cannot certify that the set of receivers is complete. Reject an incomplete proof. For a service outside that set, test the same interfaces under load and exhaustion with normal stack charging and guards.

### Checks on restricted builds

C4 and C5 show ways to keep storage and control flow easy to analyze. They impose no general C syntax bans. The build must account for every possible call, reject prohibited cycles and prove every stack fits its budget. Check expanded macros and calls across translation units. Rewriting a call as a macro cannot evade a diagnostic.

### Usage guidance and examples

The examples below illustrate useful C23 behavior and tests for 09. They impose no additional language exclusions. In particular, the first headers we implement, the size of a structure used in a test and the features exercised by the first rebuild do not limit the language.

#### Integer types

Follow A1. A byte is 8 bits, `int` is 32 bits, and `long`, pointers and `size_t` are 64 bits in the proposed native x86-64 ABI. Keep the standard signed and unsigned integer types available.

| Role | Type | Example |
| --- | --- | --- |
| Stored or exchanged integer field | Exact-width type from `<stdint.h>` matching the format | A launch record carries a `uint32_t` handle even on a 64-bit machine. |
| Object size, byte count or array index | `size_t` from `<stddef.h>` | The number of bytes available in an arena. |
| Local arithmetic or status | An ordinary integer type with adequate range | A reader returns an `int` status. |

Check the range before narrowing a value. Converting a byte count to a 32-bit field must reject a value above `UINT32_MAX` before the cast. Decode fields at checked offsets. C structure padding never defines a disk format.

For example, a record writer can accept a native byte count and prepare a field for encoding. The caller provides a valid output slot. Failure preserves its previous value.

```c
#include <stddef.h>
#include <stdint.h>

static_assert(sizeof(uint32_t) == 4);

bool encode_count(size_t count, uint32_t *field)
{
    if (count > UINT32_MAX) {
        return false;
    }
    *field = (uint32_t)count;
    return true;
}
```

#### Constants and enumerations

Use typed constants for values such as `constexpr size_t max_records = 64;`. The same constant can supply an array bound and a check such as `static_assert(max_records <= UINT8_MAX);`. Includes, guards and simple build switches suffice for many base headers. Full C23 preprocessing remains in scope. A compiler targeting a small workspace can process one expansion at a time and diagnose exhausted resources.

An ordinary enum works for a parser’s internal state. A [fixed underlying type](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=126) makes the representation explicit in `enum opcode : uint8_t { op_read = 1, op_write = 2 };`. A value of 256 cannot be an enumerator in that declaration. The reader must still check each decoded byte. A value of 3 fits the type and names no operation.

#### Pointers, unions and structures

C23 supports [`nullptr`](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=69) alongside ordinary null pointer constants, including `0` and `(void *)0`. The example in C5 needs a valid callable target in every slot it uses.

A compiler token can use a general C23 union. In a layout test, a token held a one-byte kind and either a 64-bit integer or a text span made of two 32-bit fields. Apple Clang 21.0.0 targeting `aarch64-none-elf` gave 24 bytes per token with separate fields and 16 bytes with a union after the kind, including padding. At 4,096 tokens the difference is 32 KiB. Repeat this comparison with the actual compiler.

A pointer and a length make a useful example of passing and returning a structure by value. On AArch64 the pair occupies 16 bytes. Test it with enough argument registers and again with just one register remaining under [AAPCS64 sections 6.8–6.9](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst). The pointer still borrows the same storage. Copying the structure confers no additional ownership.

## C3 · Control flow and hostile inputs

Keep ordinary `for`, `while` and `do … while` loops. The bootstrap compiler accepts a service loop that runs for the life of a process. Production analysis examines loop bounds and progress. The native tools need no proof that a loop terminates. For restricted builds, C6 still requires a bound on the stack space held across iterations.

A request handler must still defend itself against hostile input. Check lengths, indices and rights before use. Validate arithmetic before forming a pointer. For a range of `length` bytes at `offset`, first check `offset <= size`, then `length <= size - offset`. When a sender can change shared data, work from a stable copy of the fields checked or hold suitable protection through use. Keep these checks active in release builds.

**Checked arithmetic.** Support [`ckd_add`, `ckd_sub` and `ckd_mul`](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf#page=326) from `<stdckdint.h>` for every eligible combination of two operand types and a destination type. All three may differ in width and signedness. Include signed and unsigned `char`, `short`, `int`, `long` and `long long`. Reject plain `char`, `bool`, enumerated types and bit-precise integers in these roles.

Compute as if the operands retained their mathematical values. Test representability in the destination type. For example, subtracting unsigned 2 from unsigned 1 into an `int` produces −1 with no overflow. The same operation into a `uint32_t` stores `UINT32_MAX` and reports overflow.

The macros return `true` on overflow and still write a wrapped result. Compute into a temporary when failure must leave existing state intact. For example, check `ckd_mul(&bytes, count, width)` before reserving storage. Even a representable result must fit the remaining arena capacity.

For example, a reader following links in a table of `max_records` entries can reject a chain that would visit a 65th record. Check each index before reading. A two-record cycle then fails with a small counter and no visited set. The service can accept its next request.

## C4 · Allocation and failure

Prefer bounded pools and arenas for privileged storage and other predictable workloads. Identify the owner, capacity and lifetime. A pool returns individual slots to use. An arena reclaims its allocations together on reset. No reference may survive release or reset. Callers must handle failure. An allocator promising a bounded pool must never silently fall back to a general heap.

[01 Jobs and memory](01-jobs-and-memory.md) governs the job’s resident minimum and committed maximum. An Executive service’s request arena can fill even when the job has spare pages. An approved increase can fund another arena. Protected temporary space and purgeable caches remain optional. Both reference workloads must work when all extras and increases are denied.

An explicitly fallible operation can reject work before making changes. If an application needs an allocation to continue and cannot obtain it, [terminate that process](01-jobs-and-memory.md#when-an-application-runs-out-of-memory). Keep fault handling independent of heap allocation.

This example reserves a byte range in an existing buffer. The owner supplies a valid arena and a separate output slot. Its policy rejects empty requests. Failure leaves both the cursor and output unchanged.

```c
#include <stddef.h>

struct arena {
    size_t capacity;
    size_t used;
};

int reserve_bytes(struct arena *a, size_t count, size_t *offset)
{
    if (count == 0 || a->used > a->capacity ||
        count > a->capacity - a->used) {
        return -1;
    }
    *offset = a->used;
    a->used += count;
    return 0;
}
```

Account for alignment and metadata before reserving storage for typed objects. For `n` elements of positive size `width`, check `n <= available / width` before multiplication. Keep enough space to report exhaustion and release acquired resources.

## C5 · Typed, immutable dispatch

Prefer typed, immutable dispatch tables with known targets for privileged code. For restricted builds, any indirect call must have a complete, verifiable target set. This applies equally to function pointers, callbacks and Objective-C sends. A callback with known targets can qualify. An unchecked address from a requester cannot. Keep immutable tables read-only after relocation on protected mappings.

**Proposed form.** Use a file-local array of constant pointers and call directly through a checked index. Here the caller supplies a writable destination of the stated length. Each reader borrows it under A1.

```c
#include <stddef.h>
#include <stdint.h>

typedef int reader(uint8_t *dst, size_t length);

extern int read_disk(uint8_t *dst, size_t length);
extern int read_image(uint8_t *dst, size_t length);

static reader *const readers[] = { read_disk, read_image };

int read_from(size_t source, uint8_t *dst, size_t length)
{
    if (source >= sizeof readers / sizeof readers[0]) {
        return -1;
    }
    return readers[source](dst, length);
}
```

Both readers belong to the call graph. Removing `const` makes the slots writable. A restricted build must then account for all assignments that can reach the call. Reject a call whose targets cannot be established.

## C6 · Recursion and assembly

Privileged code must never recurse, directly, indirectly or through a tail call. The current C6 proof also rejects cycles in explicitly selected critical programs. Executive services outside that set may recurse. The native tools must check the complete set of possible calls in each restricted program unit. Separate translation of every file can succeed while the link still fails.

1. Record direct calls and all possible indirect targets, including Objective-C method implementations before optimizations can hide a source cycle. Include calls introduced by compiler helpers.
2. Resolve references across the selected COFF `.OBJ` files and selected `.LIB` members. Include assembly paths back into C. Reject unresolved targets and missing or incompatible call information.
3. Reject every cycle and identify a path. If `read_image` calls `read_from`, report `read_from → read_image → read_from` even when a test only selects `read_disk`. Two readers calling the same leaf are legal.

For example, a restricted parser can push one record per open parenthesis and diagnose the first push beyond capacity. A compiler in ordinary userland may instead use recursive descent. Test its peak memory and handling of excessive nesting on the reference machine.

**Future exception for a selected critical service.** No exception to this proof rule is currently authorized. A proposal for a specific critical Executive routine would need a compelling reason to prefer recursion over iteration, a statically provable maximum depth on every path and a bound on the total stack at that depth. It must explain how the native tools would enforce both limits and test the boundary with hostile inputs. A depth argument alone grants no permission to recurse. The stack requirement below would still apply.

### Static stack bounds

For every restricted program unit, the linker must establish a finite, conservative upper bound in bytes for every execution stack before publishing the image. **If the linker cannot establish a bound, the build fails.** This includes assembly and imported code. All threads, including ordinary user threads, still receive the allocation and guard protection described in [04 A5](04-execution-abi.md#stack-allocation-and-guard-pages).

An acyclic call graph bounds call depth. It cannot establish the size of a local array or the stack needed for interrupts. A variable-size local object is permitted when the tools can prove its maximum contribution to the frame on every path. A measured high-water mark or an unchecked size declaration cannot supply that proof. [09 N3](09-native-tools.md#required-stack-bounds) defines the link check.

**Proposed assembly boundary.** Give each callable assembly routine a matching C prototype where applicable, a stack cost and its possible outgoing calls. Follow A1 register and stack rules. Have the assembler check direct branches against the declared destinations. Require explicit accounting for indirect transfers. 09 defines how these facts accompany each object.

The A3 firmware adapter needs to call services supplied at boot. Expose each such service to C through a named assembly entry with a fixed prototype. Limit the adapter to the designated firmware operation. Account for any permitted synchronous re-entry into Mega-DOS in the graph. Reject unknown re-entry and arbitrary caller-supplied branch targets. 07 covers exceptions and thread switches separately.

**Developer monitor handoff.** The [machine monitor](07-microkernel-and-hal.md#machine-monitor) and its emergency stack require the same proof as the rest of the microkernel. Include all monitor work up to the explicit `go` transfer. At that point the operator takes control of the machine. No bound is claimed for the destination or any subsequent execution. This handoff gives no exemption for an unknown call, tail call or callback within the system. `run` retains all normal launch and protection requirements.

## C7 · Enforcement and compiler selection

| Stage | Responsibility |
| --- | --- |
| Native translation | Distinguish language diagnostics, implementation gaps and target-specific violations. Preserve source locations through Objective-C translation and include compiler-generated calls in proof records. |
| Native link | Check ABI compatibility and symbol resolution for all builds. For restricted outputs, also check all possible calls, reject cycles and prove every stack fits its budget, including interrupt nesting. Identify the offending entry, object or path. |
| All running code | Validate inputs, check allocation and operation results, preserve ownership and handle exhaustion. Exercise these paths with malformed data and injected failures. |
| Supplementary production analysis | Cross-check the native stack bounds against observed usage. Examine loop progress, arithmetic, concurrency and references retained after arena reset. Run more expensive tests on larger machines. |

Both offline generations must enforce every check applicable to the output. A userland checker may recurse internally while rejecting recursion in a microkernel input. Missing inputs, skipped checks or exhaustion during checking must fail the build and preserve the last working output. The tools may use bounded memory and temporary disk files. The entire [02 P1](02-reference-machine.md#p1--two-workloads-to-demonstrate) workstation shares **128 MiB of physical RAM**. Reserved swap may supply additional backing after storage startup.

[09 N4](09-native-tools.md#n4--choosing-the-bootstrap-compiler) compares a TinyCC adaptation and a new compiler against the same sources and diagnostics. Measure compiler and checker sizes, peak live RAM during compilation and linking, emitted code and data sizes, runtime helpers and changes needed to compile their own sources.

Report C23 and Objective-C23 coverage separately from the two Stage 1 offline rebuilds. A successful rebuild establishes self-hosting for those inputs. Record any missing standard behavior as implementation work. If a missing facility prevents a required build or check, that build fails. Neither a compiler limitation nor the order of implementation creates a new restriction.

**Reproducing the arithmetic test.** For each type combination in 06-L, start with four operand pairs. Use the maximum of each type, the left minimum with the right maximum, one with negative one (positive one for an unsigned right operand), and the left minimum with zero. This gives 12,000 cases. Compute the exact mathematical result independently, test it against the destination range and compare the low destination bits even on overflow.

## Acceptance cases

Use a restricted build for C6 proof tests unless the case specifies another target.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 06-A · C1–C2 | Compile the C examples in freestanding C23 mode and with the native tools for A1. Repeat the ABI checks with a 32-bit `long`. | The same source works on the matching target. The incompatible data model fails before linking. |
| 06-B · C3 | Run a service loop over a valid 64-record chain, a cycle, an invalid index and a new valid request. Try a length that would wrap on addition. | The loop compiles without a bound annotation. Invalid requests fail before unsafe access. The final request succeeds. |
| 06-C · C4 | Start with 4 of 16 bytes used. Independently request 12, 13 and `SIZE_MAX` bytes. Deny all extra memory. | Exact fit returns offset 4. Both failures preserve the original cursor and output. |
| 06-D · C5 | Select each reader, then index 2. Try a callback with two known targets, then a call with an unresolved target. | Both readers work. The bad index calls neither. The proof covers both known destinations and fails on the unresolved one. |
| 06-E · C5–C6 | Try a direct tail call to self, a cycle through a selected archive member, a table cycle and a return path through assembly. Then share a leaf without a cycle. | Each cycle fails with a path. The shared leaf passes. An unselected archive member adds no calls. |
| 06-F · C3–C4, C6 | Use a restricted parser to process valid input at the declared nesting limit, then one level deeper. Retry the first input. | One useful error at the limit violation. No stack overrun, leaked workspace or damage to earlier output. The retry succeeds. |
| 06-G · C6–C7 | Remove one assembly target description, then exhaust the checker workspace in a separate run. | Both builds stop before replacing the working image. The failed check is identified. |
| 06-H · C1, C5, C7 | In both offline generations, use a callback whose destinations the checker cannot establish. Try an ordinary tool, an unselected Executive service and a critical driver selected for a proof. | The first two builds need no proof. The critical build rejects the unresolved edge in both generations. |
| 06-I · C2–C3 | Call `encode_count` with `UINT32_MAX`, then `(size_t)UINT32_MAX + 1`. | The first call stores the maximum. The second returns `false` and leaves that field unchanged. |
| 06-J · C2–C3 | Use `max_records` for a fixed array and an assertion. Compile a local enum and the C2 opcode enum. Try a new enumerator of 256, then decode byte 3 with the original reader. | The array has 64 entries. Both enum forms compile. The compiler rejects 256. The reader rejects 3 before dispatch. |
| 06-K · C3–C4 | Use `size_t` operands to add one to `SIZE_MAX`, subtract one from zero and multiply `SIZE_MAX` by two. Try a representable product one byte larger than the free space. | Each overflow is reported. The last multiplication succeeds and the reservation fails. None of the four requests advances the arena cursor. |
| 06-L · C3, C7 | Exercise all 3,000 combinations of three operations and ten standard types in each of three positions. Include negative operands, limits, narrowing and widening. Stream the cases in batches. | Both the overflow flag and stored value agree with independent mathematical results for each case. No large test table needs to reside in RAM. |
| 06-M · C2, C5 | Compile a union with no tag and the token layout example. Compare an object pointer with `nullptr`, `0` and `(void *)0`. Use each to initialize a nullable pointer. | Both unions compile. All three comparisons agree. All three initializers are valid. Never call through the null value. |
| 06-N · C2–C3, C6 | Include a guarded header twice. Toggle a build switch. Use a function-like macro to call `ckd_add`, then a macro that expands into a recursive call. | The guard and switch work. The first macro passes. The restricted build identifies the cycle in the second case. |
| 06-O · C1–C2, C5–C7 | Compile a recursive function and a writable table with a proven finite set of call targets as ordinary C23, then in a privileged build. Repeat with iteration. | Ordinary C23 accepts both examples. The privileged build rejects the cycle. The iterative replacement passes with all targets accounted for. |
| 06-P · C2 | Pass and return a pointer-length structure between independently compiled C functions on x86-64. Repeat with the last argument registers occupied. | Argument placement, return storage and stack alignment agree with the selected native convention. Both fields survive each call. |
| 06-Q · C1–C3, C6–C7 | Select a critical Executive service for a proof. Link its loop with the temporary frame released on each iteration. Then allow the stack to grow across iterations without a proven limit. Repeat in both offline generations. | The bounded version passes without a termination proof. The second link fails with a path to the growth site and preserves the working image. |
| 06-R · C6–C7 | Build a recursive routine with a proven depth of two in the microkernel and in an Executive service selected for a proof. Replace it with a bounded iteration. | Both recursive builds fail under the current profile even if the frames fit. The iterative replacements pass. |
| 06-S · C1, C4–C7 | Use a recursive parser with callbacks and heap storage in a compiler. Link the same helper into the HAL, then an unselected Executive service. | The HAL rejects recursion even in imported code. The tool and service may use the helper subject to available memory and normal failure checks. |
| 06-T · C1–C2, C5–C7 | Build an Objective-C23 receiver with two permitted implementations in a selected critical service. Omit one runtime edge and then add an unbounded dispatch path in separate attempts. Repeat for an unselected service. | The critical link needs complete target coverage and stack bounds. Neither incomplete attempt can publish. No proof is required for the unselected service. |
| 06-U · C2, C6–C7 | In a selected critical service, let an implicit release call the same destruction path through a strong field. Try again with a loop and a complete acyclic proof. Exercise cleanup after partial construction and with a shared tail. | Reject the cycle even when the test list is short. The proven loop fits its budget, releases each exclusively held instance once and leaves surviving owners’ links intact. |
| 06-V · C1–C2, C7 | Build the [C client and Objective-C provider](../../scripts/probe-base/README.md) from unchanged sources with Clang and the native tools. Exercise their shared header in both modes. | Both builds agree on fields, results and failures. Record missing features separately for each compiler. The offline builds require no host Clang. |
| 06-W · C2, C5–C6 | Send `position` through one protocol call site to the open and slice with optimizations enabled. Try linking an initializer that exchanges the methods into both a critical and an ordinary Executive service. | The valid builds return 5 and 35. Both reject the exchange. The tables are read-only before the first initializer runs. |
| 06-X · C2 | When userland supports swizzling, warm the lookup cache, save the slice implementation and exchange it with a compatible method returning 99. Repeat the original send in a second process. | The first process sees 99 through a fresh send and 35 through the saved pointer. The second process still sees 35. |

**Next evidence.** Build representative loader, parser and service routines. Measure the cost of the largest inputs and identify any C23 facilities the candidates lack. Evaluate a new restriction only if a specific risk or cost warrants it under ADR 0002.
