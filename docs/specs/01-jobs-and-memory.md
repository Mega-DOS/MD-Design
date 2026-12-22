# 01 · Jobs and memory

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 04 Execution ABI

A person editing a program can run the compiler and assembler as one job. The two tools draw on one memory guarantee. Each still needs permission to see the other’s data. Stopping the build must leave the editor, its unsaved text and unrelated jobs intact.

This specification defines observable behavior. **Must** identifies a requirement. Examples and proposed mechanisms illustrate how to meet one. See the [glossary](../../GLOSSARY.md) and [02 · Reference machine](02-reference-machine.md).

## Execution and authority

| Unit | What belongs to it | What crossing its boundary requires |
| --- | --- | --- |
| Job | Admission, RAM commitment, lifetime of grants derived from the job | Explicit grants to other jobs |
| Process | A private virtual address space, even among siblings in one job | A grant for each shared region and access mode |
| Thread | A schedulable execution path | Threads in a process already share memory. The program and runtime must coordinate its use. |

### J1 · Launch

Every invocation must start with an explicit set of grants. This applies equally to commands, services and software agents. Knowing a volume name, starting a child or having run the same program earlier confers no access. The system must require another explicit grant to add authority later.

For example, a build gives the compiler permission to read project sources and headers and write diagnostics. It may delegate none of those rights. It also receives delegable read and write access to temporary work files. From that grant the compiler gives the assembler read access to one intermediate file and write access to one object file, with no further delegation.

### J2 · Delegation

A grant must identify a resource, its scope, the permitted operations, whether it can be delegated and the job that bounds its lifetime. The representation belongs to 04.

- Delegation requires explicit permission. A derived grant must preserve or narrow scope and rights, including further delegation.
- A delegated grant survives its sender’s exit while the enclosing job remains active. Passing it through a longer-lived process must never extend it beyond any ancestor’s lifetime.
- A service must distinguish independent grants to the same resource. Revoking one chain must leave unrelated authority intact.
- Read-only inspection may describe a grant. A description must convey no usable handle, private contents or authority to exercise the described rights.

### J3 · Shared memory

Any two processes may share a region by explicit grant, including across jobs. Read access permits observation of changes by authorized writers. Each writer needs write permission. Concurrent writers coordinate their own access. Neither access mode implies permission to delegate.

Charge backing pages once to the allocating job. Include the actual cost of additional mappings and page tables in the physical budget. If a new mapping would exhaust the capacity reserved for those structures, refuse it before granting access. All recipients lose access when the allocating job ends, unless their grants have already expired.

**Example.** A music player gives an audio service read access to a 64 KiB ring buffer. The player pays for 64 KiB of data. The service can read completed samples while the player writes new ones. Its view is live. A reader needing a stable copy must arrange that with the writer.

### J4 · Completion and cancellation

Completion and cancellation have the same effect on derived authority. Once either takes effect, no new operation may use an expired grant. Existing handles and mappings derived from it must lose access, even in surviving services. An operation racing cancellation must have a defined outcome. Already delivered data cannot be recalled.

Before reusing memory, the implementation must retire stale mappings and cached translations and finish or stop outstanding device access. Pages still reachable by a device remain charged or reserved, even after the owning job exits. Only then may the system return their capacity to the free pool. See the device handoff requirements in [02](02-reference-machine.md).

## Memory contract

### J5 · Admission and ordinary allocation

At launch a job requests a minimum `m` and a preferred maximum `p` in the machine’s allocation units. Let `A` be the largest capacity the system can still guarantee to this job after accounting for its admission costs. Apply the first matching row. The admission decision and reservation must be indivisible with respect to competing requests.

| Condition | Result |
| --- | --- |
| `m > p` or the request is unrepresentable | Reject the request without changing commitments. |
| `A < m` | Decline launch. Leave existing jobs and guarantees intact. |
| `m ≤ A < p` | Admit and report `A` as the approved maximum. |
| `p ≤ A` | Admit and report `p` as the approved maximum. |

The job can draw ordinary memory up to this maximum across all its processes. The minimum is included. An allocation beyond the maximum must not silently consume extra capacity. Returning ordinary pages reduces use while preserving the guarantee.

