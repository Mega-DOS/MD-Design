# Can two old checkpoint copies outvote a newer one?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

OpenZFS 2.3.3 selects the newest eligible uberblock it can see. **Copies do not vote.** That rule orders visible candidates. It cannot establish whether storage concealed a later write.

## What OpenZFS reads

When the pool configuration changes, OpenZFS [updates alternating sets of labels around the uberblock write](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_label.c#L56-L135). The loader [scans uberblock slots in the labels of eligible leaf devices](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_label.c#L1543-L1635). A successful read must pass uberblock verification and respect the requested transaction group ceiling. The [comparison](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_label.c#L1502-L1538) orders candidates by transaction group, then timestamp, then multihost protection sequence. A single eligible 42 outranks any number of 41s.

The [uberblock sync routine](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_label.c#L1730-L1858) requires at least one qualifying successful write. That threshold applies to this step alone. A [mirror can run degraded](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/vdev_mirror.c#L938-L952) with a surviving child. The pool must still load. If loading fails, [recovery policy can allow trying earlier transaction groups](https://github.com/openzfs/zfs/blob/zfs-2.3.3/module/zfs/spa.c#L5683-L5770). Only recovery mode commits a rewind. Changes after the selected group can be lost.

## What two stale reads hide

Consider [Mega-DOS partition publication](../docs/specs/08-disk-and-recovery.md) with two independently addressed copies per generation. Compare a reset before either write of 42 with a reset after both writes became durable and the caller received success. In the second run, return the previous contents at both addresses. All checkpoint bytes now match the first run. Even a complete, readable 41 cannot tell those histories apart.

If both stale returns are in scope, a reader needs independent evidence of freshness to certify the latest acknowledged save. Without it, recovery can describe 41 as the newest visible candidate. Treating 41 as safe for writable rollback risks reusing blocks owned by 42. Test this separately from ordered interruption, where a completed durable write remains visible.
