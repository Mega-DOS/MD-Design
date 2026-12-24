# First-run design review

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Recommendation.** Start adversarial review now. The ten drafts describe enough behavior to challenge the design. Concentrate the next writing on the boundaries where two implementers could follow the drafts and still produce incompatible components.

This is a review guide. The [numbered specifications](../README.md#draft-specifications) remain authoritative. The runs below are proposed ways to collect evidence. Host experiments and [firmware probes](../research/small-uefi.md) check individual assumptions. The first native Mega-DOS read and both self-hosted rebuilds still need demonstration.

## What counts as a first run?

**Immediate goal.** Reach the first native storage read and one working DOS command. A cross-built developer image can demonstrate both. Continue to P1 to prove that Mega-DOS can reproduce itself.

| Milestone | Demonstration | Evidence to keep |
| --- | --- | --- |
| First independent read | On the 128 MiB x86-64 PC, enter the developer installation’s loader via its named UEFI option. Hand off one image. Retire firmware I/O through the HAL, prove isolation before native transfers or user work and start the supervisor, console and storage paths with fresh queues and mappings. Keep swap unavailable. Read a known block through the isolated driver and verify the disk and installation before ordinary writes. | Pinned machine and disk inputs, reservations, physical page counts, startup grants, serial log and block comparison. A missing driver must fail before handoff. |
| Working DOS | Mount the selected system and compatible state, construct a job namespace and reach the protected interpreter. Launch a fresh program, open and save a file, run `INFO`, cancel a busy job and reopen the saved revision after reset. | Trace one command through startup, grants, I/O, exit and cleanup. Repeat with denied access, a lost reply and an unsaved edit in another job. |
| [P1 self-hosting](specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) | Demonstrate interactive development and two clean offline rebuilds and boots using replacement tools. Deny increases and optional allocations. Reserved swap may begin only after independent storage and the resident paging path work. | Physical peaks, fixed swap reservation, paging traffic, interactive response, build identities, diagnostic results and surviving edits. Verify hardware DMA confinement on the original and both rebuilt systems. Match each boot to a fresh native read of its own bootstrap test data. Repeat both workloads with swap off and record any shortfall. |

Both P1 generations reproduce the same system. A successful second rebuild demonstrates that the replacement tools work.

### A usable Stage 1

Use the [minimal self-hosting workstation](specs/02-reference-machine.md#from-the-bootstrap-system-to-stage-1) with the desktop files absent. Work in a text editor, start a build, inspect a diagnostic, correct the source and run the result. Return to an intact unsaved edit. Record resource use and responsiveness. A user can stop here.

### Separate reviews

- **[Desktop assembly](future-goals.md).** Later, install the graphical environment from Stage 1. Measure its additional cost and check that the protected prompt remains usable if the desktop fails.
- **Consumer release.** Exercise authenticated updates, interrupted trials, rollback and independent recovery on the configuration to be shipped. Preserve user files and record the accepted pair and verified fallback. This applies to a text-only release too.

## Walk one command through the system

Use `COPY SRC:HELLO.C WORK:HELLO.C` as an illustrative command. Keep a reader open on the destination’s old revision.

1. Resolve the two roots in the job’s captured namespace. Identify the grants that authorize reading the source and replacing the destination. Deny the second right and check that the destination stays untouched.
2. Trace the input, output and diagnostic grants. For a copy that publishes its own output, show how the file service issues the open and its nondelegable transaction directly to the program. Trace one short read and write through the file service and driver.
3. Close the output explicitly. Verify that acknowledgment follows durable publication, the existing reader still sees the old revision and a fresh open sees the new one. Exit, collect the status, drain retirement notices and compare resource charges with the starting state.
4. Record the save ID before close. Repeat with cancellation before delivery, a lost reply after publication and a reset between checkpoint copies. Compare the recovered revision and [receipt](specs/08-disk-and-recovery.md#save-receipts). Distinguish a surviving editor buffer from a live transaction. Verify that queries issue no second save.

## Regression case for publication ownership

An editor holds an open and its transaction. It delegates read access to the open to a helper in the same job. The editor exits while the helper or a delivered call still holds the open.

- [01 J2](specs/01-jobs-and-memory.md#j2--delegation) allows a delegate to survive its sender’s exit.
- [07 K5](specs/07-microkernel-and-hal.md#shared-target-lifetime) retires the transaction target independently of the open. Hold a delivered transaction call to delay that notice.
- [08 D12](specs/08-disk-and-recovery.md#open-and-transaction-lifetimes) preserves authorized readers of published data. A create abandoned before its first publication releases the name and leaves the handle stale.

Race owner loss against acceptance of a commit, then interrupt the write before it becomes durable. Verify that a delayed notice cannot authorize a late save. Reverse the exits and verify that losing the helper alone leaves the draft intact. See [How does the file service learn that a draft’s publication owner is gone?](https://github.com/Mega-DOS/MD-Design/issues/2).

## What needs significant definition

| When | Boundary | Smallest useful addition |
| --- | --- | --- |
| Before the first read | [02 M2–M5](specs/02-reference-machine.md#m2--x86-64-reference-configuration), [04 A3–A4](specs/04-execution-abi.md#a3--disk-loader-entry-and-kernel-entry), [07 K2](specs/07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read) | On `pc-q35-10.0`, pin the emulator and firmware builds, namespace identity and VT-d route. Check the named loader. Test replacement and fallback separately for P1. Demonstrate HAL takeover and forced stop with a dead driver. Pin the x86-64 kernel entry, ACPI handoff and protection state. Write one bootable image map and startup recipe encoding. The 480-byte directory example tests offsets. Its recipe slots do not describe a bootable service. |
| Before the first read | [01 J5](specs/01-jobs-and-memory.md#j5--admission-and-ordinary-allocation), [07 K3–K6](specs/07-microkernel-and-hal.md#k3--memory-and-authority) | Trace who can create an endpoint, redeem a recipe, map and pin a buffer, bind an interrupt, issue or revoke a grant and terminate a process. Give each operation a caller, input, failure and cleanup path. Account for all 32,768 frames with 4 KiB pages through handoff, the first read and cancellation. |
| Before a usable prompt | [03 T1–T2](specs/03-installation-trust.md#t1--what-belongs-to-an-installation), [05 B1–B3](specs/05-boot-policy.md#b1--trusted-inputs-at-loader-entry), [08 D1–D3](specs/08-disk-and-recovery.md#d1--what-moves-together) | Specify the smallest developer disk that the image builder, loader and file service can all read. Locate installation mode, boot record, manifest, system and state roots, block maps and checksum copies. Demonstrate one durable save and reclaim its old blocks only after all readers and recovery roots let go. |
| Before a usable prompt | [04 A5–A6](specs/04-execution-abi.md#a5--program-launch), [10 E1–E4](specs/10-executive-and-dos.md#interface-definition-language) | Specify the native x86-64 calling convention, trap operands, return path and saved state. Encode one end-to-end command. Cover console input, path resolution, launch roles, effective rights, versioned operations, grant slots, result errors, waits, exit and cancellation. Trace a launch grant’s view through a raw call. Compare hidden and absent operations, then retry with a visible but denied one. Show how two independent implementations exchange the same bytes. |
| Before P1 | [01 J5–J7](specs/01-jobs-and-memory.md#memory-contract), [08 D2](specs/08-disk-and-recovery.md#vm-subvolume), [10 E2–E3](specs/10-executive-and-dos.md#e2--from-the-first-process-to-the-prompt) | Budget the actual resident service roster and emergency reserves. If paging is used, trace a fault with no free ordinary frames, full swap backing and a blocked storage client. Name the reserved frames, queue slots and lock order that let the pager, prompt and cancellation path progress. |
| Before P1 | [04 A2](specs/04-execution-abi.md#a2--object-files-static-libraries-and-program-units), [06 C1–C7](specs/06-base-languages.md#c1--what-the-bootstrap-must-build), [09 N2–N5](specs/09-native-tools.md#n2--from-source-to-a-program-unit) | Check the one-shot loader and fallback file. List the exact source, runtime and tool dependencies for both generations. Pin enough COFF relocations, archive selection, PE loading and call/stack evidence to build one real command. Identify critical services and include required IDL generation and Objective-C translation. Compare compiler candidates on that input. |
| Before consumer release | [03 T3–T6](specs/03-installation-trust.md#t3--publisher-authority-and-verified-rotation), [05 B2–B6](specs/05-boot-policy.md#b2--stage-and-arm-one-trial), [08 D14](specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) | Specify durable trust and recovery records, provisioning, redundant write order and supported migration paths. Interrupt every trial, preference and policy write. Under [ADR 0005](adr/0005-owner-control-of-installed-software.md), withdrawing A cannot disable A/7. Verify that rollback preserves A/7 without reopening a spent trial or restoring a former signer's authority over new software. |

## Where review earns its time

Ask each reviewer for a concrete sequence, the first disputed transition, who holds authority and memory there, and the result a test should observe. Separate conflicting requirements from missing decisions and performance hypotheses.

1. **Exhaustion.** Start with a paged-out [reply page](specs/07-microkernel-and-hal.md#keeping-the-reply-page-stable). Trace the pin before dispatch. Stall the service, exhaust ordinary frames, then race unmapping with publication. Show that neither completion nor cancellation needs a page-in or another allocation.
2. **Isolation.** Forge a target ID in the request, revoke a source during reply preparation, then restart the service with the same local ID. Check that neither a handle nor a retirement notice crosses into the replacement instance.
3. **Progress.** Fill the call queue and deny fresh allocation. Lose a worker after cancelling a delivered call, then in another run after receiving a retirement notice. Race the late completion with process teardown. Account for the last reference, staged grants, locks and memory charges before reusing the same local ID in a fresh instance.
4. **Durability.** Interrupt a save after publication and before its reply. Advance the same object, replace the path, then expire the receipt. Which request can the editor prove succeeded? Which executable can the linker safely pass on? Repeat the interruption at the trial confirmation boundary with a newer publisher policy.
5. **Independence.** Remove the original tools, generated sources and host build inputs before the second rebuild. Identify the first missing dependency, including the tool that builds the next boot image.

**Stopping point for this pass.** Once a reviewer can follow the first read and one DOS command, including their failure paths, build those experiments. Use the results to choose table layouts, queue sizes, scheduling constants and compiler strategy. Leave richer object projections, application packaging, Swift, HTTP transport tuning, graphics, audio and the developer VM outside that work unless the first run exposes a dependency.
