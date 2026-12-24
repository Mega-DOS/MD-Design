# 02 · Reference machine

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Independent foundation for 04 Execution ABI and 05 Boot policy

The smallest reference machine must let a person work while a program compiles. It must also be able to rebuild its own minimal system from disk. These are two distinct workloads on the same physical budget.

**Must** identifies a requirement. The proposed device configuration and test fixtures are candidates for measurement. See the [glossary](../../GLOSSARY.md), [01 · Jobs and memory](01-jobs-and-memory.md) and [03 · Installation trust](03-installation-trust.md).

## M1 · Requirements for every port

- Target native 64-bit execution for the kernel, services and programs. A full MMU must provide independent address spaces, hardware privilege separation and page permissions. Development and reduced-protection releases have the same minimum.
- Support preemptive scheduling, a timer, interrupt delivery, an interactive console and persistent block storage. Define how the loader discovers memory, reservations and devices. Account for the space needed by translation tables and device buffers.
- Require flash storage for the running system on physical targets. Emulated block devices remain suitable for development. Rotating disks may work as additional storage. Optimizing for their seek and write patterns is outside the initial target.
- Provide storage completion and ordering semantics sufficient for recoverable writes. Document how to make a write durable, detect failure and stop a device before retiring its buffers. Specification 08 defines the disk protocol.
- Enforce the DMA rule in M5. Identify any protection the machine lacks. A port may run on larger hardware and exploit additional resources.

**Portability.** When the code is equally simple, keep assumptions about pointer width in the target ABI. A future contributor may explore a 32-bit port independently.

## M2 · AArch64 reference configuration

