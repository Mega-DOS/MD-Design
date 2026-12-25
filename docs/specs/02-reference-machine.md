# 02 · Reference machine

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 04 Execution ABI and 05 Boot policy

The [bootstrap system](../../GLOSSARY.md#machine-and-installation) has two milestones on the same reference machine. In Stage 0 the toolchain rebuilds itself and gives us the means to [build the first workstation](09-native-tools.md#building-the-first-workstation) on Mega-DOS. In Stage 1 the whole DOS workstation rebuilds itself. [P1](#p1--two-workloads-to-demonstrate) tests the Stage 1 workstation.

**Must** identifies a requirement. M2 fixes the first demonstration machine. Proposed mechanisms and test fixtures remain open for measurement. See the [glossary](../../GLOSSARY.md), [01 · Jobs and memory](01-jobs-and-memory.md) and [03 · Installation trust](03-installation-trust.md).

## M1 · Requirements for every port

- Target native 64-bit execution for the kernel, services and programs. A full MMU must provide independent address spaces, hardware privilege separation and page permissions. Development and reduced-protection releases have the same minimum.
- Support preemptive scheduling, a timer, interrupt delivery, an interactive console and persistent block storage. Define how the loader discovers memory, reservations and devices. Account for the space needed by translation tables and device buffers.
- Require flash storage for the running system on physical targets. Emulated block devices remain suitable for development. Rotating disks may work as additional storage. Optimizing for their seek and write patterns is outside the initial target.
- Provide storage completion and ordering semantics sufficient for recoverable writes. Document how to make a write durable, detect failure and stop a device before retiring its buffers. Specification 08 defines the disk protocol.
- Enforce the DMA rule in M5. Identify any protection the machine lacks. A port may run on larger hardware and exploit additional resources.

**Portability.** Use each machine's protection and acceleration features where they help. Define the required guarantees in common and choose the mechanisms per port under [ADR 0007](../adr/0007-hardware-enforced-grants.md). A port can enforce the same grant by different means. Measure the effect on memory, latency and throughput. When the code is equally simple, keep assumptions about pointer width in the target ABI. A future contributor may explore a 32-bit port independently.

## M2 · x86-64 reference configuration

[ADR 0006](../adr/0006-first-reference-machine.md) selects an x86-64 PC, UEFI and NVMe. Run Stage 0 and [P1](#p1--two-workloads-to-demonstrate) with **128 MiB of physical RAM (134,217,728 bytes)** from reset through the final native rebuild. **64 MiB is a stretch goal.** Record the smallest complete run and the performance costs of reducing memory. Keep the same protection and accounting rules at every size.

| Function | Reference configuration | Evidence to retain |
| --- | --- | --- |
| CPU and address translation | QEMU `pc-q35-10.0`, one x86-64 CPU, ring 0 microkernel and HAL, isolated ring 3 processes | CPU model, feature bits, enabled controls, actual privilege and access checks |
| Boot | OVMF starts the named Mega-DOS `Boot####` option on the GPT disk’s EFI System Partition | Firmware and variable store, selected option, actual device and file, loader build, memory map, exit and last firmware I/O |
| Discovery and interrupts | ACPI and PCIe enumeration | Supplied tables, interrupt routes, timer and preemption trace |
| Console | COM1 for input and output. For automation use [raw COM1 and a separate QMP connection for BREAK](../../research/serial-break.md#how-the-host-sends-break). | Monitor input, test results and extracted artifacts in Stage 0. DOS input and background build progress in Stage 1. |
| Storage | One [PCIe NVMe controller](https://www.qemu.org/docs/master/system/devices/nvme.html) and one persistent namespace | Controller and namespace identity, block geometry, flush behavior and power-loss results |
| Device isolation | Intel VT-d on the NVMe path | Actual requester, peers, interrupt route, permitted buffers and denied transfers |
| Network | No network device | Launch options and device inventory |

Use the [AArch64 UEFI serial checkpoint](13-kernel-and-ports.md#two-uefi-demonstrations) to test portability alongside Q35. It has a smaller proof obligation and is independent of P1.

Use the serial console throughout. Bring up [local text output](#first-local-display) immediately after the serial monitor works. USB input, multiprocessing and networking can follow. Try 4 KiB pages and the local APIC timer first. Test loss of confinement separately from P1. Exercise reset with and without an independent watchdog where available and record the next boot selection.

Pin the emulator build, CPU, versioned machine, firmware and device options for each result. Record the actual memory map. The [diagnostic](../../research/small-uefi.md) used a Nehalem CPU model. Select the required protection features separately. Discover the real topology on each boot. An ACPI DMAR table or [emulated Intel IOMMU](https://www.qemu.org/docs/master/system/invocation.html) alone cannot establish confinement. A virtual machine can demonstrate guest behavior without establishing the security of the host.

**Installed boot.** Register an active [UEFI boot option](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#load-option-processing) named Mega-DOS. Its short hard-drive device path identifies the EFI System Partition (ESP) by its GPT partition number and unique partition GUID, followed by `\EFI\MEGADOS\LOADER.EFI`. Allocate a free `Boot####` number and include it in `BootOrder` under [03 T1](03-installation-trust.md#t1--what-belongs-to-an-installation). The [named boot experiment](../../research/small-uefi.md#booting-through-a-named-efi-option) uses `Boot4D44` only as a test value.

**Firmware state.** Keep a private writable firmware variable store with the guest disk across reboots. Let firmware select the loader without a host override. For each P1 rebuild use [09 N5](09-native-tools.md#n5--proving-independence) to try the replacement once through `BootNext`. Verify which file actually ran. A successful [default-file boot](05-boot-policy.md#b1--trusted-inputs-at-loader-entry) is a separate recovery test.

## M3 · Physical accounting

Use the complete guest physical RAM map. Count reserved and firmware-owned RAM, additional memory banks, the boot image, resident services, live tables, stacks, caches, I/O buffers, editor and build tools. Count a shared physical page once and every extra translation structure at its real size. The host must supply no uncounted guest workspace or build steps. Explicit intermediate files on persistent storage are allowed.

Report installed RAM, reservations, peak physical use, resident minima and committed maxima separately. Enforce [01 J5](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). Reclaim loader memory only after its last use. Measure handoff, the first independent disk read, pager startup if used, the largest compilation and the final link. Include the pager’s code, tables, buffers and working frames in RAM. Report swap capacity reserved, peak swap use and bytes paged in and out separately from intermediate files and persistent outputs.

**Physical page count.** With the proposed 4 KiB page size, 128 MiB contains exactly 32,768 physical page frames. The 64 MiB stretch run has 16,384. Reserved frames count toward that total. Verify the installed byte count across all RAM banks against the physical memory map and reject any reference run that exceeds the limit.

## M4 · From disk loader to independent operation

The steps below describe startup from an installation. A [Stage 0 test image](#stage-0--self-hosting-tools) may use a temporary boot program and omit installed-system selection. The hardware handoff rules still apply. With no storage test, keep the device contained. Before ordinary writes, the storage test must independently identify its authorized disk and workspace.

Trust the platform and firmware while they control boot, including the device transfers they arrange for the trusted disk loader. Report any verification before loader entry separately. Platform firmware policy and key enrollment remain separate work.

**Protection boundary.** On the reference machine, establish effective DMA isolation before the first native device transfer or the first ordinary process runs, whichever would come first. Keep unused DMA paths blocked or confined. The trusted kernel and HAL must complete the transition even if firmware leaves a controller enabled. `ExitBootServices` ends access to boot services. It supplies no proof that transfers have stopped.

1. **Read the boot device.** Use a small platform interface backed by platform storage services or a minimal native reader. On the reference PC, use UEFI storage services. The stable loader and its configuration file live on the EFI System Partition. Its static partition and filesystem libraries locate the installation and read the boot record on `CONFIG:`.
2. **Assemble one image in RAM.** Select a permitted system and state pair under 03. For a release, verify the manifest and select only the matching startup modules and dependencies. Load the kernel, storage driver and everything needed to make the first independent read. Reject an incomplete or unauthorized combination before handoff and follow the fallback rules in 03.
3. **Transfer control.** Finish loader requests and describe the live image and reserved memory to the kernel. Preserve all pages that firmware or devices may still reach through the transition. The exact handoff format belongs to 04. Placing components directly in their final pages is a proposed way to avoid a second complete copy.
4. **Contain devices and start isolated drivers.** The HAL retires inherited device access and establishes isolation before user work. The persistent microkernel enforces memory protection, scheduling, interrupt delivery and messaging. After handoff all peripheral drivers, including storage and console, run in user space with explicit grants. While the [machine monitor](07-microkernel-and-hal.md#machine-monitor) is armed, the HAL retains COM1 and mediates byte I/O for the console driver. The first OS disk read must succeed without calling back into the loader.

The loader must leave sufficient memory for those first processes and their page tables. A common image confers no common privilege or address space.

**NVMe takeover.** Establish a known controller state before the native driver makes its first submission. Stop firmware submissions and account for any command still able to affect RAM or media. Preserve all potentially reachable pages, including firmware queues, until the old device access has ended. Create fresh administrative and I/O queues and DMA mappings under [07 K2 and K6](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read). Never adopt firmware queues or resume their pending work. If takeover cannot be verified, withhold native access and follow K7.

**Identify the boot disk twice.** The loader records the actual boot path under [04 A3](04-execution-abi.md#a3--disk-loader-entry-and-kernel-entry). The HAL independently discovers the PCIe route and binds the DMA requester. The confined storage stack identifies the controller and namespace and reads the partition table itself. For an installation, read the installation records independently. Match the namespace, disk, ESP and installation before allowing ordinary writes. On a temporary Stage 0 disk, verify the authorized workspace and its bounds independently before enabling writes there. A PCI address, drive number, firmware label or matching GUID in isolation is insufficient. On disagreement or ambiguity, withhold writes and report the conflicting identities. Recovery can still inspect the candidates read-only.

## M5 · Devices and DMA

When hardware can enforce the scope, rights and lifetime of a live grant, the driver may exercise it directly in user space. If a hardware permission would expose more, narrow the mapping, mediate the operation or decline direct access. Check the effects on the device as well as the address the driver can touch.

Restrict access to device registers, interrupts and buffers. A CPU memory grant does not by itself authorize a device transfer. For each path that can perform direct memory access (DMA), determine whether an I/O memory management unit (IOMMU) or equivalent hardware can enforce the permitted range and direction for the driver and device together.

| Effective protection | Device and driver | Required behavior |
| --- | --- | --- |
| Hardware isolation covers the path | Any pair | Confine transfers to approved buffers and operations before enabling DMA. |
| Missing or ineffective | Either untrusted, or the pair lacks approval | Keep DMA disabled. Use a safe alternative if available. |
| Missing or ineffective | Exact trusted combination approved under 03, outside P1 | DMA may be enabled with an explicit reduced-protection disclosure. |
| Devices inseparable in hardware | Different grants would be needed | Decline any assignment that would expose another device’s resources. |

Check the [actual isolation group](https://docs.kernel.org/driver-api/vfio.html#groups-devices-and-iommus), including peers that can communicate outside the remapping unit. Changing the driver or device requires reevaluation. If confinement fails on an essential device and no permitted path exists, the release cannot claim a successful startup.

After cancellation, prevent new submissions. Stop or finish outstanding transfers, retire stale CPU and device mappings and ensure no device still has access before reassigning pages. Retain the physical charge for the entire interval.

## M6 · Protection and recovery

Enforce separation between processes, including within a job. A user process must not modify kernel code. Provide a preemption path independent of cooperation by the running program.

**Proposed page permission rule.** Keep stacks non-executable. Never allow the same physical page to be writable and executable at the same time, even through different mappings.

Use an independent watchdog wherever available. Without one, a frozen system may need a manual reset. Either way the next boot follows the same rollback policy. The [UEFI boot watchdog](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html) stops when boot services end. Test the transition separately on applicable ports.

Use hardware protections where the port and tools support them. On x86-64, [evaluate execute disable, supervisor write protection, SMEP, SMAP and control-flow enforcement](../../research/x86-protection.md#hardware-worth-enabling-and-measuring). Other ports can use mechanisms such as pointer authentication and memory tagging. Obtain adequate entropy before generating release secrets. Identify any limits on verified startup and protection against restoring older disk contents. The later isolated developer VM requires hardware virtualization on its host.

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 02-A · M1, M6 | Run a busy loop alongside the console. Attempt to read a sibling’s private page and write kernel code. Under the proposed page rule, also try to execute the stack and request a writable alias of an executable page. | The console still runs. Forbidden accesses fault. Explicitly permitted shared reads succeed. Under the proposal, the alias request fails. |
| 02-B · M2–M4 | Change to another supported storage controller, retire loader I/O and read a known block through the selected driver. Repeat with a required module missing, then with one from another release. | The selected user-space driver reads the block. Neither incomplete nor mixed images receive control. The loader selects a permitted fallback or recovery. |
| 02-C · M2, M5 | Exercise allowed and out-of-range transfers. Repeat without confinement, first with one half of a pair trusted and then with an explicitly approved pair. Also try assigning different permissions to inseparable peers. | Only granted transfers succeed under isolation. Without it, unapproved DMA stays disabled and an authorized exception is visible to the owner. The conflicting assignment fails. |
| 02-D · M3, M5 | Cancel the allocating job during device I/O. Observe when its pages return to use. | No live page is counted free or reassigned before all access has ended. |
| 02-E · M6 | Freeze an attempted trial before the storage service starts, with and without a watchdog. | Automatic reset where supported, manual reset if needed otherwise. Both paths immediately select the permitted fallback or recovery. |
| 02-F · M4–M5 | Leave firmware queue addresses programmed at exit. Delay completion of an old request and separately prevent the controller from reaching the required state. | No page is reused while reachable. A successful first native read uses fresh queues and grants. An unverified takeover cannot produce a successful boot. |
| 02-G · M2, M4 | Boot through the named option with no default EFI loader. Move the controller to another PCI slot between boots. Separately substitute a different installation or present indistinguishable copies. | Record the selected option and actual image source. Rediscover the moved device. No ordinary write goes to an ambiguous or mismatched target. |
| 02-H · P1 | Supply the previous generation’s test data to a rebuilt driver. Separately substitute a cached copy without issuing an NVMe read. | Both runs fail the bootstrap proof even if the boot reaches a prompt. |
| 02-I · M2, P1 | Interrupt a one-shot loader test before confirmation. Cold-boot the same disk with its variable store intact. Separately discard the variable store on a dedicated disk. | The next ordinary boot uses the preserved order. With fresh variables, exercise `\EFI\BOOT\BOOTX64.EFI`. Neither recovery route earns credit for a rebuilt loader. |
| 02-J · Stage 0 | Start a test image without a filesystem. After firmware I/O ends, send a serial command that runs a deliberately failing test, then a second valid command. | The native monitor identifies the failure and answers again. The trace shows hardware isolation, a contained storage device and RAM-only operation. |
| 02-K · Stage 0 | Run the storage test with a valid workspace, then with another disk substituted. Reset after closing a file on the valid disk. | Read back the completed bytes through the isolated driver. No ordinary write reaches the substitute. |
| 02-L · Stage 0 | Before scheduling or IPC starts, inspect registers and change a byte in test RAM. Upload and retrieve all 256 byte values followed by a line that looks like a monitor command. Interrupt the upload before that line and deliver it late. | The edited byte is visible. A complete transfer reproduces exactly the declared bytes. The interrupted transfer yields no completed artifact. Neither payload executes a command. |
| 02-M · Stage 0 | With process isolation and preemption working, launch two programs from memory without the DOS launcher. Have the first attempt a forbidden access. Interrupt the second while it spins. | The monitor reports the protection fault and accepts another command. The operator regains control of the runaway test without its cooperation. Neither program acquires monitor authority. |
| 02-N · Stage 0 | Select two address spaces mapping the same virtual address to different test pages. Compare each with its physical page. Examine an unmapped address and a range crossing a device register. | The displayed context identifies each mapping. An unmapped access reports an error and the prompt survives. Ordinary examination never touches the register. |
| 02-O · Developer monitor | Trigger a panic with intact containment and an unusable ordinary stack. Repeat with a device the HAL cannot contain. | In the first case the saved fault state is visible on the emergency path. In the second, K7 takes precedence over any request to wait for input or resume execution. |
| 02-P · Stage 0 | Send NUL and literal `01 62` hex to a running test. Issue serial BREAK while its counter advances. Inspect the saved state, use `cont` and repeat. Then try `cont` without a saved context. | Only BREAK requests entry. The counter stops during inspection and advances again after each return. A pending vector with no UART cause produces no byte or second entry. The final `cont` fails at the prompt. |
| 02-Q · Stage 0 | Send the [ten-byte test frame](https://github.com/Mega-DOS/MD-Core/blob/main/monitor/serial-protocol.md#crc-and-examples). Corrupt the CRC, resynchronize, retry and interrupt another upload with BREAK. Deliver a delayed ENQ and `go` line after a timeout. | Decimal `10` consumes exactly ten payload bytes. The CRC is `977A2CF0`. A bad CRC gets `NAK`. A complete valid retry gets `ACK`. The interrupted artifact stays unavailable. Ignore the stale input. After clearing both directions or resetting the connection, require fresh ENQ, ACK and prompt. |
| 02-R · Developer monitor | With the monitor armed, run ordinary console traffic, try direct UART access from the driver, then stop the console service while a worker spins. Send BREAK from the host. | Ordinary traffic works through the HAL. Direct access fails. The operator can still interrupt the worker and inspect its state without the console service. |
| 02-S · Stage 0 | Use `run` to give a tool separate input, output and diagnostic streams. Let the tool exit. Export its output and use it as another tool’s input. Repeat with insufficient output capacity, then with only the log full and an exit status of zero. | Both tools receive valid A5 records. The host and second tool see exactly the same completed bytes. Unused capacity and diagnostics stay out of the artifact. Truncated output cannot serve as completed input. The [lost log](12-streams-and-pipes.md#independent-results) is visible without invalidating a complete artifact. |
| 02-T · Stage 0 | Issue `create source 64K` and `create SOURCE 1M` from different consoles. Repeat the exact first name and try a capacity whose suffix multiplication overflows. Compare `buffers` and the free memory count before and after each failure. | Both names coexist with capacities of 65,536 and 1,048,576 bytes respectively. Neither failed request changes the inventory or consumes memory. Dropping unused buffers releases their reservations. Reset clears the inventory. |
| 02-U · Stage 0 | Interrupt a tool halfway through output and try to drop its buffer. Resume and finish. Attempt a second write to that completed result. Repeat with a fresh buffer and `abort`, then with a tool that ignores an output error and exits successfully. | The suspended buffer stays live. `cont` permits completion. The completed bytes survive the overwrite attempt. The latter two results remain available only for inspection and diagnostic extraction. |
| 02-V · Developer monitor | Observe the native banner and `*` after a temporary boot. Ask for `help` before process launch is available. Boot an installed developer build with and without explicit arming. | The banner reports available RAM. The command list reflects available services. An unavailable test explains why and returns to the prompt. Only the armed boots permit monitor entry. |
| 02-W · Developer monitor | Request monitor entry from DOS with only console and diagnostic grants. Repeat with a live monitor-entry grant, after revocation and on an unarmed boot. Test physical BREAK separately. | Only the armed, authorized request can stop work. Control goes to the developer console. A denied request leaves the system running. Revoking the software grant leaves physical BREAK available while armed. |
| 02-X · Stage 0 | Produce the same bytes twice, once successfully and once with an error. Attempt `save` on both. Use `dump` for the failed result and interrupt one export. | Only complete output can pass as a build artifact. Diagnostic extraction preserves the exact produced prefix and its incomplete designation. Neither interruption nor a successful diagnostic ACK modifies the source. |
| 02-Y · Stage 0 | Overwrite the released loader-only pages with a test pattern, then repeat `map` and the known-block read. | Neither operation references loader state. Retained platform facts and the physical ledger still agree. |

## Stage 0 · Self-hosting tools

Start with a temporary boot program, HAL, microkernel and interactive serial monitor. The first tests exercise the machine without relying on a filesystem. A monitor can extract compiler output from memory for comparison. The [first-run guide](../first-run-review.md#what-counts-as-a-first-run) separates these experiments from the exit test.

Keep all live state resident in RAM. Use hardware address translation, page permissions, private address spaces, kernel and user privilege separation and the M4–M5 device protections from the start. Account for page tables, pinned buffers and tool workspace. Stage 0 has no demand paging or swap. Persistent files and explicit compiler scratch files are ordinary storage.

**Temporary packaging.** Start with the [disposable Q35 disk](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/boot/README.md). The HAL, microkernel and its monitor grow into the working system. One EFI file may carry independently linked modules through Stage 0 under [ADR 0008](../adr/0008-bootstrap-handoff.md). Observe the [expiry of the private handoff](04-execution-abi.md#bootstrap-handoff) even if the outer file stays the same. Report the loaded components and versions independently.

**Memory tests.** Use [run](07-microkernel-and-hal.md#running-tools-from-memory) for ordinary tools, [place and go](07-microkernel-and-hal.md#placing-and-starting-a-replacement) for machine experiments and [a small RAM workspace](11-datasets.md#the-first-ram-workspace) when the build needs file lookup. Quick replacement of a kernel from memory can exercise startup without reinstalling an image. It cannot prove that firmware found the right disk or that a new disk loader works.

**Storage.** For the first independent service read, add supervision, the serial driver and console service, the NVMe driver and the file service alongside the monitor. Exercise [K2](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read) before ordinary writes. Then reopen a saved file after reset on the [first writable workspace](https://github.com/Mega-DOS/MD-Design/issues/34). Choose the early disk format separately.

**Retire the loader.** By toolchain self-hosting, copy the facts needed by the running system into owned storage, switch stacks and mappings, and release loader-only code and scratch pages after their final reference and device operation. Reuse those frames. Repeat memory inspection and the independent read. Neither may call the loader or depend on its old addresses. Keep the permanent HAL, microkernel and monitor charged.

**Exit test.** On this machine the native C compiler, assembler and linker must build working replacements from source. Run the replacements together to rebuild the toolchain without the seed tools or host assistance, as described in [09](09-native-tools.md#stage-0--replacing-the-tools). The boot program, HAL and microkernel may still be cross-built. No DOS prompt, editor, installer or complete OS rebuild is required here.

### When the test kernel fails

1. **Disposable guest.** Work off the machine as long as convenient. Keep known-good checkpoints with the actual EFI image, source revision, build recipe, tool versions, QEMU and firmware configuration and the last passing observation. Use a throwaway disk, RAM and read-only tests first. Reset or reconstruct the fixture freely. The first prompt needs no updater.
2. **Expendable writes.** Exercise storage only on designated scratch media. Preserve a bootable working set separately from the candidate, including all modules it needs. Keep independent copies of anything valuable before entrusting development to a new kernel. Boot selection cannot protect a disk from arbitrary privileged code.
3. **Persistent development.** Once Mega-DOS stages its own boot experiments, use the [one-shot disk test](09-native-tools.md#n5--proving-independence). Verify the candidate alongside the working set. Leave the ordinary default alone until explicit promotion, even after a successful try. If the kernel hangs before its first message, reset manually when necessary. Demonstrate a return to the working set without editing the disk or firmware variables from the host. Keep the [installed trial policy](05-boot-policy.md#b2--stage-and-arm-one-trial) separate.

### First local display

The first display milestone follows the working serial prompt. A [Q35 diagnostic](../../research/small-uefi.md#one-glyph-after-firmware-exit) drew an asterisk directly into the inherited framebuffer after firmware exit. The [MD-Core monitor](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/monitor/README.md) now exercises interactive text on Q35.

**Why draw text?** The loader can use [UEFI text output](https://uefi.org/specs/UEFI/2.11/12_Protocols_Console_Support.html#efi-simple-text-output-protocol), including the firmware’s emulation on a graphics-only display. Successful [`ExitBootServices`](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-exitbootservices) ends access to those protocols. [ACPI’s VGA presence flag](https://uefi.org/specs/ACPI/6.6/05_ACPI_Software_Programming_Model.html#ia-pc-boot-architecture-flags) also rules out assuming legacy VGA text memory is safe to access on every PC.

**Text path.** Use the existing mode copied in the [A4 platform description](04-execution-abi.md#a4--handoff-directory). The HAL must validate the extent, dimensions, scan line stride, pixel format and mapping before use. Check row and pixel arithmetic for overflow and ensure the final visible pixel fits. Account for the memory separately from free RAM. If the display requires firmware blits, continue on serial.

Use a shared freestanding bitmap renderer with a fixed-width font, foreground and background colors, cursor placement, clearing and scrolling. Render monitor text before the first process starts. The later user-space console service uses the same routines under its own grants. Test local keyboard input as a separate milestone after display output.

**Proposed test.** Add VGA to the headless Q35 fixture. Show the banner, prompt and response to a command sent over COM1. Compare a screen capture with the serial transcript. Send a binary artifact and check that the text display does not render its payload. Exercise an unavailable or unsupported framebuffer and a stride larger than the visible width. Preserve serial interaction throughout.

**Two-input test.** Check the [monitor guarantee](07-microkernel-and-hal.md#machine-monitor) with a keyboard attached. Type `tes` locally, run `map` over COM1 and finish `t fail` locally after scrolling. Repeat with a partial serial command and a local `help`. Compare replies and prompts on the wire and in guest video memory. Try splitting a scratch write across devices in both orders. The byte must stay unchanged. Send BREAK with both drafts pending and verify neither can be resumed.

## P1 · Two workloads to demonstrate

**Scope.** P1 demonstrates interactive work and complete system self-hosting at Stage 1. Both rebuild generations reproduce the same Stage 1 base system. The second generation tests whether the tools produced by the first can do the job again.

**Acceptance.** Both workloads must finish on the 128 MiB machine with every optional allocation and increase denied. A graphical desktop is outside the demonstration.

**Isolation is part of the result.** Require effective hardware DMA confinement throughout both native rebuilds, on the original installation and both replacement generations. Record the firmware path and the transition to protected operation separately on every boot. Prove confinement at the M4 boundary on each boot and maintain it through the workload. Test a permitted transfer and a denied transfer against each driver build. An exception under M5 may support another installation but can never qualify a P1 run. A later successful boot cannot repair a gap in this evidence.

Every boot must reach the first independent disk read in M4 using RAM alone. After that, [reserved swap](01-jobs-and-memory.md#enabling-reserved-swap) on the guest device may back ordinary commitments once the paging path is ready. Declare the capacity for the run and keep it fixed across both workloads and rebuilds. Start each boot with empty swap. No host workspace or live state may carry over through swap.

**Required comparison.** Repeat both workloads with swap disabled on the same machine, starting with the same installation, inputs and job requests. Record the M3 figures, elapsed time and interactive response for each run. Record the first failure in each incomplete workload, including the stage, requested and approved capacities, cause and condition of any unsaved edits and last working outputs. Attempt each workload independently. A reported memory shortfall in this comparison does not disqualify a successful acceptance run. The RAM-only startup requirement applies to every run.

**Interactive work.** Keep the editor and DOS prompt available during an ordinary background build. A proposed fixture is a small multi-file C utility. Save it, start compilation, make an unsaved edit, inspect the build job, run the saved version and return to the intact edit. Correct a compile error and repeat. Record input response times alongside RAM use.

**Offline independence.** Keep the network device absent from reset. From the DOS prompt on a developer installation, rebuild the disk loader, boot I/O code and static libraries, HAL, kernel, required drivers and services (including the pager), DOS environment, full-screen editor, C23 and Objective-C23 tools, required runtime and generators, assembler, linker, native checks and image tools from local sources. Boot the result from the guest disk without replacing host files. Verify new build identities for the loader, kernel, storage driver and any active pager. Make the original tools unavailable and repeat the entire build using the replacement tools. Exercise mandatory diagnostics in both compiler generations. Closing other tools to free workspace is permitted for this workload.

**Bootstrap disk check.** Seed a reserved test extent on the developer disk for the starting system. Each guest rebuild must write and persist distinct verification data there for its own generation before reboot. Reserve it through normal allocation, outside boot records, recovery and user data. On each boot compare a fresh native read against that generation’s independently recorded expectation. Require [09 N5](09-native-tools.md#n5--proving-independence) evidence. This fixture belongs only to the bootstrap demonstration. Ordinary distribution builds and updates need no test extent or generation write.

[06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) defines the languages and checks for each target. The HAL and microkernel use restricted C23 and x86-64 assembly. Stage 1 provides Objective-C23. Rebuild its native translation and runtime support in both builds under [09 N2](09-native-tools.md#when-a-service-needs-objective-c23). A local translator to C23 is permitted.

Any source required to reproduce the base system remains subject to P1. Separate [application experiments](../future-goals.md#applications-and-language-support) may use cross-compilation.

## From the bootstrap system to Stage 1

Use the working Stage 0 tools to [build and boot the first workstation](09-native-tools.md#building-the-first-workstation) one capability at a time. Define the kernel and Executive modules before building the prompt. Stage 1 provides the protected command interpreter, basic file and job commands, a usable full-screen editor, full C23 and Objective-C23 language support, virtual memory, full protection and the base services needed for development. Distinguish system, machine and user authority from the outset. No login service, desktop or complete application framework is required.

Once Stage 1 passes P1 and supplies those capabilities, it takes over all further development. Rebuild from the current workstation. Retire Stage 0 as a build dependency. A stage describes the system's capabilities. A generation is one build of that system. The two P1 generations both belong to Stage 1.

The [later stages](../future-goals.md) are provisional. A person can keep using the text system without installing a graphical environment.
