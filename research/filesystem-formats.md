# File records, snapshots and reparse points in APFS, Btrfs and NTFS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research for [08 · Disk and recovery](../docs/specs/08-disk-and-recovery.md).** A source file needs only a main stream. A [program unit](../docs/adr/0001-program-units-and-applications.md) can have several typed streams. How much does the first file pay for features the second uses?

The counts below come from published layouts. They measure bytes within records. To estimate allocated space per file, also count directory entries, indexes, tree blocks, unused space and old versions retained by snapshots. See the [Mega-DOS packing experiment](plain-file-costs.md) for a separate model of our proposed records.

## APFS distinguishes optional fields from named attributes

An inode or directory entry can end at its fixed fields. If it has [extended fields](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=108), one 4-byte header gives the count and space used. Each field adds a 4-byte descriptor for type, flags and length. Each type can occur once in that record. Values follow the descriptors in the same order, with eight-byte alignment.

Take Apple’s [four-byte document identifier](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=110). Counting a padded eight-byte slot, the first field takes 16 bytes in all. Adding it to an existing collection takes 12 bytes before any alignment of the enclosing record. A one-byte value would take the same slot.

A [named extended attribute](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=82) has its own key and value. The key includes an [8-byte object and type identifier](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=72), a 2-byte name length and the terminated UTF-8 name. The value starts with 4 bytes of flags and length. A one-byte `user.tag` thus takes 8 + 2 + 9 + 4 + 1 = **24 bytes** before tree bookkeeping. APFS can embed up to [3,804 bytes](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=97) in the attribute record or refer to a data stream.

## Btrfs packs small files into metadata leaves

