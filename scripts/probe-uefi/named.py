"""Check the named boot path with disposable copies of the pinned x64 OVMF files.

Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from build import esp


START = (rb'starting Boot4D44 "Mega-DOS" from HD(1,GPT,621FACE0-E982-46FA-8695-'
         rb'06B32C278C5D,0x800,0x20000)/\EFI\MEGADOS\LOADER.EFI')
EXIT = re.compile(rb"MD64 C=\w+ M=\w+ B=\w+ L=\w+ F=([A-F0-9]{8})\r?\n")
MISSING = b"No bootable option or device was found."
TRIAL = (rb'starting Boot4D45 "Mega-DOS Test" from HD(1,GPT,621FACE0-E982-46FA-8695-'
         rb'06B32C278C5D,0x800,0x20000)/\EFI\MEGADOS\TEST\LOADER.EFI')
DEVICE = re.compile(rb'starting Boot[0-9A-Fa-f]{4} "UEFI QEMU NVMe Ctrl MD0001 1"')
RINGS = b"RINGS 0=00 1=0E 2=0E 3=1B revoked=1F"


def boot(work, base, disk, variables, slot=1, index=False, expect="normal"):
    cmd = base + [
        "-drive", f"if=pflash,format=raw,unit=1,file={variables}",
        "-drive", f"if=none,id=d,file={disk},format=raw",
        "-device", f"nvme,serial=MD0001,bus=pcie.0,addr={slot},drive=d"
                   + (",bootindex=1" if index else "")]
    log = work / "serial.log"
    with log.open("wb") as out, subprocess.Popen(
            cmd, cwd=work, stdin=subprocess.DEVNULL, stdout=out) as proc:
        try:
            if disk == "setup.raw":
                # Only the registration application requests a firmware shutdown.
                if proc.wait(timeout=30):
                    raise SystemExit("Registration failed")
                return
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and proc.poll() is None:
                data = log.read_bytes()
                marker = EXIT.search(data)
                if marker or MISSING in data or RINGS in data:
                    if expect == "trial":
                        if (RINGS in data and TRIAL in data.split(RINGS)[0]
                                and START not in data and not marker):
                            print("BootNext: Boot4D45 reached the ring test, interrupting guest")
                            return
                    elif expect == "missing":
                        if MISSING in data and START not in data and not marker:
                            print("Fresh store: no bootable option")
                            return
                    elif marker and MISSING not in data and TRIAL not in data:
                        if expect == "fallback":
                            if (not DEVICE.search(data[:marker.start()])
                                    or b"Boot4D44" in data or b"Boot4D45" in data):
                                break
                        elif expect == "absent":
                            failed = data.find(b"failed to load Boot4D45")
                            if not 0 <= failed < data.find(START) < marker.start():
                                break
                            print("Missing candidate: Boot4D45 failed before Boot4D44")
                        elif START not in data[:marker.start()] or b"Boot4D45" in data:
                            break
                        if int(marker[1], 16) & 0x15 != 0x15:
                            raise SystemExit("Expected ACPI, DMAR and MCFG in the guest")
                        path = "default file" if expect == "fallback" else "Boot4D44"
                        print(f"Slot {slot}, bootindex={index}, {path}", marker[0].decode().strip())
                        return
                    break
                time.sleep(0.1)
            raise SystemExit(log.read_bytes()[-1024:].decode(errors="replace"))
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
    parser.add_argument("variables", type=Path, help="fresh OVMF variables template")
    parser.add_argument("--resources", type=Path, help="QEMU data directory for -L")
    args = parser.parse_args()
    base = ["qemu-system-x86_64", "-accel", "tcg", "-machine", "pc-q35-10.0",
            "-cpu", "Nehalem", "-m", "128", "-smp", "1", "-nodefaults", "-no-reboot",
            "-display", "none", "-nic", "none", "-monitor", "none", "-serial", "stdio",
            "-device", "intel-iommu",
            "-drive", "if=pflash,format=raw,readonly=on,unit=0,file=code.fd"]
    if args.resources:
        base.extend(["-L", args.resources.resolve()])
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        shutil.copyfile(args.code, work / "code.fd")
        for store in ("registered.fd", "fresh.fd"):
            shutil.copyfile(args.variables, work / store)
        # The two fixtures use the same GPT identifiers. Never attach them together.
        (work / "setup.raw").write_bytes(esp(work, gpt=True, x64_source="register.S"))
        boot(work, base, "setup.raw", "registered.fd")
        disk = work / "named.raw"
        disk.write_bytes(esp(work, gpt=True, named=True))
        digest = sha256(disk.read_bytes()).hexdigest()
        for index in (False, True):
            shutil.copyfile(work / "registered.fd", work / "active.fd")
            for slot in (1, 1, 4, 4):
                boot(work, base, disk.name, "active.fd", slot, index)
        boot(work, base, disk.name, "fresh.fd", expect="missing")
        if sha256(disk.read_bytes()).hexdigest() != digest:
            raise SystemExit("Unexpected change to named disk")
        print("Unchanged disk", digest)

        # BootNext must be consumed even when the candidate never confirms anything.
        shutil.copyfile(args.variables, work / "trial.fd")
        (work / "setup.raw").write_bytes(esp(work, gpt=True, x64_source="bootnext.S"))
        boot(work, base, "setup.raw", "trial.fd")
        shutil.copyfile(work / "trial.fd", work / "absent.fd")
        boot(work, base, disk.name, "absent.fd", expect="absent")
        trial = work / "trial.raw"
        trial.write_bytes(esp(work, gpt=True, named=True, trial=True))
        digest = sha256(trial.read_bytes()).hexdigest()
        boot(work, base, trial.name, "trial.fd", expect="trial")
        boot(work, base, trial.name, "trial.fd")
        shutil.copyfile(args.variables, work / "blank.fd")
        boot(work, base, trial.name, "blank.fd", expect="fallback")
        if sha256(trial.read_bytes()).hexdigest() != digest:
            raise SystemExit("Unexpected change to trial disk")
        print("Unchanged trial disk", digest)


if __name__ == "__main__":
    main()
