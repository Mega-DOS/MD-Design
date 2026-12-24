# Four checkpoint copies and two metadata copies on flash

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**The fourth checkpoint copy costs one page per publication.** Dropping the third copy of each changed upper metadata page pays that cost as soon as one such page changes. The [adaptive reclamation workload](selective-scrubbing.md#adaptive-batching) usually changes several. Losing both copies of a required descendant still prevents access. Losing both VPBs leaves the checkpoint rings independently discoverable.

Run [model-quads.py](../scripts/model-quads.py) with `python3 -B scripts/model-quads.py` from MD-Design. The host must support temporary sparse files up to 16 TiB. No physical flash or guest filesystem is exercised.

## Where the 32 blocks go

Keep four logical rings. Double each ring from four banks to eight. Spread **all 32 checkpoint slots** over the partition. On an image of N complete 4 KiB blocks, number the slots from zero and put slot i at block floor((2i+1)N/64). Each generation g writes bank g mod 8 in every ring, at slots 8r + (g mod 8) for rings r from 0 to 3. The allocator still has four banks per page. Only two generations need protection for ordinary checkpoint selection.

On a 32 GiB partition the first bank occupies offsets 0.5, 8.5, 16.5 and 24.5 GiB. The next uses 1.5, 9.5, 17.5 and 25.5 GiB. Any two slot starts are at least 1 GiB apart. The copies of a single generation are at least 8 GiB apart. The model records all 32 addresses in a versioned 512-byte VPB prefix. It rejects mismatched layout versions, duplicate positions, allocator overlap and changed extents. The prefix and model CRC-32 are experimental. [D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) requires CRC-32C.

- **Eligibility.** The centered formula needs 32 GiB per formatted partition. The geometry tests include both sector sizes, one block either side of the threshold, and a decimal 32 GB device, which is already too small before partitioning. The 1 GiB fixture runs only the [16-slot baseline](triple-checkpoints.md).
- **Alternative interpretation.** Keeping eight adjacent banks at each old ring start separates the four copies of one generation by at least 1 GiB from a partition size of 4 GiB. It concentrates eight slots within 32 KiB. The script checks this geometry only. The measurements below use individually spaced slots.

## Publication, loss and recovery

For each of the 32 GiB and 16 TiB sparse images, interrupt generations 41–48 at all nine boundaries covering no write, a 512-byte tear and completion of each of the four writes. Require all four copies durable before acknowledgement. Use the same newest-generation and predecessor checks as the [three-copy run](triple-checkpoints.md). Reject contradictory valid records at equal generation. For each possible sole survivor, interrupt each missing partner’s repair, remount and read the selected allocator pages.

| Later checkpoint locations lost or stale | Cases per image | Selections before the last acknowledgement | Selection refusals |
|---:|---:|---:|---:|
| 0 | 72 | 0 | 0 |
| 1 | 4,608 | 0 | 0 |
| 2 | 142,848 | 0 | 0 |
| 3 | 2,856,960 | 0 | 0 |
| 4 | 41,425,920 | 384 | 1,152 |

These are exact counts under the model. For n distinct faults count 72 × C(32,n) × 2ⁿ cases. Decode actual sparse pages and group equivalent cases by surviving copies of the newest three generations. With at most four faults the selector can need at most one further predecessor. Previous slot occupants are at least eight generations old. The counts describe raw checkpoint selection before any consumer decides to proceed. They are not device failure rates.

Acknowledging after only three writes would allow 64 rewinds with three faults. With four complete writes, the script also directly replays every mix of erasures and stale returns on the four newest slots. Fifteen of sixteen leave visible damage. Four stale returns reproduce the entire prior ring, the [same limit as other disk-only designs](checkpoint-freshness.md).

## Entry without either VPB

[Disk specification D2](../docs/specs/08-disk-and-recovery.md#d2--what-the-bootstrap-must-understand) keeps two VPBs, one at each end of the partition. Disk utilities can report the volume identity and geometry from either. The first experiment stopped after losing both because the reader required a VPB before looking for checkpoints. That dependency explained the apparent benefit of two additional headers. The experiment supplied no evidence of a real-world failure rate that would justify them.

The revised reader starts with an open partition and logical sector size. It derives the possible ring addresses from the extent, then checks checkpoint identity, layout, slot, generation, geometry, features and allocator placement. A compact descriptor fits in the existing checksummed checkpoint page. The reader checks surviving VPBs against the ring evidence and follows the selected roots. It makes no repairs.

After the rings wrapped, the test closed each reader and reopened the sparse image read-only. It tried zeroed VPBs and simulated I/O errors at both ends separately. With both VPBs erased it also removed all but one copy of generation 48, taking turns keeping each location. The preceding generation remained available.

| Image | Slots | Logical sector sizes | Sole-survivor cases passed |
|---|---:|---|---:|
| 1 GiB | 16 | 512 B and 4 KiB | 6/6 |
| 32 GiB | 16 | 512 B and 4 KiB | 6/6 |
| 32 GiB | 32 | 512 B and 4 KiB | 8/8 |
| 16 TiB | 32 | 512 B and 4 KiB | 8/8 |

All 28 cases selected generation 48 and verified all 532 active allocator pages. A wrong expected volume ID or sector size, a conflicting valid VPB, a competing layout, unknown required features and loss of every copy of a required selector or leaf each stopped the probe. Intact VPBs alone could not recover an absent ring history. A full search of both possible layouts reads up to 48 candidate pages (192 KiB) before following the selected tree. The scan sizes below assume one known layout.

The reader also survived simultaneous I/O errors in both VPBs, one checkpoint, one selector and one leaf. With a missing checkpoint copy, a separate repair test refused to write through a contradictory valid VPB, conflicting selectors or an unreadable required page. The test uses a fixture volume tag and a small allocator tree. It does not exercise a complete file tree. A coherent older image can still look current.

### Advisory VPB updates

On a 32 GiB image, both layouts and both sector sizes passed the [write guide and clean-close tests](filesystem-entry-points.md#write-preferences-and-clean-close). Interrupting either close record left the selected generation unchanged. Only two complete matching records reported a clean close. Corrupting the guide preserved the close result. Publishing another generation made the old result inapplicable.

Even with both close records matching generation 40, a tear or I/O error in just the first slot for 41 raised a warning about a possible successor. These numbers identify partition checkpoints in this test. The [boot example](checkpoint-freshness.md#replaying-the-boot-decision) numbers file revisions separately.

## Host writes and concentration

Both sparse geometries use the same 255,741-node workload, 207 publications and 16 logical scrub steps per reclamation batch. Count every host write after formatting through the final rotation. Both images gave the same results. A subsequent clean close of a changed generation adds up to two 4 KiB host writes in either layout. Repeating it with both records already current adds none.

| Measurement | 16 slots, three copies and selective metadata | 32 slots, four copies and doubled metadata |
|---|---:|---:|
| Checkpoint scan | 64 KiB in four runs | 128 KiB in 32 locations |
| Checkpoint writes | 621 | 828 |
| Allocator writes | 2,536 | 2,232 |
| Total 4 KiB writes | 3,157 | 3,060 |
| Writes per checkpoint slot | 38–39 | 25–26 |
| Most checkpoint writes in one aligned 1 MiB slab | 156 | 26 |
| Most writes to one allocator page address | 28 | 28 |

The busiest checkpoint block receives about one third fewer writes. The busiest individual block in this fixture is now an allocator page. Flash translation, physical erase counts, internal write amplification, read latency and endurance remain unmeasured. The layout targets [flash storage](../docs/specs/02-reference-machine.md#m1--requirements-for-every-port). Its distributed reads would have a different cost on rotating media.

### Full-image projections

The following rows use the [range model](metadata-redundancy.md#fixed-space-and-write-traffic) with the same synthetic interactive phases and tree size for both policies at each size. These are projections of a large deletion, separate from the sparse runs. Each cell counts 4 KiB host page writes.

| Image | Three copies, selective | Four copies, doubled | Saved |
|---|---:|---:|---:|
| 32 GiB | 115,721 | 106,584 | 7.9% |
| 64 GiB | 245,876 | 222,754 | 9.4% |
| 128 GiB | 495,377 | 447,886 | 9.6% |
| 1 TiB | 4,561,342 | 3,981,740 | 12.7% |
| 8 TiB | 38,152,685 | 32,961,614 | 13.6% |
| 16 TiB | 77,198,585 | 66,518,662 | 13.8% |

For C publications, L dirty leaf pages and U dirty upper pages summed across batches, the totals are 3C + 2L + 3U and 4C + 2L + 2U. The difference is U − C pages saved. A checkpoint-only rotation costs an extra 4 KiB. One changed upper page breaks even. Reclamation has no user payload against which to calculate a write amplification ratio.

For an [illustrative file save](selective-scrubbing.md#ordinary-saves) changing four ordinary and three upper pages, metadata plus checkpoint traffic drops from 20 to 18 pages. Including the single-copy payload, host amplification falls from 21× to 19× at 4 KiB, from 2.25× to 2.125× at 64 KiB and from 1.078× to 1.070× at 1 MiB. These examples exclude splits, later reclamation and repairs.
