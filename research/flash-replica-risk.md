# When can two flash faults defeat a metadata pair?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning assessment for [D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata).** The useful event is loss of the last good copy of a required version before detection and repair. The second fault can follow the first by months if no one has checked the other copy. One event can also damage several logical addresses together.

## Geometry and a deliberately simple comparison

Each row uses the exact binary length of one simulated native partition. The [checkpoint experiment](triple-checkpoints.md) starts rings at odd eighths. The [allocator experiment](metadata-redundancy.md) puts the first copy at block 1 and the second at the halfway point, with corresponding pages separated by half the volume minus 4 KiB. The experimental third table starts at three quarters. These placements do not establish where ordinary file-tree replicas go.

| Partition image | Ring spacing | 4 KiB blocks | One more fixed metadata copy | Of that, VPB and allocator selectors only |
|---|---:|---:|---:|---:|
| 32 GiB | 8 GiB | 8,388,608 | 264.18 MiB | 2.02 MiB |
| 64 GiB | 16 GiB | 16,777,216 | 528.33 MiB | 4.02 MiB |
| 128 GiB | 32 GiB | 33,554,432 | 1,056.61 MiB | 8.02 MiB |
| 1 TiB | 256 GiB | 268,435,456 | 8.25 GiB | 64.07 MiB |
| 8 TiB | 2 TiB | 2,147,483,648 | 66.04 GiB | 512.30 MiB |

Fixed costs use [model-metadata.py](../scripts/model-metadata.py). For the shape returned by `levels(size)`, one extra copy costs one VPB plus four banks per page. Omit the first level to count selectors only. The 16 checkpoint slots stay fixed. File metadata, free-space policy and future hierarchical allocation are outside this cost. Selector pages are rewritten frequently, so a small space fraction does not imply a small share of write traffic.

For all five sizes, enumerate the 16 generation residues and all six choices of two ring-containing 1 MiB slabs to lose. Of 96 cases per size, 48 leave one copy of the completed checkpoint and 48 leave two. That counts survivors only. It says nothing about the availability of descendants. All four banks of an individual ring fit within 16 KiB and can be lost together.

Assume a first fault has already hit one copy of a particular two-copy record and exactly one more distinct block fails uniformly among N−1 remaining blocks before repair. The conditional chance of hitting the mate is 1/(N−1). At 32 GiB that is one in 8,388,607. Replace blocks with aligned 1 MiB slabs in the same thought experiment and it becomes one in 32,767. Neither is an annual rate. Both assumptions fail if two copies share an internal failure mechanism. For a fixed per-block exposure, a larger partition can also contain more vulnerable pairs.

## Interpreting real media

The [Btrfs single-device duplication warning](https://btrfs.readthedocs.io/en/latest/mkfs.btrfs.html#dup-profiles-on-a-single-device) explicitly cautions that writes close in time may share physical storage despite distant logical addresses. The [Google field study](https://www.usenix.org/conference/fast16/technical-sessions/presentation/schroeder) found no useful proportionality between reads and uncorrectable errors in its fleet. Neither a published bit-error rate nor a field count of drive failures supplies the conditional probability of losing a sister copy.

- [SD evidence](sd-failure-evidence.md). Exercise abrupt removal and power loss around acknowledged flushes, and check untouched data as well as the last transaction.
- [SSD evidence](ssd-failure-evidence.md). Verify the model and power-loss guarantees. [Micron distinguishes data at rest from data in flight](https://www.micron.com/content/dam/micron/global/public/products/technical-marketing-brief/client-vs-enterprise-performance-use-cases-tech-brief.pdf#page=5). One controller and power path remain shared.

## Design choice and remaining tests

The original comparison priced a third VPB alongside the allocator selectors. [The revised entry experiment](quad-checkpoints.md#entry-without-either-vpb) keeps two VPBs in both layouts. It compares three checkpoint copies and selectively triplicated metadata with four checkpoint copies and doubled metadata. Require distinct placement regions, [scrub all copies periodically](selective-scrubbing.md#scrubbing-and-repair) and restore redundancy from a verified current version before declaring repair complete. Suspend unsafe writes when ownership evidence is lost, even if historical snapshots remain readable. Surviving arbitrary loss of any two distinct logical blocks throughout the metadata would require triplication of every such page or equivalent protection.

On disposable media record the specific device, firmware, transport, fill, wear and power path. Compare adjacent writes of replicas with writing one complete replica set before the next, holding the commit protocol fixed. Use an external record of successful acknowledgements. Measure the fraction of first-copy failures with the corresponding second and third copies also affected, distinguish stale returns from unreadable areas, and count total device loss separately. The host simulations establish none of those frequencies.
