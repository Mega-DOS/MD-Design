# How APFS selects a checkpoint at mount

*Mega-DOS contributors. Co-authored with OpenAI Codex.*

Apple’s [Apple File System Reference, “Mounting an Apple File System Partition,”
steps 1–4](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=26)
allows the container superblock in block zero to be stale after an unclean
unmount. The reader uses it to locate the checkpoint descriptor ring. Among
the well-formed superblocks there, it selects the highest transaction ID.
Apple gives magic and checksum checks as examples. The selected superblock
and its own mapping blocks form a checkpoint, even when those blocks span
the end of the ring.

[Steps 5–10](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=27)
explain why a passing superblock checksum alone is insufficient. If any
mapped ephemeral object is malformed, the reader rejects that checkpoint
and tries an older one. A read-only implementation may defer loading those
objects. The procedure then follows object maps to volume and filesystem
roots and walks the trees as needed.

## Limits for Mega-DOS

The [mount procedure](https://developer.apple.com/support/downloads/Apple-File-System-Reference.pdf#page=26)
describes fallback among available checkpoints. It promises neither a full
scan of file contents nor recovery of an arbitrary past transaction. If all
surviving copies predate a successful write, ordering those copies cannot
reveal the missing write. A Mega-DOS recovery test should distinguish that
case from a detectable torn checkpoint and record which generation mounted.
