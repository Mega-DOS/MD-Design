# Can an SD card make an old filesystem look current?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Yes, for all three filesystems if the card hides every trace of a later save.** Take the [Mega-DOS boot record](../docs/specs/05-boot-policy.md#b2--stage-and-arm-one-trial). In one run the machine resets with Ready 40. In another it durably saves Attempted 41 and starts B. If every read after restart returns exactly the mountable image from the first run, including any logs, both runs look identical to a reader with only the card. All the old checksums still match. Here 40 and 41 identify revisions of a file, independent of filesystem transaction numbers.

## What if only some blocks are stale?

A crash can interrupt publication of 41 and leave 40 as the last complete state. Assuming storage honors [ordering and durability requests](https://docs.kernel.org/block/writeback_cache_control.html), that interruption alone cannot explain the disappearance of an already durable 41. The [Btrfs hardware guide](https://btrfs.readthedocs.io/en/latest/Hardware.html#when-things-go-wrong) describes what can happen if a device reports a flush before making the writes persistent.

Hiding just the newest roots can suffice if the old trees remain intact and no reachable log restores the save. A torn write or a mix of old and new blocks can instead cause a visible error.

- **[Btrfs](btrfs-checkpoint-selection.md), Linux v6.12.** On one conventional device, ordinary mount [reads only the primary superblock](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L3696-L3722). A stale but valid primary can lead to intact older trees even if [explicit recovery finds a newer mirror](https://github.com/kdave/btrfs-progs/blob/v6.12/cmds/rescue-super-recover.c#L110-L174). A [child generation mismatch](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L113-L138) can expose mixed metadata. An [`fsync` can use the tree log](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/file.c#L1814-L1864). [Mount replays it](https://github.com/torvalds/linux/blob/v6.12/fs/btrfs/disk-io.c#L3526-L3533) if the selected superblock points to it and replay is enabled.
- **[APFS](apfs-checkpoint-selection.md).** In [Apple’s 2020 mount procedure, pp. 26–27](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=26), even a stale block zero can locate the descriptor ring. The reader picks the well-formed superblock with the highest transaction ID there and retries an older checkpoint if mapped ephemeral objects prove malformed. Read-only mounts can defer those checks.
- **[OpenZFS](zfs-checkpoint-selection.md) 2.3.3.** [One eligible newer uberblock outranks any number of older copies](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_label.c#L1502-L1601). If the chosen pool state fails to load, [rewind requires recovery mode](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/spa.c#L5684-L5739). After a crash, [intent log replay](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/zil.c#L50-L65) can restore synchronous changes beyond the selected transaction group. Once a transaction group commits those changes, their log records can be discarded.

For Mega-DOS, [additional copies](triple-checkpoints.md) protect against bounded losses. Detecting a coherent rollback requires independent evidence, such as an off-card record of the last acknowledged generation for that volume. That record alone cannot restore missing data. This source review establishes no [SD card failure rate](sd-failure-evidence.md). We ran no device or filesystem tests.

## Replaying the boot decision

This is a design walkthrough for [issue #8](https://github.com/Mega-DOS/MD-Design/issues/8). Assume A/7 was accepted, B/8 is pending and current installation trust is established unless the row says otherwise. The [ring model](quad-checkpoints.md#publication-loss-and-recovery) exercises the storage evidence. The loader interprets the protected files using [05 B1–B5](../docs/specs/05-boot-policy.md#b2--stage-and-arm-one-trial).

| What survives the reset | Decision |
|---|---|
| Reset before the attempt write. Current Ready 40, intact expected slots, no contrary evidence. | Only the invocation that durably publishes Attempted 41 may start B. |
| Ready 40, one unreadable or torn successor slot, all other successor slots show their prior contents. Both VPBs report a clean close. | The attempt may be spent. Preserve the evidence and enter verified recovery, even if the first write simply tore. |
| One current checkpoint selecting Attempted 41, with its required history and one verified copy of the file. Older trees have Ready 40. | Skip B. Verify and use A/7. The attempt is spent even if B never executed. |
| Current checkpoint selects 41 but neither file copy survives. Alternatively, two valid copies of the same revision disagree. | Enter verified recovery. Older bytes cannot fill the gap or break the tie. |
| B confirmed at 42, then power failed before machine login and durable acceptance. | B passed its system test. Preserve that diagnosis and use verified A/7 or verified recovery. |
| B/8 accepted at 43, then power failed before the epoch snapshot set completed. | Verify and use B/8. Ignore the partial set for retirement. No new trial. |
| The publisher withdrew A and retired its signer. The B trial was spent. | Return to the installed A/7 after verifying its contents. Warn the owner. Keep the new signing policy for new content under [ADR 0005](../docs/adr/0005-owner-control-of-installed-software.md). |
| Missing `CONFIG:`, or an independent record proves 41 was spent while the disk shows 40. | Use independently verified recovery if current trust survives. Do not reconstruct an accepted pair from snapshot names. |
| A policy write leaves two credible outcomes for the same installation, publisher and mode. | Only a recovery image verified under both may run, with the restrictions in [05 B1](../docs/specs/05-boot-policy.md#b1--trusted-inputs-at-loader-entry). Otherwise stop. |
| The installation binding is lost. | Independently verified recovery can offer rescue or a fresh installation. Never infer release or developer status. Stop if recovery cannot be authenticated. |
| After B started, the device reproduces **all** pre-attempt bytes, including the former slot occupants. No outside evidence exists. | The inputs are identical to the first row. A disk-only loader can repeat B. This exceeds the storage guarantee. |

The same limit applies to [filesystem ID allocation](../docs/specs/08-disk-and-recovery.md#d10--object-identity-across-names-and-histories). Suppose the allocator advanced its exclusive bound from 1,000 to 2,000 and issued ID 1,000. If the reservation is in doubt, stop issuing IDs until the bound is established or the filesystem receives a fresh identity. A trusted boot policy alone says nothing about that bound.
