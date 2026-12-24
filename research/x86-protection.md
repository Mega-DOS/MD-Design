# What do four x86 rings buy Mega-DOS?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Wayfinder #11](https://github.com/Mega-DOS/MD-Design/issues/11) · 24 December 2026 · [ADR 0007](../docs/adr/0007-hardware-enforced-grants.md) adopts the privilege split and direct hardware access under grants. The specific mechanisms below are candidates for implementation. Section numbers refer to [Intel’s Software Developer’s Manual](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html) (SDM), revision 093.

**Use ring 0 for the HAL and microkernel. Run every driver, Executive service and application in ring 3, each in its own process.** Keep grants, message delivery and revocation common to x86-64 and a later AArch64 port. Keep the choice of entry instruction, register assignments, page tables and interrupt controllers behind [04 A6](../docs/specs/04-execution-abi.md#calling-a-service) and [07 K1](../docs/specs/07-microkernel-and-hal.md#k1--what-stays-in-the-kernel).

## Why leave rings 1 and 2 unused?

Intel retains four current privilege levels (CPLs). A ring 1 driver cannot load CR3. Yet if a kernel queue is mapped supervisor-writable in the active address space, ordinary stores from rings 0, 1 and 2 all pass the same paging check. Only CPL 3 gets user checks. Removing that queue from the driver's page tables would do the isolation work. [SDM 3A §6.5](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=174), [§6.9](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=191), [§5.6.1][pages].

Segment descriptors still govern control transfers. In 64-bit code, CS, DS, ES and SS have effective bases of zero. FS and GS retain useful bases for thread or processor data. Code and data segment limits supply no runtime bounds. A driver cannot be fenced inside a segment of shared kernel memory. [SDM 3A §3.4.4](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=97), [§§6.2.1–6.3.1](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=171).

Intel’s [call gate example](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=185) gives system components different entry rights. That fits a layered, mutually trusted kernel. It cannot stop an erroneous store through a pointer to a supervisor-writable queue. There is also a long-term cost. With [Flexible Return and Event Delivery (FRED) enabled](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=265), hardware transitions support only CPL 0 and 3. Making any service depend on CPL 1 or 2 would rule out that mode.

### A comparison with Windows

Windows separates [kernel routines](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/windows-kernel-mode-kernel-library) from [Executive managers](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/windows-kernel-mode-executive-support-library) as software interfaces. The Executive runs inside `Ntoskrnl.exe`. Ordinary kernel drivers [share system space](https://learn.microsoft.com/en-us/windows-hardware/drivers/gettingstarted/user-mode-and-kernel-mode) and can damage another component with a stray store. The [traditional x86 split](https://learn.microsoft.com/en-us/windows/win32/procthread/isolated-user-mode--ium--processes) uses rings 0 and 3. Windows can add a different boundary using [hypervisor-enforced virtual trust levels](https://learn.microsoft.com/en-us/virtualization/hyper-v-on-windows/tlfs/vsm).

For Mega-DOS, the consequential question is whose state a bad pointer can change. Keep the [Executive job](../GLOSSARY.md#programs-and-authority) as a common resource budget with private process mappings. The file service can have a grant to request a read while lacking any mapping of the driver's submission queue.

## What the guest actually did

The [ring probe](../scripts/probe-uefi/rings.S) booted from the emulated NVMe disk and left UEFI boot services. It installed its own page tables, descriptor tables, TSS and exception handlers. It ran the same instructions at each CPL with one page-table root and IOPL zero. An interrupt gate returned each result to ring 0. The handler checked the saved CS privilege bits. The fault handlers checked the faulting instruction, error code and, for a page fault, the address. The test checked the queue word after every attempt.

| CPL | Read supervisor sentinel | Write supervisor queue word | Read CR3 | Read COM1 `0x3FD` | Read neighbor `0x3FE` |
| --- | --- | --- | --- | --- | --- |
| 0 | Yes | Changed | Yes | Yes | Yes |
| 1 | Yes | Changed | #GP | #GP | #GP |
| 2 | Yes | Changed | #GP | #GP | #GP |
| 3 with one port allowed | #PF | Unchanged, #PF | #GP | Yes | #GP |
| 3 after revocation | #PF | Unchanged, #PF | #GP | #GP | #GP |

`#PF` means page fault and `#GP` means general protection fault. The TSS bitmap denied all ports for the first three rows. CPL 0 bypassed the bitmap at IOPL zero. Ring 0 cleared the bit for `0x3FD` before the fourth row and set it again before the fifth. Between the two ring 3 tests only the selected port result changed. The bitmap permits writes to that port too. The probe issued only reads there.

**Reproduce on QEMU only.** Use the [firmware and host prerequisites](small-uefi.md#repeat-the-experiment) from the boot study. The test deliberately uses coarse 2 MiB supervisor mappings, a 4 KiB user alias of its own code and fixed emulated serial ports. This is a controlled permissions test with trusted instructions and interrupts masked. It is unsuitable for physical machines or untrusted code.

```sh
probe=scripts/probe-uefi
work=$(mktemp -d)
python3 "$probe/build.py" --rings "$work/disks"
for ram in 128 64; do
  python3 "$probe/run.py" x86_64 "$ram" "$work/disks/esp.raw" \
    "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd" --console --rings
done
```

Both sizes, and a serial-only run at 128 MiB, produced `RINGS 0=00 1=0E 2=0E 3=1B revoked=1F` on UTM's QEMU 10.0.12 under TCG, `pc-q35-10.0` with one `Nehalem` CPU. The hexadecimal fault bits are 01 for the sentinel, 02 for CR3, 04 for the selected port, 08 for its neighbor and 10 for the queue write. The runner rejects a different result. These tests leave physical laptops, interrupt remapping, DMA confinement, multi-CPU revocation and performance untested.

## Proposed minimum before user code

- **Own the mappings.** Start with [four-level paging and 4 KiB pages](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=133). Require [execute disable][probe], set `IA32_EFER.NXE` and `CR0.WP`, and [deny writes to executable frames](../docs/specs/02-reference-machine.md#m6--protection-and-recovery) across every alias, including any kernel mapping of RAM. Keep stacks non-executable with guard pages. Protect tables and kernel data from user access. Invalidate stale translations on [all affected processors](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=164) before reusing a frame.
- **Keep kernel memory out of user page tables on susceptible or unidentified CPUs.** Leave only the supervisor mappings necessary for entry and exit. [Intel’s guidance on Rogue Data Cache Load](https://www.intel.com/content/www/us/en/developer/articles/technical/software-security-guidance/advisory-guidance/rogue-data-cache-load.html) explains why architectural permission checks alone can be insufficient. [Sharing lower-level user tables](https://docs.kernel.org/arch/x86/pti.html) allows a second root for 4 KiB per process, plus entry structures and transition costs. Qualify other speculation mitigations separately.
- **Own entry and preemption.** Install protected descriptor and interrupt tables. Load a [64-bit task state segment (TSS)](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=313) per active logical processor. Use `RSP0` for ordinary user interrupts and separate [interrupt stack table entries](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=224) for double fault and nonmaskable interrupt. Bound nesting. Prove a [local APIC timer](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=438) preempts a spinning process.
- **Switch the whole thread.** Initialize and restore general registers, user flags, FS/GS state and all enabled numerical state. With only x87, MMX and SSE state, budget [512 bytes for `FXSAVE64`](https://cdrdv2-public.intel.com/929353/253666-093-sdm-vol-2a.pdf#page=530) per thread. Before exposing AVX, configure `CR4.OSXSAVE` and `XCR0`, size each standard save area from [CPUID leaf 0Dh, subleaf 0, EBX](https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf#page=323) and test preemption between distinct register patterns.

## Two ways into the same IPC operation

For a first implementation, a single [DPL 3 interrupt gate](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=219) targeting ring 0 gives `INT n` a hardware stack switch. Keep device gates privileged. Return through a checked `IRETQ` frame. Reserve RCX and R11 as clobbered in either proposal so the logical inputs and results can survive a change of entry mechanism.

For frequent calls, measure [`SYSCALL`](https://cdrdv2-public.intel.com/929354/253667-093-sdm-vol-2b.pdf#page=707) with conventional IDT delivery and FRED disabled. Check [CPU support](https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf#page=526), configure STAR, LSTAR and FMASK, then enable EFER.SCE. Hardware saves the return address in RCX and flags in R11. **RSP still belongs to the caller.** Mask interrupts, single stepping, direction and AC on entry. Save user RSP and establish a trusted stack before any push or C call. Test nonmaskable entry during that transition. Keep `IRETQ` initially. [`SYSRETQ`](https://cdrdv2-public.intel.com/929354/253667-093-sdm-vol-2b.pdf#page=717) needs a proven safe return context, including a canonical user RIP and sanitized flags. [Linux’s entry code](https://github.com/torvalds/linux/blob/v6.12/arch/x86/entry/entry_64.S#L59-L121) illustrates both paths.

Neither path serializes [reply publication](../docs/specs/07-microkernel-and-hal.md#keeping-the-reply-page-stable). Keep the pin and exact mapping reference through commitment or cancellation. Sibling threads share the mapping. The caller still owes buffer privacy. User protection keys cannot enforce it against a hostile sibling because [user code can write PKRU](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=83).

## Give a driver only its device

1. **Port I/O.** Return to users with IOPL 0 and interrupts enabled. This keeps `CLI` and `STI` privileged. Initially put the I/O bitmap base beyond the TSS limit to deny every port. For a direct port grant, clear only the bits corresponding to the permitted ports. A doubleword needs four clear bits. A full bitmap costs 8 KiB plus one all-ones terminator per active copy. Mediate narrower operations such as read-only access. [SDM 1 §§20.5.1–2](https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf#page=435).
2. **Revocation.** Derive the active bitmap from live grants on every dispatch or migration. On revocation prevent redispatch with stale rights, interrupt every affected processor, install the reduced permissions and await acknowledgement before reassignment. Preserve independent grants. [Linux’s TSS refresh](https://github.com/torvalds/linux/blob/v6.12/arch/x86/kernel/process.c#L396-L449) shows why a shorter replacement must clear the old tail. Drain prior device work separately under [K6](../docs/specs/07-microkernel-and-hal.md#k6--interrupts-and-device-access).
3. **Memory-mapped registers.** Never grant a whole PCI BAR by default. QEMU 10.0.0 NVMe [normally](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L8506-L8507) places [MSI-X interrupt programming in BAR0](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L8123-L8159) on [4 KiB boundaries](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L8009-L8037). Map only authorized register and doorbell pages. Keep PCI configuration, bus mastering and interrupt routing in the HAL. Mediate mixed pages or decline assignment.
4. **DMA and interrupts.** Check the actual requester, peers, firmware reservations and active VT-d unit. Before bus mastering, restrict queues and buffers by direction in a dedicated domain. Validate interrupt sources separately and block compatibility-format bypass. A DMAR table alone proves none of this. Apply [M5](../docs/specs/02-reference-machine.md#m5--devices-and-dma) and [T4](../docs/specs/03-installation-trust.md#t4--scope-of-trust) if confinement fails. [Intel VT-d 4.1 §§3.4, 3.7, 5.1, 8.1–4, 9.9, 11.4.4][vtd].
5. **Retirement.** Start with endpoint address translation disabled. Stop submissions, fence the device, invalidate device mappings and interrupt entries and verify drain completion. Memory draining excludes peer traffic. A drained interrupt can still be pending in a local APIC. Quarantine reachable pages and old bindings until safe. [VT-d §§6.5.3–5][vtd].

**A raw controller grant carries disk authority.** VT-d confines memory traffic. The [NVMe write command](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L3488-L3527) independently selects disk blocks. A driver with control of the queues could overwrite the wrong volume using an authorized RAM buffer. [ADR 0007](../docs/adr/0007-hardware-enforced-grants.md#who-can-write-the-disk) trusts the native controller driver with all exposed media and leaves narrower client grants to volume and filesystem services.

## What UEFI left running

**On the measured Q35 profile, firmware exit left the NVMe controller enabled with bus mastering permitted and VT-d translation off.** The guest made no native storage requests. These observations establish the controller state at the sampling point. They cannot tell us whether a request was outstanding, whether translation was ever enabled earlier, or how an Intel laptop behaves.

For the [same firmware, machine, tools and disposable disk](small-uefi.md#repeat-the-experiment), add `--handoff` to the ordinary x86-64 NVMe run. After the guest reports successful `ExitBootServices` and spins, the [runner](../scripts/probe-uefi/run.py) pauses the guest through QMP. It locates the PCI configuration space, NVMe BAR0 and Intel IOMMU in QEMU's memory map and reads their registers from the host. It neither programs a controller nor substitutes for guest discovery. With `disk` and `fw` set as in the boot study, run from the repository root.

```sh
for ram in 128 64; do
  python3 scripts/probe-uefi/run.py x86_64 "$ram" "$disk" \
    "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd" --handoff
done
```

Repeat with `--console`. All four samples gave the same status values.

| Register | Value | Meaning |
| --- | --- | --- |
| PCI command, `00:01.0` | `0x0007` | [Bus master enable](https://github.com/qemu/qemu/blob/v10.0.0/include/standard-headers/linux/pci_regs.h#L37-L41) set |
| NVMe CC, CSTS | `0x00460001`, `0x00000001` | [Controller enable and ready](https://github.com/qemu/qemu/blob/v10.0.0/include/block/nvme.h#L124-L202) both set |
| VT-d [global status](https://github.com/qemu/qemu/blob/v10.0.0/hw/i386/intel_iommu_internal.h#L30-L38) | `0x00000000` | [Translation and interrupt remapping status](https://github.com/qemu/qemu/blob/v10.0.0/hw/i386/intel_iommu_internal.h#L137-L145) both clear |

The admin queue addresses were still programmed. In the 128 MiB serial guest ASQ and ACQ were `0x06755000` and `0x06756000`. Adding the console devices changed them to `0x066BC000` and `0x066BD000`. [EDK II allocates queue memory as boot services data](https://github.com/tianocore/edk2/blob/edk2-stable202608/MdeModulePkg/Bus/Pci/NvmExpressDxe/NvmExpress.c#L1034-L1067). Keep potentially reachable pages reserved until the old controller state is retired, including I/O queues and buffers outside the two administrative queues.

The [GPT and FAT32 runs](small-uefi.md#booting-the-reference-gpt-disk) reproduced the serial results. [ADR 0007](../docs/adr/0007-hardware-enforced-grants.md#who-stops-the-controller) assigns independent takeover and emergency stop to the HAL.

**Candidate NVMe reset procedure for #11.** Block new work, preserve all exposed pages, reset the controller, establish that old DMA and disk work have ended and invalidate old translations and interrupt routes. Use a bounded wait. In QEMU 10.0.0 [clearing the enable bit triggers a reset path](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L7372-L7386) that [drains namespaces and frees queues](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ctrl.c#L7123-L7190). The [backend drain and flush](https://github.com/qemu/qemu/blob/v10.0.0/hw/nvme/ns.c#L636-L646) are distinct. A cleared ready bit alone cannot establish persistence, undo an earlier write or prove every part of teardown. Verify the actual emulator build and physical targets independently. Test a delayed write, a stuck device and a dead driver before relying on this path.

**Evidence still needed.** The measured firmware interval has no demonstrated DMA confinement. Record the trusted firmware interval separately. Demonstrate the transition to effective isolation before the first native transfer or ordinary process. For [P1](../docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate), verify fresh mappings and queues, allowed and denied DMA and independent disk access on the initial boot and both replacements. The diagnostic reaches none of those milestones.

## Hardware worth enabling and measuring

Record [advertised features][probe] and actual enablement separately on Q35 and both Intel laptops. The [boot probe](small-uefi.md) uses [Nehalem](https://github.com/qemu/qemu/blob/v10.0.0/target/i386/cpu.c#L2765-L2783), a useful fallback test. Measure resident bytes and call latency at 128 MiB and again at the 64 MiB stretch goal.

| Priority | Mechanism and condition |
| --- | --- |
| Enable when present | [SMEP and SMAP][pages] prevent supervisor execution from user pages and restrict supervisor data access. Clear AC on every kernel entry when SMAP is active. Open access only for checked copies and close it on faults too. [UMIP](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=78) also restricts descriptor-table queries. |
| Test for kernel hardening | [Supervisor protection keys](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=148) can restrict data access to selected supervisor pages when supported. Access depends on `IA32_PKRS`, independent of the ring number within supervisor mode. Account for permission changes, interrupts and restoration. |
| Qualify with native tools | [CET shadow stacks and indirect branch tracking](https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf#page=411) have [separate feature bits](https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf#page=466). Test stack switching, returns, fault recovery and compiler-generated landing instructions before enabling each. |
| Measure as optimizations | Try [PCID and independently enumerated INVPCID](https://docs.kernel.org/arch/x86/pti.html) on cross-process calls. Invalidate both user and kernel contexts on revocation and before tag reuse. Compare [TSC deadline mode](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=439) with ordinary APIC one-shot timers. |
| Reserve for the developer VM | [VMX and extended page tables](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=166) can isolate guest execution and memory. Native drivers can use [VT-d without a hypervisor (§2.5.1.1)][vtd]. |

[pages]: https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=145
[probe]: https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf#page=117
[vtd]: https://cdrdv2-public.intel.com/774206/vt-directed-io-spec%20.pdf