In Linux 6.12, a [Btrfs leaf](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/btrfs_tree.h#L466-L564) keeps item headers at one end and bodies at the other. The whole leaf shares a 101-byte header including the [checksum](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/btrfs_tree.h#L376) and two [16-byte identifiers](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/btrfs.h#L63). Each item takes a 17-byte key and two 4-byte fields for offset and size.

| Item | Bytes in the leaf |
| --- | --- |
| [Inode](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/btrfs_tree.h#L866-L910) | 25 + 160 = 185 |
| [Inline extent](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/btrfs_tree.h#L1068-L1102) holding 64 uncompressed bytes | 25 + 21 + 64 = 110 |
| [New attribute item](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/dir-item.c#L21-L96) for one byte named `user.tag` | 25 + 30 + 8 + 1 = 64 |

The inode and inline extent together occupy **295 bytes**. Inlining saves a separate data allocation while consuming metadata space. The [`max_inline` mount option](https://btrfs.readthedocs.io/en/latest/btrfs-man5.html#mount-options) limits it or turns it off. The attribute example assumes a new key. Names whose hashes collide can share an item header.

## What does a snapshot capture?

[Apple’s APFS walkthrough](https://developer.apple.com/videos/play/wwdc2019/419/?time=1104) traces an update that copies a changed tree node and distinguishes versions by transaction ID. The [checkpoint procedure](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=26) describes how to find a consistent state at mount. A useful test for Mega-DOS is to interrupt publication after the new data reaches disk but before the new root does.

A [Btrfs subvolume](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html#description) has its own directory tree and inode numbers within a shared storage pool. A snapshot initially shares data blocks with the original. Copy-on-write lets the two diverge. Snapshots default to writable. Damage to a shared block can affect both versions.

Suppose `work/build` is a [nested subvolume](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html#nested-subvolumes). A snapshot of `work` contains an empty stub at `build`. Restoring both histories together would require knowing which versions belong together. [Mega-DOS boot pairs](../docs/specs/08-disk-and-recovery.md#d3--what-must-survive-interruption) face that question across partitions.

## Where could redundancy fit?

[Apple describes using APFS with a separate RAID layer](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/FAQ/FAQ.html). Keeping physical device membership below the filesystem would let Mega-DOS use the same volume-relative extent format on one device and on a future array. A checkpoint still depends on the whole storage path honoring the requested ordering and durability.

## Checksums and duplicate copies

[Btrfs checksumming](https://btrfs.readthedocs.io/en/latest/Checksumming.html) puts the metadata checksum in each tree block header and keeps file data checksums in a separate tree. [Scrub](https://btrfs.readthedocs.io/en/latest/btrfs-scrub.html) can use a verified replica to repair damage. [Single-device duplication](https://btrfs.readthedocs.io/en/latest/mkfs.btrfs.html#dup-profiles-on-a-single-device) cannot guarantee physical separation on flash. A controller might place both logical copies in one physical failure domain.

For [08 D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata), distinguish the cost of a second metadata copy from the cost of protecting file contents. In the [plain file baseline](plain-file-costs.md#small-file-contents), duplicating seven object leaves and four name leaves adds 44 KiB. Both sets of leaves together take 88 KiB. This covers just the modeled leaves and assumes the checksum fits the proposed header. Inline contents in those pages also get copied.

With 4 KiB data blocks, every GiB of fully allocated external user data has 262,144 blocks. At four bytes per block, CRC-32C occupies 1 MiB per copy. Two copies of the checksum metadata cost 2 MiB per GiB before indexing, unused space and retained revisions.

## AArch64 checksum options

[08 D14](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) specifies **CRC-32C (Castagnoli)** for metadata and user data. [Btrfs](https://btrfs.readthedocs.io/en/latest/Checksumming.html) uses it by default. It fits the integer register model of the [reference machine](../docs/specs/02-reference-machine.md#m2--aarch64-reference-configuration). The loader, recovery environment and filesystem can share test vectors and a small software implementation.

The [Cortex-A53 manual, table 4-49](https://documentation-service.arm.com/static/5e907590c8052b1608761100#page=102) reports CRC support even when the optional cryptography extension is absent. [Arm specifies](https://support.arm.com/documentation/ddi0602/2023-12/Base-Instructions/CRC32CB--CRC32CH--CRC32CW--CRC32CX--CRC32C-checksum-) this feature as optional in Armv8.0 and mandatory from Armv8.1.

| Option | Hardware path | Fit for Mega-DOS |
| --- | --- | --- |
| CRC-32C | `CRC32CB`, `CRC32CH`, `CRC32CW`, `CRC32CX` consume 1, 2, 4 or 8 bytes in general-purpose registers. | A 4 KiB block takes 512 eight-byte updates to a 32-bit accumulator. No lookup table or vector state. |
| [CRC-32 (IEEE)](https://support.arm.com/documentation/ddi0602/latest/Base-Instructions/CRC32B--CRC32H--CRC32W--CRC32X--CRC32-checksum-) | `CRC32B`, `CRC32H`, `CRC32W`, `CRC32X` offer the same widths with a different polynomial. | Useful when a format already requires IEEE. The two instruction families produce different checksums. |
| CRC-64 or parallel CRC-32C | Optional 64-bit polynomial multiplication in SIMD registers using `PMULL` and `PMULL2`. | [CRC-64/NVME](https://github.com/minio/crc64nvme/blob/main/crc64_arm64.s) uses several instructions to process wider checksums. [Linux on arm64](https://github.com/torvalds/linux/blob/master/lib/crc/arm64/crc32.h) combines parallel CRCs on long inputs. Measure the extra code and vector state before adopting either technique. |
| SHA-256 | Optional Arm SHA-2 instructions accelerate the digest computation. | A 32-byte digest may suit a signed manifest. A digest stored alongside mutable data cannot authenticate a release by itself. |

**Dispatch.** Choose the implementation once when the service starts. EL1 can read `ID_AA64ISAR0_EL1.CRC32` and advertise usable instructions to the filesystem at EL0. The loader and recovery environment can use software whenever feature information is unavailable. The on-disk algorithm stays the same. A future format must specify the covered bytes, treatment of the checksum field and byte order before independent implementations can interoperate.

### Host experiment

The [test program](../scripts/measure-checksums.c) uses [Arm C intrinsics](https://arm-software.github.io/acle/main/acle.html) for the two scalar loops. Both start with all bits set and complement the result. For the nine ASCII bytes `123456789`, CRC-32C yields `0xe3069283` and IEEE yields `0xcbf43926`. The hardware and 1 KiB table implementations of CRC-32C matched all four [RFC 3720 Appendix B.4](https://www.rfc-editor.org/rfc/rfc3720.html#appendix-B.4) vectors and each other at lengths 0 through 4,096 and offsets 0 through 7, for 32,776 comparisons.

On an arm64 Mac with Apple Clang 21.0.0 at `-O2`, each method processed 2,048 blocks of 4 KiB per batch, cycling through 256 KiB of memory. After one warm-up per method, nine batches per method rotated the execution order.

| Method | Minimum ns per block | Median ns per block | Maximum ns per block |
| --- | --- | --- | --- |
| Software CRC-32C, one byte per lookup | 8,605 | 8,889 | 9,480 |
| Scalar CRC-32C | 368 | 377 | 423 |
| Scalar IEEE CRC-32 | 369 | 376 | 431 |

The scalar CRC-32C loop was about 23.6 times as fast as this table loop. The two scalar instructions gave similar timings. This measures warm buffers on the host. Disk I/O and Cortex-A53 timing remain unmeasured.

For the Cortex-A53, the freestanding `-Oz` object contained **64 bytes of code per routine**, including initialization, tail handling and return. Neither routine calls a helper. This count excludes dispatch, software fallback and all filesystem logic.

Run the host binary only on little-endian AArch64 with CRC instructions. The second command just builds an object for inspection.

```sh
clang -std=c17 -O2 -march=armv8-a+crc scripts/measure-checksums.c -o /tmp/measure-checksums && /tmp/measure-checksums
clang -std=c17 -Oz --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -c scripts/measure-checksums.c -o /tmp/checksums-a53.o
```

## NTFS separates stream storage from recall

An NTFS file can have an unnamed [`$DATA` stream and named ones](https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams) such as `photo:preview:$DATA`. Each has its own size and allocation. The `$DATA` type describes NTFS storage. The preview’s image format is a separate question.

Each stream is an [attribute in the master file table](https://learn.microsoft.com/en-us/windows/win32/devnotes/master-file-table). In [NTFS version 3](https://learn.microsoft.com/en-us/windows/win32/devnotes/attribute-record-header), a resident attribute holds its bytes inside the file record. A nonresident one maps clusters elsewhere. Even resident streams need attribute headers, any names and record padding. Several attributes compete for space, and a file can occupy multiple records.

Microsoft’s [Remote Storage example](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points) leaves a stub when moving cold data to another medium. A reparse tag identifies the format. A matching filter interprets the stored data to retrieve the file. An ordinary open fails if that filter is missing. A caller can [open the reparse point itself](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points-and-file-operations) for inspection.

NTFS limits reparse data to 16 KiB including the tag and optional GUID, and [excludes extended attributes on the same file](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points#reparse-point-restrictions). For tiering, one recovery question remains even on a single disk. If a snapshot preserves a stub, what keeps the exact version it references available after the live file changes?
