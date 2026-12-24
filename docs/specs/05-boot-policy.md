# 05 · Boot policy

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [02 Reference machine](02-reference-machine.md) and [03 Installation trust](03-installation-trust.md) · Informs 07 and 08

An update has staged system B with checkpoint 8. If B starts but migration of 8 fails, A/7 remains the accepted pair. Return to A/7 even if the publisher has withdrawn A. Preserve the latest user data. If no accepted pair works, use verified recovery. See [ADR 0005 · The owner controls installed software](../adr/0005-owner-control-of-installed-software.md).

**Must** identifies an invariant. The state names, attempt numbers and recording procedure below are proposed for the first implementation. [04 Execution ABI](04-execution-abi.md) describes the resulting handoff. See the [glossary](../../GLOSSARY.md) for the distinction between a boot record and a release manifest.

## B1 · Trusted inputs at loader entry

Begin with the running disk loader. Trust firmware-controlled boot under [02 M4](02-reference-machine.md#m4--from-disk-loader-to-independent-operation). State independently whether the platform verified the loader. On the reference PC the named firmware option selects the loader. The loader selects the system and state pair from the disk. Keep trial accounting in the boot record even if the firmware variables change. Platform key enrollment and exceptional replacement of an installed release loader are separate work. The stable loader must reach retained boot pairs and both recovery images across configuration migrations. Its long-lived distribution root must allow independent verification of recovery even after loss of the installation records.

| Input | What it may decide | What it cannot authorize |
| --- | --- | --- |
| Platform configuration, on the ESP for UEFI | Where to find installation records, system storage and both local recovery copies | A publisher change, developer conversion or executable code |
| Protected installation records on `SYSTEM:` | Identity, mode, publisher, installed image evidence and authority for new software | Reversing a developer designation or treating a restored system checkpoint as current policy |
| Stable boot record on `CONFIG:` | Accepted boot pair, pending pair, trial progress and which update is being attempted | Combining images and checkpoints from unrelated transactions |
| Release manifest on `SYSTEM:` | Authenticated component identities, allowed combinations, hardware matches, dependencies and state compatibility | Trust in a different installation or a grant inferred from device discovery |
| Recovery manifest and independent loader trust | Which exact recovery environment can run | Authority to install a system from those files without its separate system manifest |
| Recovery preference and attempt records | Which local copy to try first | Permission to execute a copy or exclude the other one |

**Before loader entry.** On a dedicated Mega-DOS disk also install the x64 [default boot file](https://uefi.org/specs/UEFI/2.11/13_Protocols_Media_Access.html#directory-structure) at `\EFI\BOOT\BOOTX64.EFI`. Keep it usable independently of the named firmware entry. Apply the same installation, trust and recovery rules on both routes. Respect the [shared ESP rule](03-installation-trust.md#installing-alongside-other-systems). Firmware may start another working option first. External recovery media must offer to restore the named entry for an identified installation without reinstalling the OS or resetting its trial state.

The boot record must remain readable without opening the configuration database. Locate recovery independently of both that record and the active system. For normal boot and repair, bind all selections to the same installation. Treat malformed configuration and unknown mandatory versions as unusable. Keep parsing and I/O bounded.

**After interruption.** Distinguish a lost boot choice from a lost installation. Never reconstruct missing trust from a candidate's own claims, a support notice or an older checkpoint. Apply the disk-only limits in [03 T1](03-installation-trust.md#t1--what-belongs-to-an-installation).

| Evidence the loader can establish | Action |
| --- | --- |
| Current installation trust, unreadable or ambiguous boot record | Enter verified recovery. Preserve the installation and trial history. |
| Known identity, publisher and mode, but a policy write left two or more credible outcomes | Enter restricted recovery only with an image verified under **every** credible outcome. If none qualifies, report the conflict and stop. |
| Installation continuity lost, independent loader trust survives | Offer independently authenticated recovery for rescue or an explicit fresh installation. Honor surviving evidence about signing authority for new content. Never silently change mode or claim continuity. |
| No independently verifiable recovery path when needed | Stop with a diagnostic. Require independently trusted installation media. |

In restricted recovery, allow diagnostics, owner-authorized data rescue and reconciliation from authoritative records. Until the committed policy is established, withhold ordinary boot, trials and changes that depend on the disputed authority. Never pick a policy by preference, copy count or convenience. A missing record cannot authorize a new key. If all newer evidence is lost, the loader cannot detect an unseen key change.

## B2 · Stage and arm one trial

The update service verifies authorization, contents, available space, loader compatibility and a viable independent recovery path before activation. Keep A/7 intact. Stage B and make a working copy of 7 for checkpoint 8. Finish any migrations that require B before accepting B/8. One unchanged, compatible checkpoint may serve both systems if trial writes cannot damage the accepted view. Keep `USER:` outside this operation.

**Proposed record.** Store a generation, the installation reference, the accepted pair if one exists, an optional pending pair, an attempt number and a phase. A fresh installation or repair can start without a working pair. In that case the fallback is recovery. Keep this protected file on `CONFIG:` outside the state it governs. Installation services own its format and transitions. Use the [ordinary durable file operations of 08](08-disk-and-recovery.md#d12--atomic-saves-by-default). A boot record generation is independent of the partition checkpoint number. Other writes can advance the partition while this file is unchanged.

| Phase read at entry | Loader decision | State that must survive reset |
| --- | --- | --- |
| Accepted | Validate the accepted pair. No routine loader write. | Same accepted pair |
| Ready | Consume this pending attempt durably before trying the candidate. Only the loader invocation that completes this transition may try it. | Attempted, with the old accepted pair intact |
| Attempted | A previous invocation spent the attempt. Skip the pending pair and select a verified fallback immediately. | Pending pair remains ineligible, even if cleanup fails |
| System confirmed | The candidate core started but the pair has yet to pass machine checks. Select a verified fallback. | Preserve the result for diagnosis. The attempt remains spent. |
| Invalid or ambiguous | Reject the record. Use independently verified recovery. | No guessed pairing or confirmation |

**Example.** In v1 the attempt number is the reserved generation of the Attempted record. Use a monotonically increasing 64-bit sequence for the installation, with no wrap or reuse. Preserve its high-water mark across repair. If uniqueness cannot be established, decline activation.

| Boot record generation | Phase | Accepted pair | Pending | If reset here |
| --- | --- | --- | --- | --- |
| 39 | Accepted | A/7 | None | Verify and boot A/7 |
| 40 | Ready | A/7 | B/8, attempt 41 | Try to persist generation 41 |
| 41 | Attempted | A/7 | B/8, attempt 41 | Skip B/8, even before the first kernel instruction |
| 42 | System confirmed | A/7 | B/8, attempt 41 | B started. Use verified A/7 or recovery. |
| 43 | Accepted | B/8 | None | Verify and boot B/8 |

**Boot I/O requirement.** In addition to reads, a trial needs a bounded file update to mark the exact ready generation and attempt as spent. Require durable completion on the actual storage path. A successful buffered write alone is insufficient. Compare the expected generation and installation before changing the record. Never edit the active system snapshot or general configuration database from the loader.

If the mark fails or its durability is uncertain, do not enter B. Reconcile storage before further writes. Only an authoritative current Ready record permits the transition. A retained 40 says nothing about whether 41 was lost. A recovered Attempted record consumes the attempt even if the kernel never ran. A read-only boot path supports accepted startup and recovery, but cannot start a trial.

**Replay 40 and 41.** If a surviving current partition checkpoint selects the file at 41, skip B even if all copies of the previous checkpoint still expose 40. If the selected record is unreadable or valid copies of the same generation disagree, preserve the evidence and follow B1. Never substitute the file from an older tree.

If the file reads Ready 40 but even one damaged slot leaves a possible successor unresolved under [08 D14](08-disk-and-recovery.md#d14--checksums-and-redundant-metadata), decline the trial and follow B1. This can send a machine to recovery even if power failed during the first write and B never ran. A VPB close record cannot clear the uncertainty. If the medium returns exactly the pre-attempt history, the disk-only loader cannot distinguish those bytes from a reset before the mark. See the [worked cases](../../research/checkpoint-freshness.md#replaying-the-boot-decision) for [issue #8](https://github.com/Mega-DOS/MD-Design/issues/8).

[U-Boot’s boot counter](https://docs.u-boot.org/en/latest/api/bootcount.html) illustrates limiting persistent writes to update periods. Mega-DOS permits just one attempted trial. Reinstalling a corrected candidate requires a fresh activation and attempt number.

## B3 · Decide which bytes may execute

Verify that the selected pair matches its protected installation evidence under [03 T3](03-installation-trust.md#t3--publisher-authority-and-verified-rotation). Check recovery under its own authorization. A previous boot, a reference or a hash in ordinary writable state cannot establish the identity of the bytes. A publisher warning, withdrawal or change of signing authority cannot veto an installed copy. Never require a network lookup or renewed publisher approval.

The release manifest selects the permitted startup units. Each unit’s image description tells the loader how to map it. For the [minimal system](04-execution-abi.md), read the selected PE32+ streams directly with the loader’s built-in reader. Boot and recovery must work with no type registry, application unpacker or general serialization service. Optional file properties cannot confer execution rights.

For a distribution release, apply the following checks before transferring control.

1. Verify installation and distribution binding, release authorization, architecture, supported loader and handoff versions, exact snapshot identity and checkpoint compatibility. Validate the manifest before using its selection rules. Bound reads and counts before allocating memory.
2. Match actual devices against the permitted combinations. Select one kernel, one initial process and the drivers, libraries and services needed through the first independent disk read. Include every dependency once. Require an explicit priority for conflicting matches. Reject unresolved ties, missing components, dependency cycles and incompatible versions. Use a bounded work list.
3. Check each required device, driver and available DMA route against 02 M5 and 03 T4. Reject known incompatibilities before handoff. Where permitted, verify any reduced-protection exception against the exact installed pairing and disclose it. The HAL must enforce the chosen policy on the actual hardware under [07 K2](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read). A failed isolation check never silently selects an exception. A failed trial must leave no driver approval behind in writable state.
4. Check the bytes and lengths actually loaded against the authenticated selection. Use those same verified bytes through handoff. Protect the assembled image against later writes, including boot DMA. Require verified access to remaining immutable system content after startup. Reject a module from another snapshot even if it has an independently valid signature, unless this manifest explicitly authorizes those exact bytes.
5. Check aligned placement, entry points, permissions and the complete RAM budget, including enough room to start the first isolated processes. Prepare the handoff directory. Finish loader requests, retire boot I/O and transfer control once. Keep exposed memory reserved across handoff until inherited transfers can no longer reach it. No mixed or incomplete image may run.

[Signed boot configurations in U-Boot](https://docs.u-boot.org/en/latest/usage/fit/signature.html#signed-configurations) illustrate why authorizing a combination matters. If selection fails before handoff, discard all tentative bindings and reservations once safe. Rebuild the fallback from its own manifest. After platform services have been retired, reset into the durable selection state if further I/O is needed.

**Developer path.** A positively established developer installation can explicitly select a local build. Report that path and retain hardware isolation and structural checks. A failed release verification must never select it implicitly. An ordinary release on the same installation retains the developer designation. Recovery and distribution updates still require the selected publisher. Consumer builds, including reduced-protection builds, contain no monitor entry points.

## B4 · Confirm only the running attempt

At trial handoff identify the installation, current policy generation, image, checkpoint and attempt. Give only the trusted health service the right to request confirmation for that running attempt. Knowing the number or launching a replacement shell confers no such right. Use the independent watchdog wherever available and arrange a handoff of responsibility through startup. The [UEFI watchdog](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-exitbootservices) ends when boot services exit.

**Confirm B.** Start from the immutable system baseline, before applying machine overrides or opening a user session. Check that the running release and mounted read-only snapshot agree with the attempted image. Read the system through its own storage driver with loader I/O retired. The Executive must reach the protected DOS interpreter and launch a minimal test program in a fresh process with only a completion channel. Verify its identity and exit. Durably record system confirmation while keeping A/7 selected for fallback.

**Accept B/8.** In that same startup, open the candidate machine state, finish required migrations and verify all mandatory machine services and software. Reach a functioning machine login before loading personal state. At that point publish B/8 as the accepted pair and clear the pending attempt in one durable file update. Only now does B/8 become the default. No user has to sign in. A broken user preference, optional shell or desktop cannot invalidate either check.

Serialize each transition with a fresh check of policy, installation, expected record generation, attempted pair and attempt number. Reject stale, duplicate or unauthorized requests. If a required check fails, report which stage failed and restart. A stall needs a watchdog reset or, where unavailable, a manual reset. Once marked Attempted, a reset before acceptance leaves the attempt spent, including after successful system confirmation. If publication is uncertain, resolve the current record under B1–B2 before choosing any pair.

## B5 · Fallback

Start automatic fallback with the latest accepted pair the boot record can establish. Check it under B3. Evaluate retained fallbacks in descending acceptance order. Try each eligible pair at most once per selection. Never search snapshots for an arbitrary image that happens to start. Preserve identity, current signing policy, developer designation and all user files and preferences.

The owner may also select a retained, previously accepted pair with its compatible state. Keep its evidence while retained. Explain known risks without blocking selection. After a failed update report which pair started. Advisories never select, retire or suppress a fallback.

The ordinary accepted path writes no attempt marker. A reset alone cannot distinguish a hang from an intentional reboot. Provide a way to request verified recovery before starting an accepted system that repeatedly stalls.

**Startup epochs.** After every successful machine startup, record an epoch in a protected file on `CONFIG:`, then capture a matching snapshot set. Bind the exact system, compatible machine state and required software to the installation and epoch. Keep personal data on its own history. Count the epoch toward retention only once all members and the record identifying the set are durable. After interruption ignore partial sets. A missed epoch delays retirement and cannot reopen a trial.

Retain a bounded history. Only after enough complete successful epochs of B/8 may the installation retire the previous A/7 fallback, subject to existing references and a verified independent recovery path. The history depth and retirement threshold remain open. A local set cannot establish current trust, supersede the boot record or replace either recovery image.

## B6 · Independent recovery

When no accepted pair works, try the preferred local recovery image and then the other copy. Apply B1 and B3's architecture, dependency, isolation, memory and handoff checks independently to each image. A failed preference or invalid copy must never hide the other. Always offer manual selection of either verified copy, including with no writable media. A recovery boot cannot confirm a pending OS trial.

**Proposed recovery failover.** Keep preference and progress outside both immutable recovery partitions and outside the OS boot record. When reliable storage exists, record the selected copy as in progress before entry and record readiness before modifying system storage. On reset after a hang, try the other verified copy. Bound automatic attempts and report exhaustion. Without reliable progress records, use explicit selection after reset.

**Repair or reinstall.** Follow [03 T6](03-installation-trust.md#t6--independent-recovery). Repair offline where possible, requesting removable media when needed. Apply 03 T3 to new content from every source. A repaired release must pass the ordinary trial. Without an accepted pair a failed trial returns to recovery. A fresh install requires the owner's explicit choice and establishes a new identity.

**Power cuts during planned rotation.** For each step in 1 → 2 → 3, record the last durable policy, both image identities and the verified path after every interrupted write. The example below starts under 1. Use the same ordering from 2 to 3.

| Last operation attempted | What the next loader may do |
| --- | --- |
| Write or verify the inactive recovery image | Keep 1. The untouched copy works. Never rely on a partial replacement. |
| Publish replacement evidence or switch preference | Keep 1. Validate copies independently. Either preference, or no preference, must leave a verified choice. |
| Replace the other copy | Keep 1. Use the already verified replacement. |
| Commit 2 after both complete copies verify under 1 and 2 | Use the established policy if certain. If both remain credible, follow B1 in restricted recovery. Never undo a completed transition. |
| Verify a corrupt successor 3 after durable 2 | Keep 2 and its working system and recovery paths. Report the failed step. |

## Acceptance cases

Keep the trusted loader identity, selected manifest and module identities, policy generation, recorded phase, attempt, boot path, reason and peak RAM for each run. Record the actual durable outcome after reset. Exclude secrets, private files and usable handles. The release engineering demonstration follows the two offline builds. The rules below apply to its design now.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 05-A · B1–B2 | Redirect the ESP locator to another installation. Repeat with a damaged boot record, then remove both installation evidence and independent loader trust. | No publisher substitution. With intact trust use independent recovery. With no trust anchor stop. |
| 05-B · B2–B3 | Stage B/8 over A/7. Interrupt migration, publication and the attempt write separately. Make the attempt write read-only on another run. | Only complete pairs appear. B can run only following a successful durable transition from Ready. An uncertain attempt write never permits trial handoff. |
| 05-C · B3 | Boot the same release with two supported controllers. Try a tied match, missing dependency, substituted driver, unapproved DMA pairing and an oversized image. | Select only the permitted set. Every invalid required combination fails before handoff. Rebuild a fallback independently. |
| 05-D · B2–B5 | Cut power after the attempt mark, before kernel entry, during storage startup and after system confirmation but before acceptance. Stall with and without a watchdog. | Every next boot skips B and starts verified A/7 or recovery. No second automatic attempt. |
| 05-E · B4 | Break the optional shell, then the built-in launcher. Interrupt the final write. On a later trial send a stale confirmation for attempt 41. | A broken launcher or stale request cannot confirm B. An optional shell failure cannot block acceptance. Only a complete acceptance selects B/8. |
| 05-F · B3–B6 | Rotate 1 → 2 → 3. Retire A's signer, withdraw A and fail B. Restore an old checkpoint and offer a new package signed only by the former signer. | A/7 starts offline with a warning. Keep 3. Decline the new package. Preserve user data and developer status. |
| 05-G · B1, B5–B6 | Damage the preferred recovery copy, then simulate a hang and interrupt an offline repair. Cut power during replacement of the inactive copy. | A complete, verified copy remains reachable. A successful repair starts a fresh trial. No on-device qualification boot is required. |
| 05-H · B1, B3 | Offer a local build to a reduced-protection release and then to a deliberately converted developer installation. | Only the explicit developer selection may run the local build. Neither path silently changes installation mode. |
| 05-I · B2–B5 | Confirm B, then fail migration, fail a required machine service or reset before acceptance. Repeat with only a damaged user preference. | The first three preserve B’s system result and use verified A/7 or verified recovery. No retry. The last permits B/8 acceptance. |
| 05-J · B5 | Interrupt each step from the epoch write to publication of the complete snapshot set. Repeat after retirement. | No partial set counts toward retirement. No discarded pair becomes selectable. Both independent recovery images remain available. |
| 05-K · B1–B2 | Compare a reset at Ready 40 with loss of the mark after B starts. Tear just the first successor slot with two matching VPB close records. Try one surviving checkpoint, an unreadable selected file, conflicting copies, missing `CONFIG:` and a restored disk with independent evidence of 41. | A verified current 41 spends the attempt. Never use an older 40 to fill a gap. One unresolved slot blocks a new trial. With uncertain boot history and intact current trust, enter verified recovery. Apply B1 to lost trust. Disclose the indistinguishable disk-only case. |
| 05-L · B1, B6 | Interrupt every operation in the rotation table. Leave 1 and 2 both credible, first with a common recovery image and then with only images valid under one policy each. | Only an image verified under both policies can enter restricted recovery. No ordinary handoff, guessed policy or downgrade. Without a common image, stop and explain. |
| 05-M · B1, B6 | Lose `SYSTEM:` and `CONFIG:`. Select each recovery copy with writes disabled. Supply a blank target and disconnect the network. | Verify each from loader trust. On owner request install a minimal system under its separate manifest. Preserve `USER:` and grant no machine authority from it. |
| 05-N · B3–B5 | After B/8 succeeds, withdraw A and issue a warning naming its exact contents. Select retained A/7 offline. Repeat after altering an executable in A. | The intact pair boots without forced action. Detect the substitution independently of any advisory. |

07 owns the enforcement of startup grants and watchdog handoff. 08 must demonstrate durable file updates, compatibility with the oldest supported loader and reclamation of unused snapshots. The installation must keep recovery discoverable independently of `CONFIG:` damage. 10 defines the trusted service checks, fallback to the built-in shell and user-facing diagnostics.
