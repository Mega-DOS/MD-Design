# Can the Stage 0 monitor detect a serial BREAK?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Stage 0 monitor review](https://github.com/Mega-DOS/MD-Design/issues/31) · 24 December 2026 · [COM1 on the reference machine](../docs/specs/02-reference-machine.md#m2--x86-64-reference-configuration)

**Yes, while the monitor owns the UART.** Look for the break indicator in line status. An ordinary zero byte is valid [binary payload](../docs/specs/07-microkernel-and-hal.md#machine-monitor). For automated transfers, use a dedicated serial stream and send BREAK separately through the QEMU Machine Protocol (QMP).

The [UEFI experiments](small-uefi.md#repeat-the-experiment) used UTM 5.0.9. Its [source list](https://github.com/utmapp/UTM/blob/v5.0.9/patches/sources#L26) selects QEMU `v10.0.12-utm`. We compared the [UART](https://github.com/utmapp/qemu/blob/v10.0.12-utm/hw/char/serial.c), [ISA binding](https://github.com/utmapp/qemu/blob/v10.0.12-utm/hw/char/serial-isa.c) and [character device files](https://github.com/utmapp/qemu/tree/v10.0.12-utm/chardev) cited below with upstream `v10.0.12`. Those files match. Other builds and physical UARTs need separate checks.

## What interrupted the guest

**20 of 20 BREAK requests reached ring 0.** We ran the [host test](../scripts/probe-uefi/serial-break.py) five times. Each run booted twice, first with raw COM1 and separate QMP, then with QEMU’s input multiplexer. Each boot tested all 256 byte values individually and two BREAK requests. The receiver was empty before each sample.

The [guest](../scripts/probe-uefi/serial-break.S) leaves UEFI boot services, routes IRQ 4 through the I/O APIC to vector `44` hex and enables receive and line status interrupts. It then runs just `inc %r15` and `jmp spin` in ring 3 with interrupts enabled. The handler checks the interrupted code selector and samples the UART before writing any reply. It returns with `iretq`. Only the loop advances the counter. The handler requires progress between the preceding byte and BREAK and again between BREAK and the following byte. The host allows 30 ms on each side of BREAK for this check. Ordinary bytes can interrupt back to back.

| Host input | Interrupt identification | Line status | Receive buffer |
| --- | --- | --- | --- |
| Literal NUL | `C4` | `61` | `00` |
| BREAK by either route | `C6` | `71` | `00` |
| First byte after each return | `C4` | `61` | `41` then `42` |

**Check for a pending UART cause on every vector.** Each BREAK in these runs produced one additional vector with IIR bit 0 set. The first version of the test halted there because it expected the loop to run between every two interrupts. The corrected handler acknowledges the local APIC and returns without reading a byte on that path. The count is an observation about this setup. Other machines may deliver a different count.

This proves interrupt delivery and return in the diagnostic. It exercises neither a full monitor context save and `CONT` nor console handoff, DMA containment or an interrupted bulk upload. A privileged `GO` target can disable interrupts or reprogram COM1.

## Repeat the interrupt test

Use the [same host tools and pinned x86 firmware](small-uefi.md#repeat-the-experiment) and a POSIX host. We used Apple Clang 21.0.0, Python 3.9.6 and UTM’s QEMU 10.0.12 on Apple silicon. Supply `--resources PATH` if the QEMU installation needs a separate data directory.

```sh
python3 -B scripts/probe-uefi/serial-break.py \
  "$fw/edk2-x86_64-code.fd" "$fw/edk2-i386-vars.fd"
```

The runner uses `pc-q35-10.0`, TCG, one Nehalem CPU, 128 MiB, Intel IOMMU, NVMe, a disposable GPT disk and a fresh variables copy for each boot. It uses the fallback EFI path. QMP uses an inherited private socket pair. The test opens no network listener. The disk SHA-256 was `666c8f96a82924a0f1c74394b3d935f3cb380e90e54e712a3bfc28c48c7ae637`. Run this fixed-address diagnostic only in QEMU.

## How the host sends BREAK

| Host connection | What QEMU does |
| --- | --- |
| Plain stdio with `mux=off` | The [POSIX stdio backend](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-stdio.c#L106-L124) [forwards bytes](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-fd.c#L48-L75). Feeding `01 62` through a pipe supplies two data bytes. |
| Multiplexed stdio | With COM1 selected, press **Ctrl-A**, release it, then press **b**. The [mux](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-mux.c#L128-L197) consumes the pair and sends BREAK to the focused device. [Double Ctrl-A](https://www.qemu.org/docs/master/system/mux-chardev.html) sends one literal escape at the default setting. [`-serial mon:stdio`](https://github.com/qemu/qemu/blob/v10.0.12/qemu-options.hx#L3827-L3836) also puts QEMU’s own monitor on this stream. |
| [Telnet server](https://github.com/qemu/qemu/blob/v10.0.12/qemu-options.hx#L4522-L4530) | After [option negotiation](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-socket.c#L747-L754), send [IAC BRK](https://www.rfc-editor.org/rfc/rfc854.html#page-14) as `FF F3`. The [input parser](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-socket.c#L178-L222) turns this into BREAK and `FF FF` into one literal `FF`. A [plain socket](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-socket.c#L496-L522) skips that parser. |
| Separate QMP connection | For `-chardev stdio,id=com1,mux=off,signal=off -serial chardev:com1`, complete [QMP negotiation](https://github.com/qemu/qemu/blob/v10.0.12/qapi/control.json#L10-L38), then send [`{"execute":"chardev-send-break","arguments":{"id":"com1"}}`](https://github.com/qemu/qemu/blob/v10.0.12/qapi/char.json#L867-L881). [QEMU raises the event directly](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char.c#L1231-L1241). Check the guest response separately. |

## What the guest can observe

QEMU assigns the [first ISA serial port](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial-isa.c#L49-L85) base `0x3F8` and IRQ 4 by default. With the [divisor latch deselected](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L341-L369), enable receiver line status with bit `0x04` of the interrupt enable register at `0x3F9`. For an initially empty receiver, the [BREAK handler](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L576-L583) predicts the following read sequence.

1. **Interrupt identification (IIR), `0x3FA`.** Receiver line status has [first priority](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L118-L146). Expect [`06`](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L43-L58) or [`C6` with the FIFO enabled](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L287-L312). Other line errors share this cause. This read alone cannot prove delivery to a CPU interrupt handler.
2. **Line status (LSR), `0x3FD`.** Save the first sample. BREAK sets [BI (`10`) and data ready (`01`)](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L82-L89). [Reading status clears BI and overrun](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L521-L528), even when polling for transmitter space.
3. **Receive buffer (RBR), `0x3F8`.** Read the synthetic `00`. [Emptying the receiver](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L477-L499) also clears BI. Reading data first can erase the distinction from a literal NUL.

**A lone BREAK can miss a data interrupt.** With only received-data interrupts enabled and the FIFO threshold above one byte, the [BREAK path](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L576-L629) leaves an idle FIFO below threshold and never starts the ordinary receive timeout. Enable line status if an interrupt must wake the guest.

**A busy receiver has no reliable byte boundary for BREAK.** The model sets BI on the UART while older bytes can precede the synthetic zero in the FIFO. A [full FIFO](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L108-L116) drops that zero and records overrun. Without the FIFO, BREAK can replace unread data. The [mux can buffer input](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-mux.c#L199-L249) and [socket reads](https://github.com/qemu/qemu/blob/v10.0.12/chardev/char-socket.c#L143-L152) depend on [receive capacity](https://github.com/qemu/qemu/blob/v10.0.12/hw/char/serial.c#L555-L574). Abort any partial transfer and resynchronize before accepting commands.

**Console handoff matters.** A ring 3 console driver that can [read `0x3FD` directly](x86-protection.md#what-the-guest-actually-did) can consume the indication first. [ADR 0007](../docs/adr/0007-hardware-enforced-grants.md#how-do-we-test-the-first-process) therefore keeps the HAL in exclusive control of COM1 while the monitor is armed. Testing with the console service running and then failing remains open. The UART supplies no operator identity.
