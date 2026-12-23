#!/usr/bin/env python3
"""Range model for a full 16 TiB tree and a paired-history ring experiment.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from struct import pack, unpack_from
from tempfile import TemporaryFile
from zlib import crc32

from model_rings import BLOCK, discover, pair, prefix, rings

SIZE = 16 << 40
N = SIZE // BLOCK
BASES = rings(SIZE)


def layout():
    # At most 1,000 counters or 32-bit node IDs per leaf. Round each level up.
    levels = [2 * ((N + 999) // 1000)]
    while levels[-1] > 4:
        levels.append((levels[-1] + 131) // 132)
    return levels


def drain(banks):
    span = banks * sum(layout())
    nodes = N - 18 - 2 * span
    assert 0 < nodes < 2**32
    assert discover(prefix(512, SIZE // 512, span), SIZE)[0] == BASES
    # FIFO entries for this tree are consecutive node IDs. Each node in
    # [0, head) has lost one reference. The final leaf has a second owner.
    head, tail, gen, peak = 0, 1, 3, 1
    # Index by generation mod 8. Each tuple represents the two physical copies.
    pairs = [pair(BASES, i) for i in range(8)]
    assert len({b for row in pairs for b in row}) == 16
    slots = [(0, 0)] * 8
    for i in range(1, 4):
        slots[i] = (i, i)
    committed = (head, tail)
    while head < tail:
        stop = min(head + 512, tail)
        children = min(nodes, 2*stop + 1) - min(nodes, 2*head + 1)
        head = stop
        tail += children
        assert head <= tail <= nodes
        peak = max(peak, tail - head)
        gen += 1
        index = gen % 8
        previous = gen - 1
        assert slots[previous % 8] == (previous, previous)
        assert slots[index] == (max(0, gen-8),) * 2
        # Alternate interruption before and after the first complete copy.
        slots[index] = (gen, None) if (gen // 8) % 2 else (None, slots[index][1])
        winner = slots[index][0] or slots[previous % 8][0]
        assert winner == (gen if (gen // 8) % 2 else previous)
        recovered = committed if winner == previous else (head, tail)
        if winner == previous:
            # Independent closed form for a retry from the previous checkpoint.
            start, limit = recovered
            replay = min(start + 512, limit)
            recovered = (replay, min(nodes, 2*replay + 1))
        assert recovered == (head, tail)
        committed = recovered
        slots[index] = (gen, gen)
    assert head == tail == nodes
    batches = gen - 3
    gen += 1
    slots[gen % 8] = (gen, gen)
    assert slots[(gen-1) % 8] == (gen-1, gen-1)
    print(f'{banks} banks: reserved={N-nodes}, released={head-1}, '
          f'peak={peak}, batches={batches}, final generation={gen}')


def record(gen, phase):
    data = (pack('<Q', gen) + phase).ljust(BLOCK-4, b'\0')
    return data + pack('<I', crc32(data))


def histories():
    # Illustrative boot phases in ring slots. No proposed boot record encoding.
    with TemporaryFile() as file:
        file.truncate(SIZE)

        def put(block, data):
            file.seek(block * BLOCK)
            file.write(data)

        def view():
            result = []
            for base in BASES:
                for block in range(base, base+4):
                    file.seek(block * BLOCK)
                    result.append(file.read(BLOCK))
            return result

        def latest(rows):
            copies = {}
            for raw in rows:
                if crc32(raw[:-4]) != unpack_from('<I', raw, BLOCK-4)[0]:
                    continue
                gen, = unpack_from('<Q', raw)
                if copies.setdefault(gen, raw) != raw:
                    raise ValueError("conflicting phase")
            return max(copies)

        for gen in range(33, 41):
            for block in pair(BASES, gen):
                put(block, record(gen, b'Ready' if gen == 40 else b'Confirmed'))
        targets = pair(BASES, 41)
        before = view()
        # Same unreadable target slots, with or without completing 41 first.
        for b in targets:
            put(b, bytes(BLOCK))
        reset = view()
        for b in targets:
            put(b, record(41, b'Attempted'))
        assert latest(view()) == 41
        put(targets[0], record(41, b'Ready'))
        try:
            latest(view())
        except ValueError:
            pass
        else:
            raise AssertionError('conflicting copies accepted')
        put(targets[0], record(41, b'Attempted'))
        put(targets[0], bytes(BLOCK))
        assert latest(view()) == 41
        put(targets[1], bytes(BLOCK))
        lost = view()
        assert reset == lost and latest(lost) == 40
        # A complete restoration can also mask loss without invalid slots.
        for b in targets:
            put(b, record(33, b'Confirmed'))
        assert view() == before
        print('Identical ring bytes after two missing targets. Latest readable: 40.')
        print('One surviving 41 found. Conflicting copies rejected. Restored slots match.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    print('Blocks:', N, 'selector layout:', layout())
    for banks in (3, 4):
        drain(banks)
    histories()
