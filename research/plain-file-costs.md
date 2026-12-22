# What does a plain file cost?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Design experiment for [08](../docs/specs/08-disk-and-recovery.md).** How much space do we save by packing small attributes and putting short files in metadata pages? The inputs below are actual Git file lengths and names. The records, property values and page allocations are a model. We have no filesystem latency or write measurements yet.

## One ordinary file

Try 4 KiB pages with a 64-byte leaf header. Each leaf has a table of 4-byte slots giving the offset and size of each record. Round record lengths to four bytes. A variable-length object record starts with this candidate 64-byte prefix.

| Offset | Bytes | Purpose |
| --- | --- | --- |
| 0 | 16 | Local object ID and object revision, 8 bytes each |
| 16 | 8 | Logical length of the main stream |
| 24 | 16 | Creation and modification times, 8 bytes each |
| 40 | 12 | First run of main-stream data, 8-byte starting block and 4-byte block count |
| 52 | 8 | Local type and protection references, 4 bytes each |
| 60 | 4 | Storage flags and inline attribute byte count, 2 bytes each |

Use flags to distinguish no main stream, an empty stream, inline content and external content. Try small attributes immediately after the prefix, then any inline bytes. The file’s length bounds the inline payload. Put further runs and named streams in separate records keyed by object and stream. No space for a hypothetical second stream is reserved.

With no attributes or inline bytes, one leaf holds `floor((4096 − 64) / (64 + 4)) = 59` objects. The directory index separately spends 20 bytes on the parent ID, object ID, name length and flags, plus the name and a slot. For `HELLO.C`, 7 name bytes round to 8. The two records cost **100 bytes** including slots. A 100-byte inline source file brings that to 200 bytes before shared page overhead. A contiguous external file uses the same 100 bytes of metadata plus its data blocks.

## Object and directory identifiers

