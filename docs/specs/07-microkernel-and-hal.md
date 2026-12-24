# 07 · Microkernel and HAL

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [04 Execution ABI](04-execution-abi.md) and [05 Boot policy](05-boot-policy.md) · Informs [10 Executive and DOS](10-executive-and-dos.md)

An editor asks to save a document. The storage driver stops responding before the editor hears back. Can we keep the editor running? Can we tell the user the document was saved? These require separate answers. Even a successful driver restart tells us nothing about the last write.

**Data integrity takes priority over uptime.** Recover a failed peripheral driver in place and preserve unrelated jobs whenever safe. If continued execution risks corrupting data and the kernel cannot contain the fault, it must stop the system. A crash can cost unsaved work. Corruption can also destroy work the user already saved.

**Must** identifies a requirement. **Proposed** mechanisms, register assignments and scheduling choices are open for testing. See the [glossary](../../GLOSSARY.md).

## K1 · What stays in the kernel

The bootstrap core remains resident for the life of the system. Keep a mechanism here when the machine needs it to establish isolation, enforce authority or make progress independently of any user process.

| Component | Responsibility |
| --- | --- |
| Hardware abstraction layer (HAL) | Enter and leave exceptions, switch processor state and address spaces, maintain translations, program timers, route interrupts and control hardware isolation and emergency reset. |
| Microkernel | Enforce jobs and memory guarantees, address spaces, threads, scheduling, grants, messages, interrupt ownership and fault containment. |
| User processes | Run every peripheral driver including storage and console, supervise services, implement filesystems, run the shell and tools, evaluate health and perform updates. |

**AArch64 privilege boundary.** The microkernel and HAL must run at EL1 on the reference machine. All applications, system services, supervisors and peripheral drivers must run at EL0 in separate process address spaces. Even a trusted service in the immutable core receives its authority through grants. Its scheduling priority never changes its exception level.

