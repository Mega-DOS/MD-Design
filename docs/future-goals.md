# Future goals · A usable desktop

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

Start with a working [Stage 1](specs/02-reference-machine.md#from-the-bootstrap-system-to-stage-1). The user can stay there. The goal here is to add a desktop without making the text workstation pay for it when it is absent. Nothing on this page is a prerequisite for the first native read, either [P1 workload](specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) or Stage 1.

## From the text workstation to the desktop

- **Assemble the system.** Use the [Installer Service](https://github.com/Mega-DOS/MD-Design/issues/30) to add the graphical environment and its dependencies. Keep personal software, machine installations and distribution servicing under their own authority. Measure the extra memory, storage and startup cost over the working text system. The desktop budget remains open.
- **Make it useful.** Open a document, edit and save it, switch between the editor and a running build and inspect that job from a graphical tool. Use the same grants, inspection results and durable saves as DOS. A file browser can later use [projected properties and virtual streams](specs/08-disk-and-recovery.md#d4--projecting-properties-from-typed-streams) for previews and archive browsing.
- **Protect the way back.** Stop the desktop during a build. Verify that the protected interpreter remains reachable and can inspect or cancel the job with the appropriate grant. A desktop failure alone cannot invalidate an otherwise working installation.
- **Keep personal choices portable.** Explore desktop preferences, application registrations and document handlers alongside [personal sessions](https://github.com/Mega-DOS/MD-Design/issues/28) and [history and restore](https://github.com/Mega-DOS/MD-Design/issues/29). Preserve machine authority when `USER:` moves.

The [current Wayfinder map](https://github.com/Mega-DOS/MD-Design/issues/1) ends at a design for self-hosting. Consumer release qualification is separate. A text-only release still needs the [update and recovery guarantees](specs/05-boot-policy.md) and [owner control](adr/0005-owner-control-of-installed-software.md).

## Graphics and audio

**Proposed experiment.** Try a native port of Doom as an ordinary application. Start it from the prompt on a machine with graphics and audio, with no desktop running. Give it access to its data, saved games, input, a clock, a display surface and audio output. Keep device registers with their drivers. Stop the launching shell and check that play continues. Exit the program and regain the prompt.

Later, try the same executable in a window. Which services have to change when the application moves from a full screen to a window? Measure the memory and latency added by each path.

Keep [interactive preference and deadline work](specs/07-microkernel-and-hal.md#two-reasons-to-run-promptly) distinct. Dragging a window involves both kinds of work. Dispatch the pointer movement promptly. The compositor can then use the latest position for the next frame. It need not draw every intermediate position. The rest of the application's work retains its usual priority.

## Applications and language support

Try an Objective-C application and a Swift application separately under the 128 MiB reference limit, including their runtimes. These experiments may use cross-compilation. If a required part of the base system uses Objective-C23, [ADR 0004](adr/0004-executive-languages.md) already requires native translation and runtime support in both rebuilds.

The [program unit and application formats](adr/0001-program-units-and-applications.md) remain agreed. Later work includes suite libraries, association changes, shared resources and complete removal. The [plain-file bootstrap](specs/08-disk-and-recovery.md#bootstrap-files) stays independent of packaging, registration and indexing.

### Swift clients

**Proposed mapping for full userland.** Define the meaning of each operation once. Use a C call over handles and bounded records, an Objective-C protocol on a local receiver and a Swift protocol with native result and error types. A Swift client can wrap a local Objective-C proxy where the port supports it or call the same C interface directly. Preserve the distinction between transport failure and service refusal. Exchange only the versioned records and grants across processes. Keep language-specific dispatch and ownership local.

For example, `inspect_page` can fill a caller’s bounded buffer. A local Objective-C proxy can implement `Inspectable` by making that call. A Swift wrapper can check the result and return a `ReportPage` value. Sharing the operation lets a C shell, a Swift inspector and a graphical properties panel display the same fields without parsing one another’s text.

| Executive operation | Proposed Swift surface | Guarantee to preserve |
| --- | --- | --- |
| Inspect an object | `try object.inspect(page: …)` | Each fetch checks the grant. A delivered page of copied fields can be read repeatedly. |
| Begin enumeration | `try directory.entries()` | Each successful call creates an independent cursor. Copies of a reference to one cursor share it. |
| Advance an enumerator | `try cursor.next()` | Reserve `nil` for a clean end. Report a stale view, revocation or I/O failure as an error. |
| Read a stable local page | `Collection` over entries | A saved index revisits the same element in that unchanged page without a service call. Use `RandomAccessCollection` only for constant-time index movement and distance. |
| Read from an open | `try source.read(into: …)` | Consume the actual byte count from the shared position. A second wrapper cannot manufacture an independent open. |

Swift’s [Sequence](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/Sequence.swift) allows single-pass traversal. Its ordinary iterator cannot throw. Keep the throwing cursor separate from `IteratorProtocol` so a failed fetch cannot silently shorten a listing. A [Collection](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/Collection.swift) adds finite, repeatable indexed access. A pinned revision stabilizes content but a later fetch can still fail. Keep paging explicit so that iterating a directory never requires copying the whole listing into RAM.

The [host experiment](../scripts/probe-inspection/README.md) exercises both Swift bindings. The Swift application target remains separate from the [128 MiB offline rebuild](specs/02-reference-machine.md#p1--two-workloads-to-demonstrate). The base system must supply `INFO` without requiring Swift.

**Swift values.** Wrap the descriptor in a private owner. Assignment can share the owner. Before mutating, branch the descriptor if the wrapper cannot establish exclusive ownership. Even a unique owner can refer to shared blocks, so leave payload copying to the Objective-C implementation. Never expose a mutable alias to a value’s private storage. When wrapping an externally mutable collection, take an independent branch first.

## Experiments to resume

These identifiers preserve the earlier references in the drafts and research notes. The Objective-C part of 10-X remains in [10 E1](specs/10-executive-and-dos.md#copy-on-write-collections).

| Case | Exercise | Required observation |
| --- | --- | --- |
| 07-S · K4–K6 | Replay periodic buffer and frame work over a build, first without input and then during typing and dragging. Vary the time of each wakeup and introduce an overrun. | Measure missed buffers and frames, worst lateness, input delay and build stalls. Identify where the work waited. |
| 10-T · E1, E5 | For later Swift userland, try the same inspection contract through C and any supported Objective-C proxy. Revisit a delivered page. Interleave two enumerators, then revoke one before its next fetch. | Bindings agree on fields and failures. The copied page remains readable. An interrupted cursor reports an error distinct from end. The independent cursor with its own grant continues. |
| 10-X · E1 | Assign an Objective-C reference, branch its collection and edit each in turn. In Swift, assign a collection value and edit two separate shared blocks through the copy. | Reference aliases observe each other’s changes. The branch and Swift copy each isolate their edits. The store protects shared blocks even when the Swift owner is unique. Same-position edits preserve valid indices. |
