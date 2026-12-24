# How much does a third metadata copy buy?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

Run [model-metadata.py](../scripts/model-metadata.py) with `python3 -B scripts/model-metadata.py` on a host supporting 16 TiB sparse files. Both policies use [three checkpoint copies](triple-checkpoints.md) and four allocator banks. Vary the copy count for volume headers, allocator storage and other authoritative metadata. Keep external payloads single-copy and omit disposable indexes.

These two extremes bound the [selective policy and adaptive batch experiment](selective-scrubbing.md). All image sizes here are exact binary lengths used by the model.

## Damage below a valid checkpoint

A separate in-memory graph models ten logical nodes. The root reaches a directory, an object, a shared older extent, protection, snapshot, checksum, allocator, reference count and detached queue records. Check parent references by role, identity and expected version, including the older extent. At each distinct physical location inject an unreadable page, a checksummed stale version or a checksummed page from another format incarnation at the expected version. Enumerate every one- and two-location combination.

| Copies | Single faults readable | Double faults readable | Double faults refused |
|---|---:|---:|---:|
| 2 | 60/60 | 1,620/1,710 | 90 |
| 3 | 90/90 | 3,915/3,915 | 0 |

With two copies all 90 refusals hit the same logical page twice (10 × 3 × 3). Both policies rejected loss of all current copies of any one node and contradictory valid contents at the same identity and generation. The denominators differ because three copies add locations. These are constructed cases, not probabilities.

**Reformat hazard.** The original sparse allocator reader accepts a checksummed page from a previous format if the page index and generation match. The script reproduces this limitation with a substituted payload. The separate graph checks a format incarnation and rejects the foreign page. Bind the checkpoint and every descendant to the intended format before relying on generation or repairing siblings. The test assumes the reader knows the correct incarnation. It cannot identify a complete stale volume by itself.

The sparse runs exercise the actual header, allocator selector, live reference-count and queue pages at generation 41, exhausting subsets of lost headers or stale allocator copies. The third header and table use experimental fixed offsets at one and three quarters of the volume. Both sparse files use the same small tree. The larger allocator and file populations below are arithmetic models. No large on-disk format, device flush, controller behavior or guest RAM usage is established.

## Fixed space and write traffic

For C copies reserve 16 checkpoint slots, C VPBs and four banks of C copies per allocator page. Use the [existing range model](reclamation.md#16-tib-scale-and-generation-loss) with 532 allocator pages on the small image and 8,655,509 on the large one. The latter includes selectors. This assumes full provisioning and does not incorporate [#27](https://github.com/Mega-DOS/MD-Design/issues/27).

| Image size | Two copies | Three copies | Extra | Extra percentage points |
|---|---:|---:|---:|---:|
| 1 GiB | 16.70 MiB | 25.01 MiB | 8.32 MiB | 0.81 |
| 16 TiB | 264.15 GiB | 396.22 GiB | 132.07 GiB | 0.81 |

Use the same tree sized to fit three copies for both policies. Each 512-edge batch writes changed counter and queue leaves, the union of their dirty ancestors and three checkpoint blocks. Include detachment and final rotation, excluding format, diagnostic writes and repairs. Both sparse runs agreed with the small range model. The full 16 TiB traversal counts touched page ranges without issuing the writes.

| Image size | Publications | Two-copy page writes | Three-copy page writes | Increase |
|---|---:|---:|---:|---:|
| 1 GiB | 510 | 5,622 | 7,668 | 36.4% |
| 16 TiB | 8,185,755 | 139,678,719 | 197,239,446 | 41.2% |

The changes are for reclamation only. A modified metadata page costs one extra write. Checkpoint and external payload write counts stay unchanged. Nothing here measures NAND wear or elapsed device latency.

## Capacity including file metadata

Pack [plain files](plain-file-costs.md) with seven-byte names, one inline extent, 59 objects or 126 names per leaf, 1,008 external block checksums per leaf and 132 children per internal page. Count every tree level to the root. Hold fanout constant for both policies. Compare the maximum whole files fitting after fixed reservations. The model omits free-space policy, fragmentation, snapshots, extra attributes, pointer widening and emergency headroom. These are optimistic capacity bounds.

| File size | 1 GiB double → triple | 16 TiB double → triple | Relative drop respectively |
|---|---:|---:|---:|
| 4 KiB | 245,078 → 237,171 | 4,016,272,462 → 3,887,034,768 | 3.23%, 3.22% |
| 64 KiB | 16,034 → 15,861 | 262,758,767 → 259,942,114 | 1.08%, 1.07% |
| 1 MiB | 1,005 → 995 | 16,470,575 → 16,317,758 | 1.00%, 0.93% |

Inline bytes inherit metadata replication. An inline-heavy volume can cost considerably more. Three addresses on one medium remain exposed to correlated failures.
