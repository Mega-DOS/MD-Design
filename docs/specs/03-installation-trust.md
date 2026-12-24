# 03 · Installation trust

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 05 Boot policy

A machine can go offline under distribution policy 1, receive a verified update under policy 3, then fail its first boot. It must retain policy 3 even if it returns to earlier system software. If that software is now revoked, the machine must take a permitted recovery path.

**Must** identifies a requirement. Proposed procedures and examples explain possible implementations. See the [glossary](../../GLOSSARY.md) and [02 · Reference machine](02-reference-machine.md).

## T1 · What belongs to an installation

A fresh installation establishes an identity, the chosen distribution’s initial trust policy and release or developer status. Treat the running disk loader as trusted for this design phase. State any earlier verification separately. Platform key enrollment and the mechanism for selecting a working loader are deferred.

| State | Survives system rollback | Authority |
| --- | --- | --- |
| Installation identity and permanent developer designation | Yes | Installation and explicit developer conversion |
| Current distribution root policy and known revocations | Yes | Verified policy transitions under T3 |
| Accepted and pending system and state pairs, trial status | Stable boot record governs selection | Trusted update, loader and health services within their respective roles |
| System software and matching machine state | Revert together when permitted | Authorized system snapshot and compatible state checkpoint |
| Documents and personal preferences | Keep the latest user data | Ordinary user access controls |

Keep the trust history independent of the system and state snapshots it governs. Where the platform offers a rollback-resistant record outside the disk, use it to detect a stale installation identity, developer designation or trust policy. A disk-only installation cannot guarantee detection of a complete restoration of old disk contents. Disclose that limitation.

## T2 · Release and developer status

| Starting state | Event | Required result |
| --- | --- | --- |
| Release | Normal update, failed trial, rollback or recovery | Retain release status, publisher and identity. |
| Release | Owner explicitly chooses irreversible conversion to run a developer build | Permanently mark this installation as developer before allowing developer authority. |
| Developer | Reboot, install release binaries, update, roll back or repair | Retain developer status. Restoring ordinary software cannot restore release status. |
| Either | Erase the installation and independently verify a fresh release installation | Establish a new identity. The machine itself remains eligible for release use. |
| Release host | Create or discard a separate developer VM | Keep host status unchanged. The guest has its own installation identity. |

A release can run with reduced hardware protection. Identify the missing protection and its effect. Missing hardware never grants developer authority. If an interrupted conversion leaves status uncertain, do not claim verified release status or grant unrestricted access on the strength of ambiguous state.

An owner may build and boot a locally modified core on a developer installation. Building it alone cannot convert an installation. Neither the local build nor the conversion gives the owner authority to issue trusted distribution updates.

## T3 · Publisher authority and verified rotation

Only the distribution selected at installation can authorize the immutable core, its updates and recovery. Require authenticated root policy continuity through normal updates, rollback and offline repair. A replacement root must be authorized under the currently trusted policy. A package cannot establish its own authority merely by including keys. Normal rotation must require no owner key management.

The installation must retain the latest accepted policy and known revocations when switching system snapshots. Verification must cover the actual kernel, startup modules and permitted combinations in their release manifest. The boot configuration can identify candidates but cannot grant publishing authority. Independent recovery verification must work without trusting files in a failed system snapshot.

