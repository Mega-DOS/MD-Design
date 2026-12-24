# Where a filesystem reader starts

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

The first prototype below used two checkpoint copies. [D2](../docs/specs/08-disk-and-recovery.md#d2--what-the-bootstrap-must-understand) keeps two VPBs for disk utilities. Native readers now [find the rings from geometry](quad-checkpoints.md#entry-without-either-vpb) in both the 16-slot and 32-slot layouts.

**Planning research for [08 · Disk and recovery](../docs/specs/08-disk-and-recovery.md).** A disk manager can identify a native volume from a small header at byte zero of its partition. A native reader knows the 4 KiB block size and the supported placement rules.

## Which zero?

[GPT partition entries](https://uefi.org/specs/UEFI/2.10/05_GUID_Partition_Table_Format.html) give inclusive starting and ending logical block addresses. Disk LBA 0 holds the protective MBR on a conventional GPT disk. Partition LBA 0 maps to the entry’s starting LBA. A reader working through a partition device already has that offset applied.

For example, a partition starting at disk LBA 2048 begins at 1 MiB with 512-byte logical blocks and 8 MiB with 4096-byte logical blocks. A raw disk reader adds that base once. A partition image reader starts at byte zero. Both can use identical volume-relative byte offsets thereafter.

## What readers look for

| Format | First read and recovery implications |
| --- | --- |
| FAT | [Linux FAT](https://github.com/torvalds/linux/blob/v6.12/fs/fat/inode.c#L1500-L1555) reads block zero, parses the BIOS parameter block and can reread it after setting the logical sector size. The reader has to handle geometry before walking the allocation table. |
| exFAT | [Microsoft’s volume layout and validation rules](https://learn.microsoft.com/en-us/windows/win32/fileio/exfat-specification) place the main boot region in sectors 0–11 and its backup in 12–23. Each has a checksum. Sections 3.1 and 3.4 exclude volume flags and percentage in use from that checksum. The backup’s values for those fields can be stale. |
| NTFS | [Linux NTFS3](https://github.com/torvalds/linux/blob/v6.12/fs/ntfs3/super.c#L822-L940) describes 512-byte boot records at the beginning and end of the volume. An end copy separates the two locations but requires knowing the volume extent. |
| ext4 | [Linux’s ext4 layout](https://docs.kernel.org/filesystems/ext4/blockgroup.html) leaves the first 1024 bytes free. The primary superblock begins at byte 1024, in filesystem block 1 for 1 KiB blocks and block 0 for 4 KiB blocks. |

A generic tool still needs a format-specific probe. For example, [util-linux libblkid’s NTFS probe](https://github.com/util-linux/util-linux/blob/master/libblkid/src/superblocks/ntfs.c#L70-L241) matches eight bytes at offset 3 and checks geometry and master file table records. A new signature at a familiar address gives Mega-DOS tools a cheap test. Existing tools need a probe for that signature before they can identify the contents independently of the partition type.

## What to test for Mega-DOS

These are design options. [D1](../docs/specs/08-disk-and-recovery.md#d1--what-moves-together) already separates the stable boot decision on CONFIG: from the histories it selects.

- Put a signature, format version, volume identity, geometry, bounded checkpoint locations and checksum in a fixed prefix. Read a whole device logical block first. Reject unsupported sizes, arithmetic overflow and references outside the supplied extent before following pointers.
- Make the second copy findable with the first completely unreadable. A second 512-byte record at byte 512 shares the first logical block on 4 KiB media. Compare a fixed aligned offset with a final-block copy. For the latter, specify how growth, shrinkage and restoration into a larger partition relocate the copy.
- Test both copies independently on 512-byte and 4096-byte logical devices. Interrupt updates between writes, corrupt each copy in turn and present valid but conflicting generations. Check the referenced checkpoint before choosing a generation. A valid header alone cannot establish that the referenced writes survived.
- Keep volume identification separate from choosing the system and configuration pair. Verify that an unreadable CONFIG: still permits the loader to find recovery as required by D1.

## Volume Parameter Block (VPB) offset experiment

All offsets are decimal bytes from the partition start. Try little-endian integers. Use the first 512 bytes of the first 4 KiB for discovery and retain the rest for native extensions. Independently locate a second VPB in the final 4 KiB. The [FAT boot record](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/msdos_fs.h), [NTFS boot record](https://github.com/torvalds/linux/blob/v6.12/fs/ntfs3/ntfs.h) and [Microsoft exFAT tables 4 and 5](https://learn.microsoft.com/en-us/windows/win32/fileio/exfat-specification) motivate these choices.

| Offset | Bytes | Proposed use |
|---|---:|---|
| 3 | 8 | Printable MEGA-DOS identifier in the familiar OEM/name position |
| 11 | 2 | Bytes per logical sector as in FAT and NTFS |
| 13 | 1 | Sectors per filesystem block at the FAT and NTFS cluster-size offset |
| 72 | 8 | Count of logical sectors as in exFAT |
| 108, 109 | 1 each | exFAT-style log2 sector bytes and log2 sectors per block. Cross-check against 11 and 13. |

exFAT requires bytes 11–63 to be zero. Its requirement conflicts with the FAT and NTFS geometry fields. Use one canonical length at 72 rather than also copying the NTFS field at 40. Avoid legacy type strings, boot jumps and fabricated FAT counts. Validate against real probes before freezing bytes, including any boot signature. This is offset familiarity, not automatic compatibility.

### Recording the current layout

The host experiment puts a 32-bit layout version at byte 112, four 64-bit ring starts at 116, two allocator region starts at 148 and their common length at 164. Positions and lengths count 4 KiB blocks relative to the partition. Version 1 implies four banks per ring. The model CRC-32 at 508 covers the preceding 508 bytes. This tests placement, not the final D14 checksum encoding. In the 1 GiB four-bank run each allocator region occupies 2,128 blocks, starting at blocks 1 and 131,072.

The stable map records actual locations and must agree with the formula. Reject unsupported layouts, disagreement or a changed extent before mutation. Future migration needs a versioned description of both maps and durable progress before any temporary exception to that check. The experiment implements no relocation.

### Write preferences and clean close

The [host model](../scripts/model-quads.py) tries two optional records in each 4 KiB VPB. Offsets here are relative to the start of **each copy**. Each record carries its own version tag, volume incarnation and checksum. A damaged extension leaves the 512-byte prefix usable.

| Offset | Bytes | What a utility can report |
|---|---:|---|
| 512 | 44 | Preferred write size and offset, discard granularity and offset, slab size in bytes, then slots per ring |
| 1,024 | 32 | Generation and checksum of the checkpoint recorded at clean close |

**Writing.** A zero size means no preference. An offset specifies the first aligned byte relative to the partition. For example, if writes prefer 4 MiB at offset zero, try four consecutive free 1 MiB slabs starting on a 4 MiB boundary. Batch nearby asynchronous writes when convenient. Honor explicit synchronization immediately. These sizes illustrate one device profile. [Device reports vary](flash-allocation.md).

**Discard.** Check current support, alignment, granularity and maximum length independently. Trim inward to cover only durably free ranges that have passed the [reuse test](../docs/specs/08-disk-and-recovery.md#reclaiming-shared-blocks). Hold them out of allocation until completion. Skip discard if the constraints are unknown.

**Wear leveling.** Report the format’s rotation across four or eight slots per ring. Leave a healthy copy alone during a scrub. The guide describes how Mega-DOS spreads repeated writes across logical addresses. Only the device knows where those writes land on flash. After moving the volume, current device limits take precedence and the recorded ring placements stay fixed.

**Clean close.** A simple utility can display the last close reported by each copy. A native reader can compare both with the independently selected checkpoint. Two matches mean that checkpoint was closed cleanly at least once. An interrupted update can leave the result unknown. Never skip a ring check because the close records agree.

## Four rings of four checkpoint banks

[Run the placement experiment](../scripts/model_rings.py) with Python 3. Let N be the formatted extent in 4 KiB blocks. Place four consecutive single-block banks starting at floor(kN/8) for k = 1, 3, 5, 7. The model requires N ≥ 64 and a whole number of blocks. This bound only proves separation of these locators. At 1 GiB the ring starts are 128, 384, 640 and 896 MiB. Reserve their ranges before allocating payloads. Do not overlap the VPBs or dedicated allocator storage.

For generation g, use rings g mod 2 and (g mod 2) + 2. In each use bank floor(g/2) mod 4. This gives opposite copies and eight distinct positions per copy over time. Only two generations remain eligible after successful publication. A stale bank may still pass its checksum after its descendants have been recycled. Never infer permission to roll back merely by scanning for a readable older bank. Require independent evidence of retirement and resolve ambiguous loss under [#8](https://github.com/Mega-DOS/MD-Design/issues/8).

The run tested six lengths at both sector sizes, rejected twelve inconsistent prefixes and preserved the previous pair at every write through 1,024 generations (128 writes per bank). Placement uses only formatted byte length, so a replacement device's preferred transfers and discard parameters cannot change the result. This simulates addresses, not durability, NAND wear or a complete mount. The [integrated allocator experiment](reclamation.md#reusing-occupied-banks) exercises these locations with multi-page queues and interrupted writes.
