# Use one native filesystem with two backing stores

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** A compiler that encounters a header name while parsing needs a directory it can search. A [monitor buffer](../specs/07-microkernel-and-hal.md#running-tools-from-memory) gives it only the operations granted on that stream. Keep the monitor useful even with every service down. Put ordinary name lookup and file operations in a ring 3 service, starting with [a small RAM workspace](../specs/11-datasets.md#the-first-ram-workspace).

Share the native object, tree, revision, transaction and ownership algorithms. Address stored pages relative to the volume so a replacement service can map them elsewhere. Each store supplies allocation, access, publication and recovery. A RAM volume can publish a complete tree without a disk layout. On persistent media the same edit must meet the [disk checkpoint contract](../specs/08-disk-and-recovery.md#publishing-changes) before reporting durability.

This gives the tools useful file operations before writable storage and lets us exercise the common code early. It costs us an explicit distinction between publication and durability at every client that cares about survival across reset. A RAM-backed block device remains useful for exercising disk formats separately.

**Scope.** The [first persistent workspace](https://github.com/Mega-DOS/MD-Design/issues/34) can still use a temporary format. Stage 0 needs a small subset of this engine. The [longer-term dataset design](../specs/11-datasets.md#the-fog) sets no bootstrap gate.
