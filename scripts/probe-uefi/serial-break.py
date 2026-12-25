"""Exercise a Q35 COM1 IRQ from a busy ring 3 guest using disposable files.

Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
"""

import argparse
import json
import os
from pathlib import Path
import select
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import ExitStack
from hashlib import sha256

from build import esp


def receive(port, count, deadline):
    result = bytearray()
    while len(result) < count:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([port], [], [], remaining)[0]:
            raise RuntimeError(f"Timed out with {bytes(result)!r} waiting for {count} bytes")
        chunk = os.read(port.fileno(), count - len(result))
        if not chunk:
            raise RuntimeError("Serial port closed early")
        result.extend(chunk)
    return bytes(result)


def ready(port):
    marker = b"\r\nMD-BREAK\r\n"
    log = bytearray()
    deadline = time.monotonic() + 30
    try:
        while not log.endswith(marker):
            log.extend(receive(port, 1, deadline))
    except RuntimeError:
        print("Last guest output:", bytes(log[-512:]))
        raise
    # Let the guest enter the test loop before requesting its first IRQ.
    time.sleep(0.05)


def execute(qmp, command, **arguments):
    qmp.write(json.dumps({"execute": command, "arguments": arguments}).encode() + b"\n")
    while True:
        reply = json.loads(qmp.readline())
        if "event" in reply:
            continue
        if "error" in reply:
            raise RuntimeError(reply)
        return reply["return"]


def check(port, value=None):
    record = receive(port, 4, time.monotonic() + 3)
    iir, lsr, data, extra = record
    expected = (6, 0x11, 0) if value is None else (4, 1, value)
    if (iir & 0x0f, lsr & 0x1f, data) != expected:
        raise RuntimeError(f"COM1 got {record.hex()}, expected (masked) {expected}")
    return f"{record[:3].hex(' ').upper()} (extra IRQs {extra})"


def trial(work, base, mux):
    name = "mux" if mux else "raw"
    shutil.copyfile(work / "template.fd", work / "vars.fd")
    cmd = base + ["-chardev", f"stdio,id=com1,signal=off,mux={'on' if mux else 'off'}",
                  "-serial", "chardev:com1"]
    with ExitStack() as stack:
        passed = ()
        if not mux:
            control, guest = socket.socketpair()
            stack.enter_context(control)
            stack.enter_context(guest)
            control.settimeout(3)
            passed = (guest.fileno(),)
            cmd += ["-chardev", f"socket,id=control,fd={guest.fileno()}",
                    "-mon", "chardev=control,mode=control"]
        proc = stack.enter_context(subprocess.Popen(
            cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            bufsize=0, pass_fds=passed))
        try:
            if not mux:
                guest.close()
                qmp = stack.enter_context(control.makefile("rwb", buffering=0))
                if "QMP" not in json.loads(qmp.readline()):
                    raise RuntimeError("Missing QMP greeting")
                execute(qmp, "qmp_capabilities")
            ready(proc.stdout)

            # Keep the FIFO empty between samples. The mux uses 01 as an
            # escape on input only. In raw mode 01 62 must be ordinary data.
            def send(value):
                data = bytes([value])
                proc.stdin.write(data * 2 if mux and value == 1 else data)
                return check(proc.stdout, value)

            print(name, "NUL", send(0), flush=True)
            send(1)
            send(0x62)
            for value in range(256):
                send(value)
            print(name, "256 bytes passed", flush=True)
            # Allow the ring 3 counter to advance on each side of BREAK.
            # A host write immediately after a reply can still precede IRET.
            for attempt in range(2):
                time.sleep(0.03)
                if mux:
                    proc.stdin.write(b"\x01b")
                else:
                    execute(qmp, "chardev-send-break", id="com1")
                report = check(proc.stdout)
                time.sleep(0.03)
                after = send(0x41 + attempt)
                print(name, "BREAK", report, "resumed", after, flush=True)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code", type=Path)
    parser.add_argument("variables", type=Path)
    parser.add_argument("--resources", type=Path, help="QEMU data directory for -L")
    args = parser.parse_args()
    base = ["qemu-system-x86_64", "-machine", "pc-q35-10.0", "-accel", "tcg",
            "-cpu", "Nehalem", "-m", "128", "-smp", "1", "-nodefaults", "-no-reboot",
            "-display", "none", "-nic", "none", "-monitor", "none", "-device", "intel-iommu",
            "-drive", "if=pflash,format=raw,readonly=on,unit=0,file=code.fd",
            "-drive", "if=pflash,format=raw,unit=1,file=vars.fd",
            "-drive", "if=none,id=d,file=disk.raw,format=raw,snapshot=on",
            "-device", "nvme,serial=MD0001,bus=pcie.0,addr=0x1,drive=d,bootindex=1"]
    if args.resources:
        base += ["-L", args.resources.resolve()]
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        shutil.copyfile(args.code, work / "code.fd")
        shutil.copyfile(args.variables, work / "template.fd")
        disk = esp(work, gpt=True, x64_source="serial-break.S")
        print("GPT SHA-256", sha256(disk).hexdigest(), flush=True)
        (work / "disk.raw").write_bytes(disk)
        for mux in (False, True):
            trial(work, base, mux)


if __name__ == "__main__":
    main()
