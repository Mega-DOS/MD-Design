# 11 · Datasets and RAM volumes

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Design direction** · [ADR 0009](../adr/0009-native-filesystem.md) · [Disk and recovery](08-disk-and-recovery.md) · [Glossary](../../GLOSSARY.md#objects-and-types)

An assembler finishes and exits. The linker starts later, opens the object by name and reads it. Neither program needs to stay alive to keep the file in memory. A reset can discard the whole workspace.

## The first RAM workspace

**Stage 0.** Use [monitor buffers](07-microkernel-and-hal.md#running-tools-from-memory) for the first experiments. The operator can supply the input and take the output away. A compiler that discovers an include name halfway through a build needs a workspace it can search. Give the tools a directory grant and a small file service in its own address space. Present the workspace as `RAM:` to clients with access. Make this available before depending on a writable disk. [Wayfinder #40](https://github.com/Mega-DOS/MD-Design/issues/40) tracks the exact operations and memory budget.

Support just the operations the build exercises. Start with a single writable tree, bounded names and lookup, directory traversal, creation, reading, writing, seeking, replacement and deletion. Give independent opens independent positions. Test an include, an object, a temporary file and a replaced executable. Keep monitor inspection available without a healthy file service. Cross the boundary by granting or copying a particular input or output. Never require the monitor to mount the tree or a process to inspect another process’s virtual memory.

Reuse the native object, tree and transaction code as it becomes available. The [first disk workspace](https://github.com/Mega-DOS/MD-Design/issues/34) can have its own temporary format. Stage 0 can do without snapshot administration, service restart with preserved contents, paging, replication and the final disk format.

## The permanent RAM volume

**Permanent** describes support in the operating system. Each new `RAM:` starts empty unless the user loads saved work. It is useful for build products and ordinary scratch files long after bootstrapping.

- Grow on allocation and shrink as soon as storage can be reclaimed. **32 MiB is the ceiling on the reference machine**, including metadata. Do not reserve 32 MiB at boot. Allow a smaller limit and an explicit minimum if needed. Account for actual resident frames in the machine budget.
- Keep the contents resident. Never swap them, silently spill them to disk or discard a published file under pressure. A full volume or insufficient available RAM can stop growth below its limit. Reject the edit cleanly and leave the previous publication readable.
- Give the volume its own accounting lifetime. Charge a requesting job for sponsored work under [J2](01-jobs-and-memory.md#sponsoring-executive-work). Account for the transfer into volume ownership without losing or double-counting the charge. Client exit releases private drafts. A reader, another root or a clone can still hold shared pages after deletion.
- Assume reliable RAM. Keep bounds, ownership and transaction checks. Omit media redundancy, scrubbing and repair of defective memory from the RAM store.

### Publication and service restart

Use volume-relative references in the shared representation. A store supplies allocation, access, publication and recovery. A RAM store can map pages directly. A synthetic block device remains useful for testing the disk driver and disk format separately.

| Event | RAM store | Native disk store |
| --- | --- | --- |
| Commit | Publish one complete new root and its allocation state. | Apply the [partition checkpoint rules](08-disk-and-recovery.md#publishing-changes). |
| Explicit request for durability | Report that the store is volatile. Never issue a durable receipt. | Require the specified ordering, flush and evidence before confirming success. |
| File service dies | Retain the last complete publication independently of the worker. Discard uncommitted edits. | Select and validate the recoverable checkpoint and consult [save receipts](08-disk-and-recovery.md#save-receipts). |
| Machine resets or loses power | Contents are gone. | Recover the selected durable state. |

For restart, have an owner outside the replaceable process retain grants to the volume pages and a bounded publication record. Give a replacement service fresh mappings, deliberately at different addresses in the test. Recover a complete tree, allocator and identity counters before admitting writers. Reopen using fresh authority. Never revive handles, locks or the dead service’s pointers. If ownership cannot be established, leave the volume unavailable. The exact owner and publication primitive need a prototype.

## The fog

The following choices guide the native filesystem. **None is a Stage 0 exit condition.** Snapshots and writable clones are goals for the native system. Their encoding, administrative commands and policy defaults can evolve. The [installation and recovery rules](08-disk-and-recovery.md#d1--what-moves-together) still apply wherever an installed system relies on them.

### Three relationships

Take inspiration from ZFS for dataset administration and inheritance. A **dataset** is the unit of administration. Keep three relationships independent.

1. **Parentage** groups datasets and supplies inheritable properties. Start with very few. A child may inherit a mountpoint derived by appending its name, choose another location or explicitly have none. Clearing a local override restores inheritance. Moving or renaming a parent changes derived locations.
2. **Presentation** exposes a dataset in a job’s namespace under current grants. A mountpoint confers no authority. An unmounted dataset can still have a history. A [snapshot](08-disk-and-recovery.md#snapshot-boundary) stops at the dataset boundary even when another tree appears inside a directory.
3. **History** records the immutable state from which a writable branch grew. A clone can live under a different administrative parent. Moving a mountpoint, renaming a branch or moving a bookmark never rewrites ancestry.

A snapshot is read-only. Its identity must be unique across the volumes exchanging it, even when both volumes allocate the same local object numbers. A writable clone gets a fresh live identity and can share unchanged storage. Keep history by identity, with human names as movable bookmarks. Several bookmarks can name the same snapshot. A browse operation selects an exact version. A restore starts a fresh writable history and preserves the source. Keep shared ancestors and storage as long as anything still needs them. See [D10](08-disk-and-recovery.md#d10--object-identity-across-names-and-histories) for object IDs within branches.

### Saving a RAM workspace

Freeze a root briefly, then keep working while that immutable snapshot moves. A saved copy on disk can seed a new RAM workspace. The transfer can also go between persistent volumes. Transfer the selected state and the history the user chooses. Never serialize process addresses, active opens or authority.

1. Identify the source history, snapshot and any common base. Send a complete state when no usable base exists. An incremental transfer can omit data the receiver proves it already holds.
2. Stage the incoming objects privately. Preserve relationships, shared data and history identity across changes of physical layout. Map local IDs into the receiving filesystem as necessary. Compare identity and content before reusing a claimed match. A name collision alone cannot prove that two histories belong together. The same immutable identity with conflicting contents is an error. Never overwrite the good copy.
3. Publish only after verifying completeness and, for a saved disk copy, meeting the disk durability contract. Repeating an identical transfer is harmless. An interrupted transfer leaves the previous destination usable. Reclaim incomplete work. Salvage of fragments belongs to a possible future recovery tool.
4. Advance a selected destination automatically only when ancestry and the requested operation are unambiguous. If both sides changed after the common snapshot, keep both tips and report **“Can’t merge histories automatically.”** The user chooses what to keep, branch or reconcile. Neither timestamps nor matching names decide.

**Example.** Save R1 from RAM, edit to R2 and save again. With the disk still at R1 the receiver can advance. If the disk has its own D2 based on R1, preserve R2 and D2 separately. A later import of R1 must not silently rewind either branch.

### One dataset, two write policies

Choose the policy for the dataset as a whole. A contained stream cannot quietly disable history for part of an ordinary tree. Allocation preferences such as contiguous runs can make sense separately for individual streams.

| Capability | Copy on write | Prefer in-place writes |
| --- | --- | --- |
| Contents | Full object and directory model, with administrative children | Leaf with a flat set of named streams and properties |
| Ordinary writes | Publish a new version and retain referenced old blocks | Overwrite exclusively owned data when safe. Preserve shared or retained data first. |
| Historical views | Retain a branching snapshot history and bookmarks | Explicit, flat checkpoints only. No nested histories inside the image. |
| Writable clones | Branch from a snapshot | Branch from a retained checkpoint into a peer image. Either side can change. |

For a virtual disk, checkpoint A and start writable B. On the first write to a shared region by **either** image, preserve the old bytes for every remaining owner. Once a region is exclusive and no checkpoint or other guarantee protects it, an in-place update becomes possible. A write to B must never change A’s checkpoint. The image owner must coordinate application consistency. A checkpoint of a busy database cannot promise a clean shutdown. A writer that requires uninterrupted in-place access to every block must give up shared checkpoints and clones or arrange for private copies first.

Try copying a whole aligned writable unit reported by the storage stack when a smaller part changes. Measure write amplification and space use against page-sized copying. The media geometry, efficient transfer size and power-loss atomicity are separate facts. A preference for large contiguous extents is no promise of an atomic overwrite. Specify the reduced save and crash guarantees explicitly before enabling this mode. The [pager’s VM dataset](08-disk-and-recovery.md#vm-dataset) retains its separate exclusions.

**Organization.** Put related images, clones and history views beside one another under an ordinary dataset, so a user can browse them and share policy without descending into a giant stream. This is a convenient layout. Root-level images remain valid. A dedicated clone manager can wait.

### Retention and space

Supply a generous, volume-size-aware default snapshot policy at format time, with room for system maintenance. Show the space retained by shared references and the space deletion could actually free. Keep explicit user holds and required boot states distinct from automatic history. Thin eligible history under the chosen policy, respecting the [hard recovery reserve](08-disk-and-recovery.md#allocation-groups-and-pressure). Never promise that deleting one snapshot frees all its apparent bytes. Exact limits and the administrative interface remain open.

## Acceptance cases

| When | Exercise | Required observation |
| --- | --- | --- |
| Stage 0 | Assemble and exit, then link by name. Run out of RAM during replacement. | The linker reads complete bytes. The old executable survives failed publication. No durable success is reported. |
| Resident service | Grow, pin an old view, delete, release and restart at a different mapping. | Only unreferenced pages return. The last publication survives service loss. Reset loses it. |
| Transfer | Interrupt a save, retry, diverge and present conflicting bytes under an existing identity. | No partial state becomes visible, no duplicate history appears and neither conflict destroys the earlier state. |
| Administration | Override and suppress mountpoints, restore a parent and write to both sides of an image clone. | Mounts respect grants, child histories stay independent and retained bytes remain unchanged. |