**Proposed rotation procedure.** Follow [The Update Framework’s root update procedure](https://theupdateframework.github.io/specification/latest/#update-root) for continuity between policies. Version and verify each successor in order under both the current and incoming signing rules. Stage and durably commit each complete transition. On interruption resume at the last valid committed policy. Give release and recovery signing distinct roles under the chosen distribution.

| Starting policy | What the offline medium supplies | Expected decision under the proposal |
| --- | --- | --- |
| 1 | Authorized transitions 1 → 2 and 2 → 3, then permitted repair content under 3 | Verify both transitions in order, then the content. |
| 1 | Only policy 3 and a package signed under 3 | Refuse the unsupported change and retain 1. |
| 1 | Valid transition to 2, followed by an unauthorized change to 3 | Retain committed policy 2. Decline the package requiring 3. |
| 3 | Old root 1 with a previously accepted image now revoked | Keep 3. Reject the revoked image. |
| 3 | Valid current authorization for an older, still permitted system | Permit that system as a fallback if its state checkpoint is compatible. |

The precise trust record encoding, algorithms, thresholds and root provisioning procedure belong to the detailed boot and installation design. Record only protections the platform can enforce. An offline machine applies revocations it has actually received and authenticated.

## T4 · Scope of trust

The immutable release core extends through trusted system services. It covers the loader, kernel, HAL, required drivers and libraries, policy enforcement, essential services, built-in DOS interpreter, update tools and recovery. In ordinary operation only a verified distribution update may replace those components. Local compilation, successful tests or administrator approval alone cannot change them.

Release immutability governs replacement authority. [06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) separately determines which programs require restricted C. Applying extra build checks to a user program confers no privilege or trust.

- Owners may choose a different everyday shell, desktop, compiler or application library. Preserve protected copies. Independently installed peripheral drivers require isolation and a recovery path that works without them.
- Only the chosen distribution may authorize an exact trusted device and driver combination for DMA without hardware isolation. Check the selected release’s authorization and current policy on every boot. A replacement driver receives no inherited exception. Disclose reduced protection. Enforce [requirement M5](02-reference-machine.md).
- Compile the unrestricted machine monitor and its entry points out of consumer releases, including those with reduced protection. Provide read-only system inspection through authorized services. Inspection must reveal no usable capabilities or private contents.
- A developer build may include the monitor. The long-term developer VM must have separate storage. The host enforces explicit grants for directories, services and devices. Default shared access to read-only and require separate permission for writes or control. Convey no host credentials by default. A saved guest cannot revive expired host grants.

## T5 · Trust during activation

Use a stable boot record on `CONFIG:` outside the checkpoints it selects. It identifies the accepted and pending pairs independently of the configuration database schema. Verify a release before activation and check it against current trust policy at every boot. A boot record alone can never authorize an image.

**Worked example.** The stable loader initially selects snapshot A on `SYSTEM:` with checkpoint 7 on `CONFIG:`. The updater stages B on the same system partition and prepares 8 from a copy of 7. A compatible update can reuse a checkpoint. The stable disk loader remains in place for ordinary system updates.

| Event | Required result |
| --- | --- |
| Staging or migration fails before activation | Preserve the last complete permitted pair. Never start a mixture of A and B. |
| The loader rejects B before handoff | Immediately try the latest accepted pair still permitted by policy with its own manifest. If none works, enter independent recovery. |
| A trial begins | Preserve the accepted pair. Before transferring control, durably record the attempt or skip the trial if that cannot be done. |
| Power fails after the attempt but before acceptance | On the very next boot use the latest accepted pair still permitted by policy. Never automatically retry B. |
| The health service confirms B | Keep A/7 as the fallback through machine migration and mandatory service checks. |
| The health service accepts B/8 | Make the pair the default only when acceptance is durable. |
| A failure requires fallback but A has been revoked | Use another accepted pair that policy permits if one exists. Otherwise start independent recovery. |

Under [05 B4](05-boot-policy.md#b4--confirm-only-the-running-attempt), confirm the immutable core using the expected release, independent system storage access and the protected DOS interpreter’s ability to launch programs. Accept the pair separately after required machine migrations and service checks succeed. Both decisions precede the user session. A failed replacement shell or desktop alone must not invalidate an otherwise healthy trial.

After rollback, report the incomplete update and preserve the latest `USER:` files and preferences. Automatic rollback is required with or without watchdog hardware. A complete freeze may require a manual reset where the hardware cannot reset itself.

## T6 · Independent recovery

Maintain two independently verified local recovery images. Write and verify a replacement in the inactive location, switch the preferred image atomically and retain a permitted fallback. Release engineering must boot and qualify the exact recovery image before distribution. Do not impose a qualification boot on each consumer machine.

When no permitted working system pair remains, start independent recovery. If the preferred copy fails, try the other permitted copy. If neither is usable, report the failure and refuse unverified execution. Repair from local storage or prompt for removable media when no usable local package remains. Apply T3 to both sources without network access. Preserve user files, publisher, identity and developer status during repair.

**Proposed update safeguard.** Before activating a planned trust change, establish a recovery path valid under the new policy. Exercise this with both a revoked release and a revoked old recovery image. Use the recovery procedure in [05 B6](05-boot-policy.md#b6--independent-recovery) and the durable publication rules in 08.

## Acceptance cases

Record the installation identity, mode, active trust version, selected system and state pair, and recovery outcome before and after each event. Keep private data and signing secrets out of evidence.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 03-A · T1–T2 | Convert one installation. Reinstall ordinary software over it and then perform a separate clean installation. | Conversion persists across repair. Only the fresh installation has a new identity and can regain release status. |
| 03-B · T1–T2 | Restore a pre-conversion disk backup on machines with and without independent history. | The protected machine rejects the stale release claim. The disk-only profile discloses its limitation. |
| 03-C · T3 | Exercise every rotation example offline. Interrupt each policy write. Offer a package from another distribution. | Resume at a complete authenticated policy. Reject unsupported changes and foreign content. |
| 03-D · T4 | Compare release and developer build inputs, link maps and packaged components. Run DOS inspection in the release. | Monitor implementation and entry points are absent from the release. Inspection still reports resource use without transferring rights. |
| 03-E · T4 | Replace an approved storage driver with a different build and remove hardware isolation. Roll back to a release with no exception. | Keep DMA disabled in both cases. Writable state cannot carry approval from one release to another. |
| 03-F · T3, T5–T6 | Corrupt a staged module before handoff. Repeat after a verified rotation revokes A and leaves no other permitted release. | B never starts. The first run starts A with 7. The second retains the new policy and starts independent recovery. |
| 03-G · T5 | Interrupt the trial before and during system confirmation and pair acceptance. Repeat with a failed optional shell and a failed program launcher separately. | Only durable acceptance selects B with 8. A failed launcher prevents confirmation. Failure of the optional shell alone cannot prevent confirmation. An attempt interrupted before acceptance falls back immediately. |
| 03-H · T3, T6 | Disconnect the network. Offer a revoked package, a foreign package and a permitted repair. Interrupt repair and each recovery-image switch. | Reject unauthorized media. A complete, permitted recovery copy can resume repair with user data and current policy intact. |
| 03-I · T4 | As later VM work, restore a guest snapshot after its host job has ended. | Old handles grant no fresh access. Data already copied into the guest may remain. The host retains release status. |
