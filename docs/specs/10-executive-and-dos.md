# 10 · Executive and DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Opening draft** · Requires [04 Execution ABI](04-execution-abi.md), [05 Boot policy](05-boot-policy.md), [07 Microkernel and HAL](07-microkernel-and-hal.md) and [08 Disk and recovery](08-disk-and-recovery.md) · Informs [P1 Self-hosting](02-reference-machine.md#p1--two-workloads-to-demonstrate)

**DOS is the whole base operating system.** A person at the prompt can inspect the machine, edit a file, build a program and run it. The shell and the tools that ship with it give DOS much of its character. A user who replaces the shell or boots into a desktop is still running DOS.

Keep the system as small as the work allows. Editing text should require no window system. Running a graphical program should bring in the services that program needs. The test for a new dependency is which user task would fail without it.

You save `COPY.C`, start a build and continue editing. The compiler stops responding. You switch to the prompt, inspect the build, cancel it and return to your unsaved edit. What has to keep running for that to work?

**Must** identifies a requirement. **Proposed** identifies a design to test. The `INFO` command is required. Other command names and example output are illustrative.

## E1 · Who runs the machine

The microkernel enforces isolation, grants, job commitments, scheduling and message delivery. The **Executive** supplies system services in user space. Each service runs in a separate EL0 process in the [Executive job](08-disk-and-recovery.md#d6--services-in-the-executive-job). A shared guarantee gives services a common memory budget. Each still needs its own grants to call a sibling or map a buffer.

Executive services may use full C23 and [Objective-C23](06-base-languages.md#objective-c23-in-the-executive). Use ARC for local Objective-C ownership. Select critical services explicitly for static stack proofs. All services remain isolated and accountable for their resources. The built-in command interpreter is an ordinary user process outside the Executive. The [immutable release](03-installation-trust.md#t4--scope-of-trust) protects the copy available for startup and fallback. Its running instance receives only the grants provided at launch or explicitly granted later. A user can choose another everyday shell.

**Shared functions.** The editor, shell and command-line tools use the same Executive services. Use small libraries where several programs need the same complex operation. A library runs with its caller’s grants. For example, a reusable text reader can assemble a line across several reads. The file service controls which revision is open and whether another writer can open it. The editor can keep reading while the shell is stopped.

### Objective-C base library

Follow the [Clang source compatibility goal](06-base-languages.md#clang-source-compatibility). Keep public C interfaces usable from ISO C23. Use ordinary Objective-C classes, protocols and ARC for local implementations. The Executive must work without Foundation or an `NSObject` hierarchy. Host experiments may use platform frameworks when they identify those dependencies.

**Proposed public root.** Start with two methods for constructing a local instance.

```objective-c
__attribute__((objc_root_class))
@interface Object
+ (instancetype)alloc;
- (instancetype)init;
@end
```

The compiler supplies ARC operations and field cleanup. The runtime manages instance storage, reference counts, class metadata and message dispatch. Keep manual ownership operations out of the public interface. A subclass can implement [`-dealloc`](https://clang.llvm.org/docs/AutomaticReferenceCounting.html#dealloc) to relinquish a handle or other resource outside ARC. ARC supplies the superclass call. Cleanup must never publish a draft.

**Local type information.** Provide runtime functions to query the actual class, its ancestry, declared protocol conformance and available selectors without sending an overridable message. Leave room for a proxy to describe itself differently through a method such as `-class`. Neither answer establishes authority. Use pointer equality for local instance identity. Express value comparison, hashing, copying and [service behavior](#proposed-interface-contracts) through protocols as needed.

**Dispatch in services.** Follow [06 C2](06-base-languages.md#dynamic-dispatch-and-method-replacement). A service may select a different receiver for each request. It must never swizzle a method. Swizzling a proxy in an application cannot change the service’s method bindings or widen a grant. The service checks the live grant on every request, even when the proxy claims to support the operation.

A service can expose thousands of inspectable objects through one receiver backed by a table of C records. A service handle and a local object pointer have separate lifetimes. Only objects exposed through the Executive require [inspection](#inspection-and-info).

Start with caller-owned buffers, counted text and byte spans, typed status results and the collections a service actually uses. The [inspection experiment](../../scripts/probe-base/README.md) returns a small page of fields directly to a C caller. It needs no boxed numbers, dictionary or string conversion. Keep formatting in the DOS client. Add shared library facilities when a concrete service needs them.

**Library dependencies in source.** Clang’s [object literals](https://clang.llvm.org/docs/ObjectiveCLiterals.html) can introduce class dependencies. For example, `@42` and `@[item]` expect `NSNumber` and `NSArray`. Prefer ordinary integers and typed buffers in base services. Indexed subscripting can use a method on a Mega-DOS class directly.

### What is an object?

An **object** is a resource the Executive can refer to as an individual. Its service can tell whether two references still designate the same thing, when that thing ceases to exist and what a caller can do with it. The filesystem gives some objects persistence. [08 D4–D5](08-disk-and-recovery.md#d4--projecting-properties-from-typed-streams) already use this model for files and their projected contents.

**Identity and access.** Consider a build visible as both `/Jobs/7` and `BUILD:`. Two bindings name one job. A process with a direct grant can work with it even if neither name appears in its namespace. An inspector and a supervisor can hold different grants to that object. Each process uses its own handle. Closing the inspector’s handle leaves the build running. If the job ends and its number is reused, the old reference cannot reach the new job.

**Common model.** Ask what this object is, which interfaces it supports and which operations this caller may perform. A UTI describes a type. An interface describes behavior. A grant supplies authority. A type declaration in a file cannot give the file the behavior or privileges of a live job. Basic operations must work with the type registry absent.

| An object can offer | Example | Meaning |
| --- | --- | --- |
| Properties | A job’s current memory use | Read a typed value. A later query can return a different value for the same job. |
| Streams | A console’s output stream | Send bytes. The stream can support writing without supporting seeks or replay. |
| Named children | A ZIP archive’s directory view | Look up and open a member with its own identity within that archive revision. |
| Other operations | Cancel a job | Request an action through the job control interface. Reading job status gives no permission to cancel. |

All objects support [inspection](#inspection-and-info). The behaviors above are optional. A plain file can still consist of a single main stream. A directory and a job can both offer enumeration if they expose children. A command such as `DIR` can use that one interface. The service supplies the result and enforces the caller’s rights.

**Cost and lifetime.** Give the service freedom to represent identity within its own scope. A stored file has an object ID scoped to its filesystem. The selected tree determines which state is visible. A ZIP member can use a pinned archive revision and member key. A live job needs an identity valid for that particular run. No universal UUID, disk record or permanently allocated entry in the object manager is required. If the service can no longer identify the original target, report the reference as stale. Never silently resolve its former name again.

### Opens and delegation

Opens, streams, transactions, directory enumerators and namespace views are first-class objects. A service can expose each independently through a grant, even when the object has no name. A file owns its content. Each open carries its own access mode, sharing agreement and position in the selected stream. There is no requirement to allocate a separate Objective-C instance for every object.

Open a file containing `ABCDEFGHIJ` twice. Call the opens A and B. Delegate a read handle to A to a helper. The helper gets a fresh local handle with its own rights and lifetime. Both handles to A **must share its cursor**.

| Operation in order | Result | Cursor A | Cursor B |
| --- | --- | --- | --- |
| Read 3 through A | `ABC` | 3 | 0 |
| Helper reads 2 through its grant to A | `DE` | 5 | 0 |
| Read 2 through B | `AB` | 5 | 2 |
| Helper releases its handle. Read 2 through A. | `FG` | 7 | 2 |

Serialize cursor changes on the open, including across processes. Advance by the actual byte count. A short read advances only that far. If the reply is lost after delivery, the position may have changed under [07 K5](07-microkernel-and-hal.md#k5--calls-delivery-and-replies). Never silently repeat a consuming read. A new open gives an independent position subject to [08 D13](08-disk-and-recovery.md#d13--access-sharing-and-visibility).

**Atomic writable opens.** The file library can present one file to the application while holding an open and a separate transaction under [08 D12](08-disk-and-recovery.md#open-and-transaction-lifetimes). Share the open when delegation is permitted. Keep the transaction grant with its sole owner. The library routes an owner’s explicit close, commit or abort through that transaction. Closing a borrowed handle drops only that reference. ARC cleanup releases handles without requesting publication.

For example, an editor shares a read handle with a helper and then exits. The helper can finish reading the published file at their shared position if its grant remains live. It cannot recover the editor’s unpublished changes. A pending create that never published leaves the helper with a stale handle.

### Inspection and INFO

Every object the Executive exposes **must support read-only inspection**. This includes anonymous opens, transactions, enumerators, projected objects and live jobs. The responsible service answers for the object using the caller’s grant. Internal Objective-C instances and C records need no inspection method of their own.

The DOS environment **must provide** `INFO` as an ordinary client of this interface. Resolve the supplied name in the caller’s namespace and inspect that target. A program holding a handle can inspect the same object without a name. The prompt may issue the call itself when its grant cannot be delegated. Give the command no special authority. An authorized user might see the following for the build in [E3](#e3--keeping-control-of-a-build).

```text
> INFO BUILD:
Job 7     running
Memory    4 MiB resident minimum   7 MiB committed maximum
Usage     5 MiB resident           6 MiB allocated
          Used / limit
Workspace 384 / 1024 KiB
Handles   43 / 256
File pins 17 / 128
I/O       6 / 32 outstanding
Threads   4 / 16
Supports  Inspect  JobStatus  Cancel
Allowed   Inspect  JobStatus
```

Show authorized [job charges and limits](01-jobs-and-memory.md#j8--resource-accounting-and-safe-failure) from the owners’ existing counters. These figures illustrate a report. They set no default limits. File pins count distinct revisions charged to this job. Usage can change between pages. Never present an unknown value as zero or unused headroom as a reservation.

- **Filter at the source.** Start with the kernel-supplied view and rights of the invoked grant. Report the kind or UTI, versioned interfaces, permitted operations and typed properties only to the extent authorized. The example permits discovery of cancellation support without granting cancellation. Another caller may be unable to discover that interface at all. Omit hidden facts, including their names and counts. Filter before paging so hidden entries cannot create extra pages. Refuse unauthorized inspection without returning object details.
- **Keep inspection observational.** Return no usable handles, raw addresses or private contents. Never consume input, advance a shared cursor, publish a draft, change a lock or enumerate children as a side effect. A report grants no authority. Recheck every operation at use under [01 J2–J4](01-jobs-and-memory.md#j2--delegation).
- **Keep the basic report available.** Use information the owning service already has. `INFO SRC:TOOLS.ZIP` can describe the stored file without starting a ZIP reader. Inspecting an already exposed archive view describes that view. The basic command works without the type registry, indexer or machine monitor. Render unfamiliar field identifiers generically and quote control characters in displayed text.

**Bind every page to the original grant.** Check the same live grant, endpoint instance, target, interface view and inspection authority on every fetch. A second grant cannot resume the report even if its rights and view match. Reject a mismatched continuation without returning fields or disturbing the original report. On revocation or replacement, stop and report the interruption. Revocation cannot retract fields already delivered. Never splice another object’s fields into a report or present a partial report as complete.

**Proposed representation.** Return versioned, typed fields in bounded pages within [04 A6](04-execution-abi.md#shared-targets). The proposed 256-byte reply limit includes framing. A continuation names only a position in a report. Keep its binding to the grant in bounded service state, check it against kernel-supplied identity and reject stale positions. A continuation carries no rights.

### Proposed interface contracts

An interface groups operations with the same meaning across implementations. Define the arguments, results, rights, side effects on shared state and failure behavior for each operation. Version the interface independently of the class or process that implements it. The names below illustrate how small the contracts could be.

| Interface | Operation | Observable behavior |
| --- | --- | --- |
| Inspectable | Describe the target | Return only the facts visible through this grant. |
| Readable | Read up to a requested byte count | Return the bytes actually read. For an open, consume them from its shared position. |
| Writable | Write bytes | Report the actual byte count. Writing to an atomic draft leaves publication to its owner. |
| Seekable | Set the position | Change the position of that open for all its holders. A readable source can omit this interface. |
| Enumerable | Begin enumeration | Return a new enumerator. Starting a second enumeration gives it a separate position. |
| Lookup | Resolve a child by name | Enforce the view boundary and the caller’s grants even if enumeration is unavailable. |
| Enumerator | Next | Advance that enumerator and return the next visible entries or the end condition. |
| Transaction | Commit or abort | Decide the pending changes within the transaction’s scope. Check separate authority for each action. |

A service checks each operation independently of [inspection](#inspection-and-info). For example, a successful lookup does not imply the caller can list adjacent entries.

**Across processes.** Use the [04 A6](04-execution-abi.md#a6--service-calls-and-buffer-lifetime) handle and operation to select a versioned request. The service validates the [interface view and rights](#local-interface-discovery) before decoding operation-specific fields. A reply distinguishes transport failure from the service’s result. Return objects as [grant attachments](07-microkernel-and-hal.md#returning-grants). Never interpret an incoming integer as a local object pointer, method address or Objective-C selector.

**Inside a service.** A typed C function or an Objective-C protocol can implement the same operation. A C client can read from either service. One call into a service can involve several local method calls. Keep receiver selection and runtime metadata private to the service. The [Readable probe](../../scripts/probe-readable.m) shows how a service might ask a local receiver to fill its own buffer. A client cannot select an arbitrary method by supplying a string.

### Interface definition language

Define each public Executive service interface once in a dedicated **interface definition language (IDL)**. The [interface compiler](09-native-tools.md#generating-service-interfaces) generates client calls and service dispatch from the same declaration. An Objective-C proxy implements each declared method as an ordinary call to the C binding. A service can keep private protocols and helper methods local. Only documented, versioned IDL operations may cross the service boundary. Provide no private operation numbers, selector lookup or fallback dispatch for undeclared calls.

**Proposed first vocabulary.** Give each interface a stable identity and version and each operation a stable number. Never reuse a retired number within that interface. Describe requests, replies and service errors with fixed-width integers, booleans, enumerations, records and bounded byte or element sequences. Distinguish a transferred grant from every numeric field. Declare the required rights and the operation’s effects on shared state. Keep transport failures separate from service results. Leave the spelling and encoding open. See [Cap’n Proto’s numbered declarations](https://capnproto.org/language.html) and [FIDL’s bounded vectors and typed handles](https://fuchsia.dev/fuchsia-src/reference/fidl/language/language).

For a local call, check maximum encoded request and reply sizes, including framing, against [04 A6](04-execution-abi.md#a6--service-calls-and-buffer-lifetime). Reject an oversized inline declaration or use an explicit bulk transfer. Check actual lengths and grant attachments again at the receiver. The service checks live authority and the operation’s preconditions even for calls made without the generated client.

The generated binding supplies [one private reply page](04-execution-abi.md#calling-a-service) for any inline outputs. A synchronous call has room for one result. The binding can reuse that storage after consuming the result. An oversized reply leaves the slot empty and available for correction while the call remains live. For variable-length reports, request another bounded page explicitly under [inspection](#inspection-and-info).

For example, fetching an inspection page leaves the target untouched. Reading the next bytes from an open consumes them for every holder of that cursor. If delivery succeeded and the reply was lost, report the uncertainty under [07 K5](07-microkernel-and-hal.md#k5--calls-delivery-and-replies). A generated proxy must never silently repeat a consuming read.

### Interfaces as types

**Interfaces are first-class IDL types.** An operation can accept or return a `Readable`, and a record can contain one. The value refers to an object through a grant. A file open, a ZIP member and a remote stream can all satisfy the same contract. An interface reference crossing a process boundary requires real grant transfer even when nested inside a record. Each returned reference uses one [reply grant slot](07-microkernel-and-hal.md#returning-grants), including a reference implementing several interfaces.

**Proposed composition.** Write `Readable & Seekable` to require both interfaces on the same object through one grant. For an open, both operations use the same cursor. Deliver the complete result or report failure. A pipe offering only `Readable` can satisfy a copier but cannot satisfy this result. Two independent references require two fields. Never combine separate grants implicitly.

Keep each operation’s identity within its declaring interface. Reversing the order of the interfaces changes nothing. A common combination can have a local type alias without a new interface number, extra handle or additional request. Use [Objective-C protocol lists](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/ProgrammingWithObjectiveC/WorkingwithProtocols/WorkingwithProtocols.html) such as `id<Readable, Seekable>` and [Swift protocol composition](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/protocols/#Protocol-Composition) such as `any Readable & Seekable`.

**A narrower type leaves the grant unchanged.** A local routine accepting `Readable` can use the same reference without reopening the stream. A cast may recover a method the type omitted only within the grant’s fixed view. To give a helper process read access alone, explicitly [delegate](01-jobs-and-memory.md#j2--delegation) a grant without seek rights. Even a proxy implementing both methods cannot use that grant to seek. Recheck rights on each operation. Revocation affects all views of the revoked grant.

### Local interface discovery

**Discover interfaces locally.** Supply the caller’s view of the interfaces with the reference. Testing for a known interface must require no additional IPC or HTTP request, even on first use. The result type already promises its required interfaces. For example, `Readable & Seekable` needs no extra description of either one. A result promising only `Readable` can advertise optional seeking.

**The advertised interfaces and their versions must remain fixed for the lifetime of each handle.** Establish the set when delivering the handle, including any optional interfaces. A new handle to the same object may advertise a different set. Delegation filters the new holder’s view without changing the original. A change in object state, an operation failure or a later inspection cannot add, remove or upgrade an interface on an existing handle.

For example, a stream may initially permit only sequential reading. Once the service has buffered the complete stream, it can offer seeking through a new handle. The original handle still advertises sequential reading alone. A client can keep using its original view without checking for interface changes.

**Bind the view to the grant.** The authorized issuer selects supported interfaces and versions for the recipient. The kernel protects that selection and delivers it with the handle at launch, in a request or in a reply under [04 A5–A6](04-execution-abi.md#launch-record). Delegation can remove optional versions. It cannot add or substitute a version. Reject a binding that no longer satisfies the required type. Omit any reason an interface is absent. The client can answer discovery questions locally, even after copying the reference. A cached answer cannot restore a revoked grant.

**Check every call at the service.** For local calls, the kernel checks the envelope and live authority to call the endpoint. The dispatcher takes the view and rights only from the kernel. Apply these checks even to callers that construct their own messages.

1. Resolve the operation against the documented interfaces and exact versions visible through this grant. For a hidden, absent, unknown or undeclared operation, return the same `unsupported` result with no details or grants. Use identical reply bytes for these cases. Check visibility before operation-specific rights or argument decoding. Never fall back to another version.
2. For a visible operation without the required rights, return `denied`. Neither refusal may reach the implementation or change the object.
3. For a visible, authorized operation, validate its arguments, attachments and preconditions before invoking it.

For example, give one process two grants to open 91, both with read and inspection rights. Both share the cursor. Neither the target ID nor the rights distinguish the views.

| Grant | Visible stream interfaces | Raw request for Seekable v1 |
| --- | --- | --- |
| A | Readable v1 | `unsupported`, even if the sender copies B’s mask |
| B | Readable v2 and Seekable v1 | `denied` |

Even a grant carrying the seek right receives `unsupported` if its view hides Seekable v1. [Inspection](#inspection-and-info) through A omits seeking entirely. Inspection through B can show that seeking exists and is denied.

**Proposed representation.** Generate one read-only descriptor per versioned contract, shared by all matching references in a process. It identifies required interface versions and assigns stable bits to optional ones. Keep grant identity, rights, lifetime and cursor out of the descriptor. The [A5 layout](04-execution-abi.md#launch-record) packs the descriptor identifier and optional mask into the existing flags word. The [host experiments](../../scripts/probe-inspection/README.md#interface-discovery) examine discovery exchanges and [raw calls](../../scripts/probe-inspection/README.md#grant-views).

### Local calls and network RPC

Use kernel-mediated IPC locally. **HTTP is the standard transport for network RPC.** Keep the interface independent of its transport bindings, as in [WSDL 2.0](https://www.w3.org/TR/wsdl20/). The local build must work offline without an HTTP stack. A network binding can map an operation to an HTTP method and route without changing the service contract. Negotiate HTTP versions separately, allowing fallback through HTTP/1.1.

**Proposed network binding.** Expose only explicitly selected operations. A route identifies a target. Enforce the same visibility and rights checks on each remote call using the server’s binding. A hidden route must return the same response as an absent one. A path, a serialized local handle or a client’s declaration of rights cannot supply a grant. Leave local grant transfers unexported until the network binding defines equivalent delegation, lifetime and revocation rules.

| Operation | Proposed HTTP mapping | Reason |
| --- | --- | --- |
| Fetch an inspection page | `GET /objects/{object}/inspection/{page}` | The page can change between requests. Filter it for this caller and return [`Cache-Control: no-store`](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2.5). |
| Consume bytes at an open’s cursor | `POST /opens/{open}/read` | Advancing the shared cursor is an intended state change. Report a lost outcome even if the client reconnects using another HTTP version. |

Check the mapping against the operation’s [safety and idempotency](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2). For example, reject a consuming read mapped to `GET`. Connection fallback cannot justify replay after possible delivery. Keep streaming, payload formats and network authentication open for the networking design. [Smithy’s HTTP bindings](https://smithy.io/2.0/spec/http-bindings.html) illustrate how to specify routes separately from operation behavior.

### Protocols and Swift clients

**Proposed mapping for full userland.** Define the meaning of each operation once. Use a C call over handles and bounded records, an Objective-C protocol on a local receiver and a Swift protocol with native result and error types. A Swift client can wrap a local Objective-C proxy where the port supports it or call the same C interface directly. Preserve the distinction between transport failure and service refusal. Exchange only the versioned records and grants across processes. Keep language-specific dispatch and ownership local.

Choose the smallest contract that describes the operation. A copier needs `Readable` and `Writable` on its two ends. A directory tool needs `Enumerable`. A client that looks up one child needs `Lookup`. Neither lookup nor enumeration automatically implies the other. Keep independent behaviors composable, with shared semantics for cursor movement, ownership, errors and revocation.

For example, `inspect_page` can fill a caller’s bounded buffer. A local Objective-C proxy can implement `Inspectable` by making that call. A Swift wrapper can check the result and return a `ReportPage` value. Sharing the operation lets a C shell, a Swift inspector and a graphical properties panel display the same fields without parsing one another’s text.

| Executive operation | Proposed Swift surface | Guarantee to preserve |
| --- | --- | --- |
| Inspect an object | `try object.inspect(page: …)` | Each fetch checks the grant. A delivered page of copied fields can be read repeatedly. |
| Begin enumeration | `try directory.entries()` | Each successful call creates an independent cursor. Copies of a reference to one cursor share it. |
| Advance an enumerator | `try cursor.next()` | Reserve `nil` for a clean end. Report a stale view, revocation or I/O failure as an error. |
| Read a stable local page | `Collection` over entries | A saved index revisits the same element in that unchanged page without a service call. Use `RandomAccessCollection` only for constant-time index movement and distance. |
| Read from an open | `try source.read(into: …)` | Consume the actual byte count from the shared position. A second wrapper cannot manufacture an independent open. |

Swift’s [Sequence](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/Sequence.swift) allows single-pass traversal. Its ordinary iterator cannot throw. Keep the throwing cursor separate from `IteratorProtocol` so a failed fetch cannot silently shorten a listing. A [Collection](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/Collection.swift) adds finite, repeatable indexed access. A pinned revision stabilizes content but a later fetch can still fail. Keep paging explicit so that iterating a directory never requires copying the whole listing into RAM.

The [host experiment](../../scripts/probe-inspection/README.md) exercises both Swift bindings. The Swift application target remains separate from the [16 MiB offline rebuild](02-reference-machine.md#p1--two-workloads-to-demonstrate). The base system must supply `INFO` without requiring Swift.

### Collection indices

Support **integer and opaque indices** for local collections. Use an integer position for a dense buffer. For variable-length records, let the collection supply a small value that callers can copy, compare and advance without allocating an object per step. For example, the next record after byte 2 might start at byte 5. Only the collection knows how to find it.

An index identifies a position in a view. Advancing a copy leaves the original usable. A slice preserves the parent’s indices for its elements and checks its own bounds. The end position can be compared but cannot be read or advanced. An index neither keeps storage alive nor grants access. Live service cursors and report continuations retain their separate rules.

**Working size.** Use **16 bytes** for a local opaque index. Revisit this choice if real collections show a better tradeoff. A local Objective-C method can take and return the plain C structure by value. At the [04 A1](04-execution-abi.md#a1--calls-between-c-and-assembly) boundary use caller storage and an explicit status. Swift’s [`Collection.Index`](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/Collection.swift) needs an ordering that two indices can evaluate without a receiver. Comparing saved positions cannot establish that they are still valid.

#### When indices expire

**Generation rule.** A checked opaque index **must** carry a 64-bit generation and a 64-bit position. Issue generations from a process-wide counter. Each independently created collection starts with a fresh generation. A copy or slice that preserves positions inherits the source generation. On a committed structural edit, give only the changed view a fresh generation. Each view stores its current generation. Reading or advancing a position checks that local value and needs no access to the counter.

A generation describes which positions are valid. Two copies can have different values in those slots and still accept the same indices. Never use the generation to decide whether bytes are equal, storage is shared or a [file revision](08-disk-and-recovery.md#d10--object-identity-across-names-and-histories) is current.

| Change | Effect on existing indices |
| --- | --- |
| Replace a value in the same slot without changing the position scheme | Keep them. The saved position reads the new value. |
| Insert, remove, append or change record boundaries | Invalidate all positions in the changed view, including its old end. |
| Move or copy storage without changing the meaning of any position | Keep the generation. A retained snapshot or slice of the original keeps its own positions when the writer diverges. |
| Fail an edit before publication | Keep both the old contents and their generation. |

In the [generation experiment](../../scripts/probe-indices/README.md), replacing `B` in `AB` gives `AX`. Position 1 now reads `X`. Save a snapshot and insert `Z` at the front. In `ZAX`, offsets 1 and 2 are both in bounds. Reject the old position and the old end on the changed view. The saved position still reads `X` on the snapshot. This distinction matches Swift’s [element replacement](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/MutableCollection.swift) and [structural mutation](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/RangeReplaceableCollection.swift) contracts.

A checked operation must validate the generation, bounds and element boundary before use. Report a stale index separately from normal end. Protect validation and access together with the same lock or use one immutable version throughout. Publish contents and generation together. Never recycle a generation on address reuse or counter wrap. If no fresh value remains, refuse the structural change. Bare integer indices carry no generation. Bounds-check them and require callers to discard them on invalidation or use a checked position instead.

### Copy-on-write collections

**Independent values.** Editing one local collection value must leave its copies unchanged. This covers the elements stored in each position and their order. If an element refers to a mutable object, two copies can still refer to that same object. Copying a collection of handles cannot duplicate a grant, give an open a second cursor or publish a file edit.

**Objective-C storage.** Ordinary assignment of an object pointer creates another reference to the same instance. Provide an explicit operation to branch a collection into an independent descriptor. Descriptors can share backing storage. The Objective-C implementation owns the decision to copy payload bytes. Before a write, isolate the affected shared storage. Reuse private storage when safe. Keep mutable access exclusive throughout the edit. A change in storage alone preserves [index validity](#when-indices-expire).

**Swift values.** Wrap the descriptor in a private owner. Assignment can share the owner. Before mutating, branch the descriptor if the wrapper cannot establish exclusive ownership. Even a unique owner can refer to shared blocks, so leave payload copying to the Objective-C implementation. Never expose a mutable alias to a value’s private storage. When wrapping an externally mutable collection, take an independent branch first.

**Memory.** Charge storage to the job under [01 J5](01-jobs-and-memory.md#reservations-within-a-job). The allocator and collection library handle preparation and cleanup. The kernel needs no collection-specific operation. For a fallible edit, prepare the entire change before publishing the new contents and any new generation together.

**Proposed allocator example.** Copy a 64 KiB buffer in sixteen shared chunks of 4 KiB. If an edit touches two shared chunks, [prepare the operation](01-jobs-and-memory.md#reservations-within-a-job) with 8 KiB of private payload space plus any required metadata and scratch space. Keep the affected range exclusive while editing. For a fallible edit, return an error on preparation failure and leave both copies and their indices intact. A promise to write anywhere in the buffer would need room for all sixteen chunks in the worst case. If the application requires the edit to proceed and cannot obtain the memory, [stop the process](01-jobs-and-memory.md#when-an-application-runs-out-of-memory).

**Objective-C library experiment.** The [host probe](../../scripts/probe-cow/README.md#value-assignment-in-objective-c) uses Clang’s ARC-managed structures and passes a variable’s address to an edit function. The function branches once per batch and replaces the caller’s descriptor on success. Use existing language constructs for independent edits. Preserve ordinary pointer assignment. The choice of library interface and storage granularity remains open.

## E2 · From the first process to the prompt

**Proposed startup order.** Use the initial process in [07 K2](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read) as the Executive supervisor. Start with explicit handles from each startup recipe. The first processes can have empty namespaces. In particular, the file service can read the disk before any process can resolve `SYSTEM:`. Starting the object manager must never require a lookup through itself.

| Step | Who acts | Evidence of readiness |
| --- | --- | --- |
| 1 | Supervisor | Redeem the authorized startup recipes. Include enough launch machinery in the handoff image to start the next services by verified reference. The supervisor needs neither the drivers’ device registers nor the right to confirm a release. |
| 2 | Console driver, console service and storage driver | Establish independent paths for console I/O and block I/O. The console can report a storage failure without loading an error catalog from disk. |
| 3 | File service | Read a known block through the storage driver with loader I/O retired. Verify the mounted system snapshot. Use the verified selection to load remaining services under [05 B3](05-boot-policy.md#b3--decide-which-bytes-may-execute). |
| 4 | Object manager | Establish the trusted system roots from the selected snapshot. Prepare the built-in shell’s namespace from explicit grants and the immutable baseline. |
| 5 | Program launcher | Use the trusted system reference to start the protected command interpreter. Demonstrate the console path and launch a fresh process through the interpreter. |
| 6 | Health service | Verify the immutable core. On a trial, confirm only the running system and attempt under [05 B4](05-boot-policy.md#b4--confirm-only-the-running-attempt). |
| 7 | Machine state service and health service | Open the selected machine state, finish migrations and verify mandatory software and services. Only the health service may then request acceptance of the trial pair. |

**Reserved swap.** Steps 1–3 run entirely in RAM. After step 3 the supervisor may start the pager with an explicit grant to [reserved extents in the VM subvolume](08-disk-and-recovery.md#vm-subvolume). Keep its dependencies resident and satisfy [07 K3](07-microkernel-and-hal.md#k3--memory-and-authority) before admitting work against that space. If paging cannot start, report the reason and continue within RAM where possible. The same health checks still apply.

The health check must work without a user signing in or typing a command. Try a small test program with only a completion channel. Check its identity and exit. Printing a prompt alone cannot establish that launching works. If a required check fails, withhold pair acceptance and follow 05. Report whether the immutable core or machine setup failed. A broken optional shell or desktop must leave the protected interpreter reachable.

**Configuration order.** The system supplies the as-shipped baseline. Machine settings, driver configuration, required services and shared software registrations stay with the machine. Personal settings travel with `USER:`. Allow each layer to extend or override defaults within its authority. Protect the minimum required for Executive startup and user entry. A user cannot disable mandatory machine services or change machine state without administrative authority. Bring up the personal environment only after machine readiness.

### Proposed resident services

A working prompt can read and write ordinary files, run a program, run `INFO` on a job and stop it even under memory pressure. Keep the following functions available without starting another service from disk.

| Resident function | What must keep working |
| --- | --- |
| Executive supervision | Handle faults, start or restart authorized services, preserve a minimal diagnostic path and tend an armed watchdog. |
| Object manager | Maintain the Executive namespace and construct job and process views under [E4](#e4--opening-a-file-and-starting-a-program). |
| Program launch and job control | Start a program with its grants, supervise the session, inspect or cancel authorized jobs and report exit status. The kernel enforces admission and revocation. |
| Console service and console driver | Deliver input, switch to the prompt and report failures independently of ordinary disk access. |
| File service and boot storage driver | Reach the selected system and working files, open streams and complete or reconcile saves. |
| Pager when swap is active | Service faults and complete page transfers using reserved memory and I/O capacity. |

These are responsibilities. Count separate processes, stacks and page tables for each actual service under [08 D6](08-disk-and-recovery.md#d6--services-in-the-executive-job). The shell is an ordinary client. Its protected image must remain available when the user chooses a different shell.

**Needed during startup.** Read the required machine settings and complete migrations before declaring readiness. Keep the small set of live settings required for ordinary operation. Migration workers and the trial health check can exit after their work is durable and ongoing duties have transferred. Keep the state service running while it owns live state that cannot safely be reopened.

**On demand.** Start richer configuration queries, other device drivers, access methods, the type registry, indexing, package handling, update preparation, networking, audio and graphics when authorized work requires them. Keep both [offline rebuilds](09-native-tools.md#n5--proving-independence) independent of those services.

A registered name can exist while its provider is stopped. Listing names must not start providers. Only a permitted operation can request activation through the supervisor. For example, copying a ZIP file needs only the file service. Opening its directory view can start the ZIP reader. Reject circular startup dependencies. A failed optional start must leave essential services usable.

Reserve capacity for cancellation, fault reporting and essential I/O before admitting optional work. On the [16 MiB workstation](02-reference-machine.md#p1--two-workloads-to-demonstrate), measure physical usage, swap use and unused commitments separately at the first prompt, after the first optional activation and after releasing its last client. Include the peak while starting the service. An idle provider can exit only after settling outstanding operations and accounting for its live grants.

## E3 · Keeping control of a build

**Proposed session layout.** Give the shell, editor and build separate jobs. Keep the console service and job supervision in the Executive. The user must be able to return to the prompt, inspect a stalled build and request cancellation without the build answering a message or surrendering memory.

**Under pressure.** Keep the entire route from console input to a visible result available, including [service dispatch](07-microkernel-and-hal.md#queue-order-and-storage). When ordinary capacity is exhausted, protect enough capacity for **one user-directed file operation at a time**. The user can list a directory, read a file, copy it out, save work or delete a file within the usual grants and [storage constraints](08-disk-and-recovery.md#allocation-groups-and-pressure). Allow large transfers to proceed in bounded, cancellable steps. Keep inspection, cancellation and fault handling available independently, even if that transfer stalls.

Protect the work required for the selected operation. Invoking a command gives neither the shell nor a program it launches general access to the reserve. A full working volume can refuse a save. Preserve the editor’s unsaved text and the ability to save elsewhere with the necessary grants and writable space.

**Proposed grant lifetime.** Separate jobs alone cannot keep a build running if it depends on grants derived from the shell’s job. Under [01 J2](01-jobs-and-memory.md#j2--delegation), ending that job revokes the entire chain. For work intended to survive, have a longer-lived session supervisor arrange independent grants to the editor and build using its own explicitly delegable authority. If only the shell holds a grant, respect its original lifetime. Give a replacement shell fresh, scoped access to session jobs. It cannot recover the old shell’s handles by knowing their numbers.

For the [09 build](09-native-tools.md#n1--a-build-on-the-workstation), put the build driver, compiler and assembler in one job. They share its approved maximum. An editor holding unsaved changes stays outside that job. To see the difference, assume the build requested a resident minimum of 4 MiB and preferred maximum of 10 MiB. It received a committed maximum of 7 MiB.

```text
> JOBS
  7  BUILD COPY.C   running   4 MiB resident minimum   7 MiB committed maximum
> CANCEL 7
  7  cancellation requested
```

- **Inspect.** Where authorized, show the job’s state and what it is waiting for. Report its resident minimum, preferred and approved maxima, actual allocation and current residency. A description of a grant must omit usable handles, private data and raw addresses.
- **Cancel.** Require independent authority to cancel this job. The displayed number only selects an entry. A stale selection must never cancel a replacement job. A read-only inspector can run the first command and must be refused the second. Job cancellation can terminate its member processes. A call into another job gives the caller no authority to terminate a service worker.
- **Finish.** Distinguish accepting cancellation from completing it. Revoke the build’s derived grants, including those held by longer-lived services. Account for any pages still reachable by a device. Preserve the editor and unrelated jobs under [01 J2–J4](01-jobs-and-memory.md#j2--delegation).

On a consumer system these operations must work with the machine monitor entirely absent. A developer installation gives the shell no automatic monitor access.

## E4 · Opening a file and starting a program

### Job namespaces

By default a job **must capture its namespace at launch**. If the shell changes `SRC:` from project A to project B, the next assembler launched by the running build still sees A when given the build’s source binding. A new build can use B. Each process receives only the bindings and grants explicitly supplied to it under [01 J1–J2](01-jobs-and-memory.md#j1--launch).

Capture fixes the choice of root. A file saved in A can still change. Pass a pinned revision when the exact contents matter under [08 D13](08-disk-and-recovery.md#d13--access-sharing-and-visibility). Revocation still takes effect.

**Live tables are explicit.** A job can opt into live changes for one name table while retaining captured bindings everywhere else. Rebinding a name changes subsequent lookups through that table. An existing open continues to identify its original object subject to revocation. Permission to observe changes gives no permission to edit the table. A new target still requires a valid grant. If the selected binding fails, never silently try a more privileged root.

### Proposed object manager

Give the Executive a single namespace rooted at `/`. The **object manager** constructs named views of its subtrees. An application can see `SRC:` without being able to enumerate `/Volumes` or reach adjacent projects. The paths below illustrate the model. Their spelling and the visibility of absolute paths remain open.

| Executive location | Example binding | What the owner supplies |
| --- | --- | --- |
| `/Devices/Console/0` | `CON:` | The console service exposes authorized input and output. |
| `/Jobs/7` | `BUILD:` | Job control exposes inspection. Cancellation needs its own right. |
| `/Volumes/User/Projects/A` | `SRC:` | The file service resolves `SRC:COPY.C` within A and enforces sharing and revision rules. |
| `/Configuration/Console` | `SETTINGS:` | The state service supplies a typed value for `SETTINGS:Rows` without exposing the underlying partition. |

The file service persists directory entries and object identities. The state service persists keys and values. Jobs and devices can appear in the same tree for as long as they exist. A captured reference to job 7 must never reach a new job that reuses the displayed number.

Keep the root bindings small. Share immutable table descriptions between jobs and store only local changes. Keep process-local handles out of shared descriptions. Resolve a name against one consistent table version and enforce the granted boundary through parent traversal, aliases and service handoffs. Once open, use the handle directly with the owning service.

[OpenVMS logical names, chapter 11](https://docs.vmssoftware.com/vsi-openvms-user-s-manual/) illustrate scoped lookup. [NT object directories](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/object-directories) illustrate naming live objects independently of disk directories. [Plan 9](https://9p.io/plan9/about.html) illustrates composing a view for one process.

### Exploring a system view across snapshots

Can the distribution replace just the tools without changing what a program calls `SYSTEM:`? [Apple’s cryptexes](https://support.apple.com/guide/security/background-security-improvements-sec87fc038c2/web) provide a precedent for updating selected system components separately. Try using the existing read-only snapshots on the system partition. Keep the [08 D1](08-disk-and-recovery.md#d1--what-moves-together) storage layout. The job sees a directory assembled from selected subtrees.

| Name in a job | Confirmed release A | Trial release B |
| --- | --- | --- |
| `SYSTEM:Commands` | `/Volumes/System/A/Commands` | `/Volumes/System/B/Commands` (unchanged contents) |
| `SYSTEM:Libraries` | `/Volumes/System/A/Libraries` | `/Volumes/System/B/Libraries` (unchanged contents) |
| `SYSTEM:Tools` | `/Volumes/System/Tools3` | `/Volumes/System/Tools4` |

**Proposed experiment.** Keep one primary snapshot per release so the existing boot pair still selects the complete system. B can share unchanged blocks with A under [08 D8](08-disk-and-recovery.md#d8--proposed-copy-on-write-layout). Have the distribution sign a release manifest binding each destination to an exact source snapshot and subtree. The names in the table are labels for verified identities. Start with disjoint destinations so every name has one owner. Reject ambiguous mappings, missing components and combinations the distribution did not authorize, even if each snapshot is signed separately.

Keep everything needed through the first independent disk read in the primary snapshot. After that read, the Executive can assemble one read-only view for the release. Jobs can capture references to the authorized parts of that view without copying its directory trees. Use the verified system reference to launch the protected fallback shell. A user’s live table cannot redirect trusted startup.

Exercise [05 B2–B5](05-boot-policy.md#b2--stage-and-arm-one-trial) with this example. Stage all referenced snapshots before arming B/8. Try substituting signed Tools3 for Tools4 under B. Reject the mismatched view and withhold confirmation. In a separate run use the correct view. Interrupt that trial before confirmation and verify that the next boot restores permitted A/7 with Tools3 and its matching machine state. Retain each referenced snapshot while a bootable release or live view needs it. Never substitute the latest available component for a missing one.

**What would justify the extra machinery?** Compare a tools-only update using a single copy-on-write snapshot with the same update using separate signed snapshots. Measure update bytes transferred, additional blocks retained through rollback, boot time and peak RAM. Both designs can share unchanged blocks. Separate snapshots earn their cost if the distribution can usefully build, verify and deliver a component independently.

The first tools link [static libraries](04-execution-abi.md#a2--object-files-static-libraries-and-program-units). Updating a `.LIB` affects subsequent links. Fixing code already linked into a program requires replacing that program too. Shared library loading, activation without reboot and multi-snapshot support in the bootstrap remain outside this experiment.

### Launching a tool

Use the saved revision of `COPY.C`. Give the compiler input, a private output draft and a diagnostics channel. A name in the command line cannot authorize an open. A process that can open the selected source need not have permission to enumerate its parent or read a neighboring file. A launch grant to write output gives no authority to publish it. A tool that must publish needs its own transaction issued directly to it. A parent cannot delegate its transaction.

**Proposed launch path.** Start with the three roles in [04 A5](04-execution-abi.md#a5--program-launch). Check job admission, the selected executable, stack sizes and every grant before making the child runnable. Check each required role against the delivered interface versions. Install launch attachments with their validated views directly in the child. Giving a program permission to start an assembler does not by itself let the assembler inherit the program’s files.

**Returning handles.** The generated caller reserves the maximum number of returned references for the operation, up to four under [04 A6](04-execution-abi.md#a6--service-calls-and-buffer-lifetime). For example, opening a source as `Readable & Seekable` needs one slot. An atomic writable open requires two slots even if both objects use the same endpoint. The service returns the requested grants together under [07 K5](07-microkernel-and-hal.md#returning-grants). On refusal it can return just an error. Check the result, attachment count, roles, rights and kernel-delivered views together before exposing a proxy. Release all received handles on a malformed result. Never retry an open merely because the reply was lost.

**Larger launches remain open.** A launch request can carry 256 bytes and four grants. Define bounded preparation for larger argument lists and grant sets, including who pays for staging, how cancellation frees it and when to recheck grants. Keep a small launch possible in one call. Additional role numbers, operations and rights remain open.

## E5 · When a service fails

**Recover the service as a process.** Unexpected loss of a worker ends the entire service instance, even with other threads ready to receive. No sibling inherits the failed worker’s partially processed message or retirement. Preserve unrelated processes in the Executive job and surviving clients whenever containment permits.

Close all endpoints of the failed process and resolve outstanding calls under [07 K5](07-microkernel-and-hal.md#k5--calls-delivery-and-replies). If [07 K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop) permits a restart, give the replacement fresh grants and test it before reopening service. Recheck the client’s authority before connecting it to the new instance. An old handle must never silently address the replacement. If containment fails, follow the system stop rule in K7 immediately.

The supervisor must establish that the old instance can no longer act. Before admitting conflicting work, reconcile external effects through the responsible services and their recovery records. Never depend on the failed process running cleanup code. A replacement starts with fresh state. Clients must reacquire any needed handles under current authority. For example, a lost file worker can invalidate every open served by its process while the editor keeps running.

Suppose the storage driver or file service dies during a save. The surviving editor must retain its own working copy while publication is uncertain. Track the save ID and the edit it covered separately from the live draft and open. Report only what the evidence establishes.

| Evidence | What the editor or a command-line tool can report |
| --- | --- |
| Publication request cancelled before delivery | The service never received this request. Preserve the edit. |
| Delivered, outcome unknown | “Save unconfirmed. Your changes are still in the editor.” Keep the edit marked unsaved. An open or private draft may already be gone. |
| Durable acknowledgment or matching [save receipt](08-disk-and-recovery.md#save-receipts) | Report which revision was saved. Preserve edits made since that request. The name may now lead elsewhere. |

**Reconcile without replay.** The application may automatically query the original save ID with current authority. For `PENDING`, wait or check again. For `ABORTED`, report that the save did not occur. For `UNKNOWN`, keep the result unconfirmed. A service restart, a test read or matching file contents cannot establish the outcome. A successful close ends the transaction. A continuing commit may have left the transaction open, but all handles to a failed service instance are stale.

After uncertainty, require an explicit application decision to publish again. For example, the editor can offer to compare the current revision or save the retained edit as a new file. Recheck the target and authority under D12. Never treat another close as a status check. An editor’s in-memory copy alone offers no recovery after a machine reset.

If an update instead failed during startup, report the failed attempt and the selected fallback on the next usable boot under [05 B5](05-boot-policy.md#b5--fallback).

## A later test for a personal system

**Proposed experiment.** Try a native port of Doom as an ordinary application. Start it from the prompt on a machine with graphics and audio, with no desktop running. Give it access to its data, saved games, input, a clock, a display surface and audio output. Keep device registers with their drivers. Stop the launching shell and check that play continues. Exit the program and regain the prompt.

Later, try the same executable in a window. Which services have to change when the application moves from a full screen to a window? Measure the memory and latency added by each path. [07-S](07-microkernel-and-hal.md#acceptance-cases) suggests timing measurements. Graphics and audio remain optional for [P1](02-reference-machine.md#p1--two-workloads-to-demonstrate).

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 10-A · E1–E2 | Boot with loader I/O retired and optional file services absent. Attempt to use a sibling service’s device binding. | The independent read succeeds. The unauthorized operation fails. The protected interpreter launches the test program without a user session. |
| 10-B · E2 | Break the optional shell, then the protected launcher on separate trials. Try confirmation from the interpreter. | The first trial can pass using the built-in shell. The second stays unconfirmed. Only the health service can request confirmation. Report rollback on the next usable boot. |
| 10-C · E1, E3 | Stall a build at its approved maximum. Deny all optional grants of memory. Return to the prompt, inspect the build and cancel it. | The prompt remains usable. Record input latency, physical charges and any delayed reclamation. The editor retains its unsaved text. |
| 10-D · E3 | Attempt cancellation with inspection rights alone. Later reuse a display number for a different build and repeat a stale request. | Both requests fail. The inspector gains no authority and the replacement continues running. |
| 10-E · E4 | Launch with three file grants. Try to read an unrelated source by name. Cancel a larger launch after staging and revoke one grant before a separate launch completes. | Only the authorized inputs work. No partial child runs. Release tentative handles, memory and temporary state on each failure. |
| 10-F · E4–E5 | Stop the interpreter. Have the editor open a file using its own grant. Then return a server-local handle number as ordinary bytes. Restart the service safely and try an old client handle. | The editor works independently. Neither the copied number nor the old handle grants access to the replacement. A freshly authorized request can succeed. |
| 10-G · E5 | Interrupt the save before delivery and again after delivery. Restore safe reads without establishing the second save’s outcome. | Report the two outcomes distinctly. Preserve the unsaved edit. Issue no duplicate write. |
| 10-H · E1, E3 | End the shell’s entire job during a build. Keep one test grant derived from that job and give the build its own independent input grant. Start another shell. | The derived grant expires. The build can still read its input. The editor keeps its unsaved text. The new shell can inspect the build only with a fresh grant. |
| 10-I · E2, E4 | Start the first file service with an empty namespace. Disable all optional providers. Inspect the prompt’s bindings and run a command. | The first block read requires no name lookup. The shell can open files and launch the command. Listing bindings starts no optional service. |
| 10-J · E3–E4 | Give two builds different `SRC:` roots containing distinct copies of `COPY.C`. Change the shell’s default before the first build starts its next tool. Revoke that build’s directory grant. | Later tools use each job’s captured binding. After revocation the first lookup fails without falling through to another project. The second build is unaffected. |
| 10-K · E2, E4 | Use an optional provider, then repeat with insufficient memory and with a circular dependency. | Measure activation and retirement costs. Both failed starts leave ordinary file I/O, the console and job cancellation available. |
| 10-L · E4 | Give two jobs access to directories A and B. Both start with `WORK:` bound to A. Only one shares the live table. Open a file in each, rebind to B and open again. | Both original opens still refer to A. Only the live participant’s new open uses B. Revoking its B grant prevents another open through that name. |
| 10-M · E4 | Give a tool a view rooted at one project. Try a parent traversal, an alias into a sibling project and the sibling’s full Executive path. | Each attempt outside its grants fails. The tool can still open its own input. |
| 10-N · E1, E3–E4 | Give an inspector and a supervisor different grants to one job through two names. Read its memory use, try cancellation as the inspector, then close the inspector’s handle. | The authorized queries describe the same job. Cancellation is refused. The job continues and the supervisor retains its own access. |
| 10-O · E1, E4 | Use the same Enumerable interface to list a stored directory and a ZIP view. Replace the archive while a member is open. | Listing requires no extraction to disk. The original member still names the old contents or reports a stale view under 08 D5. |
| 10-P · E1, E4 | Run the two-open example across processes. Race two 2-byte reads on a fresh A, then try a short read of 9 bytes. | Sequential results match the table. The racing calls obtain `AB` and `CD` in either order. The last call returns 6 bytes and the shared cursor reaches 10. B is unchanged by work on A. |
| 10-Q · E1, E4 | Use the same C caller with C23 and Objective-C23 implementations of Readable. Discover the interface, attempt an unauthorized seek, revoke read access and try another read. | Both implementations return the same authorized bytes. Discovery and refused operations leave the cursor unchanged. No client needs the service’s runtime. |
| 10-R · E1–E3 | Run `INFO BUILD:` with broad, narrow and denied inspection grants in a consumer release. Inspect a file with optional providers stopped and a job that no longer responds. | Job control can report without the job’s cooperation. Only authorized facts appear. No rights are transferred. The file report starts no optional provider. |
| 10-S · E1, E4 | Inspect an unnamed delegated open, a live enumerator, an atomic draft and a ZIP view by handle. Force several report pages. Revoke one grant and separately rebind a name to a new target between pages. | No cursor, draft or lock changes. Denied fields and their counts stay hidden. Revocation interrupts the report. Rebinding never changes the target of an existing handle. |
| 10-T · E1, E5 | For later Swift userland, try the same inspection contract through C and any supported Objective-C proxy. Revisit a delivered page. Interleave two enumerators, then revoke one before its next fetch. | Bindings agree on fields and failures. The copied page remains readable. An interrupted cursor reports an error distinct from end. The independent cursor with its own grant continues. |
| 10-U · E1 | Traverse a dense byte buffer and a page of variable-length records. Advance one copy of a saved index, revisit the original through a slice and repeat the traversal. Try foreign, expired, interior and end positions through the checked record step. | Valid positions preserve traversal order without per-step object allocation. Invalid steps leave output unchanged. The end follows every valid element index. No operation moves a service cursor. |
| 10-V · E1 | Save an element index and the end of `AB`. Replace `B` with `X`, preserve a snapshot, then prepend `Z`. Try an unrelated view with identical contents, reuse its storage and force generation exhaustion. | Replacement preserves the position. Both old indices fail on the structurally edited view. The saved element works on the snapshot. Unrelated views reject it. Exhaustion leaves data and valid indices intact. |
| 10-W · E1–E3 | Start the pager after the independent read. Inspect a job with the E3 grant while its usage grows from 2 MiB to 6 MiB, all initially resident. Evict 1 MiB, then request cancellation under pressure. | Initially all 2 MiB stay resident. After eviction, report 5 MiB resident out of 6 MiB allocated. The 4 MiB floor and 7 MiB commitment remain unchanged until cancellation. The prompt stays usable. |
| 10-X · E1 | Assign an Objective-C reference, branch its collection and edit each in turn. In Swift, assign a collection value and edit two separate shared blocks through the copy. | Reference aliases observe each other’s changes. The branch and Swift copy each isolate their edits. The store protects shared blocks even when the Swift owner is unique. Same-position edits preserve valid indices. |
| 10-Y · E1 | In a fallible batch, edit two shared blocks. Fail the second allocation after preparing the first change. Retry with sufficient memory. | Failure leaves both values and their indices unchanged and releases temporary storage. Success publishes both edits together. The other copy retains its original contents. |
| 10-Z · E1 | Request a job report through a shared C header from an Objective-C service. Vary the grant and output capacity. Inspect the linked dependencies. | With Foundation absent, the service returns only authorized fields and reports refusal or inadequate space without partial output. The client needs no Objective-C declarations. |
| 10-AA · E1 | Give a local proxy a read-only grant. Query its actual class and protocols, then have it advertise write support and attempt a write. Revoke its grant and retry a read through the same instance. | Local metadata still identifies the proxy. The service refuses the write and the later read. Neither request changes the open’s cursor or contents. |
| 10-AB · E1 | Generate C and Objective-C clients from one declaration. Have each read through a shared open, losing the first reply after delivery. Submit a malformed length directly to the dispatcher. | The first caller learns that the outcome is uncertain. A trace shows one request for that read. The second read starts at the advanced cursor. The malformed call never reaches the implementation. |
| 10-AC · E1 | With networking absent, fetch a local report. When the network binding is available, export inspection alone and try the same request with equivalent and then narrower rights. Attempt a consuming read by guessing its route. | The local client needs no HTTP library. Equivalent grants expose the same fields for the same revision. The narrow response omits hidden facts. The unexported read leaves the cursor unchanged. |
| 10-AD · E1, E4 | Request `Readable & Seekable` first from a pipe, then from an open on `ABCDE`. Seek to offset 2. Delegate read alone to a helper, have it read a byte and attempt a seek, then read through the original grant. | The pipe yields no partial result. The helper gets `C`. Its seek fails without moving the cursor. The original holder gets `D`. Revoking the parent grant stops further calls through both grants. |
| 10-AE · E1 | Deliver references of the same type with seek support visible and allowed, visible and denied, or hidden. Trace the first and repeated local queries. Revoke the first grant before use. | Discovery makes no extra calls. The first two advertise seeking. The third reveals no difference between hidden and absent support. Neither the revoked nor the denied grant permits a seek. |
| 10-AF · E1 | Deliver a handle advertising Readable v1 without seeking. Finish buffering, then deliver a second handle to the same stream advertising Readable v2 and Seekable v1. Inspect both, fail a seek and revoke the second grant independently. | The first handle keeps its original interfaces and versions throughout. The failed seek leaves the second advertisement intact. Revocation stops use of the second handle and leaves the first usable. |
| 10-AG · E1, E4 | Open a file for atomic editing, share its read handle and release the owner’s wrapper without explicit close. Repeat with an explicit close and with the helper exiting first. | The file library uses two grants for the owner. Only explicit owner close can save in these runs. Owner cleanup preserves an authorized reader of published bytes. Helper cleanup leaves the draft and cursor intact. |
| 10-AH · E1 | Bypass the proxy. Guess a hidden seek with and without the seek right, copy a broader mask, try a hidden version, an unknown number, a private method and an absent interface. Repeat with malformed operation arguments in valid envelopes. | Each gives the same unsupported result, no grants, no operation details and no cursor movement. Visible seeking without permission gives denied. Only a valid, visible and authorized seek moves the shared cursor. |
| 10-AI · E1 | Start a paged `INFO` through A. Resume through B, then through a third grant identical in view and rights to A. Retry with A before and after revocation and after service restart. | Only the original live grant can resume. No hidden names, fields, counts or extra pages escape. Each independent live grant can still start its own report. |
| 10-AJ · E1, E4 | Remove optional seeking during delegation without reducing read rights. Launch the recipient, check both views locally and try to use the narrowed handle where `Readable & Seekable` is required. | Neither first query needs an exchange. The parent still sees seeking. The child cannot discover or invoke it and the required composition fails before use. |
| 10-AK · E5 | Lose the reply to a save of edit A, continue typing B, restart the file service and replace the path. Query with fresh authority before and after receipt eviction in separate runs. | The editor can confirm A only with evidence for A. B stays unsaved in both runs. No claim that the draft survives, no automatic publication and no replacement of the new target. |
| 10-AL · E3, E5 | Let an idle worker exit normally. In a second run fault one of two workers midway through cleanup while the other waits on the endpoint. Restart with the same local target ID. | Orderly exit keeps the service available. Unexpected loss stops both workers in the second run. The editor and unrelated services survive a contained failure. Old handles fail and no old notice reaches the replacement. |
| 10-AM · E1, E4 | Generate a caller for a reply containing bytes and four grants. Offer a reply one byte over capacity and correct it while the call is live. Then reuse the storage for another call. | Both ranges fit in one page. The oversized reply exposes nothing. Only the corrected reply publishes, and the next call receives its own result. |
| 10-AN · E1–E3 | Stall a build, exhaust ordinary pins and call slots, deny extra memory and fill the working volume with live data. Return to the prompt. Inspect the build and request cancellation first without permission, then with it. Try saving the editor’s changes to the full volume, then to another writable volume with space. | The authorized report works. Only authorized cancellation takes effect. Report pending cleanup separately. A full-volume refusal leaves the edits available for the successful second save. No step depends on a reply from the build. |
| 10-AO · E2–E3 | Exhaust ordinary capacity. Start a user-directed copy to another volume and stall the transfer. Request another file operation, inspect and cancel a job and trigger an unrelated process fault. | The second file operation can wait. Job control and fault reporting still work. After the transfer finishes or is safely cancelled, the next authorized operation can proceed. |
