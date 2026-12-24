"""Build disposable QEMU disks with Clang and Python 3, without an SDK or linker.

Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
"""

import argparse
from pathlib import Path
from struct import pack_into, unpack_from
import subprocess
import tempfile
from uuid import UUID
from zlib import crc32


SOURCE = Path(__file__).resolve().parent
TARGETS = {"x86_64": (0x8664, b"BOOTX64 EFI"), "aarch64": (0xAA64, b"BOOTAA64EFI")}


def compile_text(arch, source, work):
    """Only accept a self-contained first section with its entry at byte zero."""
    obj = work / "probe.obj"
    subprocess.run([
        "clang", "--target=" + arch + "-pc-windows-msvc", "-ffreestanding",
        "-fno-stack-protector", "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
        "-fno-jump-tables", "-O2", "-fno-vectorize", "-fno-slp-vectorize",
        "-Wall", "-Wextra", "-c", SOURCE / source, "-o", obj,
    ], check=True)
    data = obj.read_bytes()
    machine, _, _, symbols, count, optional = unpack_from("<HHIIIH", data)
    name, size, pos, refs = unpack_from("<8s8xII8xH", data, 20)
    if (machine != TARGETS[arch][0] or optional or name.rstrip(b"\0") != b".text"
            or refs or not 0 < size <= 4096 or pos + size > len(data)):
        raise ValueError(f"Expected one page of relocation-free {arch} code in .text")
    entry = b"entry" if source.endswith(".c") else b"start"
    index = 0
    while index < count:
        name, value, section, aux = unpack_from("<8sIH3xB", data, symbols + index * 18)
        if name.rstrip(b"\0") == entry and value == 0 and section == 1:
            return data[pos:pos + size]
        index += 1 + aux
    raise ValueError(f"Expected {entry!r} at start of .text")


def efi_image(machine, code):
    """PE32+ EFI application. One page of code and a no-op relocation block."""
    image = bytearray(1024 + 4096 + 512)
    image[:2] = b"MZ"
    pack_into("<I", image, 60, 128)
    pack_into("<4sHHIIIHH", image, 128, b"PE\0\0", machine, 2, 0, 0, 0, 240, 0x22)
    header = 152
    pack_into("<HBBIIIIIQII", image, header,
              0x20B, 1, 0, 4096, 512, 0, 4096, 4096, 0x100000, 4096, 512)
    pack_into("<IIIHHQQQQII", image, header + 56,
              12288, 1024, 0, 10, 0, 65536, 4096, 65536, 4096, 0, 16)
    pack_into("<II", image, header + 112 + 5 * 8, 8192, 12)
    pack_into("<8sIIII12xI", image, header + 240, b".text", len(code), 4096, 4096, 1024, 0x60000020)
    pack_into("<8sIIII12xI", image, header + 280, b".reloc", 12, 8192, 512, 5120, 0x42000040)
    image[1024:1024 + len(code)] = code
    pack_into("<IIHH", image, 5120, 4096, 12, 0, 0)
    return image


def mbr_disk():
    """MBR type EF at LBA 2048. FAT16 with two copies and 1 KiB clusters."""
    disk = bytearray((2048 + 32768) * 512)
    chs = b"\xfe\xff\xff"
    pack_into("<B3sB3sII", disk, 446, 0x80, chs, 0xEF, chs, 2048, 32768)
    disk[510:512] = b"\x55\xaa"
    volume = memoryview(disk)[2048 * 512:]
    pack_into("<3s8sHBHBHHBHHHIIBBBI11s8s", volume, 0, b"\xeb\x3c\x90", b"MSDOS5.0",
              512, 2, 1, 2, 512, 32768, 248, 64, 63, 255, 2048, 0, 128, 0, 41,
              20261224, b"MEGA DOS   ", b"FAT16   ")
    volume[510:512] = b"\x55\xaa"
    return disk, volume


def gpt_disk():
    """Single disposable x64 fixture. Never attach two copies with these GUIDs."""
    first, length = 2048, 131072
    last = first + length + 2048 - 1
    disk = bytearray((last + 1) * 512)
    pack_into("<B3sB3sII", disk, 446, 0, b"\0\2\0", 0xEE, b"\xff" * 3, 1, last)
    disk[510:512] = b"\x55\xaa"
    entries = bytearray(128 * 128)
    pack_into("<16s16sQQQ72s", entries, 0,
              UUID("c12a7328-f81f-11d2-ba4b-00a0c93ec93b").bytes_le,
              UUID("621face0-e982-46fa-8695-06b32c278c5d").bytes_le,
              first, first + length - 1, 0, "EFI System".encode("utf-16le"))
    for here, other, table in [(1, last, 2), (last, 1, last - 32)]:
        disk[table * 512:table * 512 + len(entries)] = entries
        header = bytearray(92)
        pack_into("<8sIIIIQQQQ16sQIII", header, 0, b"EFI PART", 0x10000, 92, 0, 0,
                  here, other, 34, last - 33,
                  UUID("220ca03b-e151-46ab-9a6b-9a2f752d2d99").bytes_le,
                  table, 128, 128, crc32(entries))
        pack_into("<I", header, 16, crc32(header))
        disk[here * 512:here * 512 + len(header)] = header

    # FAT32, 512-byte clusters, root at cluster 2. Both copies of boot and FSInfo.
    volume = memoryview(disk)[first * 512:(first + length) * 512]
    pack_into("<3s8sHBHBHHBHHHIIIHHIHH12xBBBI11s8s", volume, 0, b"\xeb\x58\x90",
              b"MSWIN4.1", 512, 1, 32, 2, 0, 0, 248, 0, 63, 255, first, length,
              1024, 0, 0, 2, 1, 6, 128, 0, 41, 20261224, b"NO NAME    ", b"FAT32   ")
    volume[510:512] = b"\x55\xaa"
    return disk, volume


