# 02 · Reference machine

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 04 Execution ABI and 05 Boot policy

The [bootstrap system](../../GLOSSARY.md#machine-and-installation) is our first development workstation. On the reference machine a person must be able to work while a program compiles. The workstation must also rebuild itself from local sources. P1 tests these two workloads on the same physical budget.

**Must** identifies a requirement. M2 fixes the first demonstration machine. Proposed mechanisms and test fixtures remain open for measurement. See the [glossary](../../GLOSSARY.md), [01 · Jobs and memory](01-jobs-and-memory.md) and [03 · Installation trust](03-installation-trust.md).

## M1 · Requirements for every port

- Target native 64-bit execution for the kernel, services and programs. A full MMU must provide independent address spaces, hardware privilege separation and page permissions. Development and reduced-protection releases have the same minimum.
- Support preemptive scheduling, a timer, interrupt delivery, an interactive console and persistent block storage. Define how the loader discovers memory, reservations and devices. Account for the space needed by translation tables and device buffers.
- Require flash storage for the running system on physical targets. Emulated block devices remain suitable for development. Rotating disks may work as additional storage. Optimizing for their seek and write patterns is outside the initial target.
- Provide storage completion and ordering semantics sufficient for recoverable writes. Document how to make a write durable, detect failure and stop a device before retiring its buffers. Specification 08 defines the disk protocol.
- Enforce the DMA rule in M5. Identify any protection the machine lacks. A port may run on larger hardware and exploit additional resources.

**Portability.** Use each machine's protection and acceleration features where they help. Define the required guarantees in common and choose the mechanisms per port under [ADR 0007](../adr/0007-hardware-enforced-grants.md). A port can enforce the same grant by different means. Measure the effect on memory, latency and throughput. When the code is equally simple, keep assumptions about pointer width in the target ABI. A future contributor may explore a 32-bit port independently.

## M2 · x86-64 reference configuration

[ADR 0006](../adr/0006-first-reference-machine.md) selects an x86-64 PC, UEFI and NVMe. Run [P1](#p1--two-workloads-to-demonstrate) with **128 MiB of physical RAM (134,217,728 bytes)** from reset through the final native rebuild. **64 MiB is a stretch goal.** Record the smallest complete run and the performance costs of reducing memory. Keep the same protection and accounting rules at every size.

| Function | Reference configuration | Evidence to retain |
| --- | --- | --- |
| CPU and address translation | QEMU `pc-q35-10.0`, one x86-64 CPU, ring 0 microkernel and HAL, isolated ring 3 processes | CPU model, feature bits, enabled controls, actual privilege and access checks |
| Boot | OVMF starts the named Mega-DOS `Boot####` option on the GPT disk’s EFI System Partition | Firmware and variable store, selected option, actual device and file, loader build, memory map, exit and last firmware I/O |
| Discovery and interrupts | ACPI and PCIe enumeration | Supplied tables, interrupt routes, timer and preemption trace |
| Console | COM1 for input and output | DOS session log including input and background build progress |
| Storage | One [PCIe NVMe controller](https://www.qemu.org/docs/master/system/devices/nvme.html) and one persistent namespace | Controller and namespace identity, block geometry, flush behavior and power-loss results |
| Device isolation | Intel VT-d on the NVMe path | Actual requester, peers, interrupt route, permitted buffers and denied transfers |
| Network | No network device | Launch options and device inventory |

Use the serial console throughout. Graphics, USB input, multiprocessing and networking can follow. Try 4 KiB pages and the local APIC timer first. Test loss of confinement separately from P1. Exercise reset with and without an independent watchdog where available and record the next boot selection.

Pin the emulator build, CPU, versioned machine, firmware and device options for each result. Record the actual memory map. The [diagnostic](../../research/small-uefi.md) used a Nehalem CPU model. Select the required protection features separately. Discover the real topology on each boot. An ACPI DMAR table or [emulated Intel IOMMU](https://www.qemu.org/docs/master/system/invocation.html) alone cannot establish confinement. A virtual machine can demonstrate guest behavior without establishing the security of the host.

**Installed boot.** Register an active [UEFI boot option](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#load-option-processing) named Mega-DOS. Its short hard-drive device path identifies the EFI System Partition (ESP) by its GPT partition number and unique partition GUID, followed by `\EFI\MEGADOS\LOADER.EFI`. Allocate a free `Boot####` number and include it in `BootOrder` under [03 T1](03-installation-trust.md#t1--what-belongs-to-an-installation). The [named boot experiment](../../research/small-uefi.md#booting-through-a-named-efi-option) uses `Boot4D44` only as a test value.

**Firmware state.** Keep a private writable firmware variable store with the guest disk across reboots. Let firmware select the loader without a host override. For each P1 rebuild use [09 N5](09-native-tools.md#n5--proving-independence) to try the replacement once through `BootNext`. Verify which file actually ran. A successful [default-file boot](05-boot-policy.md#b1--trusted-inputs-at-loader-entry) is a separate recovery test.

## M3 · Physical accounting

Use the complete guest physical RAM map. Count reserved and firmware-owned RAM, additional memory banks, the boot image, resident services, live tables, stacks, caches, I/O buffers, editor and build tools. Count a shared physical page once and every extra translation structure at its real size. The host must supply no uncounted guest workspace or build steps. Explicit intermediate files on persistent storage are allowed.

Report installed RAM, reservations, peak physical use, resident minima and committed maxima separately. Enforce [01 J5](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). Reclaim loader memory only after its last use. Measure handoff, the first independent disk read, pager startup if used, the largest compilation and the final link. Include the pager’s code, tables, buffers and working frames in RAM. Report swap capacity reserved, peak swap use and bytes paged in and out separately from intermediate files and persistent outputs.

**Physical page count.** With the proposed 4 KiB page size, 128 MiB contains exactly 32,768 physical page frames. The 64 MiB stretch run has 16,384. Reserved frames count toward that total. Verify the installed byte count across all RAM banks against the physical memory map and reject any reference run that exceeds the limit.

## M4 · From disk loader to independent operation

Trust the platform and firmware while they control boot, including the device transfers they arrange for the trusted disk loader. Report any verification before loader entry separately. Platform firmware policy and key enrollment remain separate work.

**Protection boundary.** On the reference machine, establish effective DMA isolation before the first native device transfer or the first ordinary process runs, whichever would come first. Keep unused DMA paths blocked or confined. The trusted kernel and HAL must complete the transition even if firmware leaves a controller enabled. `ExitBootServices` ends access to boot services. It supplies no proof that transfers have stopped.

1. **Read the boot device.** Use a small platform interface backed by platform storage services or a minimal native reader. On the reference PC, use UEFI storage services. The stable loader and its configuration file live on the EFI System Partition. Its static partition and filesystem libraries locate the installation and read the boot record on `CONFIG:`.
2. **Assemble one image in RAM.** Select a permitted system and state pair under 03. For a release, verify the manifest and select only the matching startup modules and dependencies. Load the kernel, storage driver and everything needed to make the first independent read. Reject an incomplete or unauthorized combination before handoff and follow the fallback rules in 03.
3. **Transfer control.** Finish loader requests and describe the live image and reserved memory to the kernel. Preserve all pages that firmware or devices may still reach through the transition. The exact handoff format belongs to 04. Placing components directly in their final pages is a proposed way to avoid a second complete copy.
4. **Contain devices and start isolated drivers.** The HAL retires inherited device access and establishes isolation before user work. The persistent microkernel enforces memory protection, scheduling, interrupt delivery and messaging. After handoff all peripheral drivers, including storage and console, run in user space with explicit grants. The first OS disk read must succeed without calling back into the loader.

The loader must leave sufficient memory for those first processes and their page tables. A common image confers no common privilege or address space.

**NVMe takeover.** Establish a known controller state before the native driver makes its first submission. Stop firmware submissions and account for any command still able to affect RAM or media. Preserve all potentially reachable pages, including firmware queues, until the old device access has ended. Create fresh administrative and I/O queues and DMA mappings under [07 K2 and K6](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read). Never adopt firmware queues or resume their pending work. If takeover cannot be verified, withhold native access and follow K7.

**Identify the boot disk twice.** The loader records the actual boot path under [04 A3](04-execution-abi.md#a3--disk-loader-entry-and-kernel-entry). The HAL independently discovers the PCIe route and binds the DMA requester. The confined storage stack identifies the controller and namespace and reads the partition table and installation records itself. Match the namespace, disk, ESP and installation before allowing ordinary writes. A PCI address, drive number, firmware label or matching GUID in isolation is insufficient. On disagreement or ambiguity, withhold writes and report the conflicting identities. Recovery can still inspect the candidates read-only.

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

## P1 · Two workloads to demonstrate

**Scope.** P1 demonstrates interactive work and self-hosting. Both rebuild generations reproduce the same bootstrap system. The second generation tests whether the tools produced by the first can do the job again.

**Acceptance.** Both workloads must finish on the 128 MiB machine with every optional allocation and increase denied. A graphical desktop is outside the demonstration.

**Isolation is part of the result.** Require effective hardware DMA confinement throughout both native rebuilds, on the original installation and both replacement generations. Record the firmware path and the transition to protected operation separately on every boot. Prove confinement at the M4 boundary on each boot and maintain it through the workload. Test a permitted transfer and a denied transfer against each driver build. An exception under M5 may support another installation but can never qualify a P1 run. A later successful boot cannot repair a gap in this evidence.

Every boot must reach the first independent disk read in M4 using RAM alone. After that, [reserved swap](01-jobs-and-memory.md#enabling-reserved-swap) on the guest device may back ordinary commitments once the paging path is ready. Declare the capacity for the run and keep it fixed across both workloads and rebuilds. Start each boot with empty swap. No host workspace or live state may carry over through swap.

**Required comparison.** Repeat both workloads with swap disabled on the same machine, starting with the same installation, inputs and job requests. Record the M3 figures, elapsed time and interactive response for each run. Record the first failure in each incomplete workload, including the stage, requested and approved capacities, cause and condition of any unsaved edits and last working outputs. Attempt each workload independently. A reported memory shortfall in this comparison does not disqualify a successful acceptance run. The RAM-only startup requirement applies to every run.

**Interactive work.** Keep the editor and DOS prompt available during an ordinary background build. A proposed fixture is a small multi-file C utility. Save it, start compilation, make an unsaved edit, inspect the build job, run the saved version and return to the intact edit. Correct a compile error and repeat. Record input response times alongside RAM use.

**Offline independence.** Keep the network device absent from reset. From the DOS prompt on a developer installation, rebuild the disk loader, boot I/O code and static libraries, HAL, kernel, required drivers and services (including the pager if used), DOS environment, compiler, assembler, linker, native checks and image tools from local sources. Boot the result from the guest disk without replacing host files. Verify new build identities for the loader, kernel, storage driver and any active pager. Make the original tools unavailable and repeat the entire build using the replacement tools. Exercise mandatory diagnostics in both compiler generations. Closing other tools to free workspace is permitted for this workload.

**Bootstrap disk check.** Seed a reserved test extent on the developer disk for the starting system. Each guest rebuild must write and persist distinct verification data there for its own generation before reboot. Reserve it through normal allocation, outside boot records, recovery and user data. On each boot compare a fresh native read against that generation’s independently recorded expectation. Require [09 N5](09-native-tools.md#n5--proving-independence) evidence. This fixture belongs only to the bootstrap demonstration. Ordinary distribution builds and updates need no test extent or generation write.

[06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) defines the languages and checks for each target. The HAL and microkernel use restricted C23 and x86-64 assembly. Once a required Executive service uses Objective-C23, [09 N2](09-native-tools.md#when-a-service-needs-objective-c23) requires native translation and runtime support in both builds. A local translator to C23 is permitted.

Any source required to reproduce the base system remains subject to P1. Separate [application experiments](../future-goals.md#applications-and-language-support) may use cross-compilation.

## From the bootstrap system to Stage 1

The aim is to keep the bootstrap system small enough to serve as a minimal everyday OS. Give it a usable text user interface (TUI), good text editors, a shell and the tools to build and run programs. A person should be able to stop here and keep working.

In the planned build, that workstation becomes Stage 1. Demonstrate it with the desktop absent. The [future desktop](../future-goals.md) can be assembled from this system once the installation machinery exists. Neither desktop assembly nor the full application lifecycle is a condition for completing Stage 1.