**Accounting invariant.** In a common physical unit, with disjoint charges,

`system reserves + sum of active guarantees + protected extras ≤ physical RAM`

- System reserves include unavailable RAM, system overhead and safe provision for the mappings needed to honor admitted jobs. Count each cost in one place. Move outstanding charges to a reserve before retiring the corresponding guarantee.
- Protected extras include live temporary allocations and above-guarantee buffers protected against purging. Idle discardable contents can count as available only when they can actually be reclaimed before the capacity is needed.
- A job’s current ordinary use is already covered by its guarantee. Adding it again double-counts RAM. A guarantee covers physical capacity. An individual bounded arena may fill while another arena still has space.

**Worked admission.** Suppose a 16 MiB machine has 3 MiB reserved, 5 MiB committed to other jobs and 1 MiB in protected extras. The remaining 7 MiB admits a request for 4–10 MiB at 7 MiB. If the new job uses just 2 MiB, the other 5 MiB of its guarantee still belongs to it. A second job cannot claim that capacity. These figures illustrate the arithmetic and set no subsystem budgets.

### J6 · Increasing a guarantee

A running job may request a higher maximum. The system may decline. The old guarantee stands until approval, including after refusal. Approval commits the entire increase before reporting success. A job must tolerate a refusal without compromising its existing work.

### J7 · Optional allocations and pressure

An optional allocation must never displace another job’s guarantee. Either request above the approved maximum may fail and neither changes that maximum.

| Class | After a successful request | Example |
| --- | --- | --- |
| Protected temporary | Keep the contents through release or the end of the operation. The charge may delay another launch. | Unique, unfinished linker output |
| Purgeable | Only explicitly marked, reconstructible contents may be discarded, and only while idle. | Parsed header cache |

Before using a purgeable buffer, a client must be able to protect it and learn whether its contents have survived without a race between the check and access. If discarded, reconstruct before reading. If protection cannot be granted for an optional buffer, continue without it or report the failure. The last active user releases protection before the buffer becomes purgeable again.

Purging a buffer inside an ordinary guarantee must leave the full guarantee available to that job. Memory pressure alone must never authorize disposal of live ordinary data, protected temporary data or unsaved edits.

## Acceptance cases

Record the requested and granted capacities, current use, physical charges, grant lifetimes and externally visible outcomes. Run with swap disabled.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 01-A · J1–J2 | Run the J1 example. Try to write the input, pass it on or read the source tree. Relaunch without the input grant. | The first run can read the input and write the object. All three extra operations fail. The second run has no inherited input access. |
| 01-B · J2–J4 | In a separate build, permit further delegation of read access. Let the compiler exit. Have the assembler pass the grant to a service, first requesting write access and then read access. Cancel the build. | Only the read grant succeeds. All derived access expires on cancellation. An independent service grant survives. |
| 01-C · J3–J4 | Map the ring buffer read-only in another job. Attempt a write. Repeat with explicit write grants to both participants. End the allocating job during a transfer. | First write faults. Both authorized writers can then publish changes. Data pages count once and cannot be reused before device access stops. |
| 01-D · J5 | Request 4–10 units with 3, 4, 7 and 12 units available in separate runs. Race two otherwise admissible jobs for the final 4 units with a minimum of 4 each. | Decline, grant 4, grant 7 and grant 10 respectively. Exactly one competing job starts while the 4 units remain committed. |
| 01-E · J5–J6 | Refuse an increase from 7 to 9. Consume the original 7. Free capacity elsewhere and approve 9. | All 7 remain available after refusal. The additional 2 become guaranteed only on approval. |
| 01-F · J7 | Apply pressure with an idle cache, a cache in use and protected output. Deny every optional request on a repeat run. | Only the idle cache can lose contents. Reacquisition reports the loss. Required base workloads still complete. |

## Boundaries for later specifications

04 assigns binary representations and error values. 07 defines scheduling, memory accounting internals, revocation ordering and device cleanup. 10 defines service-specific permissions and DOS reporting. The proposed deployment keeps the editor in a job separate from the build so cancellation can be tested at the user interface.
