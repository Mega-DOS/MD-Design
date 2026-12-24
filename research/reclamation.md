# Can the allocator finish freeing its own storage?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

The two-copy layouts below are the original comparison cases. The [depth-first experiment](depth-first-reclamation.md) revisits the queue cost and write traffic using [adaptive batches](selective-scrubbing.md#adaptive-batching) with the [three- and four-copy layouts](quad-checkpoints.md).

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

The model assumes writes become durable in order and valid copies are never subsequently lost. Highest generation wins **only under that fault model**. Losing both newest copies can leave plausible older checkpoints. See the [resolution of the generation-loss question](https://github.com/Mega-DOS/MD-Design/issues/8#issuecomment-8016849057).

**Scope.** This demonstrates termination only for the generated tree and fixed-depth directory with sufficient preallocated queue space. The tree has one queued edge per node. A graph with many parents can have more edges than nodes. Bound that frontier or persist a traversal cursor before generalizing. The prototype uses host arrays, a monotonic queue for one deletion and synthetic payloads. Verify repeated queue reuse, high fan-in, larger directories, service failure, arbitrary repair failures and the target RAM budget separately.

## 16 TiB scale and generation loss

Run `python3 -B scripts/model-banks.py --large` for the same 257,870-node workload at full-size offsets. The temporary sparse image had 17,592,186,044,416 logical bytes and reported 14,958,592 allocated bytes at the end of the four-bank run. Both VPBs and rings at 2, 6, 10 and 14 TiB were exercised. Each run passed 3,048 publication outcomes and 508 repair cuts. The original 1 GiB regression also passed. These runs materialize the small workload’s allocator only.

Run `python3 -B scripts/model-large.py` for the complementary full-volume range model. A 16 TiB extent has 4,294,967,296 blocks. The final index fits 32 bits but the count does not. Use wide, checked arithmetic. The regular breadth-first tree lets us represent the queue by a half-open range of consecutive IDs and the decremented references by a prefix, preserving the extra owner of the final leaf. Iterate every batch and alternate cuts around the first complete checkpoint copy on successive ring cycles. Check retries against the closed-form tree frontier. This models selector capacity and checkpoint choices without writing every metadata page or injecting every possible tear.

| Banks | Reserved blocks | Released blocks | Peak queued edges | Batches |
|---|---:|---:|---:|---:|
| 3 | 51,933,072 | 4,243,034,223 | 2,121,517,056 | 8,287,185 |
| 4 | 69,244,090 | 4,225,723,205 | 2,112,861,511 | 8,253,374 |

The four-bank reservation is 264.15 GiB. At 1,000 entries per leaf, the 4,294,968 counter pages and equally many queue pages each cost 131.07 GiB after four banks and two copies. The 65,076 + 493 + 4 selector pages cost 2.00 GiB after replication. The rest is 18 locator and checkpoint blocks. These are projected format costs, not host disk use. The counter pages use only two bytes per entry in this prototype. Compare packed counters, group-local summaries with sparse exceptions and bounded traversal before fixing the format. Splitting the same fully provisioned tables into groups alone cannot remove the cost.

### Two histories for issue 8

The same script writes illustrative boot phases to all sixteen ring locations in a separate temporary sparse image. Compare a reset before attempt 41 with both target slots unreadable against a completed Attempted 41 followed by loss of those same slots. The observations match byte for byte. Both report Ready 40 as the highest readable generation. One remaining Attempted copy is visible, conflicting copies are rejected, and restoring the old target bytes can also reproduce the original intact ring. This demonstrates ambiguity under loss. It does not establish authority or implement a boot policy.

## Combined damage at ring reuse

Run [model-ring-faults.py](../scripts/model-ring-faults.py) with `python3 -B scripts/model-ring-faults.py` and again with `--large`. The same allocator workload runs at 1 GiB and 16 TiB sparse offsets. Each run exercises the actual ordered-cut selector on generations 41–48, covering all eight target pairs. The experiment branches after staging the new allocator pages. It never relies on installation semantics.

At each generation, stop before the first checkpoint write, tear the first, finish only the first, tear the second, or complete both and acknowledge. For each stage test no further damage, all 16 single locations and all 120 distinct pairs. Each damaged bank either reads as zero (E) or returns its previous valid occupant (S). This gives 8 × 5 × (1 + 32 + 480) = 20,520 cases at each size. Each branch starts independently. Counts are test cases, not probabilities or distinct byte patterns.

A rewind selects a generation older than the last acknowledged publication. Losing an unacknowledged first copy alone does not meet this definition. The baseline selector was designed for ordered cuts only. Test three additional read-only checks against its selections before repair.

- **Partner** requires the second bank due for the next write to still hold the expected old occupant.
- **Sequence** checks all 16 locations against intact or interrupted ordered publication from a healthy full ring. A torn first bank is allowed.
- **Both** requires both next targets to retain their expected old occupants. This deliberately rejects an ordinary torn first write.

| Later faults | Cases | Baseline refusals | Baseline rewinds | Partner missed | Sequence missed | Both missed |
|---|---:|---:|---:|---:|---:|---:|
| None | 40 | 0 | 0 | 0 | 0 | 0 |
| E | 640 | 0 | 0 | 0 | 0 | 0 |
| S | 640 | 0 | 0 | 0 | 0 | 0 |
| EE | 4,800 | 40 | 24 | 0 | 0 | 0 |
| ES or SE | 9,600 | 80 | 48 | 24 | 16 | 0 |
| SS | 4,800 | 40 | 24 | 24 | 16 | 24 |

Results matched at both sizes. In the single-erasure cases, partner stopped 48 selections, sequence 576 and both 208. Among the 40 ordered-only cases, both stopped eight ordinary first-write tears. A stop here means declining automatic selection. A non-rewinding selection alone does not prove a healthy filesystem.

**Concrete replay.** Tear the first write three times. Complete it and interrupt two repairs of its partner. Removing the sole intact copy at this point loses the unacknowledged successor. With that copy present, the model repairs and mounts 41. After successful publication, losing both copies makes the baseline mount 40 with a readable allocation tree. The FIFO head falls from 15,359 to 14,847. No subsequent reuse or corruption of file data is assumed.

**Indistinguishable histories.** Replacing just the two 41 banks with their prior generation 33 bytes reproduces the entire pre-publication ring. Staged allocator pages can already exist in either history. Even a single stale second copy plus damage to the first can reproduce a first-write tear. The script compares all 16 blocks in these examples. Checksums and sequence checks cannot prove freshness when the observations match. Keep uncertain selection separate from permission to write or repair.

This is a bounded host experiment. It does not enumerate arbitrary write reordering, damage to descendants, firmware behavior or unlimited fault sequences. It does not change the existing selector.
