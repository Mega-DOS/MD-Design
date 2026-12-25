# 01 · Jobs and memory

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 04 Execution ABI

A person editing a program can run the compiler and assembler as one job. The two tools draw on one memory guarantee. Each still needs permission to see the other’s data. Stopping the build must leave the editor, its unsaved text and unrelated jobs intact.

This specification defines observable behavior. **Must** identifies a requirement. Examples and proposed mechanisms illustrate how to meet one. See the [glossary](../../GLOSSARY.md) and [02 · Reference machine](02-reference-machine.md).

## Execution and authority

| Unit | What belongs to it | What crossing its boundary requires |
| --- | --- | --- |
| Job | Admission, resident minimum, committed maximum, lifetime of grants derived from the job | Explicit grants to other jobs |
| Process | A private virtual address space, even among siblings in one job | A grant for each shared region and access mode |
| Thread | A schedulable execution path | Threads in a process already share memory. The program and runtime must coordinate its use. |

### J1 · Launch

Every invocation must start with an explicit set of grants. This applies equally to commands, services and software agents. Knowing a volume name, starting a child or having run the same program earlier confers no access. The system must require another explicit grant to add authority later.

For example, a build gives the compiler permission to read project sources and headers and write diagnostics. It may delegate none of those rights. It also receives delegable read and write access to temporary work files. From that grant the compiler gives the assembler read access to one intermediate file and write access to one object file, with no further delegation.

### J2 · Delegation

