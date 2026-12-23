# Can the allocator finish freeing its own storage?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

Run `python3 scripts/model-reclamation.py` from MD-Design. This is a host model for [#7](https://github.com/Mega-DOS/MD-Design/issues/7). No guest or device measurements.

Two groups of four logical blocks start full. Root 0 owns 2 and 3. Snapshot root 1 owns 2 and 4. Node 2 owns 5, and 4 owns 6 and 7. Each checkpoint embeds the small pending queue and two page selectors. Each allocator page has four fixed banks of two copies. Ordinary blocks never pay for bank rotation.

| Publication | Action | Eligible blocks after publication |
|---|---|---|
| 1 | Detach snapshot 1 | None |
| 2 | Release 1 and queue its children | None |
| 3 | Drop one reference to shared 2 | 1 |
| 4 | Release 4 and queue its children | 1 |
| 5 | Release 6 | 1, 4 |
| 6 | Release 7 | 1, 4, 6 |
| 7 | Rotate the last protecting checkpoint | 1, 4, 6, 7 |

Each queue step consumes one edge. Only the last drop can expose a node’s children, once in this finite acyclic graph. The queue can grow during a step. The total number of unprocessed edges falls. A final rotation changes no reference counts and creates no queue entry. A full, entirely live volume stops immediately with zero writes.

**Interruption.** For each of 24 ordered writes, retain the previous value, detect a tear or make the new value durable. All 72 single-cut outcomes recover and drain. After the first new checkpoint copy, three generations can still be named across four slots. Finish the winning pair before another bank selection. A separate check excludes a reader pin, an outstanding transfer and a VM reservation from eligible space. Losing both copies of a required page blocks allocation.

**Limits.** Copies are abstract values. The model assumes detected damage, ordered persistence and uninterrupted recovery after each cut. It tests eligibility without overwriting blocks. It does not model controller reordering, certificates of durability, lost newer generations, actual I/O fencing or the RAM cost of verification. The queue, counters and selectors fit by construction. Before fixing a format, bound queue spill, selector depth, counter overflow, workspace for deleting a file at capacity and recovery under repeated cuts. Measure metadata writes per batch. Keep rebuildable placement hints out of the ownership proof.

## One GiB with a multi-page queue

Run `python3 scripts/model-banks.py`. The host creates temporary sparse 1 GiB images (262,144 × 4 KiB). The first and final blocks hold matching experimental [VPBs](filesystem-entry-points.md). Each mount decodes the recorded placement and checks it against the formatted geometry. The test separately removes each VPB and mounts from the other. Only bookkeeping is written. The generated binary tree has 257,870 logical nodes, one leaf shared with a surviving owner. The three-bank comparison leaves the extra space occupied so the workload is identical.

Two sets of 264 pages hold 1,000 counters or queue entries per page. Four selector pages of 132 entries each lead directly to those pages. Four selectors fit inside each checkpoint. Each page outside the checkpoint has two copies per bank. The four checkpoint rings reserve 16 blocks altogether. Each generation writes two copies. The first attempt to pack 1,024 four-byte queue entries into one 4 KiB page left no room for identity or checksum. The 1,000-entry choice leaves 84 bytes after the model’s 12 bytes of framing.

| Banks | Simulated cuts | Reserved blocks | Total write attempts | Busiest bank page | Busiest checkpoint location |
|---|---:|---:|---:|---:|---:|
| 3 | 0 | 3,210 | 5,152 | 89 | 65 |
| 4 | 0 | 4,274 | 5,152 | 67 | 65 |
| 3 | 512 | 3,210 | 7,535 | 131 | 95 |
| 4 | 512 | 4,274 | 7,535 | 105 | 95 |

Counts exclude formatting and include repairs. Each interrupted batch replaces the first half of one selected page, varying the write index by batch. Remount from the image, complete a surviving new checkpoint pair or retry an unpublished batch without another interruption. The model uses host CRC-32 for damage detection, not the D14 encoding. There is no device flush or actual power loss.

All four runs drained in 512 batches of at most 512 edges, reaching 128,847 queued entries at the busiest batch boundary. After a final rotation both retained checkpoints named the same allocator pages. 257,869 blocks reached zero references. The shared leaf retained one. No bank or selector page entered the queue. The active bank follows the previous one cyclically, so with two retained generations and completed pairs the next bank cannot be either protected version. This assumes no outstanding bank I/O.

**Cost.** Four banks cost 1,064 extra blocks (4.15625 MiB). The busiest rotating page saw about 25% fewer writes without interruptions. For comparison, the original four fixed slots reached 257 writes in the uninterrupted run and 314 under cuts. The rings reduce these maxima to 65 and 95 respectively, at the cost of twelve additional reserved blocks. No NAND wear reduction is established.

### Reusing occupied banks

Generations 1–8 fill all 16 locations. At generation 9 the first target still contains generation 1. Test every reuse from 9 through 516, including every transition back to bank zero. For each of the 508 publications, branch just before writing the first checkpoint. Preserve, tear halfway through or complete each target write in order. Check that the predecessor pair survives, the expected checkpoint wins, and its directories and changed leaves remain readable. Also interrupt repair after 512 bytes of the second copy and reselect. Restore the branch point before resuming the workload. These 3,048 publication outcomes and 508 repair interruptions per run are excluded from write counts.

| First target | Second target | Expected winner |
|---|---|---|
| Old or torn | Old | Previous generation |
| Complete | Old or torn | New generation, finish the pair |
| Complete | Complete | New generation |

Only the first attempt starts with two valid eight-generation-old targets. A retry after a torn first write may encounter a damaged target. The independent workload cuts above exercise retries through completion. The branch tests check selection without individually draining each branch.

The model assumes writes become durable in order and valid copies are never subsequently lost. Highest generation wins **only under that fault model**. Losing both newest copies can leave plausible older checkpoints. The separate [generation-loss question](https://github.com/Mega-DOS/MD-Design/issues/8) remains open.

**Scope.** This demonstrates termination only for the generated tree and fixed-depth directory with sufficient preallocated queue space. The tree has one queued edge per node. A graph with many parents can have more edges than nodes. Bound that frontier or persist a traversal cursor before generalizing. The prototype uses host arrays, a monotonic queue for one deletion and synthetic payloads. Verify repeated queue reuse, high fan-in, larger directories, service failure, arbitrary repair failures and the target RAM budget separately.
