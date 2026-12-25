# 13 · Kernel mechanisms and machine ports

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[ADR 0011](../adr/0011-kernel-boundary.md) · [07 Microkernel and HAL](07-microkernel-and-hal.md) · [02 Reference machine](02-reference-machine.md)

A process is waiting for a pipe. Its last writer exits just as a deadline expires. The kernel must let the thread wake once. The pipe service knows whether bytes remain. The caller decides whether the work is still useful. No component needs all three responsibilities.

## Where behavior belongs

**Q99–Q104.** Start with the lowest layer that actually needs to understand the behavior. These are responsibilities. Several can share a protection level. [MD-Core #23](https://github.com/Mega-DOS/MD-Core/issues/23) and [#24](https://github.com/Mega-DOS/MD-Core/issues/24) track the source map and its coverage check.

| Layer | Fundamental ingredients | Example |
| --- | --- | --- |
| Hardware | Storage, computation, interrupts, physical time | Counter advances. |
| HAL | Machine state, translations, hardware protection | Program the selected clock interrupt. |
| Microkernel | Execution, isolation, authority, communication, synchronization | Make a waiting thread runnable. |
| Executive | Objects, streams, interfaces, services, namespaces | Decide what EOF means for an open. |
| Filesystem | Persistent objects, datasets, revisions, transactions | Publish a new revision. |
| Applications | Documents, projects, environments, user experiences | Decide whether to replace a build product. |

**Admission test.** Privilege needs a concrete reason. Keep the machinery needed to establish isolation, enforce authority, bound resource use, schedule execution, recover control and ensure progress even if every service stops. Give privileged hardware operations to the HAL. Put policy that can safely fail and restart in a process. The armed [developer monitor](07-microkernel-and-hal.md#machine-monitor) is an explicit exception with no consumer entry point. Its freestanding byte library gives ordinary code no privileged path.

The kernel must protect execution contexts, address spaces and their mappings, accounting lifetimes, grants, IPC and synchronization. A kernel-visible service target can be opaque. Its owner interprets opens, file types and stream contents. The service cannot evade kernel checks on authority, sponsorship or retirement by renaming a target.

**Q105–Q110.** Before adding an object kind, ask who needs to name, wait on, transfer or retire it independently. Keep a relationship with its owner when that suffices. A grant is a protected, identifiable relationship with rights, recipient, scope and lifetime. Explicit delegation can narrow it. Representing grants requires no automatic tower of grants on grants. A wait can belong to its thread. A timeout can belong to that wait. Leave private representation and syscall numbering open.

## Notifications and signals

A **notification** records pending work for an authorized recipient. Several arrivals may coalesce. A consumer wakes, checks the source and drains or acknowledges it without losing a concurrent arrival. The source keeps exact counts or queued data where they matter. Never coalesce away an IPC request, reply right, retirement obligation or transferred grant.

A **signal** carries a meaning assigned by the runtime or Executive, such as a request to stop. Dispatch it at a cooperative checkpoint, through an interruptible wait or on a designated event thread. Do not inject arbitrary user handlers into a thread halfway through an allocator or shared-state update. A process can run multiple workers and handle events concurrently. This design must also work on one CPU.

- A broken primary pipe can request orderly termination. A handler can react, clean up or continue. A diagnostic failure is independently reportable. See [pipe closure](12-streams-and-pipes.md#closure-and-failure).
- A request to stop does not itself revoke grants. An authorized supervisor can still force termination of the entire process under [J4](01-jobs-and-memory.md#j4--completion-and-cancellation). Hardware faults, forced cancellation, preemption and developer BREAK retain their own paths.
- A program that never checks its notifications can miss cooperative handling. It cannot disable kernel preemption or prevent an authorized stop.

## Waiting and time

Expose the concepts `now()` and `wait(sources, absolute_deadline)`. These names illustrate behavior. They do not allocate trap numbers or settle a C signature.

1. Supply monotonic time in unsigned 64-bit nanoseconds with a documented resolution. Compare deadlines in that clock domain. Wall-clock adjustments must never change the wait. Nanosecond units promise neither that resolution nor hard real-time dispatch.
2. Authorize and bound the sources. Check pending conditions and register interest under the same synchronization. A source may become ready just before registration. An already elapsed deadline cannot leave the thread parked.
3. Let readiness, interruption, expiry, cancellation or teardown finish a wait exactly once. Remove the losing registrations. Leave unrelated pending work discoverable. Recheck the source after waking, since another worker may have consumed the condition. Retry against the same absolute deadline.
4. Test simultaneous readiness on two CPUs, expiry racing cancellation, revocation while blocked and a notification between draining and rearming. Observe one completion, no stale waiter, no lost work and no double release. Cancelling a wait alone cannot roll back a delivered call.

**Scheduled notifications.** The HAL reads counters and arms the hardware. The kernel retains enough independent timing for scheduling, deadlines, preemption and watchdogs. No public timer object is needed for one timed wait. A service can offer separately authorized alarms and calendar scheduling. For a recurring alarm keep the original cadence. If three periods elapse before the client runs, one wake can report three expirations. Schedule the next occurrence from the original series. Distinguish that count from the coalesced wake.

This contract extends [K4 waits](07-microkernel-and-hal.md#waits-and-faults). Keep the [A4 boot watchdog](04-execution-abi.md#bootstrap-handoff) in its specified platform ticks. A general alarm service, event library, multiple CPUs and a new wait ABI are outside the first HAL cleanup.

## What a port owns

**Q111–Q115.** Select the CPU implementation and board independently at build time. Bind directly to the selected code. Reject unsupported pairings and keep build products separate. Within that selection discover actual devices, memory and capabilities at run time. Keep target-specific details out of common policy, including through headers.

| Owner | Decisions and evidence |
| --- | --- |
| UEFI adapter | Load a target-correct image, validate the boot source, obtain the final map and exit boot services. Preserve reservations. |
| CPU implementation | Entry and trap frames, registers, calling conventions, exception decoding, address translations, ordering, context switch and safe return checks. |
| Board implementation | RAM and device ranges, discovery tables, interrupt routing, serial hardware, DMA confinement and reset. |
| Common microkernel | Validate and charge physical ranges without assuming RAM starts at zero. Manage Process lifetime, grants, access, scheduling, suspension and permission to resume. |
| Monitor | Own commands, drafts, buffers and result policy. Ask the target to render a read-only diagnostic snapshot. |
| Unprivileged code | Use a small native library for call entry, ordering and processor hints. Keep device protocol logic in the driver and enforce hardware authority independently. |

**Execution test.** Use a synthetic CPU with no x86 registers. Deliver a call, an exit with a full status, preemption and faults with and without an address. Common code acts on these outcomes. The CPU implementation decides whether the native frame is safe to restore. A parked, unsafe frame can remain inspectable. Rendering it cannot make it resumable. Exercise BREAK during a call, one completion on continuation, abort and cleanup before reuse. Never infer tool success from a register dump.

**Bootstrap allowance.** Move assumptions out as each real path becomes portable. Inventory the remainder. Keep translation, ordering and device checks concrete on Q35. Cross-compilation of a driver proves nothing about live DMA isolation on a different board. Share image parsing while checking the selected machine, ABI, layout and entry constraints before use.

## Two UEFI demonstrations

**Q116–Q117.** Exercise two actual QEMU boots with one CPU and 128 MiB each. The [first reference machine](../adr/0006-first-reference-machine.md) remains the Stage 0 acceptance target. The Arm guest is an early test of the abstraction.

| Guest | Required evidence for the first cleanup |
| --- | --- |
| x86-64, Q35, OVMF | Preserve the developer monitor, protected execution, BREAK and resume, grant enforcement, DMA denial and revocation, recovery and the independent NVMe read. |
| AArch64, virt, ArmVirt | Boot a native EFI image from the guest disk. Exit firmware boot services, enter on the native stack, validate the real memory map through the shared accounting code and emit a distinct PL011 serial marker. Stop there. |

Build common sources as real objects for both architectures. Check machine types and both build orders. Record emulator, CPU, firmware, compiler, images, RAM, commands and serial evidence separately. A firmware banner, a host-generated message or an x86 image with a new label cannot satisfy the Arm test. Fail the combined check for either missing guest, an incorrect image, absent marker or unexpected exit.

[MD-Core #25](https://github.com/Mega-DOS/MD-Core/issues/25) and [#26](https://github.com/Mega-DOS/MD-Core/issues/26) start the build checks and target split. [#27](https://github.com/Mega-DOS/MD-Core/issues/27) and [#28](https://github.com/Mega-DOS/MD-Core/issues/28) separate execution from presentation. [#29](https://github.com/Mega-DOS/MD-Core/issues/29) exercises unprivileged support. [#30](https://github.com/Mega-DOS/MD-Core/issues/30) and [#31](https://github.com/Mega-DOS/MD-Core/issues/31) cover memory and Arm entry. [#32](https://github.com/Mega-DOS/MD-Core/issues/32) joins the checks. These are acceptance targets. Arm user programs, interrupt delivery, independent storage, SMMU isolation, an interactive prompt and physical hardware remain unproved by this milestone. None gates Stage 0 self-hosting on Q35.
