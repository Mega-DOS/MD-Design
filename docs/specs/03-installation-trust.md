# 03 · Installation trust

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 05 Boot policy

A workstation runs system A with machine checkpoint 7. It accepts policies 2 and 3 from offline media, then fails its first boot of system B. Keep policy 3 for new software and boot the working A/7 pair. Even an advisory identifying A as compromised cannot take it away from the owner. See [ADR 0005 · The owner controls installed software](../adr/0005-owner-control-of-installed-software.md).

**Must** identifies a requirement. Proposed procedures and examples explain possible implementations. See the [glossary](../../GLOSSARY.md) and [02 · Reference machine](02-reference-machine.md).

## T1 · What belongs to an installation

A fresh installation establishes an identity, the chosen distribution’s initial trust policy and release or developer status. Trust the platform and firmware during firmware-controlled boot and the running disk loader for this design phase. State any verification before entry separately. [02 M4](02-reference-machine.md#m4--from-disk-loader-to-independent-operation) defines when Mega-DOS must enforce device isolation itself. The reference installation registers its loader under [02 M2](02-reference-machine.md#m2--x86-64-reference-configuration). Platform key enrollment remains separate work.

| State | Survives system rollback | Authority |
| --- | --- | --- |
| Installation identity and permanent developer designation | Yes | Installation and explicit developer conversion |
| Current distribution root policy and authority to sign new software | Yes | Verified policy transitions under T3 |
| Evidence identifying installed software and its original authorization | Yes, with each retained copy | Established when the installation verifies the exact contents and their purpose |
| Accepted and pending system and state pairs, trial status | Stable boot record governs selection | Trusted update, loader and health services within their respective roles |
| System software and matching machine state | Revert together as an accepted pair | Authorized system snapshot and compatible state checkpoint |
| Documents and personal preferences | Keep the latest user data | Ordinary user access controls |

Installation services keep protected records in a separate subvolume on `SYSTEM:` outside the snapshots that rollback can select. They must be readable without `CONFIG:`. Keep the installation binding, policy history and evidence for retained images independent of the running image's own trust store. Neither a machine nor a personal trust store may override the distribution's rules for admitting new core software.

Where the platform offers a rollback-resistant record outside the disk, use it to detect a stale installation identity, developer designation or trust policy. A disk-only installation cannot guarantee detection of a complete restoration of old disk contents. Disclose that limitation.

### Installing alongside other systems

Preserve existing EFI boot options and their relative order. Let the owner choose whether Mega-DOS becomes the default. On a shared ESP leave any existing `\EFI\BOOT\BOOTX64.EFI` intact. Keep the vendor loader and the [dedicated disk fallback](05-boot-policy.md#b1--trusted-inputs-at-loader-entry) separate from other systems’ files.

**Clean installation exception.** If the owner has chosen to erase the disk or disks and the installer can establish that no other OS remains, it may silently remove stale OS boot options for the erased installations. This permission includes other vendors’ obsolete entries. It grants no additional authority to erase storage.

Before the wipe record which boot options refer to which partitions and loader paths. After the wipe check the actual result and recheck each option against that inventory. Remove only references conclusively tied to erased targets, including their obsolete positions in `BootOrder`. An option number, a display label or a temporarily absent drive cannot establish that a target was erased. Preserve uncertain entries, network boot, removable media, firmware tools, diagnostics and unrelated variables. If another OS could remain, follow the normal preservation rule.

**Interruption.** Verify the new loader on disk before registering its option. Establish and verify the option before selecting it. Preserve the order of surviving entries when updating `BootOrder`. Detach stale references before deleting their targets. Recheck the current state after interruption. File writes and multiple [UEFI variable writes](https://uefi.org/specs/UEFI/2.11/08_Services_Runtime_Services.html#variable-services) cannot be treated as one transaction.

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

**Installed software.** When admitting a system or recovery image, record its exact contents, authorized combinations and purpose in protected installation records. Verify the bytes against that evidence on use. Keep the evidence across policy changes, repairs and rollback for as long as the copy is retained. A revoked signing key cannot vouch for a new artifact. Its loss of authority cannot invalidate an installed copy, even if an advisory names that very copy.

**Advisories.** Tell the owner what is affected, what could go wrong and what remedies are available. The publisher may end support and stop offering the affected version. Receiving an advisory, declining a fix or losing contact with the publisher must never change what runs. A warning must not require acknowledgement for boot, continued use, rollback or recovery. Apply this rule to personal and machine software as well as the core.

**New software.** Only the selected distribution can authorize new release and recovery content for this installation. Use separate signing roles for system releases, recovery and advisories under a long-lived distribution root trusted by the loader. Keep the root offline during routine releases. Routine role changes leave the loader in place. An advisory cannot authorize a policy change. A package cannot establish its own authority merely by including keys.

**Planned rotation.** Apply [the root continuity checks](https://theupdateframework.github.io/specification/latest/#update-root) in order, validating each successor under both outgoing and incoming signing rules. Once the installation has authenticated a key revocation, reject new content relying on that key alone. Booting an older system cannot restore that authority. Normal rotation requires no owner key management.

For each step, preserve the accepted workstation and establish two verified recovery copies usable on either side of the transition under [T6](#t6--independent-recovery). Commit that step durably before taking the next. If a later step fails, report partial progress and keep the last established policy. If the outcome of a write is uncertain, follow [05 B1](05-boot-policy.md#b1--trusted-inputs-at-loader-entry).

| Starting policy | Offline input | Required result |
| --- | --- | --- |
| 1 | Authorized transitions 1 → 2 and 2 → 3, then permitted repair content under 3 | Verify both transitions in order, then the content. |
| 1 | Only policy 3 and a package signed under 3 | Refuse the unsupported change and retain 1. |
| 1 | Valid transition to 2, followed by an unauthorized change to 3 | Retain committed policy 2. Decline the package requiring 3. |
| 3 | Old root 1 and new content relying solely on a former signer | Keep 3. Decline the new content. |
| 3 | Installed A/7, withdrawn from distribution and signed by that same former signer | Keep 3. Verify A/7 against its installation evidence, warn and allow use. |

Trust record encoding, algorithms, thresholds and initial provisioning remain open. Report only protections the platform can enforce. An offline installation cannot know about changes it has never received.

## T4 · Scope of trust

The immutable release core extends through trusted system services. It covers the loader, kernel, HAL, required drivers and libraries, policy enforcement, essential services, built-in DOS interpreter, update tools and recovery. In ordinary operation only a verified distribution update may replace those components. Local compilation, successful tests or administrator approval alone cannot change them.

Release immutability governs replacement authority. [06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) separately determines which programs require restricted C. Applying extra build checks to a user program confers no privilege or trust.

- Owners may choose a different everyday shell, desktop, compiler or application library. Preserve protected copies. Independently installed peripheral drivers require isolation and a recovery path that works without them.
- Trust a native storage driver with all media exposed by its assigned controller, including system, user and recovery partitions on that controller. Require that scope of trust before granting raw command submission. Ring 3 isolation still applies on x86-64. File and volume clients receive only their own grants. [ADR 0007](../adr/0007-hardware-enforced-grants.md) separates this trust from permission to DMA outside granted buffers.
- Only the chosen distribution may authorize an exact trusted device and driver combination for DMA without hardware isolation. Verify the installed authorization and actual pairing on every boot. A later advisory or signing change cannot remove that approval. A replacement driver receives no inherited exception. Disclose reduced protection. Enforce [requirement M5](02-reference-machine.md#m5--devices-and-dma).
- Compile the unrestricted machine monitor and its entry points out of consumer releases, including those with reduced protection. Provide read-only system inspection through authorized services. Inspection must reveal no usable capabilities or private contents.
- A developer build may include the [machine monitor](07-microkernel-and-hal.md#machine-monitor). The temporary Stage 0 image always arms it. Installed developer builds require an explicit choice at boot. Developer installation status alone cannot arm it. While armed, give control of the designated developer console only to someone trusted with the entire machine. The same rule applies to the host end of a guest console. An ordinary stream grant conveys no monitor authority.
- The long-term developer VM must have separate storage. The host enforces explicit grants for directories, services and devices. Default shared access to read-only and require separate permission for writes or control. Convey no host credentials by default. A saved guest cannot revive expired host grants.

## T5 · Trust during activation

Use a stable boot record on `CONFIG:` outside the checkpoints it selects. It identifies the accepted and pending pairs independently of the configuration database schema. Check new software at admission and verify installed contents at each boot under T3. A boot record alone can never authorize an image.

**Worked example.** The stable loader initially selects snapshot A on `SYSTEM:` with checkpoint 7 on `CONFIG:`. The updater stages B on the same system partition and prepares 8 from a copy of 7. A compatible update can reuse a checkpoint. The stable disk loader remains in place for ordinary system updates.

| Event | Required result |
| --- | --- |
| Staging or migration fails before activation | Preserve the last working pair. Never start a mixture of A and B. |
| The loader rejects B before handoff | Immediately try the latest intact, compatible accepted pair with its own manifest. If none works, enter independent recovery. |
| A trial begins | Preserve the accepted pair. Before transferring control, durably record the attempt or skip the trial if that cannot be done. |
| Power fails after the attempt but before acceptance | On the very next boot use the latest usable accepted pair. Never automatically retry B. |
| The health service confirms B | Keep A/7 as the fallback through machine migration and mandatory service checks. |
| The health service accepts B/8 | Make the pair the default only when acceptance is durable. |
| A failure requires fallback after the distribution withdraws A | Boot intact A/7, explain the risk and offer any available fix. |

Under [05 B4](05-boot-policy.md#b4--confirm-only-the-running-attempt), confirm the immutable core using the expected release, independent system storage access and the protected DOS interpreter’s ability to launch programs. Accept the pair separately after required machine migrations and service checks succeed. Both decisions precede the user session. A failed replacement shell or desktop alone must not invalidate an otherwise healthy trial.

After rollback, report the incomplete update and preserve the latest `USER:` files and preferences. Automatic rollback is required with or without watchdog hardware. A complete freeze may require a manual reset where the hardware cannot reset itself.

## T6 · Independent recovery

Keep two independently verified, immutable, stateless local recovery images. Release engineering must boot and qualify the exact images before distribution. Consumer machines verify them without a qualification boot. Store all machine-specific records outside both images.

**Rotation example.** Verify that the loader can authenticate both recovery copies even without installation records. If a planned change from 1 to 2 needs a replacement, prepare a whole image authorized under both policies. Replace the inactive copy, verify it from disk and durably record its identity before switching preference atomically. Keep the other usable throughout. Repeat for the second location if needed. Only commit 2 once both copies work across the boundary. Repeat for 2 → 3. A replacement valid only under 3 cannot bridge 1 → 2. Defer a planned step that lacks coverage. Leave the working system and existing recovery paths available.

**Repair and installation.** Use the [same environment](05-boot-policy.md#b6--independent-recovery) for local recovery and installation media. Repair preserves the established identity, publisher, mode, policy and user data. If continuity cannot be established, report what was lost. The owner can explicitly choose a fresh installation and reconnect an intact `USER:` volume under the new machine's access rules.

Recovery can install a minimal working DOS system offline from its own files. Use distinct recovery and system manifests for the shared binaries. Permission to boot recovery alone cannot authorize a new system installation. A full installation may obtain additional components and updates from media or the network. The [P1 workstation](02-reference-machine.md#p1--two-workloads-to-demonstrate) still has to rebuild and boot itself twice offline. The minimal installation need not include the development tools.

## Acceptance cases

Record the installation identity, mode, active trust version, selected system and state pair, and recovery outcome before and after each event. Keep private data and signing secrets out of evidence.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 03-A · T1–T2 | Convert one installation. Reinstall ordinary software over it and then perform a separate clean installation. | Conversion persists across repair. Only the fresh installation has a new identity and can regain release status. |
| 03-B · T1–T2 | Restore a pre-conversion disk backup on machines with and without independent history. | The protected machine rejects the stale release claim. The disk-only profile discloses its limitation. |
| 03-C · T3 | Interrupt each policy write offline. Try a foreign publisher, a missing intermediate step and a corrupt 3 after committing 2. | Reject unsupported changes. Keep 2 after a failed successor. During ambiguity follow 05 B1. |
| 03-D · T4 | Compare release and developer build inputs, link maps and packaged components. Run DOS inspection in the release. | Monitor implementation and entry points are absent from the release. Inspection still reports resource use without transferring rights. |
| 03-E · T4 | Replace an approved storage driver with a different build and remove hardware isolation. Roll back to a release with no exception. | Keep DMA disabled in both cases. Writable state cannot carry approval from one release to another. |
| 03-F · T3, T5–T6 | Corrupt a staged B module. Repeat after an advisory names installed A as compromised and the distribution ends support and downloads. Decline the fix. | B never starts. A/7 remains bootable offline in both runs. The warning requires no response. |
| 03-G · T5 | Interrupt the trial before and during system confirmation and pair acceptance. Repeat with a failed optional shell and a failed program launcher separately. | Only durable acceptance selects B with 8. A failed launcher prevents confirmation. Failure of the optional shell alone cannot prevent confirmation. An attempt interrupted before acceptance falls back immediately. |
| 03-H · T3, T6 | Retire the signer of both installed recovery images. Offer a new image relying only on that signer, foreign media and a properly authorized repair. | Both installed copies still work. Reject the first two offers. Preserve user data and current policy through repair. |
| 03-I · T4 | As later VM work, restore a guest snapshot after its host job has ended. | Old handles grant no fresh access. Data already copied into the guest may remain. The host retains release status. |
| 03-J · T3–T4 | Deliver an urgent advisory about an installed application and a required driver with an approved DMA pairing. Retire their signer. Restart both offline and then substitute a different driver. | No lost functions, permissions or startup path for the installed software. The substitution cannot use the old approval. |
| 03-K · T3, T6 | Offer only a policy 3 recovery image for a step that needs overlapping authorization at 2. Then supply the missing overlap and repeat. | Defer the uncovered step. With overlap, verify two usable copies at every commit and retain the working workstation. |
| 03-L · T1 | Install beside another OS on a shared ESP, first as default and then as a secondary choice. Repeat after an authorized complete wipe, and with an ambiguous second drive. Interrupt each change of firmware state. | Preserve the shared fallback and existing relative order. Only a confirmed clean install permits silent removal of entries proven stale. Uncertain and unrelated entries survive. Repair can resume from the observed state. |