Use one 64-bit Arm core on [QEMU’s Arm `virt` platform](https://www.qemu.org/docs/master/system/arm/virt.html). The [P1 reference runs](#p1--two-workloads-to-demonstrate) have a hard limit of **16 MiB of physical RAM (16,777,216 bytes)**. Keep the limit from reset through the final native rebuild. A virtual machine may demonstrate guest behavior. It does not establish the security of a consumer hypervisor.

| Function | Proposed first configuration | Evidence to retain |
| --- | --- | --- |
| CPU and address translation | Cortex-A53, 4 KiB pages, microkernel at EL1, user programs and peripheral drivers at EL0 | CPU features, page size, effective privilege and access checks |
| Discovery and interrupts | Device tree, GICv3 and Arm generic timer | Supplied tree, interrupt routes and preemption trace |
| Console | PL011 serial console with input and output | DOS session log including background build progress |
| Storage | Persistent flash-backed or emulated block device with a documented flush operation | Transport and controller identity, flush behavior and power-loss results |
| Device isolation | SMMUv3 on a covered PCIe path, plus a run without that protection | Which devices and peers share an isolation boundary, permitted buffers and denied transfers |
| Reset | Independent watchdog where available, plus a run without one | Reset cause and the pair selected on the next boot |

Pin the emulator version, versioned machine model, memory map, device configuration and boot path for each result. Use the supplied hardware description to locate devices. Verify the actual DMA route. The [machine-wide SMMU](https://www.qemu.org/docs/master/system/arm/virt.html#smmu-configuration) covers the PCIe topology. Its presence alone cannot establish coverage for another transport.

## M3 · Physical accounting

Use the complete guest physical RAM map. Count reserved and firmware-owned RAM, additional memory banks, the boot image, resident services, live tables, stacks, caches, I/O buffers, editor and build tools. Count a shared physical page once and every extra translation structure at its real size. The host must supply no uncounted guest workspace or build steps. Explicit intermediate files on persistent storage are allowed.

Report installed RAM, reservations, peak physical use, resident minima and committed maxima separately. Enforce [01 J5](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). Reclaim loader memory only after its last use. Measure handoff, the first independent disk read, pager startup if used, the largest compilation and the final link. Include the pager’s code, tables, buffers and working frames in RAM. Report swap capacity reserved, peak swap use and bytes paged in and out separately from intermediate files and persistent outputs.

**Physical page count.** With the proposed 4 KiB page size, 16 MiB contains exactly 4,096 physical page frames. Reserved frames count toward that total. Verify the installed byte count across all RAM banks against the physical memory map and reject any reference run that exceeds the limit.

## M4 · From disk loader to independent operation

The contract begins at the first instruction of the Mega-DOS disk loader. For this phase, assume the platform has transferred control to a trusted loader. Firmware selection, key enrollment and verification before entry are separate platform work.

1. **Read the boot device.** Use a small platform interface backed by platform storage services or a minimal native reader. On UEFI machines, the stable loader and its configuration file live on the EFI System Partition. Its static partition and filesystem libraries locate the installation and read the boot record on `CONFIG:`.
2. **Assemble one image in RAM.** Select a permitted system and state pair under 03. For a release, verify the manifest and select only the matching startup modules and dependencies. Load the kernel, storage driver and everything needed to make the first independent read. Reject an incomplete or unauthorized combination before handoff and follow the fallback rules in 03.
3. **Transfer control.** Finish boot I/O, stop outstanding transfers and describe the live image and reserved memory to the kernel. Preserve all live pages. The exact handoff format belongs to 04. Placing components directly in their final pages is a proposed way to avoid a second complete copy.
4. **Start isolated drivers.** The persistent microkernel enforces memory protection, scheduling, interrupt delivery and messaging. After handoff all peripheral drivers, including storage and console, run in user space with explicit grants. The first OS disk read must succeed without calling back into the loader.

The loader must leave sufficient memory for those first processes and their page tables. A common image confers no common privilege or address space. The [AArch64 Linux boot protocol](https://docs.kernel.org/arch/arm64/booting.html) provides a precedent for stopping DMA before handoff.

## M5 · Devices and DMA

Restrict access to device registers, interrupts and buffers. A CPU memory grant does not by itself authorize a device transfer. For each path that can perform direct memory access (DMA), determine whether an I/O memory management unit (IOMMU) or equivalent hardware can enforce the permitted range and direction for the driver and device together.

| Effective protection | Device and driver | Required behavior |
| --- | --- | --- |
| Hardware isolation covers the path | Any pair | Confine transfers to approved buffers and operations before enabling DMA. |
| Missing or ineffective | Either untrusted, or the pair lacks approval | Keep DMA disabled. Use a safe alternative if available. |
| Missing or ineffective | Exact trusted combination approved under 03 | DMA may be enabled with an explicit reduced-protection disclosure. |
| Devices inseparable in hardware | Different grants would be needed | Decline any assignment that would expose another device’s resources. |

Check the [actual isolation group](https://docs.kernel.org/driver-api/vfio.html#groups-devices-and-iommus), including peers that can communicate outside the remapping unit. Changing the driver or device requires reevaluation. If confinement fails on an essential device and no permitted path exists, the release cannot claim a successful startup.

After cancellation, prevent new submissions. Stop or finish outstanding transfers, retire stale CPU and device mappings and ensure no device still has access before reassigning pages. Retain the physical charge for the entire interval.

## M6 · Protection and recovery

Enforce separation between processes, including within a job. A user process must not modify kernel code. Provide a preemption path independent of cooperation by the running program.

**Proposed page permission rule.** Keep stacks non-executable. Never allow the same physical page to be writable and executable at the same time, even through different mappings.

Use an independent watchdog wherever available. Without one, a frozen system may need a manual reset. Either way the next boot follows the same rollback policy. The [UEFI boot watchdog](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html) stops when boot services end. Test the transition separately on applicable ports.

Use supported protections such as privileged access restrictions, pointer authentication, branch target identification and memory tagging where the port and tools support them. Obtain adequate entropy before generating release secrets. Identify any limits on verified startup and protection against restoring older disk contents. The later isolated developer VM requires hardware virtualization on its host.

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 02-A · M1, M6 | Run a busy loop alongside the console. Attempt to read a sibling’s private page and write kernel code. Under the proposed page rule, also try to execute the stack and request a writable alias of an executable page. | The console still runs. Forbidden accesses fault. Explicitly permitted shared reads succeed. Under the proposal, the alias request fails. |
| 02-B · M2–M4 | Change to another supported storage controller, retire loader I/O and read a known block through the selected driver. Repeat with a required module missing, then with one from another release. | The selected user-space driver reads the block. Neither incomplete nor mixed images receive control. The loader selects a permitted fallback or recovery. |
| 02-C · M2, M5 | Exercise allowed and out-of-range transfers. Repeat without confinement, first with one half of a pair trusted and then with an explicitly approved pair. Also try assigning different permissions to inseparable peers. | Only granted transfers succeed under isolation. Without it, unapproved DMA stays disabled and an authorized exception is visible to the owner. The conflicting assignment fails. |
| 02-D · M3, M5 | Cancel the allocating job during device I/O. Observe when its pages return to use. | No live page is counted free or reassigned before all access has ended. |
| 02-E · M6 | Freeze an attempted trial before the storage service starts, with and without a watchdog. | Automatic reset where supported, manual reset if needed otherwise. Both paths immediately select the permitted fallback or recovery. |

## P1 · Two workloads to demonstrate

**Acceptance.** Both workloads must finish on the 16 MiB machine with every optional allocation and increase denied. A graphical desktop is outside the demonstration.

Every boot must reach the first independent disk read in M4 using RAM alone. After that, [reserved swap](01-jobs-and-memory.md#enabling-reserved-swap) on the guest device may back ordinary commitments once the paging path is ready. Declare the capacity for the run and keep it fixed across both workloads and rebuilds. Start each boot with empty swap. No host workspace or live state may carry over through swap.

**Required comparison.** Repeat both workloads with swap disabled on the same machine, starting with the same installation, inputs and job requests. Record the M3 figures, elapsed time and interactive response for each run. Record the first failure in each incomplete workload, including the stage, requested and approved capacities, cause and condition of any unsaved edits and last working outputs. Attempt each workload independently. A reported memory shortfall in this comparison does not disqualify a successful acceptance run. The RAM-only startup requirement applies to every run.

**Interactive work.** Keep the editor and DOS prompt available during an ordinary background build. A proposed fixture is a small multi-file C utility. Save it, start compilation, make an unsaved edit, inspect the build job, run the saved version and return to the intact edit. Correct a compile error and repeat. Record input response times alongside RAM use.

**Offline independence.** Disconnect the network before the first build. From the DOS prompt on a developer installation, rebuild the disk loader, boot I/O code and static libraries, HAL, kernel, required drivers and services (including the pager if used), DOS environment, compiler, assembler, linker, native checks and image tools from local sources. Boot the result from the guest disk without replacing host files. Verify new build identities for the loader, kernel, storage driver and any active pager. Make the original tools unavailable and repeat the entire build using the replacement tools. Exercise mandatory diagnostics in both compiler generations. Closing other tools to free workspace is permitted for this workload.

[06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build) defines the languages and checks for each target. The HAL and microkernel use restricted C23 and AArch64 assembly. Once a required Executive service uses Objective-C23, [09 N2](09-native-tools.md#when-a-service-needs-objective-c23) requires native translation and runtime support in both builds. A local translator to C23 is permitted.

Later, run an Objective-C application and a Swift application separately under the reference limit, including their runtimes. Those application tests may use cross-compilation and are independent of P1. Any source required to reproduce the base system remains subject to P1.
