"""Boot one disposable disk through QEMU. No virtual network, GUI or host disks.

Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time


def inspect_handoff(proc):
    """Observe the paused Q35 fixture from the host. Never program the device."""
    def execute(name, **args):
        proc.stdin.write(json.dumps({"execute": name, "arguments": args}) + "\n")
        proc.stdin.flush()
        while True:
            reply = json.loads(proc.stdout.readline())
            if "event" not in reply:
                if "error" in reply:
                    raise SystemExit(reply["error"])
                return reply["return"]

    def monitor(command):
        return execute("human-monitor-command", **{"command-line": command})

    def base(name):
        # A region may appear in multiple views of the same address space.
        hits = set(re.findall(r"^\s*([0-9a-f]+)-[0-9a-f]+ .*: " + name + r"\s*$",
                              tree, re.MULTILINE))
        if len(hits) != 1:
            raise SystemExit(f"Expected one Q35 address for {name}, found {hits}")
        return int(hits.pop(), 16)

    if "QMP" not in json.loads(proc.stdout.readline()):
        raise SystemExit("Missing QMP greeting")
    execute("qmp_capabilities")
    execute("stop")
    tree = monitor("info mtree")
    # The runner pins the controller to 00:01.0, one 4 KiB ECAM page per function.
    pci = base("pcie-mmcfg-mmio") + (1 << 15)
    nvme = base("nvme-bar0")
    iommu = base("intel_iommu")
    for label, address, size in [
            ("PCI command", pci + 4, "h"), ("NVMe CC", nvme + 0x14, "w"),
            ("NVMe CSTS", nvme + 0x1c, "w"), ("NVMe ASQ", nvme + 0x28, "g"),
            ("NVMe ACQ", nvme + 0x30, "g"), ("VT-d GSTS", iommu + 0x1c, "w")]:
        value = monitor(f"xp /1{size}x {address:#x}").strip()
        if not re.fullmatch(r"[0-9a-f]+:\s+0x[0-9a-f]+", value):
            raise SystemExit(f"Cannot read {label} at {address:#x}: {value}")
        print(label, value)


def run(args, work):
    pc = args.arch == "x86_64"
    machine = "pc-q35-10.0" if pc else (
        "virt-10.0,gic-version=3,secure=off,iommu=smmuv3,default-bus-bypass-iommu=off")
    if args.dt:
        machine += ",acpi=off"
    cmd = [f"qemu-system-{args.arch}", "-accel", "tcg", "-machine", machine,
           "-m", str(args.mib), "-cpu", "Nehalem" if pc else "cortex-a53", "-smp", "1",
           "-display", "none", "-nodefaults", "-no-reboot", "-serial", "stdio",
           "-monitor", "none", "-nic", "none"]
    if args.resources:
        cmd.extend(["-L", args.resources.resolve()])

    # Local copies also keep commas in user paths out of QEMU's drive syntax.
    shutil.copyfile(args.disk, work / "disk.raw")
    shutil.copyfile(args.code, work / "code.fd")
    if args.bios:
        cmd.extend(["-bios", "code.fd"])
    else:
        shutil.copyfile(args.variables, work / "vars.fd")
        cmd.extend(["-drive", "if=pflash,format=raw,readonly=on,unit=0,file=code.fd",
                    "-drive", "if=pflash,format=raw,unit=1,file=vars.fd"])
        if pc:
            cmd.extend(["-device", "intel-iommu"])

    if args.virtio or args.bios:
        device = "virtio-blk-pci,disable-legacy=on,num-queues=1"
        if not args.bios:
            device += ",iommu_platform=on"
    else:
        device = "nvme,serial=MD0001"
    cmd.extend(["-drive", "if=none,id=d,file=disk.raw,format=raw,snapshot=on",
                "-device", device + ",bus=pcie.0,addr=0x1,drive=d,bootindex=1"])
    if pc:
        cmd.extend(["-debugcon", "file:debug.log", "-global", "isa-debugcon.iobase=0x402"])
    if args.console:
        cmd.extend(["-device", "VGA,bus=pcie.0,addr=0x2" if pc else "ramfb",
                    "-device", "qemu-xhci,bus=pcie.0,addr=0x3,id=usb",
                    "-device", "usb-kbd,bus=usb.0"])

    line = rb"MD64" if args.bios else rb"MD64 C=(\w+) M=(\w+) B=(\w+) L=(\w+) F=(\w+)"
    if args.rings:
        line = rb"RINGS [^\r\n]+"
    serial = work / "serial.log"
    if args.handoff:
        cmd[cmd.index("-serial") + 1] = "file:serial.log"
        cmd.extend(["-qmp", "stdio"])
    with serial.open("wb") as out, subprocess.Popen(
            cmd, cwd=work, stdin=subprocess.PIPE if args.handoff else subprocess.DEVNULL,
            stdout=subprocess.PIPE if args.handoff else out, text=args.handoff) as proc:
        try:
            deadline = time.monotonic() + 30
            while True:
                match = re.search(line + rb"\r?\n", serial.read_bytes())
                if match:
                    if args.rings and match[0].strip() != b"RINGS 0=00 1=0E 2=0E 3=1B revoked=1F":
                        raise SystemExit("Unexpected fault masks: " + match[0].decode().strip())
                    print(match[0].decode().strip())
                    if args.handoff:
                        inspect_handoff(proc)
                    return
                if proc.poll() is not None or time.monotonic() > deadline:
                    for log in (serial, work / "debug.log"):
                        if log.exists():
                            print(log.read_bytes()[-1024:].decode(errors="replace"))
                    raise SystemExit("No handoff marker observed")
                time.sleep(0.1)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=["x86_64", "aarch64"])
    parser.add_argument("mib", type=int)
    parser.add_argument("disk", type=Path)
    parser.add_argument("code", type=Path)
    parser.add_argument("variables", type=Path, nargs="?")
    parser.add_argument("--resources", type=Path, help="QEMU data directory for -L")
    parser.add_argument("--dt", action="store_true", help="Arm virt with ACPI disabled")
    parser.add_argument("--virtio", action="store_true", help="modern virtio PCI block instead of NVMe")
    parser.add_argument("--console", action="store_true", help="add display and USB keyboard")
    parser.add_argument("--bios", action="store_true", help="x86 SeaBIOS control with virtio PCI")
    parser.add_argument("--rings", action="store_true", help="check the x86 privilege test results")
    parser.add_argument("--handoff", action="store_true", help="observe Q35 NVMe and VT-d at EFI exit")
    args = parser.parse_args()
    if args.handoff and (args.bios or args.rings or args.virtio or args.arch != "x86_64"):
        parser.error("--handoff requires the ordinary x86-64 EFI probe and NVMe")
    if args.rings and (args.bios or args.arch != "x86_64"):
        parser.error("--rings requires x86-64 UEFI")
    if args.dt and args.arch != "aarch64":
        parser.error("--dt requires Arm virt")
    if args.bios:
        if args.variables or args.arch != "x86_64" or args.console:
            parser.error("--bios expects x86_64, serial and no variables file")
    elif not args.variables:
        parser.error("Supply a raw UEFI variable store")
    with tempfile.TemporaryDirectory() as work:
        run(args, Path(work))


if __name__ == "__main__":
    main()
