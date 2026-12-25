# Let drivers exercise grants directly in hardware

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** On x86-64 the microkernel and HAL run in ring 0. Each peripheral driver, Executive service, supervisor and application runs in its own ring 3 process. The kernel may set up a grant once and let the driver perform authorized operations directly for its lifetime, without a kernel call per operation.

## Why

[The same instructions at all four rings](../../research/x86-protection.md#what-the-guest-actually-did) showed that rings 1 and 2 could overwrite a supervisor queue even though they could not read the page table register. Ring 3 protected the queue and still allowed the kernel to grant and revoke access to one serial port. This preserves the microkernel boundary while making direct I/O practical.

## How do we test the first process?

The [Stage 0 machine monitor](../specs/07-microkernel-and-hal.md#machine-monitor) is the microkernel’s developer interface. It must be able to diagnose a failure to start even the first user process. Keep the monitor in ring 0 with a minimal polled serial path in the HAL during bring-up. Consumer builds omit the monitor and all entry paths.

**While the monitor is armed, the HAL alone controls the designated UART and its interrupt.** The [COM1 experiment](../../research/serial-break.md) delivered BREAK to ring 0 while ring 3 was busy. Even a transmitter status check can clear the BREAK indication. Giving a second reader direct access would make entry depend on that reader’s cooperation.

Keep the console driver and service in ring 3. Give them an ordinary byte stream through the HAL while the monitor is armed. Once disarmed, the port is eligible for direct grants under the [device takeover rules](../specs/02-reference-machine.md#m4--from-disk-loader-to-independent-operation). Other ports follow the ordinary driver model throughout.

## How much access?

Compare every operation the hardware permits with the rights in the grant. For example, an x86 I/O permission bit permits both reads and writes. A read-only grant must use a narrower mechanism, a trusted intermediary or no access. Apply the same test to every register on a mapped page and every operation a command queue can initiate.

The kernel controls installation, revocation and reassignment. A driver cannot veto revocation. Stop new access and account for work already in flight under [07 K6–K7](../specs/07-microkernel-and-hal.md#k6--interrupts-and-device-access). The existing [reduced-protection DMA rule](../specs/02-reference-machine.md#m5--devices-and-dma) remains a separate, explicitly disclosed trust decision.

## Who can write the disk?

Trust the native storage controller driver with every block of every namespace its controller exposes. A controller can use a permitted RAM buffer to overwrite the wrong block. The driver therefore belongs to the trusted storage implementation even though it runs in ring 3. Volume and filesystem services enforce their clients' narrower grants.

## Who stops the controller?

Trust the platform and firmware during firmware-controlled boot. The [handoff experiment](../../research/x86-protection.md#what-uefi-left-running) found an enabled NVMe controller with addresses for both administrative queues after boot services ended. Before native device transfers or ordinary processes can begin on the reference PC, the HAL must contain inherited access and establish effective DMA isolation.

The HAL alone controls PCI configuration, bus mastering authorization, interrupt routing and IOMMU programming in Mega-DOS. The driver operates its granted registers and queues. Establish a known controller state, retire firmware access and create new queues and DMA mappings before native operation.

Keep enough device-specific code resident in the HAL to stop or reset essential hardware and check the result without a working driver. Prove separately that old work can no longer affect memory or storage. Ordinary commands, including the first native disk read, stay in the ring 3 driver.

The [P1 demonstration](../specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) requires effective hardware DMA isolation on the initial boot and both rebuilt systems. A trusted driver or an approved reduced-protection pairing cannot substitute for the isolation proof.

## Other machines

Use the protection and acceleration the machine provides. Specify permitted effects, denial, completion and revocation in the common contract. Keep the actual mechanisms in the port. A future port may mediate an operation that a PC can perform directly. Its limits give us no reason to disable the PC facility.