A grant must identify a resource, its scope, the permitted operations, whether it can be delegated and the job that bounds its lifetime. A service grant also fixes the [interface view](10-executive-and-dos.md#local-interface-discovery) available through that grant. The representation belongs to 04.

- Delegation requires explicit permission. A derived grant must preserve or narrow its parent’s scope, interface view and rights, including permission to delegate again.
- A delegated grant survives its sender’s exit while the enclosing job remains active. Passing it through a longer-lived process must never extend it beyond any ancestor’s lifetime.
- A service must distinguish independent grants to the same resource. Revoking one chain must leave unrelated authority intact.
- An atomic writable [open and its transaction](08-disk-and-recovery.md#d12--atomic-saves-by-default) have separate grants. Only the open can be shared, subject to its delegation permission. The transaction has one nondelegable grant. A surviving delegate still needs a live grant for every operation.
- Read-only inspection may describe a grant. A description must convey no usable handle, private contents or authority to exercise the described rights.

#### Sponsoring Executive work

The **sponsoring job** is responsible for work the Executive undertakes on its behalf, including work across several services. Account for temporary buffers, decompression workspace, outstanding I/O, generated objects and [revision pins](08-disk-and-recovery.md#reclaiming-shared-blocks) attributable to the request. Fixed service costs remain with the Executive. Keep the existing guarantees and the rules for shared backing in J3 and J5.

[07 K5](07-microkernel-and-hal.md#sponsoring-a-service-call) carries sponsorship through synchronous calls. A handoff to another worker or a queue requires explicit, bounded sponsorship. Neither mechanism extends an access grant, changes the executing job or entitles a worker to a particular priority. Client work cannot draw on protected capacity merely because an Executive service performs it.

For example, a client asks to inspect one archive member. If the Executive wants to retain an index for future clients, it must first secure independent discretionary capacity and the authority to retain the contents. Otherwise discard the optional index when the request finishes. The original client cannot be left paying indefinitely for a service cache.

A [RAM volume](11-datasets.md#the-permanent-ram-volume) must secure its own resident capacity for retained contents. Transfer the charge when publishing a draft. Its ceiling grants no advance claim on physical frames. Respect existing commitments and return backing as the last references end.

### J3 · Shared memory

Any two processes may share a region by explicit grant, including across jobs. Read access permits observation of changes by authorized writers. Each writer needs write permission. Concurrent writers coordinate their own access. Neither access mode implies permission to delegate.

Charge backing pages once to the allocating job. Include the actual cost of additional mappings and page tables in the physical budget. If a new mapping would exhaust the capacity reserved for those structures, refuse it before granting access. All recipients lose access when the allocating job ends, unless their grants have already expired.

**Example.** A music player gives an audio service read access to a 64 KiB ring buffer. The player pays for 64 KiB of data. The service can read completed samples while the player writes new ones. Its view is live. A reader needing a stable copy must arrange that with the writer.

### J4 · Completion and cancellation

**The process is the unit of forced termination.** A thread may exit voluntarily or cooperate with a cancellation request. No caller, supervisor or kernel recovery path may forcibly terminate one thread and leave its process running. A job may still be cancelled as a unit. The scheduler may preempt or block individual threads.

A [cooperative signal](13-kernel-and-ports.md#notifications-and-signals) can request termination before a supervisor intervenes. Cancelling a wait or an IPC request does not kill the thread handling it. An unexpected service worker failure ends its process under [07 K5](07-microkernel-and-hal.md#worker-loss-and-service-teardown). Other processes in the same job retain independent grants unless the job itself ends.

Completion and cancellation have the same effect on derived authority. Once either takes effect, no new operation may use an expired grant. Existing handles and mappings derived from it must lose access, even in surviving services. An operation racing cancellation must have a defined outcome. Already delivered data cannot be recalled.

Before reusing memory, the implementation must retire stale mappings and cached translations and finish or stop outstanding device access. Pages still reachable by a device remain charged or reserved, even after the owning job exits. Only then may the system return their capacity to the free pool. See the device handoff requirements in [02](02-reference-machine.md).

## Memory contract

### J5 · Admission and ordinary allocation

**Job guarantee.** At launch the job requests a resident minimum `m` and a preferred maximum `p`. Keep the minimum fixed and negotiate the largest supportable committed maximum `g` up to `p`. All processes in the job share these amounts.

- **Resident minimum.** Reserve capacity for `m` in RAM. If the job uses `u` ordinary pages, keep at least `min(u, m)` resident. This guarantees a quantity of RAM. Pinning particular pages for a device needs a separate check.
- **Committed maximum.** Guarantee backing for all `g` ordinary pages, including the minimum and the portion still unused. Returning pages reduces use while preserving the commitment. An increase requires J6.

**Admission.** Count in whole pages. Let `R` be RAM available for ordinary jobs after unavailable RAM, system reserves, admission costs and protected extras. Let `S` be usable capacity in swap set aside exclusively for these jobs. Include the pager’s resident workspace in system reserves. Count neither unreserved free disk space nor a second copy of the same backing. Use zero for `S` until [storage and paging are ready](#enabling-reserved-swap) and whenever swap is disabled.

| Test across admitted jobs | Required bound |
| --- | --- |
| Resident capacity | `sum(max(m, pinned ordinary pages)) ≤ R` |
| Committed capacity | `sum(g) ≤ R + S` |

Charge each resource once. Include any additional nonpageable requirement beyond a job’s minimum in the resident test. A new pin, optional grant or system reserve must still leave both bounds satisfied. Idle purgeable storage counts as available only when it can actually be reclaimed in time. Move outstanding charges to a reserve before retiring a guarantee.

**Reply pages.** Count each distinct [pinned reply page](07-microkernel-and-hal.md#keeping-the-reply-page-stable) against the calling job’s resident capacity while queued or awaiting a reply. Multiple calls using disjoint storage on one page hold separate pins. Count the frame once as pinned until the last pin ends. Unpinning alone does not free the caller’s allocation. Include the actual cost of each mapping reference, wait record, staging buffer and reserved handle slot separately. Bound outstanding calls per job and per endpoint, including delivered calls. Refuse admission before consuming the reserves for paging, cancellation or teardown.

Let `F` be the remaining resident capacity and `A` the remaining commitment after those charges. Check and reserve both amounts in one decision. Use checked arithmetic.

| Condition, in order | Result |
| --- | --- |
| `m > p` or the request is unrepresentable | Reject without changing commitments. |
| `F < m` or `A < m` | Decline launch and preserve existing guarantees. |
| Otherwise | Admit with `g = min(p, A)`. Reserve the backing before reporting success. |

**Without swap**, every approved page must fit in RAM. Since both the minimum and pinned ordinary pages are covered by the maximum, checking the sum of maxima covers both requirements. This is the original RAM-only admission rule.

**Worked admission.** A 16 MiB example below the reference budget reserves 3 MiB for the system and 1 MiB for protected extras. Other jobs have 5 MiB committed. With no swap, a request for 4–10 MiB gets 7 MiB. Even if it uses only 2 MiB, the remaining 5 MiB is committed. With the same net RAM budget and 3 MiB of reserved swap, the request can get all 10 MiB, including 4 MiB guaranteed resident. No amount of swap can admit it if less than 4 MiB of resident capacity remains. These figures illustrate the contract and set no subsystem budgets.

#### Reservations within a job

The memory manager checks and charges each request against the job’s remaining commitment atomically. A valid ordinary page request within that commitment cannot fail because a different job needs backing. Userland allocators can set aside pages they already control for particular operations. The kernel needs no per-collection reservations.

For example, 7 MiB covers 1,792 pages of 4 KiB. With 1,791 in use, a compiler and assembler can both observe one page left. Only one can acquire it while the other holds it. An explicitly fallible operation can report refusal before changing its destination.

#### When an application runs out of memory

If an application cannot obtain memory required to continue, **terminate the requesting process immediately** through [07 K4](07-microkernel-and-hal.md#waits-and-faults). Use the same rule for a private copy required by a write fault when no backing can be secured. Never select an unrelated process as a victim. Do not depend on application cleanup, a new allocation or a successful disk write to record the failure.

A refused launch, optional increase, cache request or explicitly fallible operation returns its normal failure result. A full swap reservation pool alone is no reason to stop a process. Honor existing commitments. Failure to supply already promised backing is a system fault. Distinguish a lost storage device or broken accounting from a job exhausting its own budget.

### J6 · Increasing a guarantee

A running job may request a higher committed maximum without changing its resident minimum. Recheck both J5 bounds. The system may decline. The old guarantee stands until approval, including after refusal. Approval commits the entire increase before reporting success. A job must tolerate a refusal without compromising its existing work.

### J7 · Optional allocations and pressure

An optional allocation must never displace another job’s guarantee. Both requests below can fail. Neither changes the approved maximum.

| Class | After a successful request | Example |
| --- | --- | --- |
| Protected temporary | Keep the contents through release or the end of the operation. The charge may delay another launch. | Unique, unfinished linker output |
| Purgeable | Only explicitly marked, reconstructible contents may be discarded, and only while idle. | Parsed header cache |

Before using a purgeable buffer, a client must be able to protect it and learn whether its contents have survived without a race between the check and access. If discarded, reconstruct before reading. If protection cannot be granted for an optional buffer, continue without it or report the failure. The last active user releases protection before the buffer becomes purgeable again.

Purging a buffer inside an ordinary guarantee must leave the full guarantee available to that job. Memory pressure alone must never authorize disposal of live ordinary data, protected temporary data or unsaved edits.

#### Enabling reserved swap

Every boot starts with RAM alone. [Stage 0](02-reference-machine.md#stage-0--self-hosting-tools) stays resident throughout. From Stage 1 onward, after the first independent storage read, the system may add reserved swap from the [VM dataset](08-disk-and-recovery.md#vm-dataset) once the [resident paging path](07-microkernel-and-hal.md#k3--memory-and-authority) is ready. [P1](02-reference-machine.md#p1--two-workloads-to-demonstrate) permits this during self-hosting. Existing grants stay unchanged until a job requests an increase.

Apply J5 to the same ordinary allocations with swap enabled. Reserve backing for at least the portion of total commitments that exceeds available RAM. An evicted page releases a frame and stays charged. A reserved virtual address alone supplies no backing. Compare [Windows virtual address reservation and commitment](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc) and [Linux commitment accounting](https://docs.kernel.org/mm/overcommit-accounting.html).

Never remove backing needed by an outstanding guarantee. If the system promises private copies on write faults, charge that capacity before granting the mapping. Paging ordinary data does not require fault-driven copying. Page replacement policy and the layout of slots within reserved extents remain open.

## J8 · Resource accounting and safe failure

**The user must retain control when ordinary capacity runs out.** Before admitting work, ensure the system can still reach the [prompt](10-executive-and-dos.md#e3--keeping-control-of-a-build) and perform one authorized, user-directed file operation at a time. Keep job inspection, termination and fault handling available even while that operation is blocked. Assume the offending job never cooperates and no further discretionary allocation succeeds.

Every admitted operation **must retain enough capacity to fail safely**. Include cancellation, unwinding, releasing reservations, settling or reconciling effects already accepted and returning a bounded result. Check this before each step that creates another obligation. Count shared reserves against everything that can need them at once. Never depend on releasing a resource that the same cleanup still needs.

Use the same rules for sponsorship, reservation, release, cancellation and inspection across services. Each owner chooses the units and controls needed to protect progress and data integrity.

- **Scale with the machine.** Size each pool from its usable capacity, the cost of each operation and the worst case for keeping the kernel and Executive running through recovery. Protect that capacity first. Offer the remaining capacity to ordinary work as demand grows, subject to existing commitments and each resource’s independent constraints. Exercise the accounting model from 16 MiB through 1 TiB of RAM and beyond, including the 64 MiB stretch and 128 MiB reference cases. Avoid fixed small-machine caps and tables allocated in advance for the largest machine.
- **Count each resource separately.** Spare pages cannot stand in for a missing handle, revision pin or I/O slot. A service using 64 KiB of its own backing for a client can charge 64 KiB against that job’s workspace limit. Count the physical backing once under J5.
- **Distinguish a limit from a guarantee.** A limit caps use. An ordinary request below it can still fail if the shared pool is exhausted. A guarantee reserves capacity even while unused. Honor existing guarantees and apply J5 to required memory failures.
- **Bound cumulative work where needed.** Automatic inspection of a nested archive can expand enormous amounts of data while reusing one small buffer. A limit on total expansion spans the whole request, including nested calls and queued work. Deliberate bulk copies can run in cancellable steps without a lifetime byte limit. There is no requirement to predict or meter every expensive workload.

**Proposed sizing rule.** For each resource an operation needs, subtract outstanding commitments and protected capacity from the total, counting each promise once. Divide the remainder by the worst-case additional cost per operation, rounding down. Use the smallest result across resources and apply the remaining job limit. Recheck and reserve the actual charges together on admission. Grow bookkeeping as needed. The [pin sizing experiment](../../research/block-reuse.md#sizing-runtime-budgets) illustrates why more RAM helps only while memory limits admission.

## Acceptance cases

Record requested and approved capacities, use, residency, swap reserved, grant lifetimes and externally visible outcomes. Use RAM alone for the admission examples unless the case specifies swap. Apply the [P1 rules](02-reference-machine.md#p1--two-workloads-to-demonstrate) to workstation runs.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 01-A · J1–J2 | Run the J1 example. Try to write the input, pass it on or read the source tree. Relaunch without the input grant. | The first run can read the input and write the object. All three extra operations fail. The second run has no inherited input access. |
| 01-B · J2–J4 | In a separate build, permit further delegation of read access. Let the compiler exit. Have the assembler pass the grant to a service, first requesting write access and then read access. Cancel the build. | Only the read grant succeeds. All derived access expires on cancellation. An independent service grant survives. |
| 01-C · J3–J4 | Map the ring buffer read-only in another job. Attempt a write. Repeat with explicit write grants to both participants. End the allocating job during a transfer. | First write faults. Both authorized writers can then publish changes. Data pages count once and cannot be reused before device access stops. |
| 01-D · J5 | Request 4–10 units with 3, 4, 7 and 12 units available in separate runs. Race two otherwise admissible jobs for the final 4 units with a minimum of 4 each. | Decline, grant 4, grant 7 and grant 10 respectively. Exactly one competing job starts while the 4 units remain committed. |
| 01-E · J5–J6 | Refuse an increase from 7 to 9. Consume the original 7. Free capacity elsewhere and approve 9. | All 7 remain available after refusal. The additional 2 become guaranteed only on approval. |
| 01-F · J7 | Apply pressure with an idle cache, a cache in use and protected output. Deny every optional request on a repeat run. | Only the idle cache can lose contents. Reacquisition reports the loss. Both P1 workloads still complete in the acceptance configuration with optional requests denied. |
| 01-G · J5 | With extras denied, let two processes in one job each observe the last available page. Race their explicitly fallible requests for it. Have the winner abandon its edit and release the page. | The page is charged once. The loser preserves its previous data and can retry after release. Neither the job guarantee nor another job’s balance changes. |
| 01-H · J5–J7 | Run the 4–10 MiB example with 7 MiB remaining commitment, then with 3 MiB of added swap backing. Separately leave only 3 MiB available for residency and ample swap. | Approve 7 and 10 MiB respectively. Refuse the third launch. In the second run, leave no capacity for further commitments and exercise the full grant. At least 4 MiB stays resident when fully used. |
| 01-I · J4–J7 | Deny an optional increase, then exhaust the commitment and require one more page with no backing available. Keep a separate editor running. | The refusal leaves the app running. The required allocation failure stops the requesting process without allocating. The editor retains its unsaved work and the failure is reported. |
| 01-J · J2–J4 | Delegate read access to an atomic open. Attempt to delegate the transaction. End the owner process, then the enclosing job. Repeat with the helper exiting first. | Transaction delegation fails. A permitted reader of an existing file survives owner exit under D12 and loses access at job end. Helper exit alone leaves the owner’s transaction intact. |
| 01-K · J2 | Delegate a stream twice. Hide seeking at the first step while keeping the same rights. Try to restore it or substitute a different read version at the next step. | Both attempts fail. The original holder keeps its view. A further delegation preserving the narrower view succeeds within the original lifetime. |
| 01-L · J4 | Request orderly exit of one idle worker. Then try to forcibly terminate one thread in a multithreaded process. Finally terminate the process with authority. | Cooperative exit leaves siblings running. No forced single-thread termination is available. Process termination stops all its threads and preserves independent sibling processes. |
| 01-M · J3–J5 | Stall calls with disjoint outputs on one private page and then on distinct pages. Reach the resident limit with swap enabled. Cancel one call at a time. | Count each frame once and each call separately. Refuse an unaffordable pin before delivery. Releasing one of two pins leaves the page resident. Cancellation needs no new allocation. |
| 01-N · J2–J5 | Inspect an archive member through several services. Refuse optional retention of the index, then repeat with independent retention approved. | Attribute client work to the initiating job. Drop the optional cache on refusal. An approved cache has independent backing and authority. The client’s memory guarantee survives either outcome. |
| 01-O · J5, J8 | Exhaust ordinary revision pins while a job is below its pin limit. Have it request a distinct pin and use its last committed ordinary page. | Refuse the pin. Supply the page. Keep capacity to cancel the job and release its holds safely. |
| 01-P · J2, J8 | Set an expansion limit on automatic inspection. Split the work across nested readers and a queued helper. Separately copy a larger ordinary file. | All readers share one allowance. Stop inspection at the limit and unwind. The explicit copy can continue in bounded steps and remains cancellable. |
| 01-Q · J8 | Vary modeled RAM from 16 MiB through 1 TiB and beyond. Increase demand for each resource separately, then together. Repeat with a fixed disk budget. | Usable capacity grows where RAM was limiting. Fixed storage constraints still apply. Simultaneous pressure cannot consume the resources needed for kernel and Executive operation and recovery. |

## Boundaries for later specifications

04 assigns binary representations and error values. 07 defines scheduling, memory accounting internals, revocation ordering and device cleanup. 10 defines service-specific permissions and DOS reporting. The proposed deployment keeps the editor in a job separate from the build so cancellation can be tested at the user interface.
