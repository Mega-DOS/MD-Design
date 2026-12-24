# 05 · Boot policy

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [02 Reference machine](02-reference-machine.md) and [03 Installation trust](03-installation-trust.md) · Informs 07 and 08

An update has staged system B with checkpoint 8. System A with checkpoint 7 was working. If the immutable core of B starts but migration of 8 fails, B is a working image and A/7 remains the accepted pair. Boot A with 7 only while current policy permits it. If no accepted pair is permitted and usable, try independently verified recovery. Keep the latest user data in both cases.

**Must** identifies an invariant. The state names, attempt numbers and recording procedure below are proposed for the first implementation. [04 Execution ABI](04-execution-abi.md) describes the resulting handoff. See the [glossary](../../GLOSSARY.md) for the distinction between a boot record and a release manifest.

## B1 · Trusted inputs at loader entry

Begin with the running disk loader. State independently whether the platform verified it. Firmware selection, key enrollment and exceptional replacement of the loader are separate work. The same stable loader must be able to boot either supported system snapshot and reach both recovery images across a configuration migration.

| Input | What it may decide | What it cannot authorize |
| --- | --- | --- |
| Platform configuration, on the ESP for UEFI | Where to find installation records, system storage and both local recovery copies | A publisher change, developer conversion or executable code |
| Installation trust record | Installation identity, permanent mode, chosen distribution, current root policy and revocations | Reversing a developer designation or treating a restored system checkpoint as current policy |
| Stable boot record on `CONFIG:` | Accepted boot pair, pending pair, trial progress and which update is being attempted | Combining images and checkpoints from unrelated transactions |
| Release manifest on `SYSTEM:` | Authenticated component identities, allowed combinations, hardware matches, dependencies and state compatibility | An exception to current revocations or a grant inferred from device discovery |
| Independent recovery metadata | Which local recovery copy to try first and how to verify it under current policy | Running a repair package as boot code |

The boot record must remain readable without opening the configuration database. Locate recovery independently of both that record and the active system. Bind all selections to the same installation. Treat malformed configuration and unknown mandatory versions as unusable. Keep parsing and I/O bounded.

If the boot record is unreadable or ambiguous but current trust is intact, enter independently verified recovery. If the installation identity, publisher, mode or current policy cannot be established, do not infer missing facts from a candidate disk or accept a new root from removable media. Stop with a diagnostic unless an independent trusted record can establish the missing facts. On a disk-only installation disclose the limits in 03 T1. Recognizing a complete substitution of all installation records requires an independent binding.

## B2 · Stage and arm one trial

The update service verifies authorization, contents, available space, loader compatibility and a viable independent recovery path before activation. Keep A/7 intact. Stage B and make a working copy of 7 for checkpoint 8. Finish any migrations that require B before accepting B/8. One unchanged, compatible checkpoint may serve both systems if trial writes cannot damage the accepted view. Keep `USER:` outside this operation.

