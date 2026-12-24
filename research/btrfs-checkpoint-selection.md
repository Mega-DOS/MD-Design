# Which Btrfs superblock counts?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research for [08 · Disk and recovery](../docs/specs/08-disk-and-recovery.md).** Linux v6.12 treats a surviving Btrfs mirror as potential recovery evidence. Ordinary mount can fail even when that mirror is intact.

## Ordinary mount

On a conventional, non-zoned device, the primary sits at **64 KiB** from the device start. The two additional offsets are **64 MiB** and **256 GiB**, where space permits. Linux calculates them by shifting 16 KiB left by 12 and 24 bits respectively. See the [primary constant](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/fs.h#L54), [offset calculation](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.h#L24-L41) and [write limits](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L3485-L3540).

[Mount reads the selected device](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L3030-L3050). Although [the reader compares generations](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L3440-L3483), its loop runs only for mirror zero. The kernel comment explains why. Formatting the device with another filesystem could leave a distant Btrfs copy intact. Searching every mirror could mount the old filesystem.

## Explicit recovery

In btrfs-progs v6.12, `btrfs rescue super-recover` [examines mirrors on the discovered devices](https://github.com/kdave/btrfs-progs/blob/v6.12/cmds/rescue-super-recover.c#L110-L175). It moves even readable copies below the highest accepted generation to the bad list. When repair proceeds, it [takes the first remaining good copy and attempts to rewrite all superblocks](https://github.com/kdave/btrfs-progs/blob/v6.12/cmds/rescue-super-recover.c#L238-L283). That ranking step does not resolve conflicting contents at equal generation or establish that every referenced tree is readable.

## Implication for Mega-DOS

Decide whether the partition still belongs to this volume before ranking its checkpoints. Test two failures separately. An interrupted commit can leave an older checkpoint of the same volume. A reformat can leave a perfectly readable checkpoint of a different volume. Generation alone cannot tell those cases apart.
