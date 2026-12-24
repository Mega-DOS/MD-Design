# Selective metadata protection and write amplification

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Disk specification D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) puts three copies at the top of the filesystem and two on ordinary authoritative pages. The goal is to protect structures whose loss affects many objects while keeping common updates inexpensive. Loss of both copies of one leaf can still prevent recovery. See the [fault matrix](metadata-redundancy.md) and [limits of single-device protection](flash-replica-risk.md).

[OpenZFS metadata redundancy](https://openzfs.github.io/openzfs-docs/man/7/zfsprops.7.html) varies the coverage of extra copies. [OpenZFS scrubbing](https://openzfs.github.io/openzfs-docs/Basic%20Concepts/Operations/Scrub%20and%20Resilver.html) and [Btrfs scrubbing](https://btrfs.readthedocs.io/en/latest/btrfs-scrub.html) verify stored contents and repair from good replicas where possible. The exact replica counts and progress scheme here are Mega-DOS choices.

## Method

Run `python3 -B scripts/model-scrub.py` from MD-Design. The [experiment](../scripts/model-scrub.py) uses a temporary 1 GiB sparse image and a range calculation through 8 TiB. All policies publish **three checkpoint copies**. Compare doubling both allocator levels, tripling only selectors above the leaves, and tripling all pages. Keep the same data set for each comparison. Include one publication to detach the snapshot and another to finish rotation. Exclude formatting and injected damage. The sparse fixture has the same four rotating banks as the [metadata experiment](metadata-redundancy.md).

Count unique dirty leaf pages L, unique dirty upper pages U and publications C. Count each shared ancestor once per batch. The three page totals are 2L + 2U + 3C, 2L + 3U + 3C and 3L + 3U + 3C. These count 4 KiB writes that the filesystem sends to the block interface. Device firmware may merge writes, relocate other data or erase larger units. Only device measurements can establish actual NAND amplification or endurance.

## Reclaiming a large snapshot

Reclamation has no user payload to divide by. Compare **extra host writes** relative to doubling the allocator at each batch size. A batch limit counts references released, not pages written. Each test drains a single, fully packed binary tree with a surviving shared leaf. No arbitrary graphs, concurrent foreground traffic or #27 optimizations are included.

| Image size | Selective, 512 | All triple, 512 | Selective, 4,096 | All triple, 4,096 | Selective write reduction from larger batches |
|---|---:|---:|---:|---:|---:|
| 1 GiB | +13.7% | +36.4% | +7.0% | +43.4% | 71.1% |
| 32 GiB | +19.2% | +38.5% | +9.4% | +44.5% | 75.8% |
| 64 GiB | +21.3% | +39.3% | +10.7% | +44.7% | 76.8% |
| 128 GiB | +21.4% | +39.3% | +10.8% | +44.7% | 76.9% |
| 1 TiB | +24.9% | +40.7% | +13.3% | +45.1% | 78.5% |
| 8 TiB | +26.3% | +41.2% | +14.4% | +45.2% | 79.1% |

At 1 GiB the sparse run and range calculation agree exactly. At 512 edges, 1,277 leaf writes and 769 selector writes before replication plus 510 publications give 5,622, 6,391 and 7,668 host pages. At 4,096 edges the corresponding totals fall to 1,724, 1,844 and 2,472.

At 8 TiB, the selective model falls from 87,842,665 pages (335.09 GiB) to 18,398,988 (70.19 GiB) for the entire deletion. This is cumulative traffic. Larger batches let many changes share one path and checkpoint. The upper levels occupy little space but change often. Before raising a default batch limit, measure worst-case RAM, temporary reservations, time to yield and cancellation latency under fragmentation on the 16 MiB target.

## Adaptive batching

[D8](../docs/specs/08-disk-and-recovery.md#reclaiming-shared-blocks) adopts adaptive batching. The 1 GiB fixture needs 3,157 selective writes on the mixed workload. Keeping every batch small costs 6,391 writes. Letting every batch grow to 4,096 references costs only 1,844, but gives foreground work fewer opportunities to run.

Start at 512 references. On a quiet pass, double the previous limit up to 4,096 if the backlog exceeds it. Return to 512 for interactive work. Apply the current admission budget last, even if it allows fewer than 512. The sparse test withdraws the entire budget, checks that the queue stays put with no writes, then restores the budget and restarts at 512.

Divide the work into eighths by references already processed at the start of each batch. The first and seventh eighths simulate interactive work. During the sixth, limit admission to 1,024. The remaining phases allow 4,096. This trace makes the policies comparable by work completed. It supplies the budget directly and measures neither elapsed time nor foreground latency.

| Image size | Publications | Selective page writes | Extra over double, same trace | Saved vs. selective at 512 |
|---|---:|---:|---:|---:|
| 1 GiB | 207 | 3,157 | 10.7% | 50.6% |
| 32 GiB | 6,257 | 115,721 | 15.3% | 53.5% |
| 64 GiB | 12,502 | 245,876 | 16.9% | 54.8% |
| 128 GiB | 24,992 | 495,377 | 17.1% | 54.6% |
| 1 TiB | 199,860 | 4,561,342 | 20.6% | 55.6% |
| 8 TiB | 1,598,791 | 38,152,685 | 21.6% | 56.6% |

The sparse run agrees with the range calculation for every policy. At 1 GiB, 812 leaf writes, 304 selector writes and 207 publications yield 2,853, 3,157 and 3,969 pages respectively. Larger rows are projections using exact binary image lengths. Validate admission, timing and memory under real contention before fixing the limits.

## Ordinary saves

For a file save, divide all host bytes written by the application's changed bytes. As a sensitivity example, suppose one publication touches four ordinary pages and three triplicated upper pages, including all accounting in those seven pages. Assume aligned external data, no splits and no later reclamation. The extra cost is 17, 20 or 24 pages including the checkpoint. The script evaluates these examples separately from the measured allocator runs.

| Changed bytes in one publication | Double | Selective | All triple |
|---|---:|---:|---:|
| 4 KiB | 18× | 21× | 25× |
| 64 KiB | 2.063× | 2.250× | 2.500× |
| 1 MiB | 1.066× | 1.078× | 1.094× |

This example fixes page counts to isolate the cost of replication. Actual file layouts, group commits, inline bytes, delayed frees and explicit synchronization will change the result. Never defer a required durability acknowledgement to reach a larger batch.

## Scrubbing and repair

Each sparse workload ran twice per policy and batch size. One run had no concurrent scan. The other inspected 16 logical allocator pages before each batch publication and placed a four-byte cursor in the already written checkpoint. The experiment counts all page writes, including any outside the publisher.

- **Healthy scan.** The two runs had identical write counts in all nine comparisons. A clean extra pass over the current selective allocator read 1,068 physical pages (4.17 MiB) and wrote zero. At 8 TiB a single fully provisioned current allocator would require about 33.14 GiB of reads. That projection excludes other retained versions and file trees.
- **Progress.** Remount after seven uncheckpointed steps resumed at the previous published cursor. Repeating checks is safe. An independent three-copy progress checkpoint would spend at least 12 KiB per update. The design prefers sharing an ordinary publication.
- **Damage.** In the selective case, replacing a foreign leaf replica and two damaged selector replicas took three extra page writes (12 KiB) plus readback. The fixture injects a tear and a stale version. It tests rejection of conflicting valid contents, total loss of a page and a repair plan that outlived its target version. Actual remapping or repair bookkeeping could cost more.
- **Limits.** The fixture checks the active allocator in a single thread using model CRC-32 and an experimental format tag. It does not simulate device persistence, concurrency exclusion, all retained snapshot walks, competing memory pressure or data scrubbing. The cursor is advisory. Real repair must preserve the source, fence reuse and verify durability under D14.
