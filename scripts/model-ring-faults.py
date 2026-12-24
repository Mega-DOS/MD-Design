#!/usr/bin/env python3
"""Challenge the ordered-cut checkpoint selector with later faults.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations, product
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
from struct import unpack_from
from tempfile import TemporaryFile

from model_rings import BLOCK, pair

# Use the actual selector, CRC and allocator pages from the sparse-image model.
spec = spec_from_file_location('banks', Path(__file__).with_name('model-banks.py'))
model = module_from_spec(spec)
spec.loader.exec_module(model)
Image = model.Image
valid = model.valid
ERASED = bytes(BLOCK)


def guards(image, candidate):
    """Read only observed bytes. Assume a filled ring and first-before-second writes."""
    def generation(block):
        raw = image.get(block)
        return unpack_from('<I', raw, 4)[0] if valid(raw) else None

    a, b = pair(image.bases, candidate + 1)
    partner_ok = generation(b) == candidate - 7
    # Conservative check: accept only patterns possible from an intact ring
    # under ordered interruption. Includes a partly published candidate.
    first, second = pair(image.bases, candidate)
    newest = generation(first), generation(second)
    normal = newest == (candidate, candidate)
    partial = newest[0] == candidate and newest[1] in (None, candidate - 8)
    prior_ok = all(generation(block) == gen
                   for gen in range(candidate - 6, candidate)
                   for block in pair(image.bases, gen))
    next_ok = generation(a) == candidate - 7 or (normal and generation(a) is None)
    both = partner_ok and generation(a) == candidate - 7
    return partner_ok, partner_ok and next_ok and prior_ok and (normal or partial), both


def trials(image, gen, prior, saved, totals):
    a, b = pair(image.bases, gen)
    old = prior[a]
    cp = image.get(a)
    assert old == prior[b] and cp == image.get(b)
    torn = cp[:512] + old[512:]
    assert not valid(torn)
    stages = [
        ('before', old, old, gen-1),
        ('first torn', torn, old, gen-1),
        ('one complete', cp, old, gen-1),
        ('second torn', cp, torn, gen-1),
        ('acknowledged', cp, cp, gen),
    ]
    slots = sorted(image.slots)
    clean = {s: image.get(s) for s in slots}
    for name, first, second, acknowledged in stages:
        start = dict(clean)
        start[a], start[b] = first, second
        image.put(a, first)
        image.put(b, second)
        # Stale returns the preceding complete occupant of this slot.
        # If a target was never touched, its preceding occupant is older still.
        stale = dict(saved)
        for s in (a, b):
            if start[s] != old:
                stale[s] = old
        for count in range(3):
            for damaged in combinations(slots, count):
                for modes in product('ES', repeat=count):
                    for s, mode in zip(damaged, modes):
                        image.put(s, ERASED if mode == 'E' else stale[s])
                    key = ''.join(sorted(modes)) or 'clean'
                    stats = totals[key]
                    stats['cases'] += 1
                    try:
                        candidate, _ = image.select()
                    except ValueError:
                        stats['refused'] += 1
                    else:
                        if count == 0:
                            assert candidate == (gen if first == cp else gen-1)
                        partner, strict, both = guards(image, candidate)
                        if not count:
                            assert strict, name
                        if candidate < acknowledged:
                            stats['rewinds'] += 1
                            stats['partner missed'] += int(partner)
                            stats['strict missed'] += int(strict)
                            stats['both missed'] += int(both)
                        else:
                            stats['partner stops'] += int(not partner)
                            stats['strict stops'] += int(not strict)
                            stats['both stops'] += int(not both)
                    for s in damaged:
                        image.put(s, start[s])
    image.put(a, cp)
    image.put(b, cp)


def replay(image, prior):
    # Real generation 41 allocator changes are already durable. Change only
    # the checkpoint banks. No new publication or bank recycling during replay.
    a, b = pair(image.bases, 41)
    cp = image.get(a)
    old = prior[a]
    slots = sorted(image.slots)

    def observe(first, second, expected):
        image.put(a, first)
        image.put(b, second)
        assert image.select()[0] == expected
        return tuple(image.get(s) for s in slots)

    # Repeated tears of the first write, then two interrupted repairs.
    first = old
    for offset in (512, 2048, 1024):
        first = cp[:offset] + first[offset:]
        observe(first, old, 40)
    second = old
    for offset in (512, 2048):
        second = cp[:offset] + second[offset:]
        observe(cp, second, 41)
    # Destroy the only complete copy during interrupted repair. This loses
    # recoverability of 41, but 41 has not yet been acknowledged here.
    observe(ERASED, second, 40)
    assert not any(guards(image, 40))
    observe(cp, second, 41)
    image.mount()
    assert image.get(a) == image.get(b) == cp
    new_head = image.head

    # A failed first write can leave an invalid first bank, as can a later
    # data loss plus stale return of the second. No ordered-cut rule can
    # distinguish these histories if the bad bytes also match.
    interrupted = observe(cp[:512] + old[512:], old, 40)
    observe(cp, cp, 41)
    damaged = observe(cp[:512] + old[512:], prior[b], 40)
    assert interrupted == damaged and guards(image, 40) == (True, True, False)

    # With both targets unreadable, either history has identical bytes.
    observe(old, old, 40)
    before_loss = observe(ERASED, ERASED, 40)
    observe(cp, cp, 41)
    after_loss = observe(ERASED, ERASED, 40)
    assert before_loss == after_loss
    assert not any(guards(image, 40))
    image.mount()
    assert image.head < new_head
    print('Lost both 41s: mounted 40, FIFO head', new_head, '->', image.head)

    # Restore only the two target banks, leaving all other volume bytes alone.
    before = observe(old, old, 40)
    observe(cp, cp, 41)
    restored = observe(prior[a], prior[b], 40)
    assert restored == before and all(guards(image, 40))
    image.mount()
    assert image.gen == 40
    print('Replayed two valid 33s: all 16 banks match pre-publication')
    observe(cp, cp, 41)
    image.mount()


def run():
    totals = {k: Counter() for k in ('clean', 'E', 'S', 'EE', 'ES', 'SS')}
    with TemporaryFile() as file:
        image = Image(file, 4)
        image.format()
        image.enqueue(0)
        image.commit()
        saved = {}
        for gen in range(4, 49):
            prior = {s: image.get(s) for s in image.slots}
            image.batch()
            image.commit()
            if gen >= 41:
                trials(image, gen, prior, saved, totals)
                if gen == 41:
                    replay(image, prior)
            for s in pair(image.bases, gen):
                saved[s] = prior[s]
    for k, stats in totals.items():
        print(k, dict(stats))
    assert sum(t['cases'] for t in totals.values()) == 8 * 5 * 513
    assert not any(totals[k]['rewinds'] for k in ('clean', 'E', 'S'))
    assert totals['EE']['rewinds'] and not totals['EE']['strict missed']
    assert totals['SS']['strict missed'] and totals['ES']['strict missed']
    assert sum(t['rewinds'] for t in totals.values()) == 96
    assert sum(t['strict missed'] for t in totals.values()) == 32


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--large', action='store_true', help='use 16 TiB sparse offsets')
    args = parser.parse_args()
    if args.large:
        model.BLOCKS = (16 << 40) // BLOCK
    run()