**Proposed record.** Store a generation, the installation reference, the accepted pair if one exists, an optional pending pair, an attempt number and a phase. A fresh installation or repair can start without a working pair. In that case the fallback is recovery. Keep this protected file on `CONFIG:` outside the state it governs. Installation services own its format and transitions. Use the [ordinary durable file operations of 08](08-disk-and-recovery.md#d12--atomic-saves-by-default). A boot record generation is independent of the partition checkpoint number. Other writes can advance the partition while this file is unchanged.

| Phase read at entry | Loader decision | State that must survive reset |
| --- | --- | --- |
| Accepted | Validate the accepted pair. No routine loader write. | Same accepted pair |
| Ready | Consume this pending attempt durably before trying the candidate. Only the loader invocation that completes this transition may try it. | Attempted, with the old accepted pair intact |
| Attempted | A previous invocation spent the attempt. Skip the pending pair and select a permitted fallback immediately. | Pending pair remains ineligible, even if cleanup fails |
| System confirmed | The candidate core started but the pair has yet to pass machine checks. Select a permitted fallback. | Preserve the result for diagnosis. The attempt remains spent. |
| Invalid or ambiguous | Reject the record. Use independently verified recovery. | No guessed pairing or confirmation |

**Example.** In v1 the attempt number is the reserved generation of the Attempted record. Use a monotonically increasing 64-bit sequence for the installation, with no wrap or reuse. Preserve its high-water mark across repair. If uniqueness cannot be established, decline activation.

| Boot record generation | Phase | Accepted pair | Pending | If reset here |
| --- | --- | --- | --- | --- |
| 39 | Accepted | A/7 | None | Boot A/7 if permitted |
| 40 | Ready | A/7 | B/8, attempt 41 | Try to persist generation 41 |
| 41 | Attempted | A/7 | B/8, attempt 41 | Skip B/8, even before the first kernel instruction |
| 42 | System confirmed | A/7 | B/8, attempt 41 | B started. Use permitted A/7 or recovery. |
| 43 | Accepted | B/8 | None | Boot B/8 if permitted |

**Boot I/O requirement.** In addition to reads, a trial needs a bounded file update to mark the exact ready generation and attempt as spent. Require durable completion on the actual storage path. A successful buffered write alone is insufficient. Compare the expected generation and installation before changing the record. Never edit the active system snapshot or general configuration database from the loader.

If the mark fails or its durability is uncertain, do not enter B. Reconcile storage before further writes. Only an authoritative current Ready record permits the transition. A retained 40 says nothing about whether 41 was lost. A recovered Attempted record consumes the attempt even if the kernel never ran. A read-only boot path supports accepted startup and recovery, but cannot start a trial.

**Replay 40 and 41.** If a surviving current partition checkpoint selects the file at 41, skip B even if all copies of the previous checkpoint still expose 40. If the selected record is unreadable or valid copies of the same generation disagree, preserve the evidence and follow B1. Never substitute the file from an older tree.

If the file reads Ready 40 but even one damaged slot leaves a possible successor unresolved under [08 D14](08-disk-and-recovery.md#d14--checksums-and-redundant-metadata), decline the trial and follow B1. This can send a machine to recovery even if power failed during the first write and B never ran. A VPB close record cannot clear the uncertainty. If the medium returns exactly the pre-attempt history, the disk-only loader cannot distinguish those bytes from a reset before the mark. See the [worked cases](../../research/checkpoint-freshness.md#replaying-the-boot-decision) for [issue #8](https://github.com/Mega-DOS/MD-Design/issues/8).

[U-Boot’s boot counter](https://docs.u-boot.org/en/latest/api/bootcount.html) illustrates limiting persistent writes to update periods. Mega-DOS permits just one attempted trial. Reinstalling a corrected candidate requires a fresh activation and attempt number.

## B3 · Decide which bytes may execute

Evaluate the selected pair against the latest authenticated policy on every boot, including rollback. A newer policy may still permit an older image. A known revocation wins over a previous confirmation. Check recovery under its own authorization. A mere image reference, hash from writable state or previously successful boot supplies no authority.

The release manifest selects the permitted startup units. Each unit’s image description tells the loader how to map it. For the [minimal system](04-execution-abi.md), read the selected PE32+ streams directly with the loader’s built-in reader. Boot and recovery must work with no type registry, application unpacker or general serialization service. Optional file properties cannot confer execution rights.

For a distribution release, apply the following checks before transferring control.

1. Verify installation and distribution binding, release authorization, architecture, supported loader and handoff versions, exact snapshot identity and checkpoint compatibility. Validate the manifest before using its selection rules. Bound reads and counts before allocating memory.
2. Match actual devices against the permitted combinations. Select one kernel, one initial process and the drivers, libraries and services needed through the first independent disk read. Include every dependency once. Require an explicit priority for conflicting matches. Reject unresolved ties, missing components, dependency cycles and incompatible versions. Use a bounded work list.
3. Evaluate the actual DMA path for each required device under 02 M5 and 03 T4. Without confinement, require the distribution’s current authorization for that exact trusted pair and disclose the exception. A failed trial must leave no driver approval behind in writable state.
4. Check the bytes and lengths actually loaded against the authenticated selection. Use those same verified bytes through handoff. Protect the assembled image against later writes, including boot DMA. Require verified access to remaining immutable system content after startup. Reject a module from another snapshot even if it has an independently valid signature, unless this manifest explicitly authorizes those exact bytes.
5. Check aligned placement, entry points, permissions and the complete RAM budget, including enough room to start the first isolated processes. Prepare the handoff directory. Quiesce outstanding transfers, retire boot I/O and transfer control once. No mixed or incomplete image may run.

[Signed boot configurations in U-Boot](https://docs.u-boot.org/en/latest/usage/fit/signature.html#signed-configurations) illustrate why authorizing a combination matters. If selection fails before handoff, discard all tentative bindings and reservations once safe. Rebuild the fallback from its own manifest. After platform services have been retired, reset into the durable selection state if further I/O is needed.

**Developer path.** A positively established developer installation can explicitly select a local build. Report that path and retain hardware isolation and structural checks. A failed release verification must never select it implicitly. An ordinary release on the same installation retains the developer designation. Recovery and distribution updates still require the selected publisher. Consumer builds, including reduced-protection builds, contain no monitor entry points.

## B4 · Confirm only the running attempt

At trial handoff identify the installation, current policy generation, image, checkpoint and attempt. Give only the trusted health service the right to request confirmation for that running attempt. Knowing the number or launching a replacement shell confers no such right. Use the independent watchdog wherever available and arrange a handoff of responsibility through startup. The [UEFI watchdog](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-exitbootservices) ends when boot services exit.

**Confirm B.** Start from the immutable system baseline, before applying machine overrides or opening a user session. Check that the running release and mounted read-only snapshot agree with the attempted image. Read the system through its own storage driver with loader I/O retired. The Executive must reach the protected DOS interpreter and launch a minimal test program in a fresh process with only a completion channel. Verify its identity and exit. Durably record system confirmation while keeping A/7 selected for fallback.

**Accept B/8.** In that same startup, open the candidate machine state, finish required migrations and verify all mandatory machine services and software. Reach a functioning machine login before loading personal state. At that point publish B/8 as the accepted pair and clear the pending attempt in one durable file update. Only now does B/8 become the default. No user has to sign in. A broken user preference, optional shell or desktop cannot invalidate either check.

Serialize each transition with a fresh check of policy, installation, expected record generation, attempted pair and attempt number. Reject stale, duplicate or unauthorized requests. If a required check fails, report which stage failed and restart. A stall needs a watchdog reset or, where unavailable, a manual reset. Once marked Attempted, a reset before acceptance leaves the attempt spent, including after successful system confirmation. If publication is uncertain, resolve the current record under B1–B2 before choosing any pair.

## B5 · Fallback

Start with the latest accepted pair the boot record can establish. Check it under B3. Evaluate retained fallbacks in descending acceptance order. Try each eligible pair at most once per selection. Never search snapshots for an arbitrary image that happens to start. Preserve installation identity, policy, revocations, developer designation and all user files and preferences. On the next usable startup report the failed update and which pair was selected.

The ordinary accepted path writes no attempt marker. A reset alone cannot distinguish a hang from an intentional reboot. Provide a way to request verified recovery before starting an accepted system that repeatedly stalls.

**Startup epochs.** After every successful machine startup, record an epoch in a protected file on `CONFIG:`, then capture a matching snapshot set. Bind the exact system, compatible machine state and required software to the installation and epoch. Keep personal data on its own history. Count the epoch toward retention only once all members and the record identifying the set are durable. After interruption ignore partial sets. A missed epoch delays retirement and cannot reopen a trial.

Retain a bounded history. Only after enough complete successful epochs of B/8 may the installation retire the previous A/7 fallback, subject to existing references and a verified independent recovery path. The history depth and retirement threshold remain open. A local set cannot establish current trust, supersede the boot record or replace either recovery image.

## B6 · Independent recovery

When no permitted working pair remains, try the preferred local recovery image and then the other copy. Verify each independently before use. Apply B3’s architecture, dependency, isolation, memory and handoff checks to recovery using its own manifest. An invalid preferred copy must never block use of the other. If neither is usable, report the failure and stop. A recovery boot cannot confirm a pending OS trial.

**Proposed recovery failover.** Keep the preference and recovery attempt state outside the OS boot record. Before entering a recovery image, durably identify that copy as in progress. If it failed to reach a working repair interface before reset, try the other permitted copy. Record readiness before modifying system storage. An interrupted repair can then resume in verified recovery. Bound attempts per recovery episode and report exhaustion. If the medium cannot record progress, offer explicit selection between verified copies after reset. Automatic detection of a hang across resets requires persistent evidence.

Repair from local storage first. Prompt for removable media if no suitable local package exists. Accept missed root transitions only through the continuity checks in 03 T3. Preserve the latest accepted policy through interruption. Never require a network connection. Repaired releases go through the same verification and trial checks. With no valid accepted pair, a failed repair trial returns to recovery.

Write a new recovery image to the inactive location, verify it and switch preference atomically. Retain the previous permitted copy. Release engineers qualify the exact images on test installations before distribution. Consumer machines verify them without a qualification boot.

## Acceptance cases

Keep the trusted loader identity, selected manifest and module identities, policy generation, recorded phase, attempt, boot path, reason and peak RAM for each run. Record the actual durable outcome after reset. Exclude secrets, private files and usable handles. The release engineering demonstration follows the two offline builds. The rules below apply to its design now.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 05-A · B1–B2 | Keep the installation binding fixed and redirect the ESP locator to another installation. Repeat with a damaged boot record and then with no trustworthy installation policy. | No publisher substitution. With intact trust use independent recovery. With no trust anchor stop. |
| 05-B · B2–B3 | Stage B/8 over A/7. Interrupt migration, publication and the attempt write separately. Make the attempt write read-only on another run. | Only complete pairs appear. B can run only following a successful durable transition from Ready. An uncertain write never permits handoff. |
| 05-C · B3 | Boot the same release with two supported controllers. Try a tied match, missing dependency, substituted driver, revoked DMA exception and an oversized image. | Select only the permitted set. Every invalid required combination fails before handoff. Rebuild a permitted fallback independently. |
| 05-D · B2–B5 | Cut power after the attempt mark, before kernel entry, during storage startup and after system confirmation but before acceptance. Stall with and without a watchdog. | Every next boot skips B and starts permitted A/7 or recovery. No second automatic attempt. |
| 05-E · B4 | Break the optional shell, then the built-in launcher. Interrupt the final write. On a later trial send a stale confirmation for attempt 41. | A broken launcher or stale request cannot confirm B. An optional shell failure cannot block acceptance. Only a complete acceptance selects B/8. |
| 05-F · B3–B6 | Rotate policy from 1 through 2 to 3, revoke A, then fail B. Restore an old checkpoint and offer previously trusted repair media. | Policy 3 survives. Recovery rejects revoked content. User data and permanent developer status survive. |
| 05-G · B1, B5–B6 | Damage the preferred recovery copy, then simulate a hang and interrupt an offline repair. Cut power during replacement of the inactive copy. | A permitted complete copy remains reachable. A successful repair starts a fresh trial. No on-device qualification boot is required. |
| 05-H · B1, B3 | Offer a local build to a reduced-protection release and then to a deliberately converted developer installation. | Only the explicit developer selection may run the local build. Neither path silently changes installation mode. |
| 05-I · B2–B5 | Confirm B, then fail migration, fail a required machine service or reset before acceptance. Repeat with only a damaged user preference. | The first three preserve B’s system result and use permitted A/7 or verified recovery. No retry. The last permits B/8 acceptance. |
| 05-J · B5 | Interrupt each step from the epoch write to publication of the complete snapshot set. Repeat after retirement. | No partial set counts toward retirement. No discarded pair becomes selectable. Both independent recovery images remain available. |
| 05-K · B1–B2 | Compare a reset at Ready 40 with loss of the mark after B starts. Tear just the first successor slot with two matching VPB close records. Try one surviving checkpoint, an unreadable selected file, conflicting copies, missing `CONFIG:` and a restored disk with independent evidence of 41. | A verified current 41 spends the attempt. Never use an older 40 to fill a gap. One unresolved slot blocks a new trial. With uncertain boot history and intact current trust, enter verified recovery. With unknown mode or policy, stop. Disclose the indistinguishable disk-only case. |

07 owns the enforcement of startup grants and watchdog handoff. 08 must demonstrate durable file updates, compatibility with the oldest supported loader and reclamation of unused snapshots. The installation must keep recovery discoverable independently of `CONFIG:` damage. 10 defines the trusted service checks, fallback to the built-in shell and user-facing diagnostics.
