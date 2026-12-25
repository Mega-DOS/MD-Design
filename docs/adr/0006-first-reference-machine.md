# Start on an x86-64 PC with UEFI and NVMe

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** Build for x86-64 first. Use UEFI and NVMe on a QEMU Q35 PC so we can exercise the same loader architecture and storage protocol on the Intel laptops available for development. [ADR 0011](0011-kernel-boundary.md) brings forward a second UEFI boot on AArch64 for portability testing. A complete Arm workstation, including a possible Raspberry Pi port, remains a future target.

The [first demonstration](../specs/02-reference-machine.md#m2--x86-64-reference-configuration) uses QEMU `pc-q35-10.0`, one x86-64 CPU, OVMF, ACPI and PCIe, Intel VT-d and a single NVMe controller with one namespace. Use a named UEFI boot option for `\EFI\MEGADOS\LOADER.EFI` on the GPT disk’s EFI System Partition. A dedicated disk also carries `\EFI\BOOT\BOOTX64.EFI`. Preserve other systems’ boot choices under [03 T1](../specs/03-installation-trust.md#installing-alongside-other-systems). Use COM1 for interaction and omit the network device.

The [named boot experiment](../../research/small-uefi.md#booting-through-a-named-efi-option) followed the EFI partition across a PCI slot change. After handoff the native storage stack must independently match the boot namespace, disk, partition and installation before ordinary writes. During the bootstrap demonstration, try each rebuilt loader once with `BootNext` while retaining the working loader. Each rebuild also writes distinct test data for its own driver to read on the next boot. Distribution builds have no such fixture.

## Why 128 MiB

The original AArch64 machine and 16 MiB ceiling forced us to account for the whole system. [Disk boot experiments](../../research/small-uefi.md) showed how much that ceiling would make the firmware choice drive the design. At 64 MiB the PC reached the loader with less than 16 MiB free before leaving boot services. At 128 MiB it had almost 80 MiB free at that point.

Use **128 MiB from reset** for [both P1 workloads](../specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) and **64 MiB as a stretch goal**. Measure smaller working sets alongside response time and build time. Spend memory where the measured benefit warrants it. The supported minimum remains to be demonstrated. This changes the workstation budget in [ADR 0002](0002-restricted-c.md) and [ADR 0003](0003-core-and-userland.md) and leaves their language rules intact.

## Consequences

Use the processor's protection and performance features directly. Specify what each grant allows, what must fault and when access has ended. Keep register assignments, page table formats, interrupt routing and device discovery in the relevant port. A second port can supply its own mechanisms without changing service contracts or disk formats.

The Arm measurements remain useful comparisons. Repeat target-dependent compiler, stack, protection and device tests on x86-64. The UEFI experiment establishes entry and exit only. The first independent read, interactive work and both offline rebuilds remain open.
