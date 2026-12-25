# How small can a stock 64-bit UEFI machine be?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Wayfinder #11](https://github.com/Mega-DOS/MD-Design/issues/11) · 24 December 2026 · Boot experiment. [ADR 0006](../docs/adr/0006-first-reference-machine.md) adopted x86-64, UEFI, NVMe and a 128 MiB reference budget after this comparison.

**Keep UEFI. Start at 128 MiB and measure down.** Two standard QEMU boards loaded a 64-bit EFI program from NVMe, supplied a linear framebuffer and reached code running after `ExitBootServices`. At 64 MiB the PC still worked, with only 15.72 MiB free before exit. Upstream Arm firmware stopped in memory initialization. A separate PC boot sector reached 64-bit execution at 16 MiB with SeaBIOS. That answers the emulation question without requiring a legacy boot path in Mega-DOS.

## Alternatives considered

- **For a path to the two Intel laptops**, choose x86-64 `pc-q35-10.0`, OVMF, ACPI, one PCIe NVMe disk and Intel IOMMU. Keep a serial log in QEMU and capture the firmware framebuffer information before exit. Use 64 MiB as a second test to expose oversized startup allocations. The two laptops give us independent firmware and devices to test with the same loader architecture.
- **For the shortest path through the existing drafts**, choose AArch64 `virt-10.0`, Cortex-A53, GICv3, ArmVirt, `acpi=off`, SMMUv3, PL011 and modern virtio block over PCI. This keeps the [execution ABI](../docs/specs/04-execution-abi.md#a1--calls-between-c-and-assembly), [kernel](../docs/specs/07-microkernel-and-hal.md) and [storage experiment](virt-storage.md) aligned. NVMe also booted on this board. A PC port requires its own calling convention, COFF relocations, exception entry, page tables, timer, interrupt controller and DMA setup. Sharing PE32+ and UEFI leaves that work ahead.

The target is **boot from a minimal modern 64-bit UEFI machine, work during a compile, then rebuild twice offline**. Pin the guest and charge every byte from reset as [02 M3 and P1](../docs/specs/02-reference-machine.md#m3--physical-accounting) require. Use 128 MiB as the first reproducible test size. Establish a supported minimum from the workloads. The guest disk here contains only a diagnostic.

## Measured loader budget

The [probe](../scripts/probe-uefi/probe.c) reads the [UEFI memory map](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-getmemorymap), then reports over COM1 or PL011 **only after a successful exit**. The table uses MiB. The loader itself and its map buffer account for 12 pages in each successful row.

| Guest and devices | Installed | Free before exit | Largest free descriptor | Boot services | Hardware description |
| --- | ---: | ---: | ---: | ---: | --- |
| Q35, NVMe, VGA and USB | 64 | 15.72 | 8.05 | 42.03 | ACPI, DMAR, MCFG |
| Q35, NVMe, VGA and USB | 128 | 79.72 | 39.68 | 42.03 | ACPI, DMAR, MCFG |
| Arm virt, NVMe, ramfb and USB, ACPI off | 64 | — | — | — | Firmware assertion |
| Arm virt, NVMe, ramfb and USB, ACPI off | 128 | 88.29 | 64.00 | 28.96 | Device tree |
| Arm virt, virtio PCI, serial, ACPI off | 128 | 91.58 | 64.00 | 28.67 | Device tree |
| Arm virt, NVMe, serial, default ACPI | 128 | 91.46 | 64.00 | 28.79 | ACPI, IORT, MCFG |

**Timing matters.** Free means `EfiConventionalMemory` in the final map **before** exit. The largest descriptor is included in that figure. The firmware still owns the boot services pages while the loader assembles the image. At 64 MiB on Q35, free and boot services pages sum to 57.75 MiB. The OS must take over live stacks, tables and other references before reusing those pages. In the [Q35 handoff check](x86-protection.md#what-uefi-left-running), the NVMe controller still held firmware queue addresses after exit. We did not allocate that sum or run a kernel. An 8 MiB contiguous staging buffer would almost exhaust the largest reported free descriptor on that PC. [02 M4](../docs/specs/02-reference-machine.md#m4--from-disk-loader-to-independent-operation) proposes loading directly into final pages.

**Discovery matters too.** Both upstream Arm builds exposed ACPI and no device tree by default. Disabling ACPI in the tested 202608 build exposed a device tree through the [UEFI configuration table](https://uefi.org/specs/UEFI/2.11/04_EFI_System_Table.html). Q35 exposed an Intel DMA remapping table (DMAR). Arm with ACPI exposed an I/O remapping table (IORT). The probe checks the [XSDT signatures](https://uefi.org/sites/default/files/resources/ACPI_Spec_6_5_Aug29.pdf#page=172) only. Finding a table says nothing about whether a device is confined.

**Display.** On Q35, VGA and a USB keyboard behind xHCI reduced free memory by about 0.27 MiB compared with serial alone. The display has separate device memory. On Arm, `ramfb` reduced the combined free and boot services count by 3 MiB compared with serial and the same NVMe disk. The tested `virtio-gpu-pci` exposed [UEFI graphics](https://uefi.org/specs/UEFI/2.11/12_Protocols_Console_Support.html#efi-graphics-output-protocol) but failed the linear framebuffer check. VGA and `ramfb` passed it. This checks mode metadata only. No pixels were drawn, keys read or device RAM counted as general-purpose RAM.

### One glyph after firmware exit

For the [first local display](../docs/specs/02-reference-machine.md#first-local-display) review, we ran a separate, temporary variant of [the EFI probe](../scripts/probe-uefi/probe.c). We used the same [QEMU build and x86 firmware](#repeat-the-experiment), 128 MiB, the GPT fallback path and VGA at PCI `00:02.0` without a USB controller. The probe copied the active mode before `ExitBootServices`. After successful exit it wrote a single white asterisk on black using CPU stores to display memory and reported on COM1.

OVMF supplied 1280 × 800 pixels, 1280 pixels per scan line, format 1 and a 4,096,000-byte extent starting at `0x80000000`. The test accepted only direct 32-bit RGB or BGR modes with a valid extent. At (8, 64) it drew the eight rows `00 24 18 7E 18 24 00 00` scaled eightfold on each axis. All 4,096 pixels of that rectangle matched a QMP `screendump`. With VGA absent, the same image reported over COM1 and skipped the stores.

This verifies the inherited display mode in the diagnostic. Testing a native mapping, arbitrary text, scrolling and continued interaction after the microkernel takes control remains ahead. The ordinary memory probe above still checks metadata only.

## What sets the lower limit?

**Firmware version changes the available memory.** The table above uses EDK II 202608. For comparison, with both code and variables from [QEMU 10.0.0](https://github.com/qemu/qemu/commit/065e2ecf79cdf7da94542caab2b847de57035d8c) (EDK II 202408), serial and NVMe, the 64 MiB PC had 19.70 MiB free and the 128 MiB Arm guest had 94.35 MiB free. Using the same serial configurations with the newer firmware gave 15.99 and 91.46 MiB respectively. Pin the firmware as well as the board.

- **ArmVirt.** Both [202408](https://github.com/tianocore/edk2/blob/edk2-stable202408/ArmVirtPkg/Library/QemuVirtMemInfoLib/QemuVirtMemInfoPeiLibConstructor.c#L98-L110) and [202608](https://github.com/tianocore/edk2/blob/edk2-stable202608/ArmVirtPkg/Library/QemuVirtMemInfoLib/QemuVirtMemInfoPeiLibConstructor.c#L100-L111) stopped at `NewSize >= 0x08000000` with 64 MiB. The [202408 memory layout](https://github.com/tianocore/edk2/blob/edk2-stable202408/ArmVirtPkg/MemoryInitPei/MemoryInitPeim.c#L82-L101) puts permanent early firmware RAM in the upper half of the first 128 MiB. The [64 MiB flash file](https://github.com/qemu/qemu/blob/v10.0.0/roms/edk2-build.config#L95-L120) is a separate quantity.
- **Other Arm firmware.** UTM 5.0.9’s own Arm firmware with NVMe and [Debian U-Boot](https://packages.debian.org/trixie/all/u-boot-qemu/filelist) 2025.01-3+deb13u1 with virtio PCI both reached the same EFI marker at 64 MiB. The first supplied ACPI and the second a device tree. U-Boot implements an [embedded UEFI profile](https://docs.u-boot.org/en/latest/develop/uefi/uefi.html). The 128 MiB check belongs to particular firmware builds.
- **OVMF.** The [202408 X64 build](https://github.com/tianocore/edk2/blob/edk2-stable202408/OvmfPkg/OvmfPkgX64.fdf#L63-L112) expands firmware volumes above an [8 MiB base](https://github.com/tianocore/edk2/blob/edk2-stable202408/OvmfPkg/Include/Fdf/OvmfPkgDefines.fdf.inc#L106) and needs [temporary space through 26 MiB plus 64 KiB](https://github.com/tianocore/edk2/blob/edk2-stable202408/OvmfPkg/Include/Fdf/FvmainCompactScratchEnd.fdf.inc#L43-L65). The 16 MiB run failed decoding the firmware. Its [64 MiB allowance](https://github.com/tianocore/edk2/blob/edk2-stable202408/OvmfPkg/PlatformPei/MemDetect.c#L196-L264) can [shrink to fit](https://github.com/tianocore/edk2/blob/edk2-stable202408/OvmfPkg/PlatformPei/MemDetect.c#L313-L397). A serial Q35 with virtio PCI reached exit at 48 MiB with just 3.73 MiB free. [Secure Boot with SMM](https://github.com/qemu/qemu/blob/v10.0.0/pc-bios/descriptors/50-edk2-x86_64-secure.json) has different reservations and remains untested.
- **SeaBIOS control.** [Q35’s legacy firmware](https://github.com/qemu/qemu/blob/v10.0.0/hw/i386/pc_q35.c#L344-L350) loaded a [512-byte boot sector](../scripts/probe-uefi/long.S) from virtio PCI. At 16 MiB it enabled paging and long mode, then printed `MD64` using register `r8`. [SeaBIOS enters at 0x7C00](https://github.com/coreboot/seabios/blob/rel-1.16.3/src/boot.c#L864-L914). The guest supplies the mode switch. There is no EFI handoff in this control.

## Which laptop to try first?

**Try the MSI GE63 Raider RGB first.** MSI lists the HM370 chipset, a PCIe Gen3 NVMe M.2 slot, a second M.2 slot supporting NVMe or SATA, and a 2.5-inch SATA bay on the [8RE](https://www.msi.com/Laptop/GE63-Raider-RGB-8RE/Specification), [8RF](https://www.msi.com/Laptop/GE63-Raider-RGB-8RF/Specification) and [9SF](https://www.msi.com/Laptop/GE63-RAIDER-RGB-9SF/Specification). If a slot is free and exposes a separate NVMe controller, we can give Mega-DOS a dedicated test disk. Confirm the exact variant, installed drives and [possible Intel storage remapping](https://github.com/torvalds/linux/blob/v6.12/drivers/ata/ahci.c#L1628-L1659) first. MSI documents [F11 for the one-time USB boot menu](https://us.msi.com/support/technical_details/NB_OS_USB_Device_Detection).

**Use the Intel Dell 14-inch 2-in-1 as a second firmware test.** Its model number is unknown. Two examples illustrate why the distinction matters.

| Example only | Disk | Firmware defaults in the manual |
| --- | --- | --- |
| Inspiron 14 7440 2-in-1 | [M.2 2230 PCIe Gen4 NVMe](https://www.dell.com/support/manuals/en-us/inspiron-14-7440-2-in-1-laptop/inspiron-14-7440-2in1-owners-manual/storage?guid=guid-381dc6f8-242a-41ce-b4b2-fbf5cbd0287c&lang=en-us) | [UEFI only, USB boot, Secure Boot and VT-d enabled, RAID On selected](https://www.dell.com/support/manuals/en-us/inspiron-14-7440-2-in-1-laptop/inspiron-14-7440-2in1-owners-manual/system-setup-options?guid=guid-45c031a4-80e5-48dc-9c0c-e498ff5e2912&lang=en-us) |
| Dell 14 Plus 2-in-1 DB04250 | [M.2 2230 PCIe Gen4 NVMe](https://www.dell.com/support/manuals/en-us/dell-db04250-2-in-1-laptop/dell-14-plus-db04250_om/storage?guid=guid-a00459e0-2a64-449c-9f02-581bf2e3c2cf&lang=en-us) | [USB boot and Secure Boot enabled, M.2 port enabled](https://www.dell.com/support/manuals/en-us/dell-db04250-2-in-1-laptop/dell-14-plus-db04250_om/bios-setup-options?guid=guid-f4ad12d1-03ee-4692-b64f-7d93f0e1507f&lang=en-us). This table does not establish the PCI path. |

An NVMe drive behind [Intel Volume Management Device (VMD)](https://www.dell.com/support/kbdoc/en-us/000188116/intel-11th-generation-processors-no-drives-can-be-found-during-windows-10-installation) may require an extra driver before it appears. Leave storage settings alone. [Dell documents boot failures after changing controller mode](https://www.dell.com/support/kbdoc/en-us/000216532/changing-the-storage-controller-mode-causes-windows-blue-screen-with-inaccessible-boot-device-error).

Neither laptop has been tested. Inventory the existing OS first, then use a separate, read-only EFI program that returns to firmware. The QEMU probe assumes fixed serial addresses and stops after exit. Keep it off physical hardware.

1. Check the firmware can run the x64 EFI image under the owner's existing boot policy. Record the firmware revision and any signing requirement. Capture the framebuffer address, pitch, format and mode and identify the built-in keyboard path.
2. Record the actual PCI storage function and upstream bridges. Distinguish directly visible NVMe, SATA AHCI, Intel VMD and USB boot media. A firmware read from a USB stick does not show that the native NVMe driver can reach the internal disk.
3. Record ACPI, [DMAR and device scope](https://www.kernel.org/doc/html/latest/arch/x86/iommu.html). Check the actual DMA route. On the chosen emulator, retire firmware I/O and verify a known block using each rebuilt user-space driver. Prove the allowed transfer, denial outside its grant and safe retirement of in-flight requests. Repeat without isolation and without approval as [#11](https://github.com/Mega-DOS/MD-Design/issues/11) requires.

## Booting through a named EFI option

**Installed boot uses a named entry.** The [UEFI boot manager](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html) tries active `Boot####` options in `BootOrder` during ordinary startup. A short hard-drive path matches the GPT partition’s **unique partition GUID and partition number**. A file node then selects the executable. Firmware can pick arbitrarily between duplicate matches. [The GPT specification](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html#gpt-partition-entry-array) calls for new disk and partition GUIDs on copies. The [native identity check](../docs/specs/02-reference-machine.md#m4--from-disk-loader-to-independent-operation) remains necessary before writing.

`BootCurrent` identifies the selected option when available. Capture the [actual source device and file](https://uefi.org/specs/UEFI/2.11/09_Protocols_EFI_Loaded_Image.html#efi-loaded-image-protocol) as well. `BootNext` gives an option one try ahead of `BootOrder`. Firmware consumes it before handoff. It supplies no evidence of a successful boot. The Mega-DOS trial and its outcome remain on disk under [05 B2–B4](../docs/specs/05-boot-policy.md#b2--stage-and-arm-one-trial).

**Test.** Run the [named boot experiment](../scripts/probe-uefi/named.py) with the [firmware and tools below](#repeat-the-experiment). It uses fresh temporary copies of both firmware files. A [fixture EFI application](../scripts/probe-uefi/register.S) registers `Boot4D44` as “Mega-DOS” ahead of the existing options using UEFI [variable services](https://uefi.org/specs/UEFI/2.11/08_Services_Runtime_Services.html). This number and priority are test inputs. The setup image then shuts down and is detached. The target GPT disk has only `\EFI\MEGADOS\LOADER.EFI`, with no default executable. Only one disk is ever attached. The host supplies no kernel.

```sh
python3 -B scripts/probe-uefi/named.py "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd"
```

The 128 MiB Q35 guest used one NVMe namespace and Intel VT-d. Each positive run required the pinned OVMF serial trace to identify the option and path below, followed by the application’s post-exit marker and ACPI, DMAR and MCFG flags.

```text
BdsDxe: starting Boot4D44 "Mega-DOS" from HD(1,GPT,621FACE0-E982-46FA-8695-06B32C278C5D,0x800,0x20000)/\EFI\MEGADOS\LOADER.EFI
```

| Variable store | QEMU [device ordering](https://www.qemu.org/docs/master/system/bootindex.html) | Result |
| --- | --- | --- |
| Registered, retained across cold starts | No host override | Two boots at `00:01.0` and two more after moving NVMe to `00:04.0` |
| Independent copy of the registered store | `bootindex=1` | Same four passes |
| Fresh template | No host override | OVMF reported no bootable option on the same disk |

The disk remained byte-identical (SHA-256 `3d5c2e9fc766d3252f7dbe10ea81ddae269df4d3057b56e28b9c83213cbfd45f`). This isolates firmware selection. The probe detects firmware tables and reaches code after boot services exit. The Mega-DOS loader, native disk identity check, DMA confinement and both self-hosted rebuilds remain untested. The [default-file test](#booting-the-reference-gpt-disk) below exercises a different path. Losing the firmware option can prevent entry to the loader even with both recovery partitions intact.

### Trying a replacement once

The same script also tests [`BootNext`](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#boot-manager-programming) on Q35 without a host boot override. A second [registration fixture](../scripts/probe-uefi/bootnext.S) leaves `Boot4D44` first in the ordinary order and adds `Boot4D45` only as the next boot. The candidate lives at `\EFI\MEGADOS\TEST\LOADER.EFI`. Its [ring test](x86-protection.md#what-the-guest-actually-did) produces a different serial marker from the stable probe. On the dedicated test disk, `\EFI\BOOT\BOOTX64.EFI` holds a copy of the stable probe.

| Test | Observed result |
| --- | --- |
| Start with the candidate option armed but the file absent on the earlier named-only disk | OVMF reported failure loading `Boot4D45` and started `Boot4D44` during the same boot. |
| Start from an independent copy of the armed variables with the candidate present | OVMF started `Boot4D45`. The ring test produced the expected marker. The runner stopped the guest without any OS confirmation. |
| Cold-start again with the same disk and variables | OVMF went directly to `Boot4D44`. The stable probe reached its post-exit marker. |
| Replace only the variables with a fresh template | OVMF started the generic NVMe device option and reached the stable probe through the [default file](https://uefi.org/specs/UEFI/2.11/13_Protocols_Media_Access.html#directory-structure). The earlier named-only disk failed this control. |

The trial disk’s SHA-256 stayed `37fcb076858dbd144ed41a1888373542ec5010d0174f26ff813e0cdaa3832759`. The deliberate interruption tests the next boot after a reset. A hung system still needs a watchdog or a manual reset. Firmware can return to the working loader before any Mega-DOS attempt record changes. These results prove neither OS rollback nor the safety of writing an ESP or cleaning stale variables during installation.

## Booting the reference GPT disk

OVMF found `\EFI\BOOT\BOOTX64.EFI` on the only NVMe namespace with a fresh variables template. The [GPT disk](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html) has one [FAT32 EFI System Partition](https://uefi.org/specs/UEFI/2.11/13_Protocols_Media_Access.html#file-system-format) of 131,072 sectors of 512 bytes starting at LBA 2048. We gave the NVMe device `bootindex=1` and supplied no custom firmware boot entry. This exercises the [UEFI default path](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#load-option-processing) on this dedicated disk. Other installations can have competing entries in their firmware boot order.

Use the [tools and firmware below](#repeat-the-experiment) and a fresh directory. The builder uses fixed GUIDs for reproducibility. Attach only one copy.

```sh
probe=scripts/probe-uefi
work=$(mktemp -d)
python3 "$probe/build.py" --gpt "$work/gpt"
for ram in 128 64; do
  python3 "$probe/run.py" x86_64 "$ram" "$work/gpt/esp.raw" \
    "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd" --handoff
done
```

| RAM | Serial marker after firmware exit | Administrative queue addresses |
| --- | --- | --- |
| 128 MiB | `MD64 C=00004FFD M=000027AD B=000029C2 L=0000000C F=00000015` | `0x06755000`, `0x06756000` |
| 64 MiB | `MD64 C=00000FFD M=0000084D B=000029C2 L=0000000C F=00000015` | `0x02755000`, `0x02756000` |

Both runs reproduced the [enabled NVMe controller and inactive VT-d translation](x86-protection.md#what-uefi-left-running). A separate `--gpt --rings` build at 128 MiB returned `RINGS 0=00 1=0E 2=0E 3=1B revoked=1F`. The GPT header and array checksums, duplicate tables, backup FAT boot and information sectors and both FAT copies agreed. A read-only `fsck_msdos` check on the extracted partition found 128,978 free clusters.

**Persistence check.** For three additional 128 MiB cold starts, launch QEMU directly with the runner’s serial configuration, omit the debug console and QMP inspection, and remove `snapshot=on` from the drive. Use one private writable copy each of the GPT disk and the variables template for the whole sequence. Terminate QEMU after each complete marker. All three starts produced the 128 MiB marker. The variable store changed after every start. The disk digest stayed constant. These boots used the same diagnostic throughout. P1 still needs two guest-built replacements, their native reads and the isolation tests.

## Repeat the experiment

The test host ran Apple silicon, Apple Clang 21.0.0 and Python 3.9.6. UTM 5.0.9 supplied both QEMU **10.0.12** engines and device ROMs. A small local command-line entry point called `qemu_init`, `qemu_main_loop` and `qemu_cleanup` in each framework. These measurements use UTM’s build of QEMU with versioned stock machine models. A standalone upstream executable remains a useful independent check. The firmware tags below identify the firmware files only.

By default the [builder](../scripts/probe-uefi/build.py) places two [PE32+](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) applications at the [standard EFI boot paths](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#removable-media-boot-behavior) on a FAT16 partition in a disposable MBR disk. This disk tests discovery and EFI execution. It omits the Mega-DOS partition layout and release selection.

The [runner](../scripts/probe-uefi/run.py) uses [TCG, one vCPU and no default devices](https://www.qemu.org/docs/master/system/invocation.html), serial output, a private variables copy and a temporary disk overlay. Q35 uses `Nehalem` as a conservative emulated CPU. [Arm virt](https://www.qemu.org/docs/master/system/arm/virt.html) uses `cortex-a53`. Both UEFI tests include an IOMMU and use [NVMe](https://www.qemu.org/docs/master/system/devices/nvme.html) at PCI `00:01.0` unless `--virtio` selects the [modern PCI block path](virt-storage.md). The `--console` switch adds graphics and [USB](https://www.qemu.org/docs/master/system/devices/usb.html) while keeping the host headless. No `-kernel`, host filesystem or guest network is involved.

Use Clang with both COFF targets, Python 3 and `qemu-system-x86_64` and `qemu-system-aarch64` on PATH. In a local `$fw` directory, unpack these files from [QEMU v11.2.0](https://github.com/qemu/qemu/tree/v11.2.0/pc-bios) with `bzip2 -d`. Take the x86 variables template from [v10.0.0](https://github.com/qemu/qemu/tree/v10.0.0/pc-bios) as in this experiment. See the [x64](https://github.com/qemu/qemu/blob/v11.2.0/pc-bios/descriptors/60-edk2-x86_64.json) and [Arm](https://github.com/qemu/qemu/blob/v11.2.0/pc-bios/descriptors/60-edk2-aarch64.json) firmware descriptors.

| Raw file | SHA-256 |
| --- | --- |
| `edk2-x86_64-code.fd` | `3c50ff1f61152d1d859c091714b2eb491fcaba53aefdb6449714de12cc31dfae` |
| `edk2-i386-vars.fd` | `5d2ac383371b408398accee7ec27c8c09ea5b74a0de0ceea6513388b15be5d1e` |
| `edk2-aarch64-code.fd` | `67b319d14dc0d20333950b22df5732c8f1a5d39de22208783341be2f9052d3c0` |
| `edk2-aarch64-vars.fd` | `b3b855c5a80310168051164986855692d1bdb06e67619856177965cd87c6774f` |
| `esp.raw` with `--gpt` | `6c22832a768580b95fe5aa5925aa2d9822298f92d3f63a4b3adc44eb51716849` |
| `esp.raw` with `--gpt --rings` | `39003909e8d1d9c07a2e68ef9792151ddcc6d0b902c798f2cafe84213635ac48` |
| `esp.raw` by default | `7245a47dfee470cd3f38f8f1559d96ae02a62c959d3e6ca94e9aed2c733d6310` |

From the repository root, set `fw` to the prepared directory. Supply `--resources PATH` if QEMU needs a separate data directory.

```sh
probe=scripts/probe-uefi
work=$(mktemp -d)
python3 "$probe/build.py" "$work/disks"
disk="$work/disks/esp.raw"
for ram in 64 128; do
  python3 "$probe/run.py" x86_64 "$ram" "$disk" \
    "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd" --console
done
python3 "$probe/run.py" aarch64 128 "$disk" \
  "$fw/edk2-aarch64-code.fd" "$fw/edk2-aarch64-vars.fd" --dt --console
python3 "$probe/run.py" aarch64 128 "$disk" \
  "$fw/edk2-aarch64-code.fd" "$fw/edk2-aarch64-vars.fd" --dt --virtio
```

These four runs each produced the following markers twice with fresh variables. The runner terminates the guest on the marker or fails after 30 seconds. A timeout alone is inconclusive. In the 64 MiB Arm case the firmware printed its assertion first.

```text
MD64 C=00000FB8 M=0000080D B=00002A07 L=0000000C F=00000075
MD64 C=00004FB8 M=000027AD B=00002A07 L=0000000C F=00000075
MD64 C=00005849 M=00004000 B=00001CF7 L=0000000C F=00000062
MD64 C=00005B95 M=00004000 B=00001CAB L=0000000C F=00000002
```

`C`, `M`, `B` and `L` count conventional, largest conventional descriptor, boot services and loader pages in hexadecimal. Exclude runtime attributes and divide by 256 to obtain MiB. `F` combines flags for ACPI 2.0+ (`01`), device tree (`02`), DMAR (`04`), IORT (`08`), MCFG (`10`), graphics protocol (`20`) and a direct pixel format with a nonzero framebuffer base and size (`40`).

For the separate BIOS control, supply UTM’s `bios-256k.bin` (SeaBIOS 1.16.3) and run `python3 "$probe/run.py" x86_64 16 "$work/disks/bios.raw" "$fw/bios-256k.bin" --bios`. The marker is just `MD64`.
