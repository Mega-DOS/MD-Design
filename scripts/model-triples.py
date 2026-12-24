#!/usr/bin/env python3
"""Compare checkpoint selection rules under ordered cuts and later damage.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from argparse import ArgumentParser
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryFile

from model_rings import BLOCK

spec = spec_from_file_location('banks', Path(__file__).with_name('model-banks.py'))
model = module_from_spec(spec)
spec.loader.exec_module(model)


class Triple(model.Image):
    @staticmethod
    def targets(bases, gen):
        # Stripe across four rings before advancing to the next bank.
        return tuple(bases[i % 4] + (i // 4) % 4 for i in range(3*gen, 3*gen+3))


def faults():
    for n in range(4):
        for indices in combinations(range(16), n):
            for modes in product('ES', repeat=n):
                yield indices, modes


def compare(gen, stage, visible, stale, stats):
    # Decode each possible block value once. Only the selected slots vary.
    acknowledged = gen if stage == 6 else gen-1
    for indices, modes in faults():
        view = visible.copy()
        for i, mode in zip(indices, modes):
            view[i] = stale[i] if mode == 'S' else 0
        row = stats[len(indices)]
        row['cases'] += 1
        top = max(view)
        majority = max(g for g in set(view) if g and view.count(g) >= 2)
        if top < acknowledged:
            row['newest rewind'] += 1
        try:
            chosen = Triple.newest(view)
        except ValueError:
            row['selector stop'] += 1
        else:
            if chosen < acknowledged:
                row['selector rewind'] += 1
        if majority < acknowledged:
            row['majority rewind'] += 1
        if top != majority:
            row['require two stop'] += 1
        elif top < acknowledged:
            row['require two rewind'] += 1
        if stage == 4 and top < gen:
            row['early ack rewind'] += 1


def exercise(image, gen, before, saved, stats, evaluate=compare):
    targets = image.targets(image.bases, gen)
    copies = len(targets)
    cp = image.get(targets[0])
    slots = sorted(image.slots)
    clean = {b: image.get(b) for b in slots}
    assert all(clean[b] == cp for b in targets)
    assert set(targets).isdisjoint(image.targets(image.bases, gen-1))
    records = {}
    for stage in range(2 * copies + 1):
        touched = set()
        for i, b in enumerate(targets):
            data = before[b]
            if stage >= 2*i+2:
                data = cp
                touched.add(b)
            elif stage == 2*i+1:
                data = cp[:512] + data[512:]
                assert not model.valid(data)
                touched.add(b)
            image.put(b, data)
        observed = [image.get(b) for b in slots]
        visible = [image.decode_checkpoint(b, data, records) for b, data in zip(slots, observed)]
        stale = [image.decode_checkpoint(b, before[b] if b in touched else saved[b], records)
                 for b in slots]
        assert max(visible) == image.select()[0] == (gen if stage >= 2 else gen-1)
        evaluate(gen, stage, visible, stale, stats)
    # Keep deliberate repair writes separate from normal publication traffic.
    normal_writes = image.writes.copy()
    # Read each possible sole survivor, interrupt each repair and remount.
    for survivor in targets:
        for b in targets:
            image.put(b, cp if b == survivor else before[b])
        assert image.select() == (gen, cp)
        for b in targets:
            if b != survivor:
                image.put(b, cp[:512] + before[b][512:])
                assert image.select() == (gen, cp)
        image.mount()
        assert all(image.get(b) == cp for b in targets)
        for i, token in enumerate(image.selectors):
            image.read(i, token)
    assert sum((image.writes-normal_writes).values()) == copies * (copies - 1)
    image.writes = normal_writes
    # Same-generation contradiction even with identical siblings.
    bad = model.encode(0xffffffff, gen, b'conflict')
    image.put(targets[0], bad)
    try:
        image.select()
    except ValueError as exc:
        assert 'conflicting' in str(exc)
    else:
        raise AssertionError('accepted conflicting checkpoint')
    image.put(targets[0], cp)
    # All stale targets reproduce the entire pre-publication ring.
    for b in targets:
        image.put(b, before[b])
    assert all(image.get(b) == before[b] for b in slots)
    assert image.select()[0] == gen-1
    for b in targets:
        image.put(b, cp)


def run():
    stats = [Counter() for _ in range(4)]
    with TemporaryFile() as file:
        image = Triple(file, 4)
        image.format()
        image.writes.clear()
        image.enqueue(0)
        image.commit()
        saved = {}
        while image.head < image.tail:
            gen = image.gen + 1
            before = {b: image.get(b) for b in image.slots} if gen <= 56 else {}
            image.batch()
            image.commit()
            if 41 <= gen <= 56:
                exercise(image, gen, before, saved, stats)
            if before:
                for b in image.targets(image.bases, gen):
                    saved[b] = before[b]
        image.commit()
        assert image.gen == 516
        counts = [image.writes[b] for b in image.slots]
        assert sum(counts) == 514 * 3 and max(counts) - min(counts) <= 1
        assert image.free_count() == image.size - 1
        print('generation', image.gen, 'writes', sum(image.writes.values()),
              'peak checkpoint writes', max(image.writes[b] for b in image.slots))
    for n, row in enumerate(stats):
        print(n, dict(row))
    assert sum(row['cases'] for row in stats) == 16*7*(513 + 560*8)
    assert not any(row['newest rewind'] for row in stats[:3])
    assert stats[2]['majority rewind'] == 960 and stats[2]['early ack rewind'] == 64
    assert stats[2]['require two stop'] == 17600
    assert stats[3]['selector rewind'] == 384
    assert stats[3]['newest rewind']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--large', action='store_true')
    if parser.parse_args().large:
        model.BLOCKS = (16 << 40) // BLOCK
    run()
