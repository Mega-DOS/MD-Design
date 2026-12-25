# First-run design review

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

Use [Wayfinder](https://github.com/Mega-DOS/MD-Design/issues/1) to settle one component at a time. The [numbered specifications](../README.md#draft-specifications) define the contracts. The runs below propose ways to collect evidence. Host experiments and [firmware probes](../research/small-uefi.md) check individual assumptions. The native monitor, first storage read and both self-hosting tests still need demonstration.

## What Stage 0 needs

| Milestone | What must work | What can wait |
| --- | --- | --- |
| [Bring-up](#first-native-round-trip) | Boot the disposable image, contain devices and reach the microkernel’s monitor. | User processes, writable storage and unattended recovery. |
| [Tool development](#stage-0--the-tools-replace-themselves) | Isolated `run`, rapid kernel tests with `go`, named buffers, a small RAM tree and an independently verified storage path. | DOS, paging and a final disk format. |
| [Toolchain self-hosting](specs/09-native-tools.md#stage-0--replacing-the-tools) | Reopen durable work after reset. Build and run the replacement tools, then repeat without the seeds. | Rebuilding the running boot program, HAL and microkernel. |
| [First workstation](#from-tools-to-a-workstation) | Edit, build, package, boot and correct the first developer system on Mega-DOS. | The two subsequent Stage 1 rebuilds. |
| [Stage 1 handoff](#a-usable-stage-1) | Prove interactive work and two complete offline rebuilds and boots with Stage 0 unavailable. | [Later filesystem administration](specs/11-datasets.md#the-fog) and [Stages 2–5](future-goals.md). |

## Where we stand

**Stage 0 · Published Q35 baseline.** [MD-Core at e46a9f7](https://github.com/Mega-DOS/MD-Core/tree/e46a9f7040a20d675a0869a3505f91d42da279e1) has reached a native prompt on the disposable guest. The following observations come from that revision. The [fixture](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/tools/q35.py) uses disposable disk writes and firmware variables. It cannot establish persistence across boots or behavior on physical hardware.

| Area | Evidence so far | What remains to prove |
| --- | --- | --- |
| Boot | The [fallback EFI file](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/boot/README.md) links the boot code, HAL, microkernel and monitor. Its private `QMD0` v2 record includes the boot source and memory map. | Exercise [the common handoff](specs/04-execution-abi.md#bootstrap-handoff) with an independent kernel and startup modules. Reuse loader pages safely. |
| Isolation | [Protected user tests](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/hal/docs/user.md) and [DMA checks](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/hal/docs/dma.md) exercise ring 3, allowed transfers and refusals outside a grant and after revocation. | Establish containment under real service traffic, interrupt routing, failed drivers and pending media operations. |
| Storage takeover | A [built-in ring 3 driver](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/driver/docs/README.md) sets up fresh queues and polls for completion. The monitor can request a block and check disk identity. | Run the [full service read](specs/07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read) and authorize a bounded writable workspace. |
| Monitor | [COM1, keyboard and display](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/monitor/README.md) support inspection, BREAK and isolated program tests. [Program output](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/monitor/docs/program.md) uses a bounded stream. | Exercise [independent results](specs/12-streams-and-pipes.md#independent-results), [case-sensitive commands](specs/12-streams-and-pipes.md#names-and-redirection) and real tools, implement [place and go](specs/07-microkernel-and-hal.md#placing-and-starting-a-replacement) and compare a replacement with a disk boot. |
| Portability | The [firmware experiment](../research/small-uefi.md) provides a starting fixture. | [Boot both MD-Core targets](specs/13-kernel-and-ports.md#two-uefi-demonstrations). Retain Q35 as the Stage 0 reference. Check native Arm serial output after firmware exit and memory validation. |
| Jobs, IPC and storage | The [earlier decisions](https://github.com/Mega-DOS/MD-Design/issues/1) cover grant identity, pinned replies, worker loss, publication and recovery. [Host storage models](../research/block-reuse.md) exercised interruption and reuse. | Concurrent kernel behavior, actual driver failure, persistence across reset and device-level power loss. Stage 0 still needs a writable workspace choice. |
| Toolchain | [Compiler research](../research/native-compiler.md) and the [language rules](specs/06-base-languages.md) establish comparisons and proof obligations. | Select the compiler using actual bootstrap sources. Build and run the replacement tools locally, then repeat without seeds. |

### First native round trip

1. **Boot from the disposable Q35 disk.** Use one x86-64 CPU, 128 MiB, OVMF, COM1 and NVMe. Record the boot source and memory map. Keep RAM resident. Start without a filesystem service, DOS, local display or user process.
2. **Earn the prompt.** Establish a bounded bootstrap stack, protected mappings and fault handling. Account for the handoff and every live range. Contain the inherited controller before reusing memory or accepting commands. On failure follow [07 K7](specs/07-microkernel-and-hal.md#k7--recovery-or-system-stop). A warning followed by the prompt fails this test.
3. **Exercise one failure.** After firmware I/O ends, require the native banner and `*`. Send `help`. Request a deliberately failing, contained monitor test. Check for a specific failure and a fresh prompt. Send `help` again. Use a serial transcript to distinguish a working interpreter from a boot banner or reboot.
4. **Measure and repeat.** Record image size, live frame ownership, stack bounds, time to prompt and command latency. Repeat with containment deliberately unavailable and require no prompt. Once the working path survives both runs, add the [local display](specs/02-reference-machine.md#first-local-display) while keeping the serial test.

**Proposed test transcript.** This example uses the target lowercase command spelling. The published Q35 monitor above still folds case. The host records each direction separately. The example omits measured banner fields. `test fail` is a fixture that returns a controlled error inside the monitor. It requires developer control and launches no process.

```text
guest   MEGA-DOS MACHINE MONITOR
guest   *
host    help
guest   help  test fail
guest   *
host    test fail
guest   FAIL  expected test failure
guest   *
host    help
guest   help  test fail
guest   *
```

Before isolated launch is available, attempting `run` must report the missing prerequisite. Later, use [02-M](specs/02-reference-machine.md#acceptance-cases) to distinguish this simple error return from containing a real fault in a supervised process.

**Decision from [#11](https://github.com/Mega-DOS/MD-Design/issues/11).** A deliberate kernel-only bootstrap can omit startup recipes. The first independent replacement kernel or first startup process ends the private handoff exception. The installed profile always needs an initial process. See [ADR 0008](adr/0008-bootstrap-handoff.md).

### Work remaining on the map

The [live map](https://github.com/Mega-DOS/MD-Design/issues/1) owns ordering, blockers and assignees. Keep the first prompt as a regression test while expanding the boot inventory and the program interfaces.

| Scope | Open design work |
| --- | --- |
| First boot | [Minimum component inventory](https://github.com/Mega-DOS/MD-Design/issues/20) |
| Stage 0 program interfaces | [Handle exhaustion](https://github.com/Mega-DOS/MD-Design/issues/14), [launch and output ownership](https://github.com/Mega-DOS/MD-Design/issues/15), [live pipe launch and teardown](https://github.com/Mega-DOS/MD-Design/issues/33) (can follow sequential tools) |
| Stage 0 storage | [Startup recipes and first read](https://github.com/Mega-DOS/MD-Design/issues/13), [write authority](https://github.com/Mega-DOS/MD-Design/issues/18), [RAM workspace](https://github.com/Mega-DOS/MD-Design/issues/40), [writable disk filesystem](https://github.com/Mega-DOS/MD-Design/issues/34) |
| Stage 0 tools | [Binary profile](https://github.com/Mega-DOS/MD-Design/issues/23), [stack proof](https://github.com/Mega-DOS/MD-Design/issues/24), [compiler comparison](https://github.com/Mega-DOS/MD-Design/issues/25), [replacement proof](https://github.com/Mega-DOS/MD-Design/issues/36) |
| Transition | [Reach full C23 and Objective-C23](https://github.com/Mega-DOS/MD-Design/issues/35), [build the first developer workstation](https://github.com/Mega-DOS/MD-Design/issues/41) |
| Stage 1 workstation | [Authority before login](https://github.com/Mega-DOS/MD-Design/issues/37), [module boundaries](https://github.com/Mega-DOS/MD-Design/issues/38), [native disk](https://github.com/Mega-DOS/MD-Design/issues/12), [responsiveness](https://github.com/Mega-DOS/MD-Design/issues/16), [command exchange](https://github.com/Mega-DOS/MD-Design/issues/17) |
| Stage 1 proof | [Paging under pressure](https://github.com/Mega-DOS/MD-Design/issues/19), [rebuild inventory](https://github.com/Mega-DOS/MD-Design/issues/39), [memory ledger](https://github.com/Mega-DOS/MD-Design/issues/21), [two offline rebuilds](https://github.com/Mega-DOS/MD-Design/issues/26) |

Keep [Stages 2–5](future-goals.md) provisional. A framebuffer console does not pull a window system into Stage 0. [Owner control](adr/0005-owner-control-of-installed-software.md), system servicing and recovery remain distribution commitments. The temporary test image needs no installer.

## How to work on a component

1. **Design.** Name the smallest operation the next component needs. Settle the inputs, outputs, authority, resource owner and failure behavior. Agree on one success case and a failure that could distinguish two implementations.
2. **Implement.** Build that operation in [MD-Core](https://github.com/Mega-DOS/MD-Core). Use the simplest caller available, even if it is the serial monitor. Keep a record of temporary scaffolding and what will replace it.
3. **Profile.** Pin the machine, inputs and build. Record the result, elapsed time, peak RAM and any I/O or storage that matters. Measure both the component and the whole running system. Separate host measurements from guest evidence.
4. **Refine.** Compare the results with the contract and budget. Correct the implementation or revisit the decision with the evidence. Repeat the test, link the result to the decision and keep it as a regression case before moving on.

For example, test how a client supplies a bounded output buffer before writing the compiler. Give the monitor a finished assembly listing to extract. Test an empty result, an exact fit, one byte too many and an interrupted transfer. Profile the buffer and serial path separately from compilation. The assembler can later consume the very same bytes. Settle stream ownership and failure semantics early, even when the first implementation can omit a pipe or disk backend.

## What counts as a first run?

### Stage 0 · The tools replace themselves

Start on the 128 MiB x86-64 machine with an interactive test. Keep all live state resident in RAM. Hardware page protection and device isolation apply throughout. Add only what the next operation demonstrably needs.

| Milestone | Demonstration | Evidence to keep |
| --- | --- | --- |
| Serial monitor | A temporary boot program hands off to the HAL and microkernel. Observe the native banner and `*` prompt over COM1 after firmware I/O has ended. Ask for `help`, run a test, report a failure and accept another command without a filesystem. | Machine and firmware identity, handoff, privilege and DMA state, serial exchange, interrupt trace and live frames. |
| [Local display](specs/02-reference-machine.md#first-local-display) | Next, display the native prompt and the result of a command entered over COM1. Repeat with the display absent. | Screen capture after firmware exit, serial transcript, display mode, memory cost and evidence of serial operation in both runs. |
| Local keyboard | After text output works, exercise keyboard input without depending on firmware. Repeat without a keyboard. | Device and input path, test command, failure behavior and continued serial access. |
| In-memory output | Let a tool emit into bounded memory. Extract the artifact through the monitor for inspection before storage works. | Producing tool, buffer size, actual length, exact bytes, separate diagnostics and behavior on overflow. |
| [Rapid kernel test](specs/07-microkernel-and-hal.md#placing-and-starting-a-replacement) | Inspect hand-entered bytes, then surrender the machine to a replacement kernel. | The new kernel uses the same entry as the disk loader. Reset is an acceptable end to this test. |
| [RAM workspace](specs/11-datasets.md#the-first-ram-workspace) | Resolve an include, publish an object and link it after the producer exits. Fail a replacement under memory pressure. | Current grants, resident charges, complete old or new contents and an explicit volatile result. |
| First independent read | Add the supervisor, console driver and service, NVMe driver and file service with the monitor available. Retire firmware I/O. Read a known block with fresh queues, mappings and grants. Verify disk identity before writes. | Reservations, startup grants, serial log, permitted and denied transfers and block comparison. An image requiring storage must reject a missing driver. |
| Writable workspace | Create a file, close it, reset and reopen it. Interrupt a replacement. | Selected disk and format, completed bytes, scratch space, retained output and known limits of the chosen format. |
| [Native toolchain](specs/09-native-tools.md#stage-0--replacing-the-tools) | Compile, assemble and link the three tools on Mega-DOS. Run the replacements and repeat without the seed tools. The boot program, HAL and kernel may remain cross-built. | Inputs, actual executables, results, restart path and peak RAM for each step. Host inspection is allowed. A required host transformation fails the test. |

### From tools to a workstation

[Build and boot the first Stage 1 system](specs/09-native-tools.md#building-the-first-workstation) with the replacement tools on Mega-DOS. Include image construction and a one-shot failed kernel boot followed by a local source fix. This catches a missing helper even when the tools can reproduce themselves. Distinguish a deliberately disposable experiment from a [persistent development boot](specs/02-reference-machine.md#when-the-test-kernel-fails).

The [filesystem work in the fog](specs/11-datasets.md#the-fog) can wait. Snapshot transfers, image clone administration and large-volume policies do not determine whether a compiler can find a header or the next boot can find a working kernel.

### A usable Stage 1

Iterate on the working tools until the workstation can take over. Define the essential kernel and Executive modules before building the prompt. Build support for a new language feature before using it in the compiler’s own source.

| Milestone | Demonstration | Evidence to keep |
| --- | --- | --- |
| Working DOS | Reach the protected interpreter with no login or desktop. Navigate and change files, launch a fresh program, run `info`, cancel a busy job and reopen a saved revision after reset. | Module boundaries, system, machine and user authority, launch and cleanup trace. Repeat with denied access and a lost reply. |
| Development workstation | Edit in a full-screen text editor, compile, correct a diagnostic and run the result. Return to an intact unsaved edit while another job is busy. Exercise full C23 and Objective-C23 and virtual memory. | Language coverage, runtime and generator dependencies, protection checks, responsiveness, resident paths and paging costs. |
| [P1 self-hosting](specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) | Demonstrate interactive work and two clean offline rebuilds and boots of the same Stage 1 base system. Deny increases and optional allocations. | Physical peaks, fixed swap reservation if used, paging traffic, diagnostics, build identities and surviving edits. Verify isolation on all three boots and a fresh read of each generation’s own data. Repeat with swap off and record shortfalls. |

**Handoff.** Remove the Stage 0 platform and seed tools from the available build inputs. Work from the rebuilt Stage 1 installation from here on. Retain the component tests and their measurements.

### Separate reviews

- **[Stages 2–5](future-goals.md).** Expand the text environment first. Later, install the graphical environment. Measure its additional cost and check that the protected prompt remains usable if the desktop fails.
- **Consumer release.** Exercise authenticated updates, interrupted trials, rollback and independent recovery on the configuration to be shipped. Preserve user files and record the accepted pair and verified fallback. This applies to a text-only release too.

## Walk one command through the system

Use `copy SRC:hello.c WORK:hello.c` as an illustrative command. Keep a reader open on the destination’s old revision.

1. Resolve the two roots in the job’s captured namespace. Identify the grants that authorize reading the source and replacing the destination. Deny the second right and check that the destination stays untouched.
2. Request raw byte transfers. Trace the input, output and diagnostic grants. For a copy that publishes its own output, show how the file service issues the open and its nondelegable transaction directly to the program. Trace one short read and write through the file service and driver.
3. Have the transaction owner explicitly close the output with save. Verify that acknowledgment follows durable publication, the existing reader still sees the old revision and a fresh open sees the new one. Exit, collect the status, drain retirement notices and compare resource charges with the starting state.
4. Record the save ID before committing. Repeat with cancellation before delivery, a lost reply after publication and a reset between checkpoint copies. Compare the recovered revision and [receipt](specs/08-disk-and-recovery.md#save-receipts). Distinguish a surviving editor buffer from a live transaction. Verify that queries issue no second save.

## Regression case for publication ownership

An editor holds an open and its transaction. It delegates read access to the open to a helper in the same job. The editor exits while the helper or a delivered call still holds the open.

- [01 J2](specs/01-jobs-and-memory.md#j2--delegation) allows a delegate to survive its sender’s exit.
- [07 K5](specs/07-microkernel-and-hal.md#shared-target-lifetime) retires the transaction target independently of the open. Hold a delivered transaction call to delay that notice.
- [08 D12](specs/08-disk-and-recovery.md#open-and-transaction-lifetimes) preserves authorized readers of published data. A create abandoned before its first publication releases the name and leaves the handle stale.

Race owner loss against acceptance of a commit, then interrupt the write before it becomes durable. Verify that a delayed notice cannot authorize a late save. Reverse the exits and verify that losing the helper alone leaves the draft intact. See [How does the file service learn that a draft’s publication owner is gone?](https://github.com/Mega-DOS/MD-Design/issues/2).

## What needs significant definition

| When | Boundary | Smallest useful addition |
| --- | --- | --- |
| Before an independent kernel | [04 A3–A4](specs/04-execution-abi.md#bootstrap-handoff), [07 K1](specs/07-microkernel-and-hal.md#placing-and-starting-a-replacement) | Encode the platform data and module inventory. Compare the kernel entry and live ranges from both origins. |
| Before the first read | [02 M2–M5](specs/02-reference-machine.md#m2--x86-64-reference-configuration), [04 A3–A4](specs/04-execution-abi.md#a3--disk-loader-entry-and-kernel-entry), [07 K2](specs/07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read) | On `pc-q35-10.0`, pin the emulator and firmware builds, namespace identity and VT-d route. Check the named loader. Test replacement and fallback separately for P1. Demonstrate HAL takeover and forced stop with a dead driver. Write one bootable image map and startup recipe encoding. The 480-byte directory example tests offsets. Its recipe slots do not describe a bootable service. |
| Before the first read | [01 J5](specs/01-jobs-and-memory.md#j5--admission-and-ordinary-allocation), [07 K3–K6](specs/07-microkernel-and-hal.md#k3--memory-and-authority) | Trace who can create an endpoint, redeem a recipe, map and pin a buffer, bind an interrupt, issue or revoke a grant and terminate a process. Give each operation a caller, input, failure and cleanup path. Account for all 32,768 frames with 4 KiB pages through handoff, the first read and cancellation. |
| During Stage 0 design | [04 A5](specs/04-execution-abi.md#a5--program-launch), [09 N2](specs/09-native-tools.md#n2--from-source-to-a-program-unit) | Verify the calling convention, trap and return path against the [standard roles](specs/12-streams-and-pipes.md#standard-roles). Settle launch staging and publication ownership. Trace one tool through its actual launch, handoff and failure paths. Pin the first assembly, COFF and PE32+ subset. |
| Before toolchain self-hosting | [06 C1](specs/06-base-languages.md#c1--what-the-bootstrap-must-build), [09](specs/09-native-tools.md#stage-0--replacing-the-tools) | Compare candidate compilers against the first real sources. Determine the minimum writable filesystem, required helper code, resident workspace and checks for critical outputs. |
| Before a usable prompt | [03 T1–T2](specs/03-installation-trust.md#t1--what-belongs-to-an-installation), [05 B1–B3](specs/05-boot-policy.md#b1--trusted-inputs-at-loader-entry), [08 D1–D3](specs/08-disk-and-recovery.md#d1--what-moves-together) | Specify the smallest developer disk that the image builder, loader and file service can all read. Locate installation mode, boot record, manifest, system and state roots, block maps and checksum copies. Demonstrate one durable save and reclaim its old blocks only after all readers and recovery roots let go. |
| Before a usable prompt | [04 A5–A6](specs/04-execution-abi.md#a5--program-launch), [10 E1–E4](specs/10-executive-and-dos.md#interface-definition-language) | Trace the startup dependencies of the essential modules. Encode one end-to-end command. Cover console input, path resolution, launch roles, effective rights, versioned operations, grant slots, result errors, waits, exit and cancellation. Trace a launch grant’s view through a raw call. Compare hidden and absent operations, then retry with a visible but denied one. Show how two independent implementations exchange the same bytes. |
| Before P1 | [01 J5–J7](specs/01-jobs-and-memory.md#memory-contract), [08 D2](specs/08-disk-and-recovery.md#vm-dataset), [10 E2–E3](specs/10-executive-and-dos.md#e2--from-the-first-process-to-the-prompt) | Budget the actual resident service roster and emergency reserves. If paging is used, trace a fault with no free ordinary frames, full swap backing and a blocked storage client. Name the reserved frames, queue slots and lock order that let the pager, prompt and cancellation path progress. |
| Before P1 | [04 A2](specs/04-execution-abi.md#a2--object-files-static-libraries-and-program-units), [06 C1–C7](specs/06-base-languages.md#c1--what-the-bootstrap-must-build), [09 N2–N5](specs/09-native-tools.md#n2--from-source-to-a-program-unit) | Check the one-shot loader and fallback file. List the exact source, runtime and tool dependencies for both generations. Pin enough COFF relocations, archive selection, PE loading and call/stack evidence to build one real command. Identify critical services and include required IDL generation and Objective-C translation. Check language coverage independently of the chosen command. |
| Before consumer release | [03 T3–T6](specs/03-installation-trust.md#t3--publisher-authority-and-verified-rotation), [05 B2–B6](specs/05-boot-policy.md#b2--stage-and-arm-one-trial), [08 D14](specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) | Specify durable trust and recovery records, provisioning, redundant write order and supported migration paths. Interrupt every trial, preference and policy write. Under [ADR 0005](adr/0005-owner-control-of-installed-software.md), withdrawing A cannot disable A/7. Verify that rollback preserves A/7 without reopening a spent trial or restoring a former signer's authority over new software. |

## Where review earns its time

Ask each reviewer for a concrete sequence, the first disputed transition, who holds authority and memory there, and the result a test should observe. Separate conflicting requirements from missing decisions and performance hypotheses.

1. **Exhaustion.** Start with a paged-out [reply page](specs/07-microkernel-and-hal.md#keeping-the-reply-page-stable). Trace the pin before dispatch. Stall the service, exhaust ordinary frames, then race unmapping with publication. Show that neither completion nor cancellation needs a page-in or another allocation.
2. **Isolation.** Forge a target ID in the request, revoke a source during reply preparation, then restart the service with the same local ID. Check that neither a handle nor a retirement notice crosses into the replacement instance.
3. **Progress.** Fill the call queue and deny fresh allocation. Lose a worker after cancelling a delivered call, then in another run after receiving a retirement notice. Race the late completion with process teardown. Account for the last reference, staged grants, locks and memory charges before reusing the same local ID in a fresh instance.
4. **Durability.** Interrupt a save after publication and before its reply. Advance the same object, replace the path, then expire the receipt. Which request can the editor prove succeeded? Which executable can the linker safely pass on? Repeat the interruption at the trial confirmation boundary with a newer publisher policy.
5. **Independence.** Remove the original tools, generated sources and host build inputs before the second rebuild. Identify the first missing dependency, including the tool that builds the next boot image.

**Next handoff.** Trace one service launch through to a verified block read. Compare it with the built-in polling probe and keep the serial round trip in the regression checks.
