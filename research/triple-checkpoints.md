# Three checkpoint copies and the limits of voting

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Issue #8](https://github.com/Mega-DOS/MD-Design/issues/8) asks when an older generation can look current. The [two-copy test](reclamation.md#combined-damage-at-ring-reuse) lost acknowledged writes after two faults. Three durable copies prevented those rewinds under the same fault types, provided the reader considered the newest valid generation even when only one copy remained.

## Reproduce

Run from MD-Design with Python 3 on a filesystem supporting sparse files.

```sh
python3 -B scripts/model-triples.py
python3 -B scripts/model-triples.py --large
```

The [model](../scripts/model-triples.py) subclasses the existing allocator. It uses a temporary 1 GiB or 16 TiB sparse file with the same 257,870-node workload. For generation g, take positions 3g, 3g+1 and 3g+2. Position i uses ring i mod 4 and bank floor(i/4) mod 4. No two copies share a ring. The predecessor stays intact through wraparound. This experimental schedule would need a distinguishable layout version before use on disk.

Test generations 41–56 to cover all 16 starting positions. For each, stage allocator changes and branch at seven boundaries from before publication through each torn and completed write. A tear replaces the first 512 bytes. Decode the real model pages once per branch, then enumerate all choices of zero to three distinct checkpoint locations returning either an unreadable block or their previous valid contents. Count generation matches only after checking position, checksum and agreement of same-generation contents. Count a rewind only if the choice predates the last acknowledged generation. Counts represent cases, not probabilities.

## Results per geometry

Both geometries agreed. All three copies must complete before acknowledgement in this table.

| Faults | Cases | Newest with predecessor check, rewinds / stops | Newest generation with ≥2 copies, rewinds | Require ≥2 of newest or stop, rewinds / stops |
|---|---:|---:|---:|---:|
| 0 | 112 | 0 / 0 | 0 | 0 / 32 |
| 1 | 3,584 | 0 / 0 | 0 | 0 / 1,088 |
| 2 | 53,760 | 0 / 0 | 960 | 0 / 17,600 |
| 3 | 501,760 | 384 / 896 | 27,136 | 384 / 178,816 |

After all three copies of 41 were acknowledged, remove two. One 41 and three 40s remain. A two-copy threshold with fallback selects 40. Refusing fallback preserves safety at the cost of availability. Acknowledging after the second write instead of the third would allow 64 two-fault rewinds at that boundary even with newest-first selection. Restoring all three old target values exactly reproduces the sixteen pre-publication checkpoint blocks.

The real selector also rejected a checksum-valid contradiction at equal generation in each rotation. Each sole survivor was tested through two interrupted repairs and a final remount, reading the selected allocator pages. A valid checksum on an unexpected competing history does not establish its authority.

Both runs reached generation 516 and released 257,869 blocks. Excluding format and injected repair traffic, 514 publications cost 5,666 logical page writes against 5,152 for pairs. The busiest checkpoint bank received 97 writes instead of 65. No extra checkpoint blocks were allocated. This does not measure latency, barriers or flash wear.

## What transfers from other filesystems

- [OpenZFS](zfs-checkpoint-selection.md) orders eligible uberblocks by recency. Explicit rewind can discard history.
- [Btrfs](btrfs-checkpoint-selection.md) separates ordinary mount from mirror recovery. Bind every candidate to the intended volume before ranking it.
- [APFS](apfs-checkpoint-selection.md) checks referenced checkpoint state as well as the superblock. Mega-DOS must verify dependencies before repairing or exposing a candidate.

The model assumes ordered publication, durable descendants before the first checkpoint write, detectable tears, and no subsequent faults in the descendants. Allocator metadata still has only two copies. A single device can lose three addresses together. Neither equal-generation disagreement nor an unreadable newer tree should silently authorize writable fallback. Test those boundaries separately before adopting a disk format.
