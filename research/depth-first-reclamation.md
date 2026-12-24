# How much does depth-first reclamation save?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**A bounded depth-first walk saves 7.98 MiB on the 1 GiB image and 132.07 GiB on the 16 TiB image.** Keeping the original breadth-first block placement increases reclamation writes by 88% and 241% respectively. Placing related blocks together can reverse that result. The [disk draft](../docs/specs/08-disk-and-recovery.md#reclaiming-shared-blocks) adopts the bounded walk. Placement and admission limits remain experimental.

## Comparing the same deletion

Run these [#7](https://github.com/Mega-DOS/MD-Design/issues/7) host experiments from MD-Design. Use Python 3, a C11 compiler named `cc` and a temporary directory that supports 16 TiB sparse files.

```sh
python3 -B scripts/model-depth.py
python3 -B scripts/model-pins.py
```

[The depth-first model](../scripts/model-depth.py) repeats the [FIFO workload](quad-checkpoints.md#host-writes-and-concentration) with the same binary tree, one extra owner of its final leaf, and identical numbers of reference drops in each [adaptive batch](selective-scrubbing.md#adaptive-batching). Hold the node count fixed so the smaller metadata footprint buys no extra work. Include detachment and the last rotation in both runs. The walk visits children before dropping their parent. A frame owns the parent and the suffix of children still to visit. A shared child keeps its own outgoing references until its final incoming reference goes away.

There are two scales of evidence.

- **Sparse files.** Both partition sizes run 255,741 nodes and 207 publications, including 16 logical scrub steps per work batch. Each run releases 255,740 nodes. The host writes checksummed allocator, selector and checkpoint pages at their image offsets. The tree itself is synthetic. Count all host page writes after format through final rotation. Report fault injections separately.
- **Full 16 TiB tree.** The [C helper](../scripts/count-postorder.c) walks all 4,191,101,169 nodes in 3,197,568 publications including detach and rotation. It counts writes without materializing that much metadata. Within a batch, postorder visits a contiguous interval at each depth of the breadth-first numbering. Merge the corresponding page intervals at each selector level, counting a page only once per publication. The small case independently checks these counts against the sparse writes. The full-size totals are projections.

**What reached flash?** The original scratch files were on an internal SSD under APFS. The [counter](../scripts/model-scrub.py) increments once per page handed to the image writer. Running `python3 -B scripts/model-depth.py --memory` substitutes an in-memory page map for those images. All six sparse write totals matched exactly. These counts describe the write workload presented to the host file layer. They cannot establish how many writes reached the device, how many bytes it programmed, or physical wear.

## Reserved metadata

| Partition | FIFO | Depth-first | Saved |
|---|---:|---:|---:|
| 1 GiB | 4,290 pages | 2,246 pages | 2,044 pages · 7.984 MiB (47.65%) |
| 16 TiB | 69,244,106 pages | 34,622,154 pages | 34,621,952 pages · 132.072 GiB (50.00% rounded) |

This prices the fixed allocator, ring slots and two VPBs. Both versions retain four banks per allocator page, 1,000 counters per leaf and 132 entries per selector. The 1 GiB layout uses 16 checkpoint slots, three checkpoint copies, three selector copies and two leaf copies. The 16 TiB layout uses 32 slots, four checkpoint copies and two copies of all allocator pages. The earlier [264.15 GiB calculation](reclamation.md) used 16 fewer checkpoint slots.

The original FIFO reserves one queue entry per potential node. The experiment replaces its table with one spare root page and nine pages of 124 deferred records. The latter cover 1,024 distinct pins at 32 bytes per record, with some slack. All ten pages cost 320 KiB after banks and replication. These are illustrative capacities. The single detached root in the test enters the active traversal directly. Each checkpoint carries the active path in its existing space, up to 32 frames of 16 bytes and a 16-byte header. Any final encoding must prove room for this alongside the other checkpoint fields.

On 1 GiB the allocator shrinks from 528 leaves and four selectors to 274 leaves and three selectors. On 16 TiB it shrinks from 8,589,936 leaves to 4,294,978. The three selector levels fall from 65,076 / 493 / 4 to 32,538 / 247 / 2. The remaining counter table dominates. The final counter width, other filesystem metadata and migration costs still need sizing. [D8](../docs/specs/08-disk-and-recovery.md#reclaiming-shared-blocks) refuses any increment that would overflow.

## Host write amplification

There is no new user payload in a deletion. Measure **4 KiB host writes per 1,000 nodes released** and compare total writes with FIFO. A 1 GiB publication costs three checkpoint pages plus two per changed leaf and three per changed selector. The large layout costs four checkpoint pages plus two per changed allocator page. Healthy scrubs add no writes.

| Placement and traversal | 1 GiB writes | Per 1,000 | Full 16 TiB writes | Per 1,000 |
|---|---:|---:|---:|---:|
| FIFO, original placement | 3,157 | 12.34 | 66,518,662 | 15.87 |
| Depth-first, original placement | 5,939 | 23.22 | 227,060,698 | 54.18 |
| Depth-first, scattered 1 MiB runs | 4,729 | 18.49 | 151,170,908 | 36.07 |
| Depth-first, scattered 4 MiB runs | 2,994 | 11.71 | 74,930,932 | 17.88 |
| Depth-first, scattered 16 MiB runs | 2,427 | 9.49 | 54,502,892 | 13.00 |
| Depth-first, ideal postorder placement | 2,159 | 8.44 | 46,816,984 | 11.17 |

**Why writes increase.** FIFO advances along consecutive counters. On the same tree a depth-first batch can touch a different page at every depth. The small run dirties 2,062 counter pages and 398 selectors summed over the batches, up from 812 leaves including FIFO updates and 304 selectors. The busiest counter bank receives 50 writes with depth-first traversal on the old placement and three in the ideal placement.

**Placement sensitivity.** For the ideal control, consecutive visits touch consecutive counters. For each scattered control, pack consecutive visits into equal runs and permute whole runs using a fixed coprime stride near 61.8% of the run count. Keep the partial tail in place. These are calculated layouts, with an independent set-based check on the small tree. They assume no migration writes. The 4 MiB case saves 5.2% on the small image but costs 12.6% more at full size. At 16 MiB both improve, by 23.1% and 18.1%. This establishes a locality effect for one trace. It does not establish a default slab size, flash erase geometry or physical wear.

**Sparse cross-check.** The same small tree at 16 TiB offsets produces 3,060 FIFO writes, 5,748 depth-first writes on the original layout and 2,160 in ideal order. Actual sparse writes agree with the independent counts on both images. At one wrapped publication near the end of each depth-first run, keep the old page, tear after 512 bytes or complete each write. The original and ideal order runs passed 135 and 48 cases on 1 GiB and 132 and 48 on 16 TiB. A cold reader reconstructed the exact remaining traversal in RAM. An unresolved first-slot tear still bars automatic mutation under [D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata).

**Shared parent.** A separate seven-node test shares an internal node with a second owner. The walk drops one reference and skips both children. Interrupt publication of that drop and resume the traversal in memory from the selected checkpoint. The parent and both children each retained one reference while the other four nodes reached zero. Both placements passed 48 outcomes per geometry, 96 in all. This test is separate from the large tree’s write counts.

## Many simultaneous readers

[The pin model](../scripts/model-pins.py) issues 65,536 overlapping requests before detaching the tree. Each selected leaf represents an independently pinnable revision. The experiment limits distinct pins to 1,024. Sharing a pin consumes ordinary reader resources outside this accounting. The request count is a stress input, with no claim that the 16 MiB guest can host that many opens.

| Requested revisions | Admitted readers | Refused | Deferred entries | Nodes released while held |
|---|---:|---:|---:|---:|
| One shared revision | 65,536 | 0 | 1 | 255,739 |
| 1,024 revisions, 64 readers each | 65,536 | 0 | 1,024 | 254,716 |
| 65,536 distinct revisions | 1,024 | 64,512 | 1,024 | 254,716 |

The two sparse geometries agree. Opening and closing alone issued zero image writes. At saturation another share was admitted. Closing every reader left the deferred entries occupied. Reopen the image and rebuild the free slots by excluding every recovered obligation before admitting new readers. With all slots occupied a fresh distinct pin was refused until the first cleanup batch committed, then admitted. The new mount drained the remaining work, restored every credit and preserved the separately owned final leaf.

**Interrupt the first release with no spare slots.** For [08-BO](../docs/specs/08-disk-and-recovery.md#acceptance-cases), start with 1,024 pending records and release one revision. At each ordered page write, try the old page, the first 512 bytes of the new page over the old remainder and the complete new page. Reopen read-only each time and check all records, the released leaf’s reference count and the total zero counts.

| Sparse image | Still pending, count 1 | Settled, count 0 | Mismatches |
|---|---:|---:|---:|
| 1 GiB | 32 | 7 | 0 |
| 16 TiB | 26 | 10 | 0 |

The other 1,023 records survived every cut. A zero count alone never authorizes reuse while a predecessor still protects the block. The fault injections are excluded from the write counts below.

For the same 1,024 revisions with 64 readers each, the initial walk including parking cost 6,945 writes on 1 GiB and 6,556 at 16 TiB offsets. Only the grouping of the subsequent drops changes below. Counts include the final rotation.

| Deferred drops per publication | 1 GiB cleanup writes | 16 TiB sparse cleanup writes |
|---|---:|---:|
| 1 | 13,315 | 12,292 |
| 64 | 486 | 470 |
| 1,024 | 291 | 290 |

A separate arithmetic experiment holds the top 1,024 nodes of each full tree simultaneously. A single root pin can retain the entire tree. Releasing ancestors first exposes up to 512 independent deferred roots. Releasing the root last needs only one deferred entry. Both orders drain after the last close. Overlap makes the number of readers a poor estimate of reclaimable bytes.

**Remaining limits.** The models serialize operations and use ordered host writes. They do not run the guest, measure flash, simulate actual device fences, or prove arbitrary shared graphs fit in the reserve. A useful next comparison would replay real file placement and churn under the same publication budgets. In the meantime, favor locality where feasible and batch ready deferred releases within the existing latency and space limits.

## Protecting essential work

Run `python3 -B scripts/model-pin-budget.py` to compare policies on a single partition. The [admission model](../scripts/model-pin-budget.py) starts empty. It tries 65,536 different ordinary revisions followed by 64 different revisions needed for essential work. Each cell counts successful requests. The limits illustrate the trade-off and remain open to sizing on the reference machine.

| Policy for 1,024 slots | One job | Essential after one job | 64 jobs | Essential after 64 jobs |
|---|---:|---:|---:|---:|
| Common pool | 1,024 | 0 | 1,024 | 0 |
| 128 per ordinary job | 128 | 64 | 1,024 | 0 |
| 64 protected | 960 | 64 | 960 | 64 |
| Both limits | 128 | 64 | 960 | 64 |

**Charging rule.** Count one physical slot per distinct revision in its history. Charge each job once for each such revision it independently opens. Processes in one job share the limit. Delegating a handle retains the originating open and its charge through the last use. A service doing ordinary work on behalf of a client needs trusted attribution to that client’s job. Executive membership alone cannot qualify the work for protected capacity. The model assumes the attribution is already available. [07 K5](../docs/specs/07-microkernel-and-hal.md#sponsoring-a-service-call) defines the propagation rule and proposes a query through the reply handle.

**Sharing at saturation.** Fill the protected capacity first and then fill the ordinary budget. A new ordinary share of an existing ordinary pin costs no additional partition slot. An ordinary job joining a revision held exclusively for essential work must still fit the ordinary budget. Otherwise it could hold all protected slots after the essential work finishes. With the check in place, all 64 protected slots could be reused.

**Repeated open and close.** Closing the last reader of a detached revision leaves its pending release charged until durable cleanup. In the experiment, one job with 128 deferred obligations could admit no new distinct pins. A separate editor still could. Committing 64 releases allowed the original job to pin 64 more revisions. Job exit cannot erase pending work. The experiment covers accounting decisions in sequence and does not establish concurrency, teardown or resource guarantees for a real implementation.

**No spare pins.** Leave 960 ordinary and 64 protected releases pending. Even essential work now fails to acquire a new pin. Completing one protected release against its existing record lets essential work reuse that slot. An ordinary editor still cannot take it. Draining the remaining releases brings all charges to zero. This model checks who can use a slot. The sparse experiment above checks publication of the release independently of sponsorship.

Enough ordinary jobs can still exhaust ordinary capacity. The reserve protects essential work against ordinary demand. [01 J8](../docs/specs/01-jobs-and-memory.md#j8--resource-accounting-and-safe-failure) also requires the system to retain enough resources to clean up work it has already admitted.
