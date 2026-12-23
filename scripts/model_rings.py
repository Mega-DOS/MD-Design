#!/usr/bin/env python3
"""Checkpoint placement experiment. Co-authored by Mega-DOS contributors and OpenAI Codex."""
from collections import Counter
from struct import pack_into, unpack_from
from zlib import crc32

BLOCK = 4096


def rings(length):
    # Whole 4 KiB blocks, one four-bank run per eighth-offset midpoint.
    if length % BLOCK or length < 64 * BLOCK:
        raise ValueError('unsupported extent')
    return tuple((length // BLOCK * i // 8) for i in (1, 3, 5, 7))


def pair(bases, generation):
    return tuple(bases[i] + generation // 2 % 4
                 for i in (generation % 2, generation % 2 + 2))


def prefix(sector, count, span=0):
    # Experimental layout version 1. Addresses and lengths in filesystem blocks.
    raw = bytearray(512)
    raw[3:11] = b'MEGA-DOS'
    pack_into('<HB', raw, 11, sector, BLOCK // sector)
    pack_into('<Q', raw, 72, count)
    raw[108] = sector.bit_length() - 1
    raw[109] = (BLOCK // sector).bit_length() - 1
    length = sector * count
    pack_into('<I4Q3Q', raw, 112, 1, *rings(length), 1, length//BLOCK//2, span)
    pack_into('<I', raw, 508, crc32(raw[:508]))
    return raw


class DamagedPrefix(ValueError):
    """Unreadable copy. Other format or geometry errors must propagate."""


def discover(raw, length):
    if len(raw) != 512 or crc32(raw[:508]) != unpack_from('<I', raw, 508)[0]:
        raise DamagedPrefix("invalid VPB checksum")
    sector, unit = unpack_from('<HB', raw, 11)
    count, = unpack_from('<Q', raw, 72)
    if (raw[3:11] != b'MEGA-DOS' or sector not in (512, 4096)
            or sector * unit != BLOCK or count * sector != length
            or sector != 1 << raw[108] or unit != 1 << raw[109]):
        raise ValueError('inconsistent volume geometry')
    version, *locations = unpack_from('<I4Q3Q', raw, 112)
    bases = tuple(locations[:4])
    first, second, span = locations[4:]
    if (version != 1 or bases != rings(length) or first != 1
            or second != length//BLOCK//2 or first+span > bases[0]
            or second+span > bases[2]):
        raise ValueError('inconsistent placement')
    return bases, (first, second), span


def test():
    for blocks in (64, 65, 16384, 262144, 262145, 2**36):
        length = blocks * BLOCK
        bases = rings(length)
        locations = {b + i for b in bases for i in range(4)}
        assert len(locations) == 16 and min(locations) > 0 and max(locations) < blocks-1
        for sector in (512, 4096):
            raw = prefix(sector, length // sector)
            assert discover(raw, length)[0] == bases
            raw[108] ^= 1
            pack_into('<I', raw, 508, crc32(raw[:508]))
            try:
                discover(raw, length)
            except ValueError:
                pass
            else:
                raise AssertionError('accepted inconsistent sector size')
    raw = prefix(512, 2**21)
    for offset, value in ((116, 0), (148, 0), (164, 2**30), (112, 2)):
        bad = raw.copy()
        pack_into('<Q', bad, offset, value)
        pack_into('<I', bad, 508, crc32(bad[:508]))
        try:
            discover(bad, 2**30)
        except ValueError:
            pass
        else:
            raise AssertionError('accepted invalid placement')
    for extent in (2**30 - BLOCK, 2**30 + BLOCK):
        try:
            discover(raw, extent)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted changed extent")
    bases = rings(2**30)
    disk = {}
    hits = Counter()
    for gen in range(1024):
        for block in pair(bases, gen):
            disk[block] = gen
            hits[block] += 1
            # The old pair survives even if interrupted after the first write.
            if gen:
                assert all(disk[b] == gen-1 for b in pair(bases, gen-1))
    assert len(hits) == 16 and set(hits.values()) == {128}
    print('1 GiB ring starts:', bases, 'writes per bank:', hits[block])
    print('12 geometry cases, 12 inconsistent prefixes rejected, 2048 writes passed')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    test()
