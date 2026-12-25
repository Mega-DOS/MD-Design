# 08 · Disk and recovery

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Opening draft** · Requires [04 Execution ABI](04-execution-abi.md) and [05 Boot policy](05-boot-policy.md)

A developer saves a source file after preparing an OS update. The new system fails its first boot. The machine must recover the old system and its compatible configuration while keeping the developer’s latest durable save.

**Must** identifies a requirement. D4–D6 describe how the Executive presents stored bytes to applications. D7–D9 propose a layout to test. D10–D11 separate local object identity, revision history and document tracking. D12–D14 cover saving, sharing and integrity. The exact interface and physical encoding remain open for discussion.

**Stage boundary.** D1 and D2 describe a native installation. The [Stage 0 writable workspace](https://github.com/Mega-DOS/MD-Design/issues/34) may use an early filesystem driver. Compare a small native subset and alternatives such as exFAT before choosing. Keep the workspace distinct from the EFI System Partition. Define what a completed write, interrupted replacement and reopen mean on that format. Never infer native transaction or snapshot guarantees from the ability to read and write a file.

**Backing stores.** [11 Datasets and RAM volumes](11-datasets.md) shares the native object and transaction model with volatile storage. Disk checkpoints, media protection, durable receipts and recovery across reset apply to persistent media. The first RAM workspace needs only the operations its tools exercise.

## D1 · What moves together

Give system software, machine-wide state and user data separate partitions. Checkpoint each partition independently. [Snapshots](#snapshot-boundary) capture individual datasets. The boot record selects the system snapshot and compatible state checkpoint together under [05 B2](05-boot-policy.md#b2--stage-and-arm-one-trial).

When swap is enabled, use a [dedicated VM dataset](#vm-dataset) within an existing native partition. The installation needs no additional partition. The choice of host partition remains open.

| Storage area | Contents | What happens during an OS update |
| --- | --- | --- |
| EFI System Partition on UEFI machines | Named loader, platform configuration and [dedicated disk fallback](05-boot-policy.md#b1--trusted-inputs-at-loader-entry) where applicable | An ordinary update leaves these in place. |
| Dedicated GPT partition on simpler platforms | The same loader behind a platform-specific first stage. Try a 16 MiB raw image. | Preserve the same loader boundary across updates. |
| `SYSTEM:` | Immutable system snapshots and a separate protected dataset for installation records | Stage the candidate alongside the accepted pair's system snapshot. Preserve installation records across rollback. |
| `CONFIG:` | Machine-wide state, its checkpoints and the stable boot record | Migrate state separately. Keep the boot record outside the checkpoints it selects. |
| `USER:` | Personal files, projects and preferences | Keep the latest durable data through trial, rollback and repair. |
| Two local recovery partitions | One independently verifiable, immutable and stateless recovery image per partition | Replace and verify the whole inactive copy before switching preference. Keep the other usable. |

The loader must be able to read the boot record without opening the configuration database. It must reach recovery even if `CONFIG:` is unreadable. Keep installation identity, permanent developer status, signing policy and evidence for installed images outside the history that an OS rollback can restore. [03 T1](03-installation-trust.md#t1--what-belongs-to-an-installation) describes the limits of disk-only trust.

**Ownership.** Installation services keep the boot record and startup history as protected ordinary files on `CONFIG:` outside the machine state they can restore. Keep recovery preference and progress outside the recovery images. Require at least two separately located, checksummed copies of boot and recovery records and installation policy, including any external file blocks. Installation services own the formats, freshness checks and update rules. The filesystem supplies durable file updates, redundancy and snapshots. It interprets no installation phase. Keep loader addresses and installation records out of the VPB.

## D2 · What the bootstrap must understand

### Finding a native volume

Unconditionally reserve **block zero** of every native partition. Its first 4 KiB span one 4096-byte or eight 512-byte logical sectors. Disk LBA zero remains available for the platform partitioning scheme. Exclude this volume header from ordinary allocation, snapshots and discard.

Following the [filesystem entry-point comparison](../../research/filesystem-entry-points.md), use a **Volume Parameter Block (VPB)** with a stable 512-byte discovery prefix. The remaining 3,584 bytes are available for native extensions. Align useful fields with FAT, NTFS and exFAT where their meanings agree. Give a simple inspector a distinctive printable signature, version and header length, volume ID and label, sector and block sizes, volume length, required features, checkpoint locations and checksum. Document units and offsets before freezing the encoding. Do not imitate another filesystem’s identity. Keep changing counters and current generation selection out of this record. A tool need not understand trees to report geometry.

Keep **two VPBs** in both layouts. Reserve the first and last 4 KiB blocks of the formatted partition and checksum each prefix independently. Write the stable geometry at format time. A disk utility can read either copy for an overview. A readable VPB alone cannot select a generation or grant boot authority.

**Write preferences.** At format time include a [short guide for disk utilities](../../research/filesystem-entry-points.md#write-preferences-and-clean-close) in the extension area. Record preferred write size and alignment, discard granularity and alignment, slab size and rotation depth. Describe how the volume spreads logical writes. The controller manages physical wear. Check current device requirements before use. Ignore stale preferences. They cannot move a ring, authorize discard or delay a required flush.

**Clean close.** Once writers have stopped, drain outstanding I/O and make every required copy of the final checkpoint durable. If the checkpoint changed, record its volume incarnation, generation and checksum in each VPB in turn. Skip this optional update on an uncertain history or with a damaged prefix. Normal boot, saves, rotation and scrubbing leave the VPBs alone. Checksum the guide and the close record separately from each other and the prefix.

Report a clean close for the selected checkpoint only when both records validate and match it. Otherwise report unknown. A match means that checkpoint was closed cleanly at least once. It cannot tell whether a later mount ended cleanly without publishing another checkpoint. Always perform the same discovery, verification and recovery checks. Neither extension supplies a vote, a repair source or permission to start a trial.

**Native entry.** The [checkpoint rings](#d14--checksums-and-redundant-metadata) are the filesystem entry points. Given the partition extent and logical sector size, compute the candidate slots for each supported layout that fits. A valid VPB can guide the probe. Without either copy, the reader must still be able to find and validate the current tree. Bound the search to the known positions. The two proposals together require at most 48 candidate block reads.

Each checkpoint must independently identify its format, volume incarnation, formatted extent, sector and filesystem block sizes, required features, generation and roots. Include or deterministically derive the allocator locations and lengths. Verify the checksum, expected slot, bounds, volume identity and required descendants before use. A partition can contain old signatures after reformatting. Never rank generations across different volumes or layouts. Reject ambiguous or unsupported state.

**Recorded placement.** Both VPBs summarize the same layout as the checkpoints, including placement and lengths in partition-relative blocks. Report missing or damaged copies. Their loss alone does not invalidate a verified checkpoint. Apply the ordinary identity, history and ownership checks before mutation. A checksum-valid contradiction blocks automatic repair and writes. Never relocate structures merely because a block manager reports a different size.

Reserve extension space for a future migration record identifying the old and target geometries, actual placements and restartable progress. During a future transition the recorded map would locate structures still awaiting relocation. Finish by bringing every placement into conformity with the target geometry. The current design supports no live resize. Refuse writes for changed extents, unknown migration states or inconsistent placements.

### Bootstrap files

Make the plain file cheap. A source file needs only its text. The filesystem can carry `.OBJ` and `.LIB` as opaque bytes. A command can travel as one PE32+ stream. Both offline builds must meet the [P1 memory budget](02-reference-machine.md#p1--two-workloads-to-demonstrate). Neither build may depend on named streams, extended properties, a type registry or a package service. See [04 A2](04-execution-abi.md#a2--object-files-static-libraries-and-program-units).

The richer filesystem can represent a program unit as a manifest and typed streams. [ADR 0001](../adr/0001-program-units-and-applications.md) defines the interchange boundary. PE32+ carries one program unit. ZIP carries an application that can contain several units and shared resources. A PE32+ stream can stay intact when the system inspects it through D4. The loader still validates the image directly under 04 and 05.

<a name="vm-subvolume"></a>

### VM dataset

Store the reservation as a file with exclusive extents in the VM dataset. The filesystem protects and accounts for its allocated blocks as it would for any other reserved file. Make all required copies of the checkpoint publishing the reservation durable **before granting the pager access**. Limit the grant to those extents and keep the mapping stable while it is active. Count [reserved swap](01-jobs-and-memory.md#enabling-reserved-swap) as backing only after the resident paging path is ready.

Exclude the VM dataset from ordinary file access, snapshots, cloning and rollback. Other datasets on the same partition can still take and restore snapshots. Keep the reservation in the partition’s protected allocation metadata under D8 and D14. Restoring a sibling tree cannot release or reassign live paging blocks.

The reservation survives reboot until explicitly released. Verify the extents and issue a fresh grant before paging resumes. The [pager](07-microkernel-and-hal.md#k3--memory-and-authority) owns page validity and slot contents. It can invalidate a slot without releasing, erasing or discarding a filesystem block. To shrink or disable swap, cover outstanding commitments, retire the affected grant and finish or stop all outstanding I/O. Publish the explicit release through the partition allocator and apply the D8 reuse test.

## D3 · What must survive interruption

In [05 B2](05-boot-policy.md#b2--stage-and-arm-one-trial), A/7 is accepted and B/8 is the candidate. Finish writing snapshot B and checkpoint 8 before publishing a boot record that selects them for trial. Keep A/7 intact. After a reset the loader must see a complete verified pair or take the independent recovery path. It must never assemble a pair by choosing the newest entry on each partition.

The same distinction between a completed request and durable storage matters for a single document. If the storage driver fails during a save, [07 K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop) requires the editor to preserve uncertainty. A restarted driver alone cannot prove which version reached the medium. Use the [save receipt](#save-receipts) for the specific attempt.

The physical design still needs to specify storage ordering and flush requirements, interrupted saves and reclamation of unused snapshots. Installation services own the placement and validation of independent recovery records. The oldest supported loader must still be able to start a verified fallback and find both recovery copies.

## D4 · Projecting properties from typed streams

**Scope.** D4–D5 describe optional access methods for [richer applications](../future-goals.md#from-the-text-workstation-to-the-desktop). Read, write and copy plain files during the bootstrap and on Stage 1 with those methods absent. If a method is present, the same grants, locks and publication rules apply.

The [Executive object model](10-executive-and-dos.md#what-is-an-object) applies to stored and live objects alike. The disk store adds persistence. It records the directory entries, properties, streams and identities that survive a restart. A projected ZIP member can be an object in its own right without a separate record on disk. The layout in D7 and the revision rules in D10 apply to stored objects.

Store a photograph as one plain file. Its main stream contains the original JPEG bytes and carries the UTI `public.jpeg`. A byte reader gets exactly what the camera wrote. An application inspecting the same object can ask for the image dimensions. A search for images at least 3,000 pixels wide can find both JPEG and TIFF photographs without knowing either format.

**Access method.** The type registry associates a stream’s UTI with an access method. It exposes the properties it can extract through the same typed property interface used by applications, command-line tools and search. A client can enumerate available properties or ask for a particular value. Give equivalent facts the same identifier, type and units across formats. Preserve format-specific properties where the meanings differ.

| A caller asks for | Source of the answer |
| --- | --- |
| The original photograph | The main stream, readable even without a JPEG reader |
| Encoded width in pixels | The JPEG or TIFF access method, using the same integer property for both |
| A filing tag added by the owner | A stored object property, independent of any keywords embedded in the photograph |
| Target architecture of a program | A PE32+ access method reading the image header, with no authority to approve execution |

The [JPEG and TIFF identifiers](https://developer.apple.com/library/archive/documentation/Miscellaneous/Reference/UTIRef/Articles/System-DeclaredUniformTypeIdentifiers.html) both conform to `public.image`. [Spotlight importers](https://developer.apple.com/library/archive/documentation/Carbon/Conceptual/MDImporters/Concepts/Importers.html) provide a precedent for choosing a reader by type. In Mega-DOS direct property access must work even if the search index is empty.

**One source for each projected value.** Identify the source stream of a projected property. A thumbnail’s width must never silently replace the main image’s width. Keep independently stored properties distinguishable from embedded values. Reading or indexing an object leaves its streams unchanged. An edit to an embedded value follows the access method’s rules in D5.

**Optional persistence.** Compute a property on demand or reuse a cached value for the same version of the source object in the same view under D10, with the same stream, UTI and access method version. A late result for an earlier version cannot populate the current view. Search must recheck that a match is current and visible to the caller. Discarding the cache or index loses no original data or user annotations.

## D5 · Virtual streams and directory views

An access method can answer three questions about a typed stream. What properties describe it? What other streams can I open? What children can I browse? A child can have its own typed main stream, so the same operations apply again.

Consider a single file named `TOOLS.ZIP`. Opening its main stream yields the original archive bytes. Opening its directory view lets a directory tool list members and open one by name. The ZIP remains a plain file on disk. A directory view does not require a second copy of its contents.

The following example shows views of the same stored file. The labels describe operations and results, leaving DOS path syntax open.

```text
TOOLS.ZIP                              stored main stream
└── DRAW.EXE                           ZIP member, virtual PE32+ stream
    └── Resources                      PE resource directory view
        └── JPEG / SPLASH / neutral    virtual image stream
            ├── Encoded width          projected integer property
            └── Thumbnail              virtual stream, if embedded
```

The ZIP reader supplies the selected member. The PE reader can expose an image’s [resource tree](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#the-rsrc-section) by type, name or identifier, and language. Here the program author included a JPEG resource named `SPLASH`. The JPEG reader can inspect it just as it would a standalone photograph. Browsing the tree neither installs the package nor executes the program. The boot path in D2 needs none of these readers.

**Editing is specific to each access method.** Each method defines which properties, streams and children can change, which operations it supports and when edits take effect. For example, a ZIP method might allow adding members directly, another might require an explicit commit, and a PE method might offer read-only resource browsing. These choices belong to the individual methods.

**Supported operations and authority.** Let callers discover the available operations. At use, check both support for the operation and the caller’s live grants. A nested edit must be possible and authorized at every layer it would change. If the JPEG method can edit a caption but the PE method cannot replace the embedded image, reject the edit without changing the archive or reporting a cached value as saved.

**Proposed view lifetime.** Bind a view to its source version. If the backing stream changes, continue reading from that version while available or report that the view is stale. Never let an old member handle silently read or overwrite a replacement archive. Keep projected names scoped to their view. An archive entry cannot redirect lookup outside the archive or hide an unrelated stored child.

## D6 · Services in the Executive job

The Executive groups system services in one job. Each service module runs in its own user process with private mappings and explicit grants under [07 K1–K3](07-microkernel-and-hal.md#k1--what-stays-in-the-kernel). Membership alone conveys no access to a sibling’s memory, service endpoints, devices or scheduling privileges. Specification 10 owns the full service roster and startup policy.

**Proposed storage services.** Keep ordinary file I/O, type registration, indexing and each access method in separate processes. Start optional methods on demand. A file tool asks the file service to enumerate children, open a stream or request an edit through the same interface for stored and projected content. The service uses the type registry to locate an access method only when needed. A user can copy an archive even when the ZIP method is absent. A failed JPEG process can make the thumbnail unavailable while the tool continues browsing the archive.

For the example in D5, give the PE reader read access to the selected member and the JPEG reader access to the selected resource. Derive access only where the source grant permits it. Preserve the source’s access limits and lifetime across every view, including cached results. Ending a caller’s job retires its delegated access even though the Executive outlives it. [01 J2–J4](01-jobs-and-memory.md#j2--delegation) governs independent grants and shared buffers.

**Memory within the job.** The Executive’s processes draw from one [job guarantee](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). Reserve enough for essential file I/O and fault handling before admitting optional work. Bound the total workspace, output and depth of a nested request across all readers. Validate the bytes even when the type is declared. If a reader fails or reaches its limit, report the affected view as unavailable. Preserve authorized reads of the original stream and access to unrelated services.

**Work for a client.** Charge new revision pins acquired on a client’s behalf to the initiating job throughout nested Executive calls. The ZIP, PE and JPEG readers above must observe the same client limit. Each service still needs its own grants. Only independently authorized essential operations may use protected pin capacity. Executive membership, inherited priority and a job number in a message supply no such authority.

## D7 · Proposed file records

Start with a plain file and one contiguous run of blocks. A lookup by parent and name returns an object ID. The object record holds the length, type, protection reference and first run of the main stream. Reading it requires no further lookup for a stream descriptor, attributes or format handler. An empty file allocates no data blocks. A short file can store its bytes beside the record.

Try two copy-on-write B+ trees per dataset, one for names and one for objects. Pack variable-length records into 4 KiB tree leaves. The [64-byte object prefix](../../research/plain-file-costs.md#one-ordinary-file) starts with an unsigned 64-bit local ID and an unsigned 64-bit object revision. Its leaf slot takes another 4 bytes. The name entry for `HELLO.C` takes 32 bytes including its slot. A directory with no main stream and a file whose main stream is empty remain distinct.

This split keeps the name index compact and lets a rename preserve object identity. A DOS directory listing that shows sizes and times also has to fetch object records. Measure that cost on a cold cache before duplicating fields in both trees.

| Optional feature | Proposed cost when present |
| --- | --- |
| Small stored properties | Append a bounded list of tag, byte length and value. Test two 16-bit header fields and round each whole entry to four bytes. An absent list costs no tail space. |
| Large or numerous properties | Spill into separate records keyed by object and property. Bind local tags to stable on-volume definitions so a changed registry cannot reinterpret old data. |
| Fragmented main stream | Index runs by logical offset. Compare keeping the first run in the object with moving all runs into an extent map. |
| Named stream | Add a descriptor with its own name, type, length and storage. Allocate it only when created. |
| Projected property or virtual stream | Derive it from the source under D4–D5. Indexes and cached copies are optional and disposable. |

Keep ordinary file operations independent of the optional records. Measure the cost of growing past the inline limit, adding a first attribute and reading through a fragmented run. The [comparison of existing formats](../../research/filesystem-formats.md) explains the alternatives. No file size cutoff or alignment is fixed yet.

## D8 · Proposed copy-on-write layout

Each native partition manages its own blocks. Each dataset has its own root. Its [administrative parent and mountpoint](11-datasets.md#three-relationships) need not match its history. Ordinary datasets can retain independent histories. Start with one ordinary writable work area per writable partition and a separate VM dataset where paging is configured. An updater can build a candidate privately and publish a read-only `SYSTEM:` snapshot. Keep the mounted release immutable.

### Snapshot boundary

**A filesystem snapshot must capture exactly one eligible dataset.** Retain its root and all published objects reachable within that tree at the instant of capture. No object, stream or directory can opt in or out separately. An ordinary directory participates even if it is named `Build`. A single-file clone under D10 remains available independently.

Stop at a dataset boundary, including one presented inside a directory by the Executive. Preserve any entry the parent tree owns. Never follow a binding into another tree to capture its contents. Restoring the parent alone must leave the other tree untouched. Restoring a name grants no access to its target. A partition checkpoint records multiple roots for recovery. Restoring one snapshot must preserve the other live roots and their allocation claims.

**Recovery.** With the appropriate grants, browse a snapshot read-only, clone it to a separate writable tree or restore its dataset. To restore, validate the saved root and current authority, then publish a [fresh history](#d10--object-identity-across-names-and-histories) for that dataset in one new checkpoint. Preserve the snapshot and current ID allocation bounds. Existing opens and captured bindings retain their original targets subject to revocation.

**Applications coordinate their own snapshots.** An application that needs several snapshots must decide which versions belong together and handle interruption between operations. Each capture and restore stands on its own, even when the same partition checkpoint records both roots. For example, restoring `Projects` leaves `Dependencies` at its current version. The build tool decides whether those dependencies are usable.

### Restoring a project with disposable output

Suppose the project owns an empty `Build` directory. The [Executive namespace](10-executive-and-dos.md#job-namespaces) presents a directory from a separate output dataset there. Browsing the project snapshot alone must show the empty directory without opening or creating any output.

When the project designates that output as disposable through [Create fresh](#restoring-namespace-bindings), the restored project must start with **fresh, empty output**. With current permission, allocate a directory in the existing output dataset for this binding and the restored project’s [new tree identity](#d10--object-identity-across-names-and-histories). Reopening that same restored project must reuse its directory. Restoring the same snapshot again creates a distinct tree and gets independent output. If the binding cannot be established, report output unavailable. Never write into the project directory as a fallback.

Give each build a captured output binding under [10 E4](10-executive-and-dos.md#job-namespaces). Subject to revocation, an earlier build keeps its original directory and open handles. Its late writes cannot populate the restored project’s output. Restoration never empties or deletes an existing target. Reclaim obsolete output separately.

### Publishing changes

**One save.** A snapshot still names yesterday’s version of `HELLO.C`. Write changed data to free blocks and copy only the affected metadata paths. An inline edit can fit entirely in a replacement leaf and its ancestors. Keep the previous root reachable. A snapshot retains its root and shares unchanged blocks. A writable branch for configuration migration begins at a retained root.

**Publish one partition.** Retain two checkpoint generations, each with the copy count recorded by the D14 layout. Each checkpoint identifies the dataset roots, allocation state and retained [save receipts](#save-receipts). Make new data, corresponding checksums and required metadata copies durable before publishing the replacement checkpoint. Make every required copy of that checkpoint durable before acknowledging a durable save. After interruption, select a complete consistent generation or report uncertainty. Never reuse a block while a selectable checkpoint, snapshot or open version still references it. Reserve space for publication and reclamation before beginning a change.

**Keep RAM bounded.** Locate the roots without loading a volume-wide allocation map. Walk trees one path at a time and reclaim unreachable blocks in restartable batches. Test the oldest loader against fragmented and nearly full volumes. The encoding of shared-block counts, checksum placement and the guarantees required of each device remain open.

**Publish a boot pair.** A partition checkpoint cannot select a release. Only after both B and 8 are durable may the update service arm B/8 under [05 B2](05-boot-policy.md#b2--stage-and-arm-one-trial). Keep installation trust, trial history and independent recovery outside ordinary snapshot rollback. A rollback cannot give a different stream the same cache identity as an earlier version.

**Device boundary.** The initial filesystem sees a single logical block device with explicit ordering, durability and error reporting. Target flash under [02 M1](02-reference-machine.md#m1--requirements-for-every-port). Spread repeated writes across logical locations and measure the result separately from device wear. Use volume-relative addresses. Replicate authoritative metadata on this device under D14. Future software RAID could supply the block interface below the filesystem. Defer array membership, degraded operation and rebuilds. The loader and recovery would also need access to any array holding boot data.

### Reclaiming shared blocks

The partition owns physical allocation across every dataset. Count direct references to shared tree nodes and extents persistently. A snapshot adds a root reference. Copying a parent adds references to its children. All physical copies of one logical metadata node carry one set of outgoing references. Verify ownership independently by walking the roots with bounded RAM and reserved scratch space. If no copy establishes ownership, suspend affected allocations and permit only independently verified reads until safe reconstruction.

**Reference count limits.** Choose a generous representable range for the format. A volume keeps the same range when moved between machines. Check the combined increments for each target before publishing new references, including those introduced by copied parents. Refuse an unrepresentable change atomically. Keep existing owners and allow drops. Never wrap, silently saturate or rely on an overflow table. Size in-memory bookkeeping independently under [01 J8](01-jobs-and-memory.md#j8--resource-accounting-and-safe-failure).

**Detach first.** Transfer a deleted snapshot’s root reference to a durable queue in the same publication that removes its name. Reclaim depth-first in bounded batches. When the last reference to a parent is due for release, keep its block and the references to its unvisited children protected. Save the parent and next child position at each active level. Traverse shared children only on the last drop. Release the parent when the walk has accounted for every child. Publish counts, traversal positions, deferred work, allocator state and changed trees together. A restart observes the whole batch or its predecessor. Pending releases are not free space.

Reserve the traversal path separately from the detached roots and deferred releases. Bound it by the supported tree depth. A wide directory can otherwise consume the entire queue while the worker tries to enqueue its children. The [depth-first experiment](../../research/depth-first-reclamation.md) compares space and host writes at equal batch sizes.

**Pinned revisions.** Budget revision pins independently of memory, handles and free disk space. Reserve capacity for a deferred release before granting a new pin, including any pin required when a writer leaves surviving readers. Share the reservation across readers of the same immutable revision in the same history. Keep the pin through the last outstanding user. Ordinary admission needs no disk write. Refuse a new distinct pin if capacity is unavailable. Charge the opens and grants separately. See the [job and Executive admission experiment](../../research/depth-first-reclamation.md#protecting-essential-work) for possible limits.

Apply a limit per job across its processes and protect capacity for essential Executive work on the partition. Charge each job once per distinct revision it independently pins. Delegating an existing open preserves the initiating job’s charge. If an ordinary reader joins a pin held exclusively for essential work, require room in the ordinary budget before granting access. Otherwise that reader could keep the protected slot after the essential operation ends. Several jobs can exhaust ordinary capacity. Keep supervision, cancellation and recovery available in that case.

If a release would drop the last durable reference to a pinned node, defer it with its outgoing references intact and let unrelated work proceed. A reader of revision 7 still needs the data blocks reached through its extent map after revision 8 replaces it. Return the reserved capacity only when neither a live pin nor a deferred obligation needs it. **Closing the last reader and processing its deferred release must work without acquiring a fresh revision pin**, even when all protected slots are occupied. Fence outstanding transfers independently, including after a service restart.

**Reuse test.** Never spend a release in the transaction that made it. Require a durable allocation state permitting reuse and no claim from any selectable generation, retained tree, queued obligation, open version, reservation or outstanding transfer. Check both generations even when the latest count is zero. Under ordered interruption a complete first checkpoint copy can make a generation recoverable. Finish all required copies before acknowledging durability or recycling storage protected by the displaced copy. Never use this rule alone to decide whether a newer generation was lost (D14). A sibling restore must preserve VM reservations under D2.

**From a file to reserved swap.** Follow one block of revision 7 through [#7](https://github.com/Mega-DOS/MD-Design/issues/7). Assume no other claims and successful I/O on the uninterrupted path. The checkpoint numbers illustrate the order of events.

| Checkpoint | What happens to the block |
| --- | --- |
| 40 | A viewer opens revision 7. A snapshot also retains it. |
| 41–43 | A writer replaces the block in revision 8. Deleting the snapshot transfers its root to the queue. The walk reaches the pinned revision and defers its last drop. The viewer can still read the old bytes. |
| 44 | The viewer closes and the final read completes. Cleanup publishes a zero count. Checkpoint 43 still protects the block. |
| 45 | The next publication displaces 43. Once all required copies are durable, 44 and 45 both permit reuse. The allocator can now claim the block exclusively. |
| 46 | Publish the VM reservation. Only after all required copies are durable can the pager receive access. Restoring a sibling leaves the reservation intact. Reboot invalidates the slot and its grant while preserving the reservation. |

The [block reuse experiment](../../research/block-reuse.md) continues through restoring a sibling, rebooting, explicitly releasing the reservation and writing a new short file to the same block. The pager owns slot validity. Every newly readable file byte must come from authorized contents or read as zero, independent of the previous use of the block.

**Discard.** The partition allocator checks eligibility and acquires an exclusive claim on the range in one operation for either allocation or discard. It may cancel an unsubmitted discard in favor of allocation. After submission, keep the claim until the device has finished or the command provably cannot affect the range. The resident storage path must track outstanding ranges independently of the file service. If that evidence is lost, quarantine the affected storage under [07 K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop). Neither confidentiality nor zero initialization depends on discard.

Group independent asynchronous changes into bounded publications. Respect ordering, individual receipts and explicit synchronization, which forces timely publication through the requested changes. Recover through checkpoints and bounded housekeeping without a conventional replay journal. Revisit specialized live-write workloads separately.

**Adapt reclamation batches.** Closing the last reader makes a deferred release eligible for the next batch. It need not force a publication. Give ready releases higher priority when either pin capacity or free space runs low. Keep batches small during interactive work. Grow them when the queue backs up and the foreground is quiet. Before each batch, cap the work by available RAM, reserved publication and queue space, I/O capacity and time to the next required yield. Count the cost of all replicas. If nothing fits, leave the durable queue intact, skip the empty publication and retry when resources return. Low space guarantees the worker opportunities to make progress within those limits. Never wait for a larger batch before honoring a synchronization request. The [512 to 4,096 reference experiment](../../research/selective-scrubbing.md#adaptive-batching) tests the policy. The limits need measurements on the reference machine.

**Termination experiment.** Prototype four permanently reserved banks per allocator page. Use D14’s copy counts for selectors and leaves. Changing the number of checkpoint slots leaves the four allocator banks unchanged. Rotate through eligible banks in order to spread logical writes. Update changed pages only. Reuse a bank by exclusion from all protected references after fencing, without queueing the bank itself for release. Include directories, queue storage and final bookkeeping in the reserve calculation. Bound each operation’s queue growth before admitting it. With mutations suspended, temporary holds drained and successful I/O, require finite work to a stable state even when zero blocks can be freed. See the [cut-point model](../../research/reclamation.md) for the small case and outstanding proof obligations.

### Allocation groups and pressure

Prefer nearby placement for related blocks within a subtree when geometry and replication constraints permit. The [locality comparison](../../research/depth-first-reclamation.md#host-write-amplification) motivates further 4–16 MiB run experiments under #27. These preferences impose no minimum file allocation.

Try 64 MiB allocation groups with 1 MiB slabs and 4 KiB blocks. A group has 16,384 blocks. A 2 KiB bitmap leaves **at most** 2 KiB of a 4 KiB page before headers, identities, integrity fields and other accounting. Experiment with disposable summaries of contiguous free runs per slab. For a 4 MiB write preference, find four adjoining free slabs at a suitable device offset, checking the bitmap and all holds before allocation. Ignore stale hints after moving media. Honor independent write and discard limits, including alignment across group boundaries. No minimum file size or mandatory consolidation follows from a hint. See [flash geometry](../../research/flash-allocation.md).

[Hierarchical allocation (#27)](https://github.com/Mega-DOS/MD-Design/issues/27) extends the experiment through allocation regions and stops at **allocation nodes**. Try 4 GiB regions and 256 GiB nodes. The format must represent exclusive ownership of one whole node or a run of adjacent nodes compactly, without one allocation record per constituent block. A large non-CoW binary is a motivating case. Account for reserved metadata holes and keep checksum coverage independent of the allocation encoding. Defer the specialized request API.

Reserve a hard minimum for worst-case bounded publication, recovery and reclamation. Admit work only if the remaining resources guarantee completion or safe recovery. Charge metadata including all copies, without a percentage ceiling. Target the larger of this minimum and 10% of allocatable capacity, revisiting the percentage for large devices.

- **Normal.** Reclaim opportunistically. Consolidation is optional.
- **Low space.** Allow use of the margin above the minimum. Report persistent warnings and reduced optimizations. Curtail speculative allocation and discretionary consolidation. Guarantee reclamation CPU time, resident memory, service dependencies and I/O slots. Throttle competing allocations as needed. Keep cancellation responsive and restore normal priorities with hysteresis.
- **Critical.** Refuse ordinary work that would breach the minimum. Report full when all remaining storage is held. Never silently delete user data or snapshots.

Apply [01 J8](01-jobs-and-memory.md#j8--resource-accounting-and-safe-failure) even when reclamation returns zero blocks. Keep capacity to close a file, account for a deferred release and report the outcome of a save. An authorized deletion can remove a name while a snapshot or reader still holds the data. Never promise space for a new write on the strength of that deletion or spend the hard minimum on its payload.

**Deletion at capacity.** Reserve the ability to evaluate a bounded deletion and finish or unwind it safely. Include queue entries, copied directory paths, replicas and publication workspace. A snapshot can keep every old block live, so the deletion may consume permanent space. Publish only if the hard minimum remains covered afterward. Otherwise leave the name and its contents intact, explain the constraint and offer an authorized removal of other data or a snapshot through Recovery. Never depend on the proposed deletion freeing blocks in its own transaction.
If essential system storage cannot maintain safe operation, suspend ordinary mutations and enter resident emergency recovery under [K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop). Preserve unsaved state where safe. Warn against reset, report progress, fence I/O, drain eligible work and verify accounting. Remain restartable throughout. Explain the verdict and resume only if safe. Otherwise offer Recovery to remove data or controlled shutdown. A full data volume alone does not warrant a system stop. Stop immediately if integrity cannot be contained.

## D9 · Proposed use of reparse tags

Ask two independent questions. Where do the bytes come from? What can we do with them?

| Situation | How to get bytes | How to interpret bytes |
| --- | --- | --- |
| Local photograph | Open the main stream directly. | Its UTI selects the JPEG method for image properties. |
| Local ZIP | Copy the archive directly, even if no ZIP method is installed. | Request a directory view to invoke the ZIP method. |
| Tiered photograph, later work | A tagged reference identifies the provider and exact stored version to retrieve. | The same JPEG method can inspect the returned stream. |

Use the UTI as the ordinary attachment for access methods. Experiment with an optional tag and bounded, versioned data for a stream that needs special handling to supply its bytes. Resolve the tag through approved Executive services. A tag conveys no authority to load code, follow a path or fetch remote data. Keep inspection of the reference separate from recall. If a required provider is absent, report the stream unavailable. Never present the reference itself as file contents.

Before supporting tiering, establish how a snapshot retains the exact referenced version after the live object changes. The bootstrap and independent repair paths must work without optional providers. Neither tiering nor software RAID is required for self-hosting.

### Restoring namespace bindings

Each namespace binding persisted in a directory entry must specify one restore policy. Store its description in the parent tree so the snapshot retains the choice. A purely job-local binding needs no disk record. The target dataset still enforces its own storage and retention policies.

| Policy | Effect when restoring the parent | Example |
| --- | --- | --- |
| **Reconnect** | Resolve the same target by stable identity under current grants. Leave its contents and history alone. | Reopen the project’s `Originals` collection, including photographs added since the project snapshot. |
| **Create fresh** | Allocate independent, empty storage for this binding in the new tree history. Reuse it on reopen or retry. Never clear an existing target. | Give [`Build`](#restoring-a-project-with-disposable-output) a new output directory. |
| **Detach** | Preserve the description and leave the name unbound, even if the target is available and authorized. Require explicit, authorized reconnection. | Keep a reference to a removable archive without opening it. |

The saved description conveys no authority. The [Object Manager](10-executive-and-dos.md#proposed-object-manager) must check current authority and target policy before establishing a binding. Keep a failed binding unresolved and report it unavailable. Distinguish that failure from deliberate detachment. Never substitute a same-named directory or use the underlying directory as a writable fallback. Browsing a snapshot and inspecting a description must neither open the target nor allocate output.

### Proposed directory reparse point

Try a distinct tag on the project’s directory entry with bounded, versioned data identifying the policy and the target or storage location it needs. A stored reference cannot cause privileged code to follow an arbitrary path. An unknown policy or unsupported version leaves the binding unresolved. Ordinary entries need no extra fields.

## D10 · Object identity across names and histories

Use [exact case](12-streams-and-pipes.md#names-and-redirection) for native directory entries and stream names. Two names differing only in case can select different objects. Resolve the binding before comparing object IDs.

**The name belongs to the directory entry.** Within a chosen tree, look up a parent ID and a name to obtain the target object ID. A rename within the tree changes the entry and preserves the target ID. A hard link adds another entry for the same object. Neither its name nor the blocks that hold its bytes determine its identity. Resolving an ID always requires the appropriate grant.

**Proposed local allocation.** Give every stored object a 64-bit unsigned ID from one counter per filesystem. Use this compact key in both indexes. System files, build products and scratch files need no UUID. A number alone means nothing on a different filesystem.

Keep the allocation counter outside the dataset histories it serves. A writable branch shares existing IDs with its source and draws fresh numbers from the same allocator. For bulk creation, reserve a range by durably advancing the upper bound before issuing IDs from it. After interruption skip unused numbers. Deletion and rollback never rewind that bound. If the latest reservation is uncertain, stop issuing IDs until the bound is established or the filesystem is given a fresh identity. Never wrap the counter.

**Proposed snapshot and clone rules.** Suppose `HELLO.C` names object X at revision 7. Take snapshot S and make a writable branch B from it. The original live tree is A.

| Operation | Result |
| --- | --- |
| Rename `HELLO.C` to `MAIN.C` in A | A still names X. S and B retain the old name. The rename alone leaves X at 7. |
| Edit X differently in A and B | Both can reach revision 8. A’s X/8 and B’s X/8 contain different bytes. S still holds X/7. |
| Clone `MAIN.C` as an independent file in A | The new entry names Y. X and Y can share every data block until either changes. |
| Save a new revision of X in A | All hard links to X in A see the change. A save may replace every block while preserving X. |
| Replace the entry `MAIN.C` with a temporary file | The entry now names the temporary file’s ID. Other links to X still refer to X. |
| Restore S as a writable tree | Give the restored tree a fresh identity. Its next edit of X cannot accidentally revive a cached result for A’s X/8. |

An independent file clone creates a new object. A writable clone of a whole tree creates a new context for the existing IDs. It can share the original root immediately without visiting every file to assign fresh IDs. Keep that context in the root metadata. A caller following X in a live tree must select the tree. A caller pinning an exact historical state can name S and X while S is retained.

**Object revision.** Use an unsigned 64-bit counter. Advance it once when publishing a changed object, even when several streams and stored properties change together. Renaming a child changes its parent directory. Physical relocation, discarded drafts and rebuilding a derived cache leave the revision unchanged.

Compare revisions only within one object and one tree history. A history identifier is scoped to the filesystem and stays stable across normal saves. Rollback and divergent writable clones establish fresh histories. A projected ZIP member can use the containing archive’s version and a member key under D5. It needs no persistent ID of its own until materialized as an independent file.

**No silent wrap.** The counter records publications over time. Even if the disk retains only one revision, a suspended editor can still hold an old revision number. Reusing it in the same history could let a stale save pass its conflict check. At exhaustion, refuse further publication until a distinct history is established. The [size comparison](../../research/plain-file-costs.md#object-and-directory-identifiers) records the alternatives considered.

## D11 · Document identity and aliases

An object ID answers which local file to open. A **document ID** lets a future alias follow a user document when it moves to another filesystem. Store it once as an optional, system-managed attribute of the object. A proposed first policy assigns a 16-byte UUID when an application creates a user document or when the owner enables tracking for an existing file. The same text format can hold a document or a compiler’s temporary output. Looking up a property must never assign an ID. See the [generation and storage costs](../../research/plain-file-costs.md#local-counters-and-optional-document-ids).

Suppose an alias records a last known location and document ID P for `REPORT.TXT`, object 42 on the work volume.

| Operation | Local object | Document ID under the proposal |
| --- | --- | --- |
| Rename, link or save a revision | Still 42 | Still P, shared by every hard link |
| Move to a second filesystem that supports the attribute | Destination allocates its own ID, say 801 | Preserve P so the alias can find the moved document |
| Make an independent copy or file clone | Allocate a fresh ID | Give the new document its own UUID if tracked, otherwise leave the attribute absent |
| Snapshot or branch the containing tree | Keep 42 in each view | Keep P. Select a view explicitly when several versions are visible |
| Export just the main stream | Destination decides | A byte-only transfer cannot promise to preserve P. Report the limitation when identity matters |

**Proposed resolution.** Try the remembered location first and verify the expected ID. Search only locations the caller may inspect. A UUID match alone grants no access and cannot distinguish an old snapshot, a divergent branch or a duplicate left by an interrupted move. Never silently retarget an alias to a different document at the same path. Report ambiguity when several eligible candidates remain.

An identity-preserving move must make the destination data and ID durable before retiring the source. An interruption can leave two copies. Define reconciliation, moves of multiply linked documents and metadata transport through foreign filesystems before promising seamless alias tracking. Both offline builds must work with document tracking absent.

## D12 · Atomic saves by default

An ordinary writable open must give its owner a private edit. **Explicit close requests a save. Automatic cleanup never requests one.** A caller can also commit while keeping the file open, abort the edit or explicitly opt into live writes. Every mode observes D13.

An editor opens object 42 at revision 7 through one of two hard links. It changes the text, thumbnail stream and title property. The editor sees its draft. Permitted readers see the complete published revision. One save publishes all three changes as revision 8, preserving both names, the document ID, protection settings and untouched streams and properties.

### Open and transaction lifetimes

An atomic writable open returns two grants together under [04 A6](04-execution-abi.md#shared-targets). The **open** supplies access to the selected stream and its shared cursor. The **transaction** controls publication of this open’s draft. Give its single nondelegable grant to the [publication owner](../../GLOSSARY.md#objects-and-types). The file service binds the two targets when it creates them. A caller cannot pair a transaction with a different open, even on the same file.

Only the owner can request commit, explicit close with save, or abort through the transaction. A delegate can exercise its granted operations on the open. Write permission alone cannot publish. The file service must detect owner loss even when delegates keep the open alive.

| Event | Effect on an ordinary writable open |
| --- | --- |
| Write, truncate or edit a property | Stage the change privately in bounded chunks under D8. A flush of draft bytes alone cannot publish them. |
| Explicit commit | Publish pending changes durably. Keep the transaction and lock for further edits based on the committed revision. |
| Explicit close by the owner | Commit pending changes and end the transaction on success. A clean close of an existing file leaves the revision unchanged. |
| Explicit abort | Discard unpublished changes and end the transaction. |
| Owner exit, crash, job cancellation, release or revocation of the transaction grant | Resolve any accepted publication once, abandon remaining changes and end the transaction. |
| Release or revocation of a delegate’s grant | Drop that reference alone. Leave the owner’s transaction intact. |

**Owner loss.** Use the transaction target’s ordinary [retirement notice](07-microkernel-and-hal.md#shared-target-lifetime) for cleanup. A call using that target can delay its notice. A call using the open alone cannot. Normal exit with forgotten handles, ARC cleanup and the final drop of either target can never request a save.

**File service loss.** If the worker dies after receiving a retirement, the entire instance fails under [07 K5](07-microkernel-and-hal.md#worker-loss-and-service-teardown). The notice may already be gone. Keep conflicting access fenced while reconciling outstanding effects. Discard the old instance’s locks, name reservations and unpublished drafts once safe, whether cleanup had started or finished. Never reconstruct a grant from a path, replay the notice or infer that a save failed. Consult the [save receipts](#save-receipts) for accepted publications.

**Creation and truncation.** For a new file, reserve the parent and name against competing creates. Publish the directory entry and initial object together on the first successful commit or explicit close, even for an empty file. Cleanup before then releases the reservation without leaving a visible file. Opening an existing file for truncation stages an empty main stream. Readers retain the previous contents until publication.

**Publication.** Bind the edit to the filesystem, tree history, object ID, live grant and revision actually read. Recheck them and the lock in the same serialized decision that accepts publication. Never refresh a stale expectation or reopen the target by path. If another writer has already saved, report a conflict. A failed staging write must prevent a later close from publishing a partial draft. Report the failure to the caller. Acknowledge a successful save only after the new checkpoint is durable under D8.

**Death during commit.** Order acceptance of the explicit request against loss of the transaction grant under [07 K5](07-microkernel-and-hal.md#shared-target-lifetime). If loss comes first, discard the draft even if the service already received the request. If acceptance comes first, finish or reconcile that one request even if the caller dies. Freeze the accepted contents against later writes. Keep conflicting operations fenced until the outcome is safe. A reset during publication can reveal either complete revision. A lost reply leaves the caller uncertain. Revision 8 alone cannot identify which writer won. Apply [07 K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop) and never replay a save blindly.

### Save receipts

These receipts attest to durable publication on native disk. A [RAM publication](11-datasets.md#publication-and-service-restart) can become visible to other opens without surviving a reset.

**Identify one attempt.** The publication owner must know a fresh **save ID** before sending a commit or an explicit close that can publish changes. Bind it to that transaction and request. Only the owner can submit it, once. A second commit on the same transaction needs a fresh ID. Never reuse an ID within the filesystem, even after restart, restore or receipt expiry. An ID grants no authority.

**Publish the evidence with the revision.** For each atomic save, record a **save receipt** in the same partition checkpoint as the new revision under [D8](#d8--proposed-copy-on-write-layout). Bind the save ID to the filesystem, tree history, object ID, base revision or creation, resulting revision and whether the owner requested commit or close. Reserve the space before acceptance. Refuse acceptance if the service cannot reserve space for both. A failure after acceptance follows the recovery rules above. A clean close that publishes no revision produces no save receipt.

Keep a bounded history of receipts in protected partition metadata under D14, independent of names and dataset restores. A later publication may retire old receipts in checkpoint order. Dropping evidence must never allow a spent ID to publish again. A receipt neither pins the file contents nor keeps a transaction open. After interruption, consult only the recovered, durable state. A staged receipt, an unselected checkpoint or a completed device command cannot confirm publication.

**Query without writing.** A caller may ask for the outcome automatically. Require current authority to inspect that attempt, including after reconnecting to a replacement service. Check authority before revealing whether a receipt exists. The lookup uses the original filesystem and save ID. Never resolve the file by its current path. Return one of these results to an authorized caller.

| Result | Evidence for this attempt |
| --- | --- |
| `COMMITTED` | A matching durable receipt identifies the published revision. That revision may already have been superseded. |
| `PENDING` | The service can identify an outstanding request whose outcome is still being settled. |
| `ABORTED` | The service can establish that this request never published and can no longer publish. |
| `UNKNOWN` | No conclusive evidence remains. In particular, a missing or expired receipt alone cannot establish failure. |

A status query never replays a write, commits a draft, reacquires a lock or revives a handle. After an uncertain save, **only a new explicit application decision can request another publication**. First settle any outstanding effects under K7. Check current authority, the intended object, tree, base revision and lock again. Use a new save ID. Neither a negative answer nor an expired receipt authorizes a retry.

For example, the editor sends close for X/7 with ID 41. If its receipt names X/8, the editor can establish that it published X/8 even after another writer publishes X/9 and the name moves to Y. If a different writer published X/8, even identical bytes give no evidence for 41. Once the receipt expires the two histories may be indistinguishable.

**Proposed first implementation.** Reserve ranges of save IDs using the [D10 counter discipline](#d10--object-identity-across-names-and-histories). Supply the first ID with the writable open and the next with a successful continuing commit. Keep only the next eligible ID on the live transaction and consume it on submission. After a lost reply, a continuing owner can request a fresh ID once the previous attempt has settled. Try a fixed number of receipt slots with copy-on-write replacement. Measure retention under build traffic, metadata writes and peak resident pages before choosing the capacity. The [host model](../../scripts/model-save-receipts.py) uses a deliberately short history to force eviction.

**Surviving readers.** Once the transaction ends and outstanding operations are safe, release the writer’s lock. Keep the same cursor for holders with continuing read authority under D13. Pin the last published revision of this open’s object in its original tree, including any save just established as durable. Old handles cannot stage further changes. Never confer read access on a write-only delegate. Job cancellation or revocation still ends every affected grant under [01 J2–J4](01-jobs-and-memory.md#j2--delegation).

If no revision was ever published, invalidate the open and release the name reservation. A later create using the same name cannot revive it. A failed truncation of an existing file leaves its previous published bytes intact.

**Explicit opt-out.** Request live writes at open, for example for a growing log. Completed changes can become visible to permitted readers before close. Process death cannot undo already published work. Visibility alone promises no durability. Keep the grant checks, file lock and storage integrity rules. Reject an unsupported request for live writes. Never silently fall back to live writes after an atomic save fails.

This contract covers one stored object. An access method can group projected edits into one save of its backing object under D5. Replacing a directory entry with a different object follows D10.

## D13 · Access, sharing and visibility

A viewer opens revision 7. An editor publishes 8. The viewer can finish reading 7 while someone else opens 8. If the viewer must keep the live object at 7 for a second consumer, it can deny writes for as long as it holds the file open.

Every independent open specifies two independent choices. **Access** says what the opener requests. **Sharing** says what access it permits other opens to request. Read, write and read/write access require matching live grants. Sharing can allow either, both or neither. It grants no authority.

| Example | Requested access | Share with others | Effect |
| --- | --- | --- | --- |
| Ordinary viewer | Read | Read and write | Keep a stable revision while allowing saves. |
| Verify an object for another reader | Read | Read only | Allow other readers and exclude writers. |
| Private inspection | Read | None | Exclude all other opens without gaining write access. |
| Ordinary editor | Read and write | Read only | Let readers see published revisions while editing privately. |
| Exclusive update | Write | None | Require sole access to the object. |

**Sharing an open.** Each independent open is an [Executive object](10-executive-and-dos.md#opens-and-delegation). A delegated handle identifies the same open. It shares the cursor and the existing sharing agreement and can have narrower rights. Only an independent open creates another cursor and takes another lock. Dropping or revoking a delegate’s grant alone cannot publish, abort or retire the owner’s edit.

**Admission.** Acquire the lock atomically with opening. For each existing open, the new access must fit within its sharing permissions and the existing access must fit within the new sharing permissions. Otherwise return a sharing error and leave existing opens intact. A reader denying writes cannot displace a writer already present. [Windows file sharing](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) provides a precedent for this two-way check.

**Proposed defaults.** Readers allow reads and writes. Writers allow reads. Retain the initial one-writer limit even if two writers offer each other write sharing. Default readers pin the published revision at open. A reader can explicitly follow a growing stream. Neither choice exposes an atomic draft. Live writes under D12 still honor sharing restrictions.

**When a writer leaves surviving readers.** Remember whether sharing was explicit. Once D12 has settled the transaction, replace the writer’s lock with the remaining read agreement in one step. Never admit another opener between dropping the old restrictions and applying the remaining ones. Use default reader sharing if the writer took the default. Preserve an explicit sharing mode even when its bits match the writer default. Keep enforcing it until the surviving read access ends. Apply the same two-way admission check through every hard link.

For example, an editor opens X/7 with default sharing and delegates a read to a helper. The editor dies. After safe cleanup, another editor can save X/8 while the helper finishes X/7. If the first editor explicitly allowed only readers, a new writer must wait for the helper to close.

**Scope.** Key the lock by filesystem, tree history and object ID. Enforce it across hard links, stored streams, property edits and access methods. An independent clone or a retained snapshot has its own scope. Retain the writer’s lock through safe cleanup, then enforce any remaining reader agreement. A later writer must still validate its expected revision under D12.

Renaming an entry preserves the lock on the original object. Replacing a name can direct later lookups to another object. To inspect and then use the exact same contents, pass an authorized reference to the pinned revision or recheck identity and revision on reopen. A separate rule for denying rename or removal remains open.

## D14 · Checksums and redundant metadata

The native filesystem must use **CRC-32C (Castagnoli)** for all metadata and, by default, all user data. Protect authoritative metadata according to its role. See the [fault experiment](../../research/metadata-redundancy.md), [flash assessment](../../research/flash-replica-risk.md) and [write counts](../../research/selective-scrubbing.md). Only an explicit opt-out may disable checksums for external user data. Metadata protection always applies, including to inline file contents. Verify protected blocks before using them. Distribution signatures and installation policy under 03 and 05 remain mandatory wherever required. A checksum alone conveys no trust.

**CRC-32C convention.** Start each checksum at `0xffffffff`. Process bytes in storage order, least significant bit first, with the reflected polynomial `0x82f63b78`. Complement the 32-bit result. The nine ASCII bytes `123456789` must yield `0xe3069283`.

**Portability.** The loader, recovery environment and filesystem must compute the same CRC-32C for the same bytes. Use software when acceleration is unavailable. A reader that encounters an unsupported required algorithm must report an unsupported format before using the affected contents.

### Metadata protection by role

| Contents | Protection |
| --- | --- |
| Checkpoints | Four separately located, checksummed copies of each retained generation in the 32-slot experiment. Three in the 16-slot layout. |
| VPBs | Two copies with stable discovery prefixes and advisory extensions under D2. |
| Separately stored root locators, partition roots and allocator selectors above the leaves | Two separately located, checksummed copies in the 32-slot experiment. Three in the 16-slot layout. Locators inside a checkpoint inherit its protection. |
| Reference counts, free-space leaves, reclamation queue contents and filesystem ID allocation bounds | Two separately located, checksummed copies. |
| Directory, object, extent, protection, snapshot and checksum trees below the partition roots | Two checksummed copies, including stored attributes and type definitions. |
| Rebuildable indexes and caches | Checksum stored metadata. Discard and regenerate a damaged derived copy from verified sources. |
| Inline file bytes | Cover the entire containing metadata block, including inline bytes and padding. |
| External user data | Cover every main and named stream by default. Keep checksums in protected metadata and publish them with the corresponding data under D8 and D12. |

The strongest applicable protection governs a mixed page. Put replicas in separate logical regions and avoid sharing an allocation group where the geometry allows. A third copy of a root cannot reconstruct a missing child. Loss of both copies of a required leaf can still prevent safe use. Copies on one flash device share a controller and may share physical storage.

Assign a fresh volume identity on format. Validate references against that incarnation even when an old block has the expected version and a valid checksum. Adapt transfers to current read, write and discard requirements or refuse unsafe operations. Device preferences cannot change the recorded layout.

**Opting out.** Start with a volume setting for newly written external blocks. Record any intentional absence of coverage in protected metadata. A missing required checksum is an integrity error. A policy change preserves the protection of existing blocks, including those shared with snapshots. Choosing live writes under D12 leaves the checksum policy unchanged.

**32-slot experiment.** For new partitions, try [four checkpoint copies with doubled metadata](../../research/quad-checkpoints.md) wherever all 32 block starts can be spaced at least 1 GiB apart. For N formatted 4 KiB blocks, slot i starts at floor((2i+1)N/64), numbered from zero. This geometry qualifies at 32 GiB per partition. Use four logical rings of eight slots. In ring r, generation g uses slot 8r + (g mod 8). Record all 32 addresses in each VPB. Verify spacing, bounds and exclusion from every other reservation. Keep both retained generations intact until the replacement is safe.

**16-slot baseline.** Keep the existing placement on smaller partitions for comparison. Use four rings with four banks each. For N formatted 4 KiB blocks, start each ring at floor(kN/8) for k in 1, 3, 5, 7. Reserve four consecutive blocks there. For generation g, take positions 3g, 3g+1 and 3g+2. Position i uses ring i mod 4 and bank floor(i/4) mod 4, numbered from zero. Reduce g modulo 16 before placement arithmetic. Never wrap the stored generation.

**Both layouts.** Fix the layout at format time. Never infer it from the device size at mount or silently switch it during repair. Distinguish both versions from the [two-copy prototype](../../research/filesystem-entry-points.md#four-rings-of-four-checkpoint-banks). Validate all reservations against partition geometry. Keep discovery independent of device preferences. Use independent physical failure domains where available.

**Selection.** Preserve the previous generation while publishing its successor. Select the newest independently verifiable eligible generation under the supported fault model. A lone valid successor can outrank multiple predecessors. Reject conflicting valid representations of the same generation and preserve the evidence. Never resolve disagreement by voting. Verify volume incarnation and required descendants before repair. A damaged newer tree cannot silently authorize writable fallback. Old ring entries outside retained history confer no rights. See the [checkpoint fault matrix](../../research/triple-checkpoints.md).

**Limit of the evidence.** Under ordered, durable publication, one copy of an acknowledged generation survives up to three later checkpoint locations erased or returning their previous contents in the four-copy experiment, or two in the baseline. This bound covers checkpoint copies alone. A missing VPB is independent of checkpoint selection. Loss of required descendants can still prevent access. A device that returns an internally consistent earlier history can conceal every trace of a later write. Detecting that case requires evidence outside the affected storage.

Report degraded redundancy separately from uncertainty about which generation governs. Check the expected slots for the next publication. Even one unreadable slot, torn page or missing expected occupant can leave a possible successor unresolved. An unused slot on a freshly formatted volume is normal. Expose uncertainty to callers even when the selected tree is readable. When authority is uncertain, preserve evidence and refuse mutation, including automatic repair.

**Read and repair.** Check the expected volume, logical block identity, role and generation as well as the checksum. A shared block can predate the checkpoint that references it. Use the version expected by its reference. On failure, try the remaining copies. Use a verified match, report degraded protection and restore the damaged copy safely before relying on redundancy again. Keep the surviving copy intact during repair.

Two conflicting copies with valid checksums cannot establish authority by majority. If the required state cannot be established, isolate the affected data and suspend unsafe writes. Apply [05 B1–B2](05-boot-policy.md#b1--trusted-inputs-at-loader-entry) to ambiguous boot and installation records and [07 K7](07-microkernel-and-hal.md#k7--recovery-or-system-stop) when containment fails. An older copy must never restore a former signer's authority over new content, reopen a spent trial or rewind an allocation bound.

### Background scrubbing

Check the VPBs, retained checkpoints and indispensable roots on mount. Scrub allocated metadata incrementally, including cold replicas, retained snapshots, allocator selectors and pending reclamation. Check each physical copy against its expected volume incarnation, role, identity, generation and checksum. Respect older shared versions. Exclude obsolete banks and unallocated blocks from repair. Support verification of checksummed external data without promising reconstruction of a single copy.

Use bounded reads and buffers. Yield to foreground work and required recovery. After detecting damage, promptly check the other copies and related metadata, report degraded protection and prioritize safe repairs. A clean pass must not rewrite healthy blocks. Carry advisory progress in an already scheduled checkpoint when possible. A reset may repeat work. Discard stale progress after a change of volume or incompatible traversal state. Give cold ranges a turn even after repeated short mounts. Never use a cursor as evidence of allocation or integrity.

Before writing, revalidate the verified source and exact target version under exclusion from publication, reclamation and reuse. Keep the surviving copy untouched, write only damaged replicas, establish durability and verify readback before clearing the fault. Revisit a changed target through its current owner. Never repair from ambiguous evidence or on a read-only volume. Fail closed on lost ownership evidence. Distinguish detected, repaired, deferred and unrecoverable damage in the report.

**User data.** If a protected data block fails verification, return an integrity error unless another independently verified copy supplies the exact expected bytes. A checksum detects damage but cannot reconstruct missing content. When enabling coverage on a populated volume, distinguish pending blocks from verified ones. Do not claim full coverage until existing data has been processed. A first checksum records the bytes found at that time. It cannot certify their earlier history.

The storage research covers [space costs and device limitations](../../research/filesystem-formats.md#checksums-and-duplicate-copies) and [AArch64 acceleration](../../research/filesystem-formats.md#aarch64-checksum-options). Checksum placement and encoding, generation validation, scrub scheduling and restart cost remain open.

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 08-A · D1, D3 | Stage B/8, save a source edit and a personal preference, then interrupt the attempted trial before acceptance. | The intact A/7 pair returns with both durable user changes intact. No A/8 or B/7 pairing appears. |
| 08-B · D1 | Make the configuration database unreadable, then repeat with the entire partition unavailable and the installation records on `SYSTEM:` intact. | The first fault leaves the boot record readable. The second still permits discovery and independent verification of recovery. Neither writes to a recovery image. |
| 08-C · D2 | Run both offline builds with only single-stream file support. Measure a small source file’s metadata, I/O and resident memory. | The toolchain and rebuilt loader work without richer object services. Report the cost of the plain file separately. |
| 08-D · D3 | Interrupt a document save after delivery and before the editor receives its result. Restart the driver if safe. | No automatic duplicate write or false success. Only the matching durable receipt confirms this save through a status query. |
| 08-E · D4 | Read the encoded widths of a JPEG and a TIFF with no index. Build an index and search by width. Include a thumbnail of a different width. | Direct reads and search agree on the main images. The original streams remain byte-for-byte identical. |
| 08-F · D4, D10 | Replace the main stream of the same JPEG object while its old reader is running. Change the reader version, drop the index and repeat with the reader unavailable. | Stale results cannot describe the replacement. Stored tags survive. The stream still opens without a reader. |
| 08-G · D4, D6 | Revoke access after indexing a private photograph. Repeat the property query and search with the same caller. | Neither cached values nor search matches reveal the inaccessible content. |
| 08-H · D4–D5 | Copy `TOOLS.ZIP` as bytes, then browse to the embedded image in `DRAW.EXE`. Compare its width and thumbnail with the same JPEG opened directly. | The archive copy is identical. Both image views agree. No package installation, program launch or persistent extraction is required. |
| 08-I · D5 | Replace the archive while a member is open. Include a member name that attempts to leave the view. | The handle still names the original version or fails as stale. No lookup escapes the view. |
| 08-J · D5–D6 | Have a reader attempt to read sibling memory and unrelated files without grants. Fail the JPEG process during inspection. Repeat with an exhausted expansion allowance. | Unauthorized access fails. The failure stays local to the affected view. Ordinary file I/O and ZIP enumeration remain usable within the Executive guarantee. |
| 08-K · D6 | End the caller’s job while a nested read is pending. Keep a second job’s independent grant live. | The Executive survives. No reader can use the expired delegation again. The independent grant still works. |
| 08-L · D4–D6 | Try a supported edit with a live write grant, then revoke it between discovery and use. Try the same edit inside a read-only enclosing view. | The authorized change follows the method’s save rules. Both refusals leave the source unchanged and report no saved edit. |
| 08-M · D7 | Create an empty file and a short source file. Grow past the inline cutoff, fragment the main stream and add a property and a named stream. | Trace bytes and page reads at each step. The plain file requires no optional records. Storage transitions preserve all streams and properties. |
| 08-N · D7–D8 | Retain a snapshot and edit the live file. Cut power before and after each durability boundary. Repeat near capacity and during reclamation. | An acknowledged save survives reset. No selected root mixes old and new data. The snapshot remains readable and no reachable block is reused. |
| 08-O · D8 | Publish B and 8 on separate partitions. Interrupt after each publication and before updating the boot record. | A/7 remains selected if permitted. The newest partition checkpoints alone cannot activate B/8. |
| 08-P · D4, D9 | Remove the JPEG access method. Separately simulate a missing provider for a tiered image. | The local image remains byte-readable. The tiered stream reports unavailability. Neither case runs code named by file contents. |
| 08-Q · D7, D10 | Link and rename X. Save through one name, clone the file and then replace that name with a different object. | Both links see the save. The independent clone has its own ID. Replacement changes only the selected entry. |
| 08-R · D4, D8, D10 | Edit the same archived image differently in two writable branches of S. Restore S, repeat the edit and simulate counter exhaustion. | The snapshot remains unchanged. Equal local counters in distinct histories cannot alias cached properties, virtual streams or stale write handles. |
| 08-S · D8, D10 | Create files in two writable branches, interrupt a range reservation and roll back one branch. | Fresh IDs never collide within the filesystem. Skipping unused numbers is safe. If the durable bound is uncertain, allocation stops. |
| 08-T · D10–D11 | Move a tracked document to a second filesystem. Put a different file at its old path, then make an independent copy of the document. Repeat with an interruption before source retirement. | The moved document retains its UUID. The replacement and independent copy do not inherit it. Ambiguous matches cannot redirect the alias silently. |
| 08-U · D2, D11 | Build system files and temporary outputs with UUID generation disabled. Read their properties and export a tracked document as raw bytes. | Builds and inspection require no UUIDs. A byte-only export gives no assurance of alias continuity. |
| 08-V · D8, D10–D12 | Hold a reader and snapshot at 7. Save new text, thumbnail and title through one of two hard links. Repeat with a document larger than RAM. | One increment publishes all changes. New opens through both names see 8. Old reads stay at 7. IDs and untouched fields survive. Workspace fits the job guarantee. |
| 08-W · D10, D12–D13 | Have two editors read 7 and request writable opens. Retry the second after the first closes successfully. Repeat after rollback to a new history at 7, revocation and counter exhaustion. | Overlapping writers conflict at open. A later save based on 7 cannot overwrite 8. No stale, revoked or wrapped publication succeeds. |
| 08-X · D3, D8, D12 | Abort a draft, fail a staging write and explicitly close, interrupt checkpoint publication and lose a reply after durable commit in separate runs. | A failed draft leaves 7 intact. Recovery sees only complete revisions. A lost reply never triggers an automatic retry. Acknowledged data survives reset. |
| 08-Y · D12–D13 | Compare explicit close, forgotten close on exit and death after commit followed by further edits. Race death against acceptance of explicit close. Repeat with create and truncate. | Only explicit requests publish. Cleanup loses only unpublished edits, leaving no phantom file or accidental truncation. A race resolves at most one publication. A new writer enters only after safe cleanup. |
| 08-Z · D5, D12–D13 | Test read access sharing both, sharing read only and sharing neither. Open a writer before and after each reader through a hard link or projected stream. Repeat with live writes. | Both orders enforce the same compatibility rules. A pinned reader keeps 7 across publication of 8. A reader denying writes prevents publication by a new writer. Neither mode exposes drafts. |
| 08-AA · D8, D14 | Damage one critical copy. Substitute a valid block from another generation. Interrupt repair, then damage every copy in a separate run. | Use only the expected verified version. The surviving copy remains intact. Unrecoverable metadata prevents unsafe use. |
| 08-AB · D3, D8, D14 | Interrupt publication between checkpoint copies. Present two conflicting valid boot records or an old counter bound. | No premature durable acknowledgement. Uncertainty cannot authorize a trial, policy rollback or ID reuse. |
| 08-AC · D7, D12, D14 | On a fresh volume with default settings, corrupt inline data, an external main stream and a named stream independently. Repeat across a save and snapshot. | Detect corruption before returning affected bytes. Each revision uses its own checksums. Never claim repair without a valid source. |
| 08-AD · D12, D14 | Use live writes, explicitly opt out of user data checksums, write new blocks, then restore coverage. Separately remove a required checksum. | Live writes alone retain coverage. Only explicitly exempt external blocks may lack checksums. Metadata, inline bytes and earlier protected revisions stay protected. Report pending coverage during restoration and reject a missing required checksum. |
| 08-AE · D14 | Run the nine-byte check above with acceleration enabled and forced off. Verify metadata and user data blocks, then substitute an IEEE CRC-32 that differs from the expected CRC-32C. Try an unsupported required algorithm in the loader and recovery environment. | Both paths yield `0xe3069283` for the check, accept the valid blocks and reject the substituted checksums. Unsupported formats cause a clear error before use. No reader silently skips verification. |
| 08-AF · D12–D13 | Create a private draft. Delegate a handle with limited rights, release it, then revoke another delegate. Separately let the owner crash. | Neither delegate can publish. Losing their grants leaves the owner’s cursor, draft and lock intact. Owner cleanup discards the unpublished draft under D12. |
| 08-AG · D1–D2, D8, D14 | Reserve paging extents, fill the remaining ordinary space, then page out and back in. Try to snapshot and clone the VM dataset. Separately restore a sibling snapshot taken before the reservation while paging is active, then reboot. | Paging succeeds without a filesystem allocation. The VM snapshot and clone fail. The sibling restore cannot free or reuse live paging blocks. After reboot no previous page is readable as current data. |
| 08-AH · D1, D8, D10 | Snapshot a project with a populated ordinary directory and an empty directory bound to a separate output dataset. Attempt to exclude one ordinary file. Change both trees and restore only the project. | No per-file exclusion takes effect. The ordinary directory returns to its saved contents. The snapshot retains the empty directory. The independent output tree keeps its later changes and the restore grants no access to it. |
| 08-AI · D8, D10, D13 | Hold an output open in an earlier build. Restore and launch a new build, then finish the old save. Repeat without permission to bind new output. | The restored project starts with empty output. The old save reaches only the old directory. With permission denied the build reports unavailable output and leaves the project tree unchanged. |
| 08-AJ · D8–D10 | Restore a project, write output and reopen it. Restore the same snapshot a second time. | The first restore keeps its output across reopen. The second starts empty. Neither changes the other’s files. |
| 08-AK · D8–D9 | Snapshot a project, add a photograph to its external collection and restore with Reconnect. Repeat after revoking the grant and with a replacement collection at the same path. | Browsing never opens the target. The authorized restore sees the added photograph. Neither a revoked grant nor path reuse allows substitution or restores access. |
| 08-AL · D8–D9 | Restore with Detach while the archive and valid grants are available. Inspect the binding, reopen the project and explicitly reconnect. Repeat reconnection without authority. | The reference survives. Inspection and reopen never contact the archive. Only the authorized explicit request binds it. |
| 08-AM · D8–D9 | Retry Create fresh after allocation but before receiving a reply. Repeat with another binding to the same storage in the same project. | The retry finds the first directory with its contents intact. The second binding gets independent empty storage. |
| 08-AN · D8, D10, D13 | Browse a saved project, edit a writable clone and restore the original project. Keep a reader pinned to the pre-restore revision. | The saved root stays read-only. The clone keeps its edits. The restored project gets a fresh history and the reader retains its original view. |
| 08-AO · D8 | Save snapshots of `Projects` and `Dependencies` on one partition. Change both. Restore `Projects` and reset after acknowledgement, before requesting the second restore. | The restored project and newer dependencies survive together. The filesystem initiates no further restore. The application can inspect the versions and decide how to proceed. |
| 08-AP · D12–D13 | Open X/7 through one hard link. Keep an independent reader at 7 and delegate a read on the writable open. Race owner loss with commit acceptance in both orders. Repeat after a successful commit followed by an unsaved truncation. | Loss first preserves 7. A durable commit leaves the delegate at 8 and the independent reader at 7. Both names expose the same published revision. No draft bytes escape. The delegate retains its cursor and cannot publish. |
| 08-AQ · D12–D13 | Delegate read access to a pending create. Revoke the transaction grant before the first publication, recreate the same name and try the old handle. In a separate run revoke just after the first durable commit. | In the first run the name becomes available, no file appears from cleanup and the old handle is stale. In the second run a surviving authorized reader can read the committed file. |
| 08-AR · D12–D13 | Repeat the surviving reader example with default writer sharing and with explicit read-only sharing. Request a second writable open through a hard link before and after the helper closes. | After safe cleanup the default permits another editor while the helper finishes the pinned revision. Explicit denial blocks the new writer until the helper closes. |
| 08-AS · D8, D12 | Cut power before publication, between checkpoint copies and after durability but before reply. Recover with the original save ID. Repeat with no room for the receipt. | Each selected generation publishes both revision and receipt or neither at this boundary. Unresolved storage gives no confirmation. Reservation failure prevents acceptance. |
| 08-AT · D10, D12 | Have two writers separately produce X/8 from X/7 with identical bytes in alternative runs. Advance to X/9, replace the path with Y and restore a snapshot. Query the first ID before and after eviction. | Only the first writer’s own receipt attributes its publication. Restore never reassigns the ID. Expiry alone yields unknown. Neither lookup changes any object. |
| 08-AU · D12 | Query a pending commit, a conclusively rejected request and an expired receipt. Repeat with a guessed ID and no inspection authority. Resubmit a spent ID on the same transaction. | The authorized results are pending, aborted and unknown respectively. Unauthorized queries reveal no existence. No query or duplicate submission publishes a revision. |
| 08-AV · D12–D13 | Lose the worker handling the retirement of transaction 92 just before and just after releasing the lock. Repeat with an unpublished create and with an accepted save. | Both orderings leave no old lock or name reservation after safe reconciliation. No cleanup publishes a draft. A committed save stands. The replacement cannot apply the old notice to its own 92. |
| 08-AW · D8 | Fill a partition, detach a shared snapshot and interrupt each bank and checkpoint write. Hold an old reader, transfer and discard across rotation in separate runs. | No early reuse or double release. With holds drained, reclamation stops without allocating ordinary workspace. A full all-live volume stops with no false promise of free space. |
| 08-AX · D8 | Cross the target and minimum under load. Exhaust essential storage, restart during recovery and repeat on a data volume. | Warnings and guaranteed progress survive pressure. Protect the minimum and cancellation path. Explain the outcome without deleting user data or stopping unrelated work unnecessarily. |
| 08-AY · D8 | Group asynchronous saves with a synchronous request. Inject stale four-slab hints and change discard alignment. | Receipts and durability respect ordering. Hints never authorize reuse. No discard overlaps protected storage. |
| 08-AZ · D2, D8, D14 | Wrap each ring. Interrupt each publication write and each repair. Remove all but one VPB, then remove the last. Repeat with a contradictory placement or changed extent. | Under ordered interruption the old generation survives and the first complete successor is recoverable. A stale bank alone grants no authority. Even without either VPB, locate and validate the rings from geometry. Refuse writes on geometry disagreement. |
| 08-BA · D14 | Scrub cold replicas with foreground publications. Reset before saving progress. Repeat short mounts. | Healthy copies receive no writes. Progress can repeat safely. Bound memory and latency and demonstrate eventual coverage. Count all extra writes. |
| 08-BB · D14 | Damage a leaf replica and two copies of a selector. Interrupt repair. Replace the target while queued. Substitute a foreign format with matching page and generation. | Preserve verified sources. Never overwrite a reused location or accept a foreign copy. Verify repairs and report remaining failures. |
| 08-BC · D14 | Lose both copies of an allocation leaf while all selector copies survive. Repeat with contradictory valid replicas. | Suspend unsafe allocation and preserve evidence. No older checkpoint, automatic repair or majority vote establishes ownership. |
| 08-BD · D8 | Alternate interactive work with a quiet backlog. Withdraw and restore the worker budget. Repeat under low space with a synchronous save. | Shrink, pause without an empty publication, resume and grow within reservations. Release each reference once. Preserve timely synchronization and guaranteed reclamation progress. |
| 08-BE · D2, D8, D14 | Test the 32-slot threshold on either side of 32 GiB. Lose any three checkpoint locations after acknowledgement. Separately lose both copies of an allocator selector. | Require 1 GiB between slot starts. A sole verified checkpoint survives the first case. Refuse allocation in the second. Measure peak writes per address and total host writes. |
| 08-BF · D2, D14 | Reopen both layouts without cached state. Lose both VPBs and all but one current checkpoint copy. Repeat with missing selectors, competing layouts or a conflicting valid VPB. | A sole verified current copy can lead to its tree. Missing required metadata or conflicting evidence prevents automatic repair. Two good VPBs alone cannot supply a checkpoint. |
| 08-BG · D2, D14 | Interrupt each VPB close update. Corrupt the write guide, advance the rings and damage one successor slot in separate runs. | The guide and close records fail independently. Only two matches report a clean close for that checkpoint. Discovery and checks for a possible successor always run. |
| 08-BH · D8, D13 | Pin revision 7, publish 8, delete the snapshot of 7 and rotate both checkpoints. Reach the last reference to 7’s extent map. Queue unrelated releases behind it. | Unrelated work progresses. The original reader can still read every old block. Defer the last drop until the pin ends. An outstanding read still excludes reuse after close. |
| 08-BI · D2, D8 | Race discard against a VM reservation on the same eligible range. Interrupt each reservation copy, then restore a sibling during paging and reboot during a slot write. | Only one range claim can win. A partial publication cannot grant paging access. A durable reservation survives restore and reboot. No old grant or slot contents carry into the new boot. |
| 08-BJ · D8, D13 | Fill the deferred release budget with distinct revisions. Share one pin, attempt a new one, close all readers and restart during cleanup. | Shared readers consume no new deferred slot. Refuse a new distinct pin at the limit. Preserve unreleased work through restart. Release each reference once without blocking unrelated work. |
| 08-BK · D8 | Fill the root queue. Defer the first root and walk a wide tree behind it. Interrupt the walk at every level and lose the file service during a pending discard. | The reserved traversal path permits progress. Resume at the saved child without repeating drops. No outstanding discard can affect a new owner. |
| 08-BL · D8 | Exhaust the pin budget with ample disk space. Close readers in a burst while another job requests a synchronous save. | Prioritize eligible deferred releases, coalesce them within the available budget and honor the save promptly. Existing pins stay valid. |
| 08-BM · D6, D8 | Use one job’s last revision pin through nested access methods. Request another distinct pin through a different worker. Repeat with another job. | The first job cannot bypass its limit. The second has its own allowance subject to partition capacity. No ordinary request consumes the essential reserve. |
| 08-BN · D6, D8 | Fill ordinary capacity with many jobs. Try to share an essential-only pin, then end the essential operation. | The ordinary share requires ordinary capacity. The protected capacity remains available for authorized work. Delegating an existing ordinary open keeps its original charge. |
| 08-BO · D8 | Fill every ordinary and protected slot with a deferred release. Close the last readers and interrupt publication of the first eligible protected release. | Cleanup can start with zero spare pins. After restart the obligation is still pending or durably settled exactly once. Reusing the slot leaves the underlying blocks subject to the full reuse test. |
| 08-BP · D2, D8, D13–D14 | Run the 40–46 sequence above on both layouts. Request the same block for swap at each step. Keep the viewer open through 43 and delay its final read past close. At each allocation change and replica write, try interruption before, during and after the write. Restore a sibling taken before 46, write a page and reboot. | No reachable block changes owner. A partial publication never authorizes early reuse or paging. On each restart check the retained roots and reservation independently. A fresh pager cannot read the previous boot’s page as valid. Uncertain authority precludes mutation. |
| 08-BQ · D8 | Add several references to a nearly full counter in one publication. Retry after a durable drop. | An excess increment leaves all owners unchanged. A change that fits succeeds. |
| 08-BR · D8 | Delete a file whose directory and contents remain in a snapshot. Try with just enough workspace and then with room for all permanent metadata too. | Refuse the first deletion intact. The second can remove the name while retaining every shared block. Both leave the recovery minimum available. |
