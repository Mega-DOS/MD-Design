#!/usr/bin/env python3
"""Model metadata redundancy beneath three checkpoint copies.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations, product
from pathlib import Path
from struct import pack, unpack_from
from tempfile import TemporaryFile

spec = spec_from_file_location('triples', Path(__file__).with_name('model-triples.py'))
triples = module_from_spec(spec)
spec.loader.exec_module(triples)
model = triples.model
PAGE = model.PAGE
GIB = 1 << 30
TIB16 = 16 << 40
BATCH = model.BATCH


def ceil(n, d):
    return (n + d - 1) // d


def levels(size):
    # Match the padded small fixture and the large range experiment.
    if size == GIB:
        return [model.LEAVES, model.DIRS]
    result = [2 * ceil(size // PAGE, model.SLOTS)]
    while result[-1] > model.DIRS:
        result.append(ceil(result[-1], model.FANOUT))
    return result


def fixed(size, copies):
    # One VPB per copy, sixteen checkpoint slots, four banks per allocator page.
    return 16 + copies * (1 + 4 * sum(levels(size)))


def page_counts(size, choose):
    """Count the union of dirty FIFO and reference-count paths per admitted batch."""
    shape = levels(size)
    nodes = size // PAGE - fixed(size, 3)
    queue = shape[0] // 2 * model.SLOTS
    strides = [model.SLOTS * model.FANOUT**i for i in range(1, len(shape))]
    # Enqueue the detached root. End with one checkpoint-only rotation.
    head, tail = 0, 1
    leaves, selectors, commits = 1, len(strides), 2
    limit = 512
    while head < tail:
        limit = choose(limit, head, tail, nodes)
        assert limit > 0
        end = min(head + limit, tail)
        new = min(nodes, 2 * end + 1)
        lo, hi = queue + tail, queue + new - 1
        leaves += (end-1)//model.SLOTS - head//model.SLOTS + 1
        if new > tail:
            leaves += hi//model.SLOTS - lo//model.SLOTS + 1
        for stride in strides:
            selectors += (end-1)//stride - head//stride + 1
            if new > tail:
                selectors += hi//stride - lo//stride + 1
                selectors -= (end-1)//stride == lo//stride
        commits += 1
        head, tail = end, new
    return commits, leaves, selectors


def range_writes(size):
    commits, leaves, selectors = page_counts(size, lambda *_: BATCH)
    return leaves + selectors, commits


def tree(leaves):
    total = leaves
    while leaves > 1:
        leaves = ceil(leaves, model.FANOUT)
        total += leaves
    return total


def capacity(size, copies, blocks):
    # Packed 4 KiB leaves, 64-byte header, 7-byte names. First extent inline.
    # Per external block, one 4-byte checksum. One object and name per file.
    def cost(files):
        return (tree(ceil(files, 59)) + tree(ceil(files, 126))
                + tree(ceil(files * blocks, 1008)))
    room = size // PAGE - fixed(size, copies)
    lo, hi = 0, room // blocks + 1
    while hi - lo > 1:
        n = (hi + lo) // 2
        if blocks*n + copies*cost(n) <= room:
            lo = n
        else:
            hi = n
    return lo, cost(lo)


class ReplicaImage(triples.Triple):
    """Fixed small workload on either sparse geometry. Third table derived for test only."""
    def __init__(self, file, copies):
        self.copies = copies
        super().__init__(file, 4)
        self.size = model.WORKLOAD - fixed(GIB, 3)
        self.reserve = fixed(GIB, copies)

    def header_locations(self):
        base = super().header_locations()
        return base if self.copies == 2 else base + (model.BLOCKS // 4,)

    def locate(self):
        super().locate()
        if self.copies == 3:
            self.tables += (3 * model.BLOCKS // 4,)


def sparse(size, copies, expected):
    model.BLOCKS = size // PAGE
    with TemporaryFile() as file:
        image = ReplicaImage(file, copies)
        headers = image.header_locations()
        for n in range(1, copies+1):
            for bad in combinations(headers, n):
                for b in bad:
                    image.put(b, bytes(PAGE))
                try:
                    image.locate()
                    assert n < copies
                except ValueError:
                    assert n == copies
                for b in bad:
                    image.put(b, image.vpb)
        image.locate()
        image.format()
        image.writes.clear()
        image.enqueue(0)
        image.commit()
        while image.head < image.tail:
            image.batch()
            image.commit()
            if image.gen == 41:
                # Damage real directory, reference count and live queue pages.
                for index in (model.LEAVES, image.head//model.SLOTS, model.LEAVES//2+image.head//model.SLOTS):
                    token = (image.roots[0] if index == model.LEAVES
                             else image.selectors[index])
                    version, bank = divmod(token, image.banks)
                    addresses = image.replica_blocks(index, bank)
                    raw = image.get(addresses[0])
                    for n in range(1, copies+1):
                        for damaged in combinations(addresses, n):
                            for b in damaged:
                                image.put(b, model.encode(index, version-1, raw[8:-4]))
                            try:
                                assert image.read(index, token) == raw[8:-4]
                                assert n < copies
                            except ValueError:
                                assert n == copies
                            for b in damaged:
                                image.put(b, raw)
                    # The original minimal page reader has no format identity.
                    old = model.encode(index, version, b'other format')
                    image.put(addresses[0], old)
                    assert image.read(index, token) == old[8:-4]
                    image.put(addresses[0], raw)
        image.commit()
        assert image.free_count() == image.size-1
        assert sum(image.writes.values()) == expected
        print('sparse', size, copies, 'writes', expected, 'released', image.size-1)


# Tiny independent tree with explicit typed references and a shared older node.
# Each record holds a format incarnation and expected child versions.
EDGES = {
    'root': ('directory', 'allocator', 'snapshot', 'checksums'),
    'directory': ('object',), 'object': ('extent', 'protection'),
    'extent': (), 'protection': (), 'snapshot': ('extent',),
    'allocator': ('counts', 'queue'), 'counts': (), 'queue': (), 'checksums': (),
}
NAMES = list(EDGES)


def version(name):
    return 37 if name == 'extent' else 41


def record(name, generation, volume):
    refs = b''.join(pack('<II', NAMES.index(k), version(k)) for k in EDGES[name])
    body = pack('<Q16sI', volume, name.encode(), len(EDGES[name])) + refs
    return model.encode(NAMES.index(name), generation, body)


def walk(pages, volume):
    pending = [(0, 41)]
    seen = set()
    while pending:
        index, gen = pending.pop()
        if (index, gen) in seen:
            continue
        seen.add((index, gen))
        name = NAMES[index]
        valid = set()
        for data in pages[index]:
            if not model.valid(data):
                continue
            tag, generation, identity, role, _ = unpack_from('<IIQ16sI', data)
            if (tag, generation, identity, role.rstrip(b'\0')) == (index, gen, volume, name.encode()):
                valid.add(data)
        if len(valid) != 1:
            return False
        data = valid.pop()
        count, = unpack_from('<I', data, 32)
        if count > (PAGE-40)//8:
            return False
        pending.extend(unpack_from('<II', data, 36+8*j) for j in range(count))
    return seen == {(i, version(k)) for i, k in enumerate(NAMES)}


def damage(copies):
    pages = []
    alternatives = []
    for name in NAMES:
        gen = version(name)
        pages.append([record(name, gen, 2)] * copies)
        alternatives.append((bytes(PAGE), record(name, gen-1, 2), record(name, gen, 1)))
    assert walk(pages, 2)
    results = Counter()
    locations = list(product(range(len(NAMES)), range(copies)))
    for n in (1, 2):
        for targets in combinations(locations, n):
            for modes in product(range(3), repeat=n):
                changed = [row.copy() for row in pages]
                for (i, j), mode in zip(targets, modes):
                    changed[i][j] = alternatives[i][mode]
                ok = walk(changed, 2)
                assert ok == (n < copies or targets[0][0] != targets[1][0])
                results[n, ok] += 1
    for i, name in enumerate(NAMES):
        changed = pages.copy()
        changed[i] = [alternatives[i][2]] * copies
        assert not walk(changed, 2)
        changed[i] = pages[i].copy()
        changed[i][0] = model.encode(i, version(name), pages[i][0][8:128]+b'conflict')
        assert not walk(changed, 2)
    print('graph', copies, sorted(results.items()))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    for replicas in (2, 3):
        damage(replicas)
    small, publications = range_writes(GIB)
    for size in (GIB, TIB16):
        for replicas in (2, 3):
            sparse(size, replicas, small*replicas + 3*publications)
        pages, commits = range_writes(size)
        for copies in (2, 3):
            print(size, copies, 'fixed blocks', fixed(size, copies),
                  'pages', pages, 'commits', commits, 'writes', copies*pages+3*commits,
                  'capacity', [capacity(size, copies, b) for b in (1, 16, 256)], flush=True)