The baseline uses 8 bytes each for object ID and version. Try a [128-bit UUID](https://www.rfc-editor.org/rfc/rfc9562.html#section-4) with a 4- or 8-byte revision. Put the full ID in the object key and in both the parent and target fields of each directory entry. Each additional name pays the directory cost again. The table includes slots in the `HELLO.C` totals. It uses all 389 files without optional attributes or inline contents.

| ID bytes | Revision bytes | Block count | Object prefix | HELLO.C metadata bytes | Objects per leaf | Object leaves | Name leaves | Leaf KiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | 8 | Stored | 64 | 100 | 59 | 7 | 4 | 44 |
| 16 | 4 | Stored | 68 | 120 | 56 | 7 | 6 | 52 |
| 16 | 8 | Stored | 72 | 124 | 53 | 8 | 6 | 56 |
| 16 | 4 | Derived | 64 | 116 | 59 | 7 | 6 | 52 |
| 16 | 8 | Derived | 68 | 120 | 56 | 7 | 6 | 52 |

For a contiguous stream with no holes, compression or excess allocation, derive the block count by rounding length up to whole blocks. The 8-byte starting block can instead point to an extent map when the flag selects a more complex layout. That trades the stored count for a possible extra lookup. All rows assume four-byte record lengths and explicit field decoding.

**Most of the additional bytes are in names.** The 16-byte ID increases the `HELLO.C` name record from 32 to 48 bytes. With derived counts, widening the revision adds four bytes to each object but costs no extra leaves on this sample. Test larger trees and the effect of key ordering on splits and cache locality. The model holds packing order constant and omits internal keys, view metadata and any index that translates local IDs to UUIDs.

**Identity precedents.** [Btrfs](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html#inode-numbers) qualifies inode numbers with the subvolume ID. The [APFS inode write counter](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=76) is a 32-bit field that can wrap. [08 D10](../docs/specs/08-disk-and-recovery.md#d10--object-identity-across-names-and-histories) explores a stable object ID across snapshots and a separate history for each writable branch. Even a 64-bit counter can coincide on the first edit in two branches.

At one published revision per second, a 32-bit counter lasts about 136 years. At 1,000 per second on a single busy object, it lasts about 49.7 days. These are illustrative rates. The [atomic save contract](../docs/specs/08-disk-and-recovery.md#d12--atomic-saves-by-default) uses revision equality to guard against stale writes. The 64-bit revision fits the baseline prefix and makes exhaustion exceptionally remote.

## Local counters and optional document IDs

The current [08 D10–D11 proposal](../docs/specs/08-disk-and-recovery.md#d10--object-identity-across-names-and-histories) keeps the 8-byte local ID in the indexes and gives a document an optional UUID attribute. The [APFS volume superblock](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=55) contains a 64-bit next object identifier. Windows has distinct operations to [read an existing object identifier or create one on demand](https://learn.microsoft.com/en-us/windows/win32/api/winioctl/ni-winioctl-fsctl_create_or_get_object_id). These are independent precedents for the two roles.

Using the four-byte attribute header below, a tracked object pays 20 bytes once. Every other object pays zero extra bytes. Hard links add no UUID copies. For 100,000 objects with 1,000 tracked documents that adds 20,000 bytes before page packing or a possible reverse index. A lookup index for aliases could be sparse and rebuilt from the attributes. It is outside these totals.

### Generation cost on the development host

The [host experiment](../scripts/measure-identifiers.c) allocates 100,000 local IDs from a single writer’s already reserved range in every run. It also calls the system’s `uuid_generate_random` for the indicated fraction. One warm-up per case precedes 12 measured rounds with rotating order. The table reports elapsed milliseconds on one arm64 Mac with Apple Clang 21 and `-O2`.

| UUIDs per 100,000 objects | Minimum ms | Median ms | Maximum ms |
| --- | --- | --- | --- |
| 0 | 0.074 | 0.083 | 0.119 |
| 1,000 | 0.251 | 0.274 | 0.392 |
| 100,000 | 17.544 | 17.929 | 24.773 |

That is roughly 0.18 microseconds of additional work per object when every object receives a UUID. This measures one generator, counter increments, selection and memory stores. It excludes filesystem I/O, range reservation, contention and index maintenance. It cannot tell us whether UUID generation would dominate file creation on the reference machine. [RFC 9562](https://www.rfc-editor.org/rfc/rfc9562.html#section-6.2) also describes approaches to batch generation.

To reproduce on macOS, run from MD-Design. Each line of output describes one timed batch.

```sh
work=$(mktemp -d)
clang -Wall -Wextra -Werror -O2 -std=c17 scripts/measure-identifiers.c -o "$work/measure"
"$work/measure"
```

Next measure bulk create and unlink with the same durability contract. Compare a counter advanced with each filesystem transaction against ranges reserved ahead of time. Include a crash after each publication step, then confirm that a restored snapshot cannot cause an issued number to be reused.

## Small attributes

Return to the baseline layout for this and the following experiment. Consider five illustrative values of 1, 2, 4, 8 and 16 bytes. The payload is 31 bytes. Give each value a local tag and length. Compare a short header with 1 byte for each field against a wider one with 2 bytes each. The short variant needs an escape or another record for large tags or values. Numeric tags must have stable meanings on the volume, including after a system rollback.

The entry multiple rounds up each **header plus value**. The list multiple rounds the final size once. These are length rules. They imply no native pointer alignment. Decode fields explicitly and validate every length within its record.

| Header bytes | Entry multiple | List multiple | Added bytes per file | Objects per leaf | Object leaves for 389 files |
| --- | --- | --- | --- | --- | --- |
| No attributes | — | — | 0 | 59 | 7 |
| 2 | 1 | 4 | 44 | 36 | 11 |
| 4 | 1 | 4 | 52 | 33 | 12 |
| 4 | 4 | 4 | 56 | 32 | 13 |
| 4 | 8 | 4 | 64 | 30 | 13 |
| 4 | 16 | 4 | 96 | 24 | 17 |
| 4 | 1 | 16 | 64 | 30 | 13 |

**First candidate to test.** A four-byte header and four-byte entry multiple cost four extra bytes over tight packing here. A 16-byte multiple per entry makes a 16-byte identifier occupy 32 bytes including its header. Test actual tag counts and sizes before reserving any fixed slots. An object with no optional attributes pays zero tail bytes under all variants.

## Small file contents

The [model](../scripts/model-storage.py) bulk-loads records in repository and Git path order, filling a leaf until the next record no longer fits. It charges one name entry per file and whole 4 KiB blocks for external contents. It assumes no optional attributes, compression, sharing or duplicate removal. It omits directory objects, internal nodes, allocation metadata, shared dictionaries, integrity structures, free space and retained versions. These totals cover only the modeled leaves and file data.

| Inline cutoff in bytes | Files inline out of 389 | Object leaves | Name leaves | External data blocks | Total KiB | Total KiB excluding .agents |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 | 7 | 4 | 943 | 3,816 | 1,896 |
| 128 | 45 | 8 | 4 | 898 | 3,640 | 1,896 |
| 256 | 120 | 11 | 4 | 823 | 3,352 | 1,896 |
| 512 | 127 | 12 | 4 | 816 | 3,328 | 1,892 |
| 1,024 | 152 | 18 | 4 | 791 | 3,252 | 1,860 |
| 2,048 | 205 | 41 | 4 | 738 | 3,132 | 1,836 |

The 389 files contain 2,785,688 bytes. Excluding the shared tooling under each top-level `.agents/` leaves 44 files containing 1,821,146 bytes. The apparent 464 KiB saving at 256 bytes vanishes entirely on the smaller set. The 2,048-byte policy saves more disk space but increases the object leaves from 7 to 41. On the 16 MiB machine, directory scans and copy-on-write updates deserve a separate test.

## Reproducing the comparison

Run from MD-Design with local checkouts of the three repositories. Adjust paths as needed.

```sh
python3 scripts/model-storage.py ../MD-Core@1b11a2a .@d08fabb ../../Sites/MD-Web@8e034e7
```

For the next comparison, collect a native source tree, compiler outputs, configuration records and real property lengths. Replay directory listings, edits across the inline cutoff and snapshot deletion during a build. Count page reads, rewritten and retained pages, peak resident bytes and time to reopen a saved file. Compare the same operations with identical cold and warm caches.