The bootstrap and normal operation must work without control of EL2. Reserve EL2 for future virtualization, including a developer guest whose access to host resources is explicitly granted under [03 T4](03-installation-trust.md#t4--scope-of-trust).

Apply [06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) to all privileged code, including any future nanokernel or hypervisor. Keep the assembly boundary small enough to audit and rebuild. EL0 Executive services may use C23 and Objective-C23. Only selected critical services and explicitly designated user programs require static stack proofs at EL0. Isolation and DMA policy still apply to every driver.

Consumer builds must omit the machine monitor and its entry points, including fault and emergency paths. A diagnostic tool may report a fault through authorized read-only inspection. Keep private buffers, usable handles and raw memory out of that report. A developer build may include the monitor under [03 T4](03-installation-trust.md#t4--scope-of-trust). A guest monitor cannot override host grants.

## K2 · From handoff to the first independent read

1. **Establish protection.** Enter under 04 A3. Install exception vectors, protect the bootstrap stack and validate the A4 directory, regions and recipes before releasing pages or issuing grants. Establish kernel mappings, an independent preemption timer and responsibility for any armed watchdog before starting user work.
2. **Account for the live image.** Reserve the kernel, handoff data, stacks, translation tables, startup modules and required kernel objects. Retire each loader range only after its final reference and transfer end. Never count a page twice because it appears in two mappings.
3. **Start the initial process.** Validate its recipe and create its private address space, stack and A5 launch record. Give it explicit authority to start the other selected modules. It must have no general power to manufacture grants, choose a different image or confirm a trial.
4. **Redeem the remaining recipes.** Check each target, binding, dependency and memory commitment. Install the permitted grants directly in the target. Publish a runnable thread only after the entire launch succeeds. On failure unwind unpublished resources and contain any live device activity under K6.
5. **Read through the driver.** The file service requests a known block through the storage driver’s service endpoint. The driver uses its own granted registers, interrupt and buffer. Check the returned bytes with loader I/O unavailable. A successful read satisfies one prerequisite for [05 B4](05-boot-policy.md#b4--confirm-only-the-running-attempt). Only the health service can request confirmation for that exact trial.

**Proposed recipe redemption.** Keep the validated descriptions in protected memory. Give the initial process one nondelegable launch handle per selected module. Bind each handle to this boot, one module, its resource limits, permitted device assignment and the exact endpoints it may use. Redeeming it consumes the handle on success. Reject substitution, a second launch and conflicting device claims. Mint separate restart authority for a supervisor where policy permits K7. Restarting a service never reopens an old launch handle.

In the 04 A4 example, module 2 starts modules 3 and 4. The kernel grants module 3 access to the storage device and grants module 4 calls to module 3. Neither the initial process nor the file service needs the device registers. The example’s 16-byte recipe slots illustrate placement only. They set no size limit for a real recipe.

## K3 · Memory and authority

The kernel must enforce [01 Jobs and memory](01-jobs-and-memory.md) even when a service exits unexpectedly. Keep each thread in its process’s address space. A second process needs an explicit grant for every shared region, including one in the same job. Check requested permissions against the grant and all existing aliases. Keep the page protection rules of [02 Reference machine](02-reference-machine.md).

A live handle resolves in just one process. Recheck its resource, scope, rights and ancestry at use. Bind each service grant’s immutable interface view in protected kernel state. Delegation can only narrow or preserve authority and visibility. A sender’s exit leaves valid descendants in other processes intact while the enclosing job and resource remain live. Terminating the job revokes its chains, including descendants held in longer-lived services. Closing a service endpoint ends calls to that instance even if the caller’s job continues.

To revoke a mapping, prevent new use, remove affected mappings and invalidate [cached translations](https://docs.kernel.org/core-api/cachetlb.html) on every processor that could use them. Synchronize with any device access under K6. A stale handle, alias or delayed completion must never reach a new owner. Preserve independent grants to the same resource.

For [P1](02-reference-machine.md#p1--two-workloads-to-demonstrate), count all kernel storage within **16 MiB of physical RAM**. Bound and charge stacks, grants, page tables, wait records and message buffers. Reserve the ability to cancel work, revoke access and stop a device before admitting work that may require those actions. Memory exhaustion must never require another successful allocation to contain a fault.

**Reserved swap.** Count [swap backing](01-jobs-and-memory.md#enabling-reserved-swap) only after K2’s independent read, exclusive reservation of the storage and a successful write and read through the resident path. If setup fails, keep the RAM-only limits. Reserve the frames, tables, request slots and buffers needed to evict and restore a page even when all ordinary frames and swap slots are occupied. No step may depend on paging in its own code or data, allocating disk blocks or waiting for a lock held by the faulting thread.

**Proposed division of work.** An EL0 Executive pager handles replacement and I/O through the storage driver. Keep the required paths resident. The kernel blocks the faulting thread, protects frames during transfer and rechecks the mapping, permissions and lifetime before installing a returned page. A late completion after cancellation must never restore access. If the driver loses backing for committed pages, contain the storage fault under K7. Never substitute zeroes for lost data.

**Page ownership.** The pager tracks which slots contain valid pages for this boot. Start a new boot with every slot invalid and prevent stale bytes from reaching a new user. Slot updates require no filesystem allocation or publication. The [file reservation](08-disk-and-recovery.md#vm-subvolume) persists independently. A file service restart permits uninterrupted paging while the pager, its independent grant, the driver and the device remain healthy. Loss of the live slot map during this boot is an integrity failure. Unless ownership can be independently reconstructed, enter emergency recovery or stop under K7.

## K4 · Threads, scheduling and faults

  **Keep the user in control under load.** On the [02 P1 workstation](02-reference-machine.md#p1--two-workloads-to-demonstrate), the user must be able to type, switch back to the prompt, inspect a busy build and request its cancellation while the build competes for CPU and storage. The build should use spare capacity and continue to make progress during ordinary interaction. Mega-DOS makes no hard real-time deadline guarantee.

Preempt a running thread even when it never enters the kernel. Preserve the state required by A1, including any enabled user register state. Clear or restore that state before another thread uses it. A blocked thread consumes no execution time and retains its memory charge.

### Two reasons to run promptly

**Interactive priority is automatic.** When the system recognizes user input, it must give timely preference to the work needed to respond. An application needs no special grant to handle input. The preference is temporary and bounded. An application cannot create it by marking its own messages urgent.

**Soft real-time priority follows a deadline.** Audio playback must supply samples before the device needs them. Window composition must assemble a frame in time for presentation. Both can be urgent while the user is idle. A missed deadline is a quality failure to record and recover from. It gives no permission to bypass isolation, memory guarantees or the integrity rules in K7.

Dragging a window involves both kinds of work. Dispatch the pointer movement promptly. The compositor can then use the latest position for the next frame. It need not draw every intermediate position. The rest of the application's work retains its usual priority.

### Priority and authority

A thread’s **base priority** is its ordinary setting. Its **effective priority** determines when it runs. Its **priority ceiling** is the highest level at which the kernel may schedule it.

- An application may lower its own base priority freely. Raising it, including restoring a level given up, requires an explicit capability. Compare against the current base even during a boost. A denied request changes nothing.
- A thread has an ordinary ceiling unless a live scheduling grant authorizes more. Check the grant’s target, permitted operations, upper bound and lifetime under [01 J2](01-jobs-and-memory.md#j2--delegation). Permission to inherit up to a higher ceiling alone gives no right to set that level as a base.
- Enforce the ceiling on every priority change, including automatic input preference, inheritance and boosts before delivery. On revocation or expiry, remove any elevation that depended on the grant. Reconsider a running thread immediately and apply the new limit before a blocked thread can run again. Preserve independent grants.
- Only the scheduler applies automatic input preference. Starting a child, waking again or forwarding a call cannot renew the interval or convert it into a base priority increase.

### Message priority inheritance

Follow [QNX message priority inheritance](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Priority_inheritance_messages.html) with a capability-based ceiling at each receiver.

1. **On receive**, the worker takes the lower of the sender’s current effective priority and the worker’s own ceiling. This can lower the worker below its base. A nested call uses the worker’s resulting priority as its input. Inheritance itself transfers no grant.
2. **On reply**, leave the inherited priority in effect. A blocked worker consumes no CPU. Its next receive replaces the inherited level, even for a lower-priority sender. A worker doing independent work can explicitly resume its authorized base or request a different setting under the rules above. Ending a delivered call by cancellation or failure likewise leaves a surviving worker’s priority alone.
3. **When all receivers are busy**, use the [QNX server boost](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/ipc_Server_boost.html) model. If the highest-priority waiter outranks an associated worker, temporarily raise one such worker toward the waiter’s priority, capped at the worker’s ceiling. Reassess the boost on receive, cancellation or a change in the waiting priorities. When no waiter justifies it, remove only the boost. K5 still governs delivery and reply rights.

Retaining an inherited level never extends a grant or an input preference. Carry the original expiry with a temporary input increase through every hop. When it expires, remove that contribution even if the worker has replied, blocked or never entered the kernel again.

For example, an editor calls a file service, which calls a disk driver. If the file worker’s ceiling limits the editor’s priority, the driver can inherit at most that reduced level from the worker. While the chain waits for hardware, the compiler can run. After replying, the file worker can block immediately. Receiving a background build request next sets the worker to the build’s priority, subject to its ceiling.

### Proposed first scheduler

Use one rule on the single-core reference machine. **Run the ready thread with the highest effective priority.** When a higher-priority thread becomes ready, preempt at the next safe point. Try round-robin time slices only to break ties. A thread waiting for a message or a device leaves the ready queue. See [QNX scheduling policies](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.sys_arch/topic/kernel_SchedulingAlgorithms.html).

A worker handles one [delivery](#worker-loss-and-service-teardown) at a time. Associate a worker with the endpoint on which it most recently received. When audio and display services exist, give their time-sensitive workers appropriate authorized priorities. They wake for a buffer or frame, do the work and block again. The service knows when the result is due. The scheduler only compares priorities.

**Measure the limits.** A priority ceiling places no limit on CPU time. If a server spins without replying, the preemption timer must still return control to the kernel. A continuously ready thread can still starve lower priorities. Measure that risk and the delay when a busy service receives a boost before adding policy. See the [scheduling research](../../research/scheduling-priorities.md#what-to-try-on-mega-dos).

### Waits and faults

Register a wait and check for an already pending event under the same synchronization. A completion, cancellation or fault can end that wait exactly once. Allow orderly thread exit under [01 J4](01-jobs-and-memory.md#j4--completion-and-cancellation). Forced termination stops the entire process. Never reclaim a stack before its thread stops. If a service endpoint closes, resolve all its queued and delivered calls under K5. A supervisor must be able to cancel a blocked job without assistance from the service it is waiting for.

A user protection fault stops the offending execution before the forbidden access completes. Report it to an authorized supervisor. The proposed default ends the faulting process and resolves its pending calls under K5. An unexpected worker death always ends its service process. A bad user buffer in a system call returns a bounded error under A6. If the kernel cannot trust its own protection or ownership records, take the emergency path in K7. The pager may resolve a missing page only for an existing authorized mapping. Guard pages and forbidden accesses remain faults.

On [failure of a required application allocation](01-jobs-and-memory.md#when-an-application-runs-out-of-memory), stop all threads of the requesting process immediately. Use reserved space to record the reason for its supervisor. Neither the application nor the disk needs to respond. Resolve pending calls and device access under K5–K6. Apply [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default) to the owner’s drafts and any publication already in flight. Siblings retain their independent grants.

## K5 · Calls, delivery and replies

Use the synchronous call in 04 A6. A caller blocks first for delivery, then for a reply. Define **delivery** as the instant the kernel makes the complete request, its authorized attachments and the right to reply available to the receiver. Order it against revocation and cancellation. Only one outcome can win.

**Delivery and reply commitment are separately atomic.** A worker can be preempted, block on a device or call another service while handling a message. A second worker may handle a different message concurrently. Each service must synchronize its shared state and define when an operation takes effect. A read can advance a shared cursor before its reply is lost. A service contract such as [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default) can supply a transaction for the effects.

### Sponsoring a service call

The kernel records a protected reference to the [sponsoring job](01-jobs-and-memory.md#sponsoring-executive-work) when it accepts a client call. For a synchronous subcall made by an Executive worker handling that delivery, carry the same reference into the next call record. Bind it to this delivery only. Neither a caller-supplied job number, the invoked grant’s identity, the worker’s previous request nor its effective priority can select the sponsor. Check each service’s grants independently.

A handoff outside the synchronous chain must explicitly preserve the sponsorship through a bounded kernel-controlled operation. Check it against cancellation and job exit. Do not fall back to Executive capacity if the handoff fails. Retiring a reply right prevents new discretionary spending on a cancelled request. Keep outstanding uses charged until safe release, including across teardown. Preserve capacity already reserved to finish or reconcile accepted effects and to perform mandatory cleanup.

**Interface proposal.** Let an authorized service use its live reply handle to ask the kernel for an opaque accounting identity. A cached identity alone cannot authorize a new charge. Serialize admission with cancellation. Keep the [A6 receive layout](04-execution-abi.md#shared-targets) unchanged while testing this approach. The exact operations and representation remain open.

### Interruption outcomes

| Last completed step | If interrupted | Caller observation |
| --- | --- | --- |
| Queued, still undelivered | Remove the request and release tentative resources. No recipient acquired an attachment. | Return (7, 0, 0) on cancellation or instance teardown. |
| Delivered, reply outstanding | Invalidate the reply right and release reserved reply slots. The operation may have taken effect. | Return (8, 0, 0). Neither output changes. Never replay a write automatically. |
| Reply committed | Complete once. A later fault cannot retract the reply. | Return 0, the reply length and the grant count. The service result in the reply describes the operation. |

Success of the message exchange alone says nothing about storage durability. A service that has lost the outcome of a downstream write must preserve that uncertainty in its reply. If the caller dies, retire its wait and reply right without writing into dead memory. Delivered grants follow their own lifetimes under K3.

A lost save reply remains a transport failure even if a later [receipt query](08-disk-and-recovery.md#save-receipts) establishes publication. The file service owns this evidence. Reply handles, grant identities and target IDs have no durable meaning across service instances. Keep save history outside the kernel.

**Shared targets.** Route calls to an endpoint shared by the service’s objects. At delivery check the live grant, ancestry and authority to call that endpoint. Supply the bound target ID, effective rights, interface view and a way to distinguish the invoked grant under [04 A6](04-execution-abi.md#shared-targets). Ignore claims in request bytes. The [service dispatcher](10-executive-and-dos.md#local-interface-discovery) checks visibility before operation-specific rights. The kernel needs no method table.

**Proposed receive and reply operations.** Extend `svc #0` in A6.

| Selector in `x8` | Inputs | Success |
| --- | --- | --- |
| 2, receive | `x0` receive handle, `x1` address of a writable 336-byte record | Wait for a call or retirement notice. Use the A6 receive results in `x0–x6`. A call carries a single-use reply handle local to the receiver. |
| 3, reply | `x0` reply handle, `x1` reply address, `x2` byte length, `x3` A5 source grant address, `x4` entry count | Consume the reply right, publish the complete result and wake the caller. Return zero in `x0–x2` to the service. |

Apply A6 range and status rules. Receive preserves SP and `x7–x30`. Reply preserves SP and `x3–x30`. Bind each reply handle to this receiver and call. It cannot be delegated or reused. A failed receive publishes nothing. A stale reply fails with 3. Receive and reply errors return zero in `x1` and `x2`.

For a call the receive record holds four little-endian 32-bit fields in order — operation, request length, reply byte capacity and request attachment count. Bytes 16–271 hold up to 256 request bytes. Bytes 272–335 hold up to four 16-byte A5 grant entries with fresh recipient handles. Zero unused space. For child launch, install attachments only in the child under A5 and A6. The intermediary receives no copies of those handles.

### Shared target lifetime

**One target, independent grants.** Only an authorized issuer can bind an ID to its endpoint instance. Keep the binding fixed. Charge the target once and charge each grant separately. Retain revocation ancestry as long as a descendant depends on it. Ancestry alone gives no access to the object. Retire the endpoint’s entire identity on service death. Never deliver an old call or notice to its replacement.

**Count every use.** Acquire a reference for each grant and each call or transfer that can still access the target, including provisional work. Check liveness and increment together. Reject overflow before exposure. On failure release staged references. On transfer keep the target alive through the handoff. Closing a handle, cancelling a job and completing an operation must each release only the references they own.

A cancelled caller can return before the worker stops using the object. Retire the right to reply immediately. Keep the delivered call’s target reference until the worker finishes access or teardown stops it. In the proposed single-request worker model, the matching final reply attempt on a cancelled call returns 3 and releases the worker’s remaining reference exactly once. Retain only bounded worker state for this purpose. An invalid attempt on a live call that the worker can correct retains the reference.

**Reuse the retiring record.** Serialize the last drop with acquisition. At zero, refuse all new references and enqueue that same record once on the owning endpoint’s retirement queue. No allocation, ordinary call slot or caller is required. The proposed [16-byte target](../../research/open-grants.md) keeps the ID and zero count. Its 32-bit endpoint index becomes the next queue index because the queue itself identifies the endpoint. Reserve queue heads and tails when creating the endpoint. Keep pending records charged.

Commit removal only on successful receipt of the [A6 notice](04-execution-abi.md#shared-targets). An interrupted receive leaves it pending. Recycle the slot only after delivery or teardown of that endpoint instance, once old references are impossible. A dead instance needs no notice. A live service takes responsibility for cleanup on receipt. Release locks and abandon unpublished work according to [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default). Retirement never authorizes a save.

**Two targets on one endpoint.** Suppose the file service issues open 91 and transaction 92 together. After issuance the publication owner holds the sole grant to 92. A helper and a pending read can keep 91 alive without holding 92. When the owner exits or loses that grant, drain any uses of 92 and queue its own ordinary retirement notice. The file service can then clean up the transaction without waiting for 91. Either notice may arrive first. Retain enough service state to settle the other target independently.

**Acceptance during a call.** A reference held by a worker protects the target even after the invoking grant expires. For a decision that requires live authority under [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default), the service must order acceptance against loss of that grant. Neither delivery nor the absence of a retirement notice establishes that the caller still has authority.

**Proposed check.** The service freezes the candidate and checks the object, revision and lock. While those checks remain valid, use the call’s reply handle to have the kernel check the original invoking grant and call together, serialized with revocation, cancellation and exit. Success at that instant accepts just this request. Failure permits no publication. The check leaves the reply separate so the service can report the durable result later. Keep file policy in the service and charge the check’s state to the call.

### Worker loss and service teardown

**A worker finishes one delivery before receiving again or exiting normally.** For a call, finish all use of the target and complete the reply, including the matching final attempt if cancellation won. A correctable reply error leaves the call outstanding. For a retirement, successful receipt transfers responsibility to the service instance. The worker must complete cleanup before returning to the receive loop. An interrupted receive transfers nothing. A notice takes no reply or second acknowledgment.

Treat exit with an unfinished delivery as worker loss. The kernel can check its outstanding call record, including a use retained after cancellation. The service runtime must enforce the same rule for retirement handlers, since receipt can already have recycled the kernel record. For example, honor an orderly stop request at the receive loop boundary and end the process if a handler abandons its work.

**Unexpected worker loss fails the service process.** Workers share memory. Another thread cannot infer whether the failed worker had just released a lock or was still updating it. Even if another receiver is waiting, never continue the damaged instance, assign the work to a sibling or replay a consumed notice. Caller cancellation, preemption and recoverable wait interruptions do not constitute worker loss.

1. **Close the instance.** Order process teardown against delivery, reply commitment and notice receipt. Close all its endpoints to new work and stop all its threads. Resolve each surviving caller once using the K5 table. Release unused reply reservations and abandon provisional grants as under [Returning grants](#returning-grants). An already committed reply stands even if its handles subsequently expire.
2. **End each use once.** Keep the delivered call’s outstanding target reference in protected state through cancellation. The worker’s final completion and teardown compete to consume that same reference. Teardown can consume it only after access stops. A losing completion can neither release it again nor publish a reply. Drop the dead process’s own grants under K3. Keep independent grants subject to their own lifetimes.
3. **Discard the dead instance’s notices.** Drain queued records without delivery. A consumed notice may already have lost its kernel record. Cleanup of service state follows [10 E5](10-executive-and-dos.md#e5--when-a-service-fails) for the whole instance. Never wait for a dead worker to acknowledge cleanup. No old record, reply or lock can attach to a replacement using the same local ID.
4. **Keep unsafe resources charged.** Use already reserved records for cancellation and teardown even with a full queue and no spare allocation. Release each charge only when its resource is safe to reuse. Fence outstanding device access under K6 and keep any unresolved external effects isolated under K7. If safe restart needs unavailable resources, leave the service offline.

### Keeping the reply page stable

**Before queueing**, check the [A6 ranges](04-execution-abi.md#calling-a-service) and snapshot the request bytes and outgoing entries. Once captured, the input ranges alone need no pin. For nonempty outputs, fault in the destination, resolve any private copy and secure write access before delivery. After any blocking preparation, recheck permissions, identity and overlap before admission. If the original mapping disappeared during preparation, fail with 6 without following a replacement. Admit the call only after reserving its page pin, mapping protection, handle slots and completion resources together. Unwind partial reservations on failure.

**Protect both the frame and the mapping.** Keep the frame resident from admission through completion or abandonment. Bind the call to the exact installation of that writable page in that process. Removing and recreating the mapping makes a new installation even at the same address with the same frame, backing and permissions. A pin prevents eviction. It cannot establish identity. A protected reference to the live mapping with a list of dependent calls is one possible implementation. Never allow a new alias or device mapping to bypass the protection.

**Order removal against delivery and reply commitment.** An authorized unmap, replacement, loss of write access or revocation invalidates all calls still depending on that mapping. It must be possible to remove the mapping without waiting for a service to reply. Prevent new accesses, settle each race below and detach the old calls before exposing replacement memory. Do not hold a VM lock across the service wait.

| Winning event | Result for a surviving caller |
| --- | --- |
| Initial range or privacy check fails | Return 6 before dispatch. A shortage of pin or completion capacity instead returns 5. |
| Removal wins while queued | Cancel before delivery with 7. The service receives nothing. |
| Removal wins after delivery, before commitment | Return 8. The service may have acted. Abandon the reply and reject a late reply with 3. |
| Reply commits first | Publish the complete reply and grants. Removal may then proceed. The installed grants stand even if the bytes become inaccessible before the caller runs. |

No losing reply may change either output or install even one handle. Stage and validate the entire reply before the first store. Resolve any fault reading the server’s inputs before entering the final publication step. Complete the final publication without page faults or allocation, ordered against invalidation. Release the call’s pin and mapping reference exactly once when kernel access ends, even if a cancelled worker still holds its separate target reference. Use reserved state for this path. Caller exit takes the same cleanup path without writing to the dying process.

### Returning grants

**A reply may carry zero to four grants independently of request attachments.** Snapshot and validate call inputs before blocking. Reserve the resources for delivery and completion before making the request visible. Reserve the requested capacity in the caller, including handle numbers, accounting and space for the grant records, before delivery. Charge only the requested capacity. Return 5 without dispatch if the reservation fails. Bound all reservations even if the service stalls.

1. **Prepare.** For delegation, attach a live, explicitly delegable grant. To issue a first grant for a new open, the service must have explicit authority to issue grants for that resource. Prepare a provisional source handle in the service. The reply right alone authorizes only completion of the call. The authorized issuer binds the [interface view](10-executive-and-dos.md#local-interface-discovery) to the provisional grant within the target’s supported interfaces and recipient policy.
2. **Validate.** Snapshot the reply and its A5 entries. Check both capacities and every source grant, including the last. Check scope, rights, delegation, job lifetime and revocation against the source of authority. As at launch and request transfer, reject descriptor substitution or added interface bits on delegation. Bind the validated view to each new grant before delivery. Keep the original caller as recipient. A malformed entry, revoked source or excessive reply publishes nothing. Return 1 to the service for a count above four and 5 for a legal count or byte length above the caller’s capacity. Failed validation leaves the reply right usable for correction while the call remains live.
3. **Commit once.** Order publication against cancellation, revocation and process exit. Recheck the [original reply mapping](#keeping-the-reply-page-stable) if present and the source authority. Protect both output ranges through the last store. Install fresh handles, publish their recipient entries and the reply bytes, consume the reply right and resume the caller as one completion. Release unused reservations. Callers must keep the output buffers private to the waiting call until it returns.
4. **Abandon.** On cancellation after delivery, loss of an output mapping or service death before commit, discard the staged grants and release reservations. A surviving caller gets 8. If the caller exits, retire the reply without writing. Retire unissued objects and provisional locks on abandonment. Preserve independent grants and any already delivered request attachments under K3. Never publish a draft as cleanup.

Delegating an existing grant leaves the source with its holder. On successful issuance release the service’s provisional handle without revoking the delivered grant. A service crash after commitment can invalidate the endpoint under K3. It cannot turn a completed call into an undelivered one. The kernel enforces grant publication. The service remains responsible for object cleanup and reconciliation of any effects outside that publication.

### Queue order and storage

**Keeping control under pressure.** Test [01 J8](01-jobs-and-memory.md#j8--resource-accounting-and-safe-failure) with every ordinary queue slot occupied and every ordinary worker blocked. An authorized supervisor must still be able to receive a fresh cancellation request, act on it and report status. Include request and reply storage, handles, a runnable receiver and every service it needs. Raising a blocked worker’s priority cannot supply a missing slot or break a wait on the job being cancelled.

**Queue order.** For ordinary calls choose the pending caller with the highest current effective priority, oldest first among equals. Use kernel scheduling state. A priority field in the payload has no effect. A K4 boost while the caller waits conveys no request bytes, attachments or reply right. Drain retirement notices in arrival order even when the call queue is full. When both queues stay busy, try alternating between them. A notice has no sender. Resume the receiver’s authorized base priority subject to K4, with no inherited caller boost from the notice.

**Proposed storage.** Keep pending requests with blocked senders. Bound the number admitted per endpoint. For 32 pending maximum requests, 32 × (256 + 4 × 16) = 10 KiB of request and attachment data alone. At four return slots each, those callers also reserve capacity for 128 grants. Their output vectors occupy up to 2 KiB of caller memory. With distinct reply pages, 32 calls can keep 128 KiB of existing 4 KiB frames resident. This includes the vectors. Charge kernel handle storage, links, saved state and reply staging separately. This example sets no queue depth. A [single-use reply capability in seL4](https://docs.sel4.systems/Tutorials/ipc.html) illustrates the separation between receiving a request and answering it.

## K6 · Interrupts and device access

Keep privileged interrupt routing in the HAL and device-specific handling in the driver. Bind delivery to a live grant for this device and driver instance. A device’s presence in the hardware description conveys no access.

**Proposed notification.** Record pending work, suppress repeated dispatch for that source and wake the assigned driver. The driver services the device and acknowledges its notification. Recheck its binding before rearming. A notification means work may be pending. The driver must check the device for all completions, including work arriving during acknowledgement. A stale acknowledgement must never rearm a replacement driver’s source. See [seL4 interrupt notifications](https://docs.sel4.systems/Tutorials/interrupts.html#receiving-interrupts) for a precedent.

Enforce 02 M5 before enabling direct memory access (DMA). Check the [hardware isolation group](https://docs.kernel.org/driver-api/vfio.html#groups-devices-and-iommus), including peers. A CPU mapping alone cannot authorize a transfer. Without effective confinement, verify the exact pairing's approval in the installed release under [03 T4](03-installation-trust.md#t4--scope-of-trust) and disclose reduced protection. Reevaluate every replacement.

**Teardown.** Stop new submissions, suspend the failed instance and revoke its access to registers and interrupts. Block or drain outstanding transfers using trusted platform mechanisms. Retire CPU and device translations, pending notifications and old completion queues. Verify that no old transfer can affect a reused page or a replacement device binding. Keep every possibly reachable page charged or reserved until safe under 01 J4. Consult the [DMA mapping lifecycle](https://docs.kernel.org/core-api/dma-api-howto.html) when defining each port’s evidence.

A dead process, elapsed timeout or masked interrupt alone proves nothing about the device’s ability to write memory. A port must identify the mechanism that can contain a failed driver even if the driver never cooperates.

## K7 · Recovery or system stop

The kernel enforces containment. A trusted user-space supervisor may request a restart only within its grants. Check memory and persistent storage separately. An IOMMU can restrict the RAM available to a controller while that controller still holds outstanding commands to overwrite disk blocks.

Check past exposure as well as future access. A reset cannot undo a stray write. Identify and isolate any suspect pages, buffers and volumes before returning control to their users. If the kernel cannot establish containment or trust its record of what was exposed, take step 1 immediately.

1. **Stop the system if integrity is at risk.** If the kernel cannot protect live memory or storage against further damage, it must stop normal execution immediately. This includes a device that can still overwrite arbitrary memory or storage and cannot be fenced, and damage to kernel ownership records. Never resume normal execution on the strength of an unverified reset.
2. **Keep the device offline if the fault is contained but recovery is unsafe.** Deny new operations. Preserve other jobs. Quarantine suspect buffers and keep their charges. If the affected volume’s state is uncertain, block further writes to it until a trusted service reconciles the state. A safe read-only path may remain available.
3. **Recover in place when safe.** Require completed teardown, a known device state, a clean authorized driver image and sufficient memory. Launch a fresh process, recheck policy, issue fresh grants and test the device before reopening service. A failed storage driver cannot be the only way to fetch its own replacement. Limit retries. Return to step 1 or 2 on failure.

**Emergency path.** Stop scheduling ordinary work. Use the port’s independent emergency controls to block dangerous transfers and stop or reset the affected hardware, escalating to platform reset when necessary. Halting the CPU alone can leave a device running. Do not flush caches through the suspect driver, write a crash dump to the affected disk or wait on a failing service. Preserve a minimal reason only where safe. Document any hardware limits on stopping damage already in flight.

**The interrupted save.** If the write was delivered, the editor must not infer success from a driver restart. Keep the unsaved edit when the session survives. Report that the save could not be confirmed. Reconcile the document’s durable state before offering another write. Never silently repeat the save or treat a driver restart as evidence that the previous version is intact. Specification 08 defines durable storage behavior. 10 owns service reconnection and user reporting.

**Startup and rollback.** A failed required trial check must prevent acceptance and trigger a restart. An emergency stop before acceptance leaves the attempt spent, even if the system image was confirmed. Follow 05 B4–B5 on the next boot. Restarting a driver grants no authority to confirm a release or accept a pair. An ordinary crash after acceptance does not turn that release back into a trial.

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 07-A · K1–K2 | Retire loader I/O and read a known block through the selected driver. Repeat with a substituted module, altered device request and already consumed launch handle. | The first read uses only user-space driver grants. No failed launch exposes a partial grant or runnable target. |
| 07-B · K2–K3 | Exhaust the budget while installing the last startup mapping. Repeat with all optional allocations denied and adequate ordinary RAM. | Failure unwinds safely. Startup through the first independent read fits in 16 MiB before swap is available. |
| 07-C · K3 | Job A grants memory to B and independently to C. B delegates to C, then the sender exits. End B, then A. | Sender exit preserves both paths. Ending B revokes only the path through B. Ending A removes the remaining mapping and cached translations. |
| 07-D · K3–K4 | Run a compiler job with many busy threads beside a single-threaded editor. Block and wake a thread repeatedly, then fault one compiler process on a forbidden mapping. | Preemption preserves editor progress and unsaved text. No duplicate wake or register leak occurs. The fault is confined. |
| 07-E · K5 | Send 256 bytes and four grants. Repeat with a fifth grant, a revoked final grant and a full queue. | One 336-byte receive record holds the valid request. Failed requests deliver no bytes or handles. Refusal releases tentative charges. |
| 07-F · K5 | Race cancellation against delivery and reply. Replace the reply mapping during a wait, then attempt a late and a duplicate reply. | Each call resolves once. Cancellation yields 7 before delivery or 8 after it. A committed reply stands. No late write reaches a new mapping. |
| 07-G · K6 | Inject a completion during interrupt acknowledgement and a delayed old acknowledgement after rebinding. Cancel a job with DMA active. | No live completion is lost. The stale acknowledgement has no effect. Pages remain charged and unavailable for reuse through teardown. |
| 07-H · K5–K7 | Crash the disk driver between accepting a save and replying. Supply a safe reset, a clean replacement and a valid restart grant. | The session survives. The driver receives fresh grants. A new read works. The save remains uncertain until reconciled and no duplicate write occurs. |
| 07-I · K3, K6–K7 | Confine a failed device to reserved pages, establish that no further disk writes are possible and deny reset or replacement memory. | The device stays offline. Suspect pages stay reserved. Other jobs retain their guarantees and continue. |
| 07-J · K1, K6–K7 | Simulate loss of containment during a write, once in trial 41 of 05 B2 and once after pair acceptance. Trace all further I/O. | Normal execution stops. No unsafe flush or dump occurs. The trial follows rollback on reboot. The accepted pair follows ordinary boot policy. |
| 07-K · K1, K7 | Trigger the emergency path on ordinary and reduced-protection consumer builds. Inspect their link maps and fault entry points. | Neither build contains monitor code or a path to unrestricted inspection. |
| 07-L · K6–K7 | Repeat 07-I with the same RAM confinement but a controller still capable of corrupting the document on disk. Make a local device stop impossible. | The machine takes the emergency path. Memory isolation alone cannot justify continuing the session. |
| 07-M · K4–K6 | Replay the same input sequence at idle, during a CPU-bound build and during a build saturating storage. Vary the number of build threads. Request cancellation at the prompt. | Edits appear, the build advances before cancellation and the shell acknowledges the cancellation request without waiting for final device teardown. Report input latency and time to safe teardown separately. |
| 07-N · K4–K5 | Queue two equally favored editor reads while the only file worker serves a low-priority build. Run a medium-priority compiler. Repeat with one or both reads cancelled before delivery. | A waiting editor can boost the worker within its ceiling before receive. No early delivery occurs. One cancellation preserves the other editor’s claim. Removing both ends the boost. At receive, the highest current priority wins, oldest first among equals. |
| 07-O · K3–K4 | Lower a worker’s priority, then try to restore it without a grant and again during an automatic boost. Supply a grant for that worker, try a different target and an excessive level, then raise within scope and revoke. | Lowering succeeds. Both unprivileged increases and both out-of-scope requests fail. Only the authorized increase succeeds and it ends on revocation. |
| 07-P · K4–K5 | Open the spelling menu while a background scan runs. Repeat with an application-generated urgent message and start a child during the real interaction. | The menu receives automatic preference. The scan retains its lower base priority. The message creates no preference and the child gains no lasting elevation. |
| 07-Q · K4 | Run two equally ranked CPU-bound threads. Wake a higher-priority thread, then block it again. Repeat with that thread continuously ready for a fixed test interval. | Equal peers take turns. The higher priority preempts at the next safe point. The peers resume when it blocks. Record their longest stall. |
| 07-R · K3–K5 | Call a file worker from above its ceiling, then have it call a driver with a higher ceiling. Trace both replies, a blocked receive and a subsequent request below the worker’s base. Repeat with cancellation after delivery and an explicit return to base. | Each receiver caps the incoming priority. The driver inherits at most the file worker’s capped level. Reply or cancellation alone preserves it. The next receive can lower it below base. An explicit reset uses the authorized base. Inheritance transfers no grant. |
| 07-S · K4–K6 | As a later experiment, replay periodic buffer and frame work over a build, first without input and then during typing and dragging. Vary the time of each wakeup and introduce an overrun. | Measure missed buffers and frames, worst lateness, input delay and build stalls. Identify where the work waited. Audio and graphics remain optional for the 16 MiB DOS demonstration. |
| 07-T · K1–K4 | Boot without control of EL2. Trace the kernel, HAL, supervisor and storage driver during the first read. Launch an application and grant the supervisor a higher scheduling ceiling. | The kernel and HAL run at EL1. All three processes run at EL0 with separate mappings. The scheduling grant changes no processor privilege or device access. |
| 07-U · K3–K5 | Have a server spin without replying to a privileged caller. Test an ordinary ceiling, then a grant permitting higher inheritance only. Try setting the elevated base. Revoke the grant while running and repeat while blocked. Let an input preference expire before and after reply. | Timer preemption works without cooperation. The caller cannot override the ceiling. The base increase fails. Revocation removes the elevation even without a reply and before resumption. Input preference ends at its original expiry in both runs. Record lower-priority stalls. |
| 07-V · K2–K4 | Attempt to count swap before the independent read and again with a failed paging probe. Then enable it, fill ordinary frames and reserved slots, and fault in a page. Repeat with cancellation during I/O. | Both early attempts leave the RAM-only limit intact. With paging active, restore the exact bytes without extra allocation or a dependency on the blocked client. A late reply cannot recreate the cancelled mapping. |
| 07-W · K3–K7 | With no spare backing, force a required allocation beyond the app’s grant while it owns an uncommitted edit. Separately fail the device holding a committed page. | The first fault stops the app and reports exhaustion without a new allocation or disk write. Cleanup never publishes its draft. The second fault invokes K7 and is reported as lost backing. |
| 07-X · K3, K5 | Offer four reply slots. Try a fifth grant, an invalid fourth source, an unauthorized issuance and a nondelegable source. Correct the reply on the same live call, then replay it. | No failed attempt changes either output or installs a handle. The corrected reply commits once. The duplicate fails with 3. Rights and lifetimes stay within authority. |
| 07-Y · K3, K5 | Race a reply carrying a new open against cancellation, source revocation, remapping the grant output, caller exit and service death. Run each ordering around commit. | If the service cannot correct a rejected reply, abandon the call. An abandoned call leaves no new handle or provisional lock. No stale write reaches a replacement mapping. If commit wins, the whole reply stands and later revocation or death follows K3. |
| 07-Z · K5 | Send four grants with no return slots. Attempt to return one grant, then send a byte-only refusal. Repeat with four grants in each direction. | The first receive reports zero slots. Only the refusal completes that call. The second exchange delivers four grants each way with an unchanged 336-byte receive record. |
| 07-AA · K3, K5 | Delegate an open, close the original, cancel a delivered call and drop the last grant. Race the worker’s final access against release in both orders. | No retirement while access remains possible. One last drop queues one notice. A stale reply cannot publish or drop a second reference. |
| 07-AB · K3–K5 | Fill the call queue and deny allocation. Retire several targets. Interrupt a receive, then drain both queues. Repeat with a service restart before receipt. | No allocation or lost notice. Both queues advance. No retired ID can be reacquired. The replacement gets no old notice or handle. |
| 07-AC · K3, K5 | Hold a read on open 91 while its owner exits. Repeat with a delivered commit on transaction 92, losing authority just before and just after acceptance. Delay retirement delivery and deny extra allocation. | The read cannot delay retirement of 92. The delivered commit can delay its notice but cannot authorize itself. Only the accepted request can proceed. Each target queues one notice after its own final use. |
| 07-AD · K3, K5 | Give one process two grants to a shared target with equal rights and different views. Reverse issuance order. Attempt a transfer whose last entry copies a broader mask from its sibling. Revoke one grant independently. | Each receive identifies the invoked grant and its view in either order. The invalid transfer installs nothing. The independent sibling retains its view and cursor. |
| 07-AE · K5, K7 | Lose a close reply after durable publication and restart the file service safely. Reuse a local target number in the replacement. | The original call still reports 8 to its surviving caller. The old handle fails. A separately authorized receipt query can confirm the save without another close. |
| 07-AF · K4–K5, K7 | Cancel a delivered call, drop the last grant and lose its worker before the final stale reply. Race final completion against teardown in both orders. Keep a second worker busy, fill the ordinary queue and deny allocation. | The caller gets 8 once. All workers stop. Exactly one path releases the reference. No provisional grant escapes, no stale completion publishes and charges return only after use ends. |
| 07-AG · K4–K5, K7 | Lose a worker before or after receiving a retirement and after cleanup. Also try an early exit from the handler. Keep the queue full and deny allocation. Restart safely with the same local ID. | No surviving worker continues the failed instance. Teardown needs neither an acknowledgment nor a spare queue entry. The replacement gets no stale work or duplicate release. |
| 07-AH · K3, K5 | Unmap and recreate the same address on the same physical frame while queued, after delivery and after commitment. Repeat with write revocation. Submit a late reply with four grants. | Removal first yields 7 or 8 according to delivery. No reply reaches replacement memory or installs a partial grant set. Commitment first preserves the whole result. Every path releases its pin once. |
| 07-AI · K3, K5 | Start with a paged-out reply destination and a copy-on-write destination in separate runs. Stall the storage worker after delivery. Exhaust ordinary frames, then complete or cancel. | Resolve faults and private copies before dispatch. Neither publication nor cancellation calls the pager or needs another allocation. Charge the frame until access ends. |
| 07-AJ · K3, K7 | Restart the file service while paging through an independent grant. Separately lose the pager’s slot map during this boot, then test a fresh boot with the same reservation. | A healthy paging path continues through file service loss. Lost live ownership requires independent reconstruction, emergency recovery or a stop. On a new boot the pager invalidates the slots and the reservation remains allocated. |
| 07-AK · K4–K5 | Pass a call through three services. Hand work to another worker, then race cancellation against a new charge. Reuse the first worker and the displayed job number. | Synchronous calls inherit one sponsor. The handoff needs bounded approval. Cancellation blocks new discretionary charges. The original obligations survive until safe release and cannot follow a worker or number into another job. |

These cases describe evidence to collect. Record the machine profile, boot identity, physical memory charges, call outcomes, device isolation and reset evidence for each applicable run. For 07-M measure from input arriving at the console to the corresponding output at the same console. Record sample count, median, 99th percentile and worst observed delay alongside build throughput. Use the results to tune priorities and time slices. Compare any added policy against this baseline under the same load, including its cost in kernel code, RAM and CPU time.