def esp(work, rings=False, gpt=False, *, named=False, x64_source="probe.c", trial=False):
    if trial and not named:
        raise ValueError("The trial extends the named disk")
    if named and not gpt:
        raise ValueError("The named x64 option uses the GPT fixture")
    disk, volume = gpt_disk() if gpt else mbr_disk()
    cluster_bytes = volume[13] * 512
    reserved, copies, root_entries = unpack_from("<HBH", volume, 14)
    fat_sectors = unpack_from("<I", volume, 36)[0] if gpt else unpack_from("<H", volume, 22)[0]
    root = (reserved + copies * fat_sectors) * 512
    eof = 0x0FFFFFFF if gpt else 0xFFFF
    fat = [0x0FFFFFF8, eof, eof] if gpt else [0xFFF8, eof]
    efi, boot = len(fat), len(fat) + 1
    fat.extend((eof, eof))

    def offset(cluster):
        return root + root_entries * 32 + (cluster - 2) * cluster_bytes

    def record(directory, index, name, cluster, size=0):
        pack_into("<11sB14xHI", volume, directory + index * 32,
                  name.ljust(11), 32 if size else 16, cluster, size)

    record(root, 0, b"EFI", efi)
    record(offset(efi), 0, b".", efi)
    record(offset(efi), 1, b"..", 0)
    record(offset(efi), 2, b"MEGADOS" if named else b"BOOT", boot)
    record(offset(boot), 0, b".", boot)
    record(offset(boot), 1, b"..", efi)

    def add_file(parent, index, name, arch, source):
        image = efi_image(TARGETS[arch][0], compile_text(arch, source, work))
        cluster = len(fat)
        record(offset(parent), index, name, cluster, len(image))
        fat.extend(range(cluster + 1, cluster + (len(image) + cluster_bytes - 1) // cluster_bytes))
        fat.append(eof)
        start = offset(cluster)
        volume[start:start + len(image)] = image

    add_file(boot, 2, b"LOADER  EFI" if named else TARGETS["x86_64"][1],
             "x86_64", "rings.S" if rings else x64_source)
    if not gpt:
        add_file(boot, 3, TARGETS["aarch64"][1], "aarch64", "probe.c")
    if trial:
        # Keep the known loader, add a distinct one-shot test and a disk fallback.
        for parent, name, file, source in [
                (boot, b"TEST", b"LOADER  EFI", "rings.S"),
                (efi, b"BOOT", b"BOOTX64 EFI", "probe.c")]:
            directory = len(fat)
            fat.append(eof)
            record(offset(parent), 3, name, directory)
            record(offset(directory), 0, b".", directory)
            record(offset(directory), 1, b"..", parent)
            add_file(directory, 2, file, "x86_64", source)
    for copy in range(copies):
        addr = (reserved + copy * fat_sectors) * 512
        pack_into(f"<{len(fat)}{'I' if gpt else 'H'}", volume, addr, *fat)
    if gpt:
        free = (len(volume) - offset(len(fat))) // cluster_bytes
        pack_into("<I480xIII12xI", volume, 512, 0x41615252, 0x61417272,
                  free, len(fat), 0xAA550000)
        volume[6 * 512:8 * 512] = volume[:1024]
    return disk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="new output directory")
    parser.add_argument("--rings", action="store_true", help="use the x86 privilege test for BOOTX64")
    parser.add_argument("--gpt", action="store_true", help="build the x86-64 GPT/FAT32 EFI disk")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        disk = esp(Path(temp), args.rings, args.gpt)
        sector = compile_text("x86_64", "long.S", Path(temp))
        if len(sector) != 512 or sector[-2:] != b"\x55\xaa":
            raise ValueError("Expected a signed boot sector")
        args.directory.mkdir()
        (args.directory / "esp.raw").write_bytes(disk)
        (args.directory / "bios.raw").write_bytes(sector + bytes(2047 * 512))


if __name__ == "__main__":
    main()
