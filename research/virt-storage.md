# Can the first disk read on Arm virt be isolated?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Which QEMU Arm virt storage paths can support an isolated first read?](https://github.com/Mega-DOS/MD-Design/issues/10) · **Source review only.** On QEMU 10.0.0, modern virtio block over PCI has a route through the emulated SMMUv3 when platform DMA is enabled. The board’s virtio MMIO transports have no such route. Neither a device tree entry nor a negotiated feature proves confinement. No guest ran and no transport has been selected.

## What the guest would discover

- **PCI.** Find the [generic ECAM host in the supplied tree](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/virt.c#L1566-L1624). Use `reg` and `bus-range` to enumerate functions, `ranges` for BAR placement and `interrupt-map` for INTx. Expect modern block ID `1af4:1042`. Locate common, notification, ISR and device registers through the PCI capabilities ([Virtio 1.2 §§4.1, 5.2][virtio]). The board maps all 65,536 requester IDs to like-numbered SMMU streams. For the fixture below, [the encoding](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/pci/pci-iommu.txt#L1-L42) predicts stream 8 for `00:01.0`.
- **DMA.** QEMU [attaches the SMMU to PCI](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/smmu-common.c#L939-L946). The [virtio bus](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio-bus.c#L81-L99) starts with system memory. Only with [`iommu_platform`, off by default](https://github.com/qemu/qemu/blob/v10.0.0/include/hw/virtio/virtio.h#L387-L388), does it request the [PCI DMA address space](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio-pci.c#L1377-L1383). The guest must accept bit 33, `VIRTIO_F_ACCESS_PLATFORM`, when offered here or [feature validation fails](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio.c#L2204-L2212). The bit [permits translation][virtio]. A [disabled or bypassed SMMU](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/smmuv3.c#L1059-L1124) can still pass addresses through unchanged.
- **MMIO.** Replace the PCI device line with `-global virtio-mmio.force-legacy=false -device virtio-blk-device,drive=d`. Probe [`virtio,mmio` nodes by their address and interrupt](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/virt.c#L1166-L1195). Check magic and version 2, skip device ID 0 and look for ID 2 ([§4.2][virtio]). This [system bus transport](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio-mmio.c#L858-L878) supplies no DMA address space callback. PCI’s `iommu-map` does not cover it.

## Candidate experiment

Use a fresh directory with a disposable raw disk and a separately supplied bare-metal AArch64 `probe.elf`. Link its first load segment at `0x40200000` and keep the image below `0x41000000`. This leaves space for the [generated tree at RAM base](https://github.com/qemu/qemu/blob/v10.0.0/docs/system/arm/virt.rst#L235-L257) under [ELF direct boot](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/boot.c#L957-L976). The probe would exercise the driver after handoff. This bypasses firmware and cannot demonstrate disk-loader startup.

```sh
dd if=/dev/zero of=probe.raw bs=512 count=8192
printf 'MD10' | dd of=probe.raw bs=512 seek=8 conv=notrunc
qemu-system-aarch64 -accel tcg -nodefaults -display none -serial stdio \
  -machine virt-10.0,gic-version=3,iommu=smmuv3,default-bus-bypass-iommu=off \
  -cpu cortex-a53 -smp 1 -m 16M -kernel probe.elf \
  -drive if=none,id=d,file=probe.raw,format=raw,cache=writeback,rerror=report,werror=report \
  -device virtio-blk-pci,bus=pcie.0,addr=0x1,drive=d,disable-legacy=on,iommu_platform=on,num-queues=1
```

For each run, pin the [machine version](https://github.com/qemu/qemu/blob/v10.0.0/hw/arm/virt.c#L3405-L3414), QEMU binary, probe and disk contents. Retain the tree, memory map, actual peers, negotiated features and stream configuration. Account for the tree, image, tables, queues and buffers within the original Arm experiment’s 4,096 frames of 4 KiB each. [ADR 0006](../docs/adr/0006-first-reference-machine.md) selects an x86-64 PC and NVMe for the first implementation.

1. Before enabling bus mastering, configure translation for the observed stream. Use separate pages for device reads of descriptors, available ring and header, and device writes of used ring, data and status. Test the effective permissions. Give the data buffer a bus address different from its physical address. Leave a sentinel at the corresponding untranslated address. From the EL0 driver, read sector 8 without loader assistance. Expect `MD10` followed by 508 zero bytes only at the translated destination.
2. Repeat with an unmapped destination, then a read-only destination. Capture stream, address, direction, fault or emulator trace and unchanged sentinels. Check the [queue mappings](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio.c#L247-L268) as well as [payload mappings](https://github.com/qemu/qemu/blob/v10.0.0/hw/virtio/virtio.c#L1576-L1587). A timeout alone cannot establish confinement.
3. **Negative control.** Change only `iommu=smmuv3` to `iommu=none`. Expect the PCI disk to remain discoverable but lose the stream mapping. For this unapproved replacement, verify that DMA stays disabled here, on MMIO and with `iommu_platform=off` even if the SMMU remains. A rebuilt driver inherits no distribution exception ([03 T4](../docs/specs/03-installation-trust.md#t4--scope-of-trust)).

## What completion proves

**Read.** With a split queue, drain the used ring with the required memory ordering. Match the descriptor head, check returned length and require `VIRTIO_BLK_S_OK` plus the expected bytes. An interrupt only prompts inspection ([Virtio §§2.7, 5.2][virtio], [QEMU completion](https://github.com/qemu/qemu/blob/v10.0.0/hw/block/virtio-blk.c#L54-L70)).

**Persistence.** For writeback, negotiate `VIRTIO_BLK_F_FLUSH`. Wait for the relevant writes to succeed before submitting `VIRTIO_BLK_T_FLUSH` with sector zero and no data. Require successful flush completion ([§5.2.6][virtio]). QEMU [submits a backend flush](https://github.com/qemu/qemu/blob/v10.0.0/hw/block/virtio-blk.c#L338-L352). [QEMU’s cache settings](https://github.com/qemu/qemu/blob/v10.0.0/qemu-options.hx#L1618-L1634) allow host caching with flushes in writeback mode and suppress flushes in unsafe mode. Record the host filesystem and storage stack. Inject write and flush failures and test recovery across power loss separately. Restarting QEMU leaves host caches alive.

**Reset.** Write device status zero and wait to read zero. Until reinitialization, the device must cease queue interaction and notifications ([§2.4][virtio]). [QEMU drains in-flight I/O and detaches queued requests](https://github.com/qemu/qemu/blob/v10.0.0/hw/block/virtio-blk.c#L1109-L1135). A write can finish during drain. Reset neither reverses it nor confirms persistence. Test a driver death mid-transfer, revoke register and interrupt access, verify containment and translation invalidation, and watch for late writes and stale completions before reusing pages. Keep suspect pages charged and reconcile the disk separately ([07 K6–K7](../docs/specs/07-microkernel-and-hal.md#k6--interrupts-and-device-access)).

[virtio]: https://docs.oasis-open.org/virtio/virtio/v1.2/cs01/virtio-v1.2-cs01.html
