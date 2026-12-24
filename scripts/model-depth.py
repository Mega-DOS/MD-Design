#!/usr/bin/env python3
"""Compare depth-first and FIFO reclamation at equal work per publication.

Co-authored by Mega-DOS contributors and OpenAI Codex.
Run python3 -B scripts/model-depth.py on a sparse-file capable host with cc.
"""
from argparse import ArgumentParser
from array import array
from collections import Counter
from contextlib import contextmanager, nullcontext
from importlib.util import module_from_spec, spec_from_file_location
from math import gcd
from pathlib import Path
from struct import Struct, pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory, TemporaryFile

spec = spec_from_file_location('quads', Path(__file__).with_name('model-quads.py'))
q = module_from_spec(spec)
spec.loader.exec_module(q)
m, meta = q.model, q.meta
GIB, LARGE = q.GIB, meta.TIB16
# Experiment only. One cold page for queued roots, plus 32-byte parked records.
# The active traversal lives in the checkpoint. No dirty work page per step.
PINS = 1024
PER_PAGE = 124
FRAME = Struct('<QQ')
START = q.OFFSET + q.DESCRIPTOR.size
HEADER = Struct('<8sII')
LIMIT = 32
assert START + HEADER.size + LIMIT * FRAME.size < m.PAGE - 4


def shape(size, pins=PINS):
    counts = meta.levels(size)[0] // 2
    levels = [counts + 1 + meta.ceil(pins, PER_PAGE)]
    while levels[-1] > m.DIRS:
        levels.append(meta.ceil(levels[-1], m.FANOUT))
    return levels


def footprint(levels, wide):
    return (34 if wide else 18) + 8 * levels[0] + (8 if wide else 12) * sum(levels[1:])


def trace(nodes):
    """Replay exactly the original adaptive publication boundaries."""
    sizes = array('H')
    head, limit = 0, 512
    while head < nodes:
        tail = min(nodes, 2*head + 1)
        limit = q.scrub.next_limit(None, limit, head, tail, nodes)
        count = min(tail - head, limit)
        sizes.append(count)
        head += count
    assert sizes.itemsize == 2 and head == nodes
    return sizes


def totals(wide, commits, leaves, upper):
    return (4 if wide else 3)*commits + 2*leaves + (2 if wide else 3)*upper


def project(exe, size):
    wide = size == LARGE
    old, new = meta.levels(size), shape(size)
    # Match the earlier metadata comparison, including its common unused space.
    nodes = size//m.PAGE - meta.fixed(size, 3)
    sizes = trace(nodes)
    commits = len(sizes) + 2
    # Clustered control: visits all counter indices once in ascending order.
    # Count pages touched again at a batch boundary only if it splits a page.
    strides = [m.SLOTS*m.FANOUT**i for i in range(len(new))]
    clustered = [meta.ceil(nodes, s) for s in strides]
    end = 0
    for count in sizes:
        end += count
        if end != nodes:
            for i, stride in enumerate(strides):
                clustered[i] += (end % stride != 0)
    result = run([str(exe), str(nodes), str(len(new)), str(m.SLOTS), str(m.FANOUT)],
                 input=sizes.tobytes(), capture_output=True, check=True)
    done, batches, *data = map(int, result.stdout.split())
    depth = len(new)
    assert done == nodes and batches == len(sizes) and len(data) == 4*depth
    dirty = data[:depth]
    for i, mib in enumerate((1, 4, 16), 1):
        pages = data[i*depth:(i+1)*depth]
        if not wide:
            # Independent set-based counts for all three permutations.
            run_blocks = 256*mib
            groups = nodes//run_blocks
            step = groups*618//1000
            while gcd(groups, step) != 1:
                step += 1
            pos, check = 0, [0]*depth
            for count in sizes:
                blocks = [((g*step%groups if g < groups else g)*run_blocks+offset)
                          for g, offset in (divmod(x, run_blocks) for x in range(pos, pos+count))]
                for k, stride in enumerate(strides):
                    check[k] += len({b//stride for b in blocks})
                pos += count
            assert check == pages
        print(size//GIB, 'GiB scattered', mib, 'MiB runs, dirty', pages,
              'writes', totals(wide, commits, pages[0], sum(pages[1:])), flush=True)
    c, l, u, baseline, quad = q.write_counts(size)
    assert c == commits and totals(wide, c, l, u) == (quad if wide else baseline)
    print('geometry GiB', size//GIB, 'nodes', nodes, 'releases', nodes-1, 'commits', commits,
          'max depth', nodes.bit_length(), 'pages by level', old, '->', new)
    print('reserved pages', footprint(old, wide), '->', footprint(new, wide),
          'saved', footprint(old, wide)-footprint(new, wide))
    print('depth-first dirty pages per level', dirty, 'clustered', clustered)
    traffic = {}
    for name, leaves, upper in [('FIFO', l, u), ('DFS', dirty[0], sum(dirty[1:])),
                                ('clustered', clustered[0], sum(clustered[1:]))]:
        writes = totals(wide, commits, leaves, upper)
        traffic[name] = (commits, leaves, upper, writes)
        print(name, 'logical dirty leaves, upper', leaves, upper, 'writes', writes,
              'per 1000 released', round(writes*1000/(nodes-1), 3),
              'change %', round(100*(writes/traffic['FIFO'][-1]-1), 2), flush=True)
    return sizes, traffic


COUNTERS = m.LEAVES // 2
LEAVES, DIRS = shape(GIB)
ACTIVE = (*range(LEAVES), *range(m.LEAVES, m.LEAVES + DIRS))


def postorder(nodes, node=0):
    """Independent ordering oracle for the sparse workload."""
    if node < nodes:
        yield from postorder(nodes, 2*node+1)
        yield from postorder(nodes, 2*node+2)
        yield node


class Walk:
    """Use the previous bank writer with a compact physical table and cursor."""
    @property
    def span(self):
        return self.banks * len(ACTIVE)

    def make_vpb(self, span):
        return super().make_vpb(self.span)

    def descriptor(self):
        # Reject these experimental images in a reader expecting a full FIFO.
        return super().descriptor()[:-4] + pack('<I', 1)

    def replica_blocks(self, index, bank):
        # Retain the host writer's logical selector IDs. Close up the old FIFO hole.
        if index < LEAVES:
            return super().replica_blocks(index, bank)
        assert m.LEAVES <= index < m.LEAVES+DIRS
        offset = (index-m.LEAVES)*self.banks + bank
        return tuple(base + (LEAVES*self.banks if i < 2 else 0) + offset
                     for i, base in enumerate(self.tables))

    def format_walk(self, clustered, initial_counts=()):
        self.clustered = clustered
        self.reserve = footprint(shape(GIB), self.layout == 2)
        self.gen = self.head = self.tail = 0
        self.roots = [0]*m.DIRS
        self.selectors = [0]*(DIRS*m.FANOUT)
        self.stack = []
        self.cache = {i:array('H', [1])*m.SLOTS if i < COUNTERS else array('I', [0])*m.SLOTS
                      for i in range(LEAVES)}
        self.dirty = set(self.cache)
        self.shared = (next(i for i, v in enumerate(postorder(self.size)) if v == self.size-1)
                       if clustered else self.size-1)
        self.update(*divmod(self.shared, m.SLOTS), 2)
        for node, count in initial_counts:
            self.update(*divmod(node, m.SLOTS), count)
        self.commit()
        self.commit()

    def checkpoint_data(self):
        result = super().checkpoint_data()
        assert len(result)+8 == START and len(self.stack) <= LIMIT
        return (result + HEADER.pack(b'MDDEPTH1', self.clustered, len(self.stack))
                + b''.join(FRAME.pack(*f) for f in self.stack))

    def reopen(self):
        cold = type(self)(self.file, self.sector, existing=True)
        cold.load_checkpoint(*cold.select())
        return cold

    def load_checkpoint(self, gen, raw):
        self.gen = gen
        self.head, self.tail = unpack_from('<II', raw, 8)
        self.roots = list(unpack_from('<4I', raw, 16))
        self.cursor, = unpack_from('<I', raw, 32)
        self.cache, self.dirty, self.selectors = {}, set(), []
        for d in range(DIRS):
            data = self.read(m.LEAVES+d, self.roots[d])
            self.selectors.extend(unpack_from('<132I', data))
        tag, self.clustered, length = HEADER.unpack_from(raw, START)
        assert tag == b'MDDEPTH1' and length <= LIMIT
        self.stack = [FRAME.unpack_from(raw, START+HEADER.size+i*FRAME.size)
                      for i in range(length)]
        assert (self.head < self.tail) == bool(self.stack)

    def subtree_size(self, node):
        # Number of postorder ranks covered by this binary subtree, including
        # the parent. Only the final level can be partially populated.
        width, total = 1, 0
        while node < self.tail:
            total += min(width, self.tail-node)
            node = 2*node+1
            width *= 2
        return total

    def advance(self, count):
        # A frame owns the node and its unvisited suffix. The child becomes
        # the next frame before the parent can lose its final reference.
        while count and self.stack:
            node, offset = self.stack[-1]
            child = 2*node+1+offset
            if offset == 0 and child < self.tail:
                span = self.subtree_size(node)
                parent = self.head+span-1 if self.clustered else node
                page, index = divmod(parent, m.SLOTS)
                refs = self.page(page)[index]
                assert refs > 0
                if refs > 1:
                    # Another owner keeps every outgoing edge. Skip the
                    # descendants' ranks without spending any of their drops.
                    self.head += span-1
                    offset = 2
            if offset < 2 and child < self.tail:
                self.stack[-1] = (node, offset+1)
                self.stack.append((child, 0))
                continue
            self.stack.pop()
            position = self.head if self.clustered else node
            leaf, slot = divmod(position, m.SLOTS)
            refs = self.page(leaf)[slot]
            assert refs > 0
            self.drop(node, leaf, slot, refs)
            self.head += 1
            count -= 1
            yield node

    def drop(self, node, leaf, slot, refs):
        self.update(leaf, slot, refs-1)

    def audit(self, count):
        for _ in range(count):
            assert not self.inspect(ACTIVE[self.cursor])[3]
            self.cursor = (self.cursor+1)%len(ACTIVE)


class Small(Walk, q.Native):
    pass


class Wide(Walk, q.Quad):
    pass


@contextmanager
def record_writes(image):
    log = []
    original = image.put

    def record(block, raw):
        log.append((block, image.get(block), raw))
        original(block, raw)

    image.put = record
    try:
        yield log
    finally:
        image.put = original


def publication_cuts(image, log, tears=(512,)):
    """Interrupt each page in one publication. Fresh mounts never repair."""
    writes = image.host_writes
    for b, old, _ in log:
        image.put(b, old)
    targets = image.targets(image.bases, image.gen)
    previous = image.gen-1
    for b, old, new in log:
        for n in (0, *tears, m.PAGE):
            value = new[:n]+old[n:]
            image.put(b, value)
            cold = image.reopen()
            gen = cold.gen
            complete = image.get(targets[0]) == log[-1][2]
            assert gen == previous + complete
            assert cold.successor_damage(gen) == (b == targets[0] and value not in (old, new))
            yield cold, complete
    # The final cut leaves the complete publication on disk. Exclude injections.
    image.host_writes = writes


def cut_check(image, log):
    order = list(postorder(image.size))
    for cold, _ in publication_cuts(image, log):
        # Reconstruct the exact unfinished order from the cold frames.
        if cold.tail:
            # Dry-run in RAM only, including when uncertainty bars writes.
            expected = order[cold.head:]
            assert list(cold.advance(cold.tail-cold.head)) == expected
            assert cold.head == cold.tail and not cold.stack
            assert cold.free_count() == cold.tail-1
    return 3*len(log)


def shared_parent(size, storage):
    """A surviving owner of node 1 keeps both children 3 and 4."""
    m.BLOCKS = size//m.PAGE
    outcomes = 0
    for clustered in (False, True):
        with storage() as file:
            image = (Small if size == GIB else Wide)(file)
            image.size = 7
            order = list(postorder(7)) if clustered else list(range(7))
            image.format_walk(clustered, ((order.index(1), 2), (order.index(6), 1)))
            image.stack, image.tail = [(0, 0)], 7
            image.commit()
            with record_writes(image) as log:
                assert list(image.advance(1)) == [1]
                image.commit()
            for cold, complete in publication_cuts(image, log):
                # Read-only replay in RAM. A torn successor cannot grant writes.
                assert cold.head == (3 if complete else 0)
                expected = [5, 6, 2, 0] if complete else [1, 5, 6, 2, 0]
                assert list(cold.advance(7)) == expected
                assert cold.head == cold.tail and not cold.stack
                assert [cold.page(0)[order.index(i)] for i in range(7)] == [0, 1, 0, 1, 1, 0, 0]
                outcomes += 1
    print(size//GIB, 'GiB shared parent, both placements, ordered cuts', outcomes, flush=True)


def sparse(size, kind, sizes, storage=TemporaryFile):
    wide = size == LARGE
    m.BLOCKS = size//m.PAGE
    with storage() as file:
        image = (Wide if wide else Small)(file)
        image.format_walk(kind == 'clustered')
        addresses = [b for i in ACTIVE for k in range(image.banks)
                     for b in image.replica_blocks(i, k)]
        assert len(set(addresses) | image.slots | set(image.header_locations())) == image.reserve
        assert len(addresses)+len(image.slots)+2 == image.reserve
        image.host_writes = 0
        image.writes.clear()
        image.stack = [(0, 0)]
        image.tail = image.size
        image.commit()
        expected = postorder(image.size)
        dirty = Counter()
        # Use a single wrapped publication near completion for the separate cut run.
        for n, count in enumerate(sizes):
            for node in image.advance(count):
                assert node == next(expected)
            dirty['leaves'] += len(image.dirty)
            dirty['upper'] += len({i//m.FANOUT for i in image.dirty})
            image.audit(16)
            if n == len(sizes)-2:
                with record_writes(image) as log:
                    image.commit()
                cuts = cut_check(image, log)
            else:
                image.commit()
        assert next(expected, None) is None and not image.stack
        image.commit()
        assert image.free_count() == image.size-1
        assert image.page(image.shared//m.SLOTS)[image.shared%m.SLOTS] == 1
        image.audit(len(ACTIVE))
        commits = image.gen-2
        assert image.host_writes == sum(image.writes.values()) == totals(
            wide, commits, dirty['leaves'], dirty['upper'])
        print('sparse', size//GIB, 'GiB', kind, 'commits', commits, 'writes', image.host_writes,
              'peak counter bank', max(image.writes[b] for b in addresses[:COUNTERS*8]),
              'ordered cuts', cuts, flush=True)
        return commits, dirty['leaves'], dirty['upper'], image.host_writes


class MemoryImage:
    """Page-aligned control for the sparse runs, with no backing file."""
    def __init__(self):
        self.position = self.end = 0
        self.pages = {}

    def truncate(self, size):
        assert not self.end
        self.end = size

    def seek(self, offset, whence=0):
        self.position = (0, self.position, self.end)[whence] + offset
        assert 0 <= self.position <= self.end and self.position % m.PAGE == 0
        return self.position

    def read(self, size):
        assert size == m.PAGE and self.position+size <= self.end
        self.position += size
        return self.pages.get(self.position-size, q.ZERO)

    def write(self, data):
        assert len(data) == m.PAGE and self.position+m.PAGE <= self.end
        self.pages[self.position] = bytes(data)
        self.position += m.PAGE
        return m.PAGE


def main():
    parser = ArgumentParser()
    parser.add_argument('--memory', action='store_true',
                        help='repeat both sparse geometries using only a map of pages')
    args = parser.parse_args()
    storage = (lambda: nullcontext(MemoryImage())) if args.memory else TemporaryFile
    print('Image backing:', 'in-memory page map' if args.memory else 'temporary file')
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/'count'
        run(['cc', '-std=c11', '-O3', '-Wall', '-Wextra', str(Path(__file__).with_name(
            'count-postorder.c')), '-o', str(exe)], check=True)
        sizes, small = project(exe, GIB)
        for size, reader in ((GIB, q.Native), (LARGE, q.Quad)):
            shared_parent(size, storage)
            q.sparse(size//GIB, reader, storage)
            for kind in ('DFS', 'clustered'):
                result = sparse(size, kind, sizes, storage)
                assert result[:3] == small[kind][:3]
                assert result[3] == totals(size == LARGE, *result[:3])
        project(exe, LARGE)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    main()
