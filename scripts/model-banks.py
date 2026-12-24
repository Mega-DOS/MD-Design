#!/usr/bin/env python3
"""Sparse image with a fixed 1 GiB workload, ordered logical writes, simulated interruption.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from argparse import ArgumentParser
from array import array
from os import fstat
from collections import Counter
from struct import pack, unpack_from
from tempfile import TemporaryFile
from zlib import crc32

from model_rings import BLOCK as PAGE, DamagedPrefix, discover, pair, prefix

WORKLOAD = 2**30 // PAGE
BLOCKS = WORKLOAD
SLOTS = 1000
FANOUT = 132
LEAVES = 528  # 264 pages per table including slack
DIRS = LEAVES // FANOUT
BATCH = 512


def encode(tag, generation, data):
    body = (pack('<II', tag, generation) + data).ljust(PAGE - 4, b'\0')
    assert len(body) == PAGE - 4
    return body + pack('<I', crc32(body))


def valid(raw):
    return crc32(raw[:-4]) == unpack_from('<I', raw, PAGE - 4)[0]


class Image:
    targets = staticmethod(pair)
    layout = 1
    run_length = 4

    def __init__(self, file, banks):
        self.file = file
        file.truncate(BLOCKS * PAGE)
        self.banks = banks
        span = banks * (LEAVES + DIRS)
        self.reserve = 18 + 2 * span
        self.size = WORKLOAD - 18 - 2 * 4 * (LEAVES + DIRS)
        self.writes = Counter()
        self.probes = 0
        self.probed = set()
        self.repair_cuts = 0
        self.vpb = self.make_vpb(span)
        for block in self.header_locations():
            self.put(block, self.vpb)
        self.locate()

    def make_vpb(self, span):
        return prefix(512, BLOCKS * PAGE // 512, span, layout=self.layout).ljust(PAGE, b'\0')

    def header_locations(self):
        return (0, BLOCKS - 1)

    def locate(self):
        copies = set()
        prefixes = set()
        for block in self.header_locations():
            try:
                raw = self.get(block)[:512]
                copies.add(discover(raw, BLOCKS * PAGE, layout=self.layout))
                prefixes.add(raw)
            except DamagedPrefix:
                continue
        if len(copies) != 1 or len(prefixes) != 1:
            raise ValueError("no unambiguous placement")
        self.bases, self.tables, span = copies.pop()
        if span != self.banks * (LEAVES + DIRS):
            raise ValueError("unexpected allocator size")
        self.index_slots()

    def index_slots(self):
        self.slots = {b+i for b in self.bases for i in range(self.run_length)}

    def put(self, block, data):
        self.file.seek(block * PAGE)
        written = self.file.write(data)
        assert written == PAGE

    def get(self, block):
        self.file.seek(block * PAGE)
        return self.file.read(PAGE)

    def decode_checkpoint(self, block, raw, choices):
        if not valid(raw):
            return 0
        tag, gen = unpack_from('<II', raw)
        if not gen or tag != 0xffffffff or block not in self.targets(self.bases, gen):
            raise ValueError("misplaced checkpoint")
        if choices.setdefault(gen, raw) != raw:
            raise ValueError("conflicting checkpoint copies")
        return gen

    @staticmethod
    def newest(generations):
        gen = max(generations, default=0)
        if not gen or (gen > 1 and gen-1 not in generations):
            raise ValueError("missing checkpoint or predecessor")
        return gen

    def candidates(self):
        self.locate()
        choices = {}
        for block in self.slots:
            self.decode_checkpoint(block, self.get(block), choices)
        return choices

    def select(self):
        # Ordered cuts only. No claim about subsequent loss of all newest copies.
        choices = self.candidates()
        gen = self.newest(choices)
        return gen, choices[gen]

    def load_checkpoint(self, gen, raw):
        self.gen = gen
        self.head, self.tail = unpack_from('<II', raw, 8)
        self.roots = list(unpack_from('<4I', raw, 16))
        self.cache = {}
        self.selectors = []
        for i, token in enumerate(self.roots):
            data = self.read(LEAVES + i, token)
            self.selectors.extend(unpack_from('<132I', data))
        self.dirty = set()

    def mount(self):
        gen, raw = self.select()
        self.load_checkpoint(gen, raw)
        missing = [b for b in self.targets(self.bases, gen) if self.get(b) != raw]
        if missing:
            self.repair_checkpoint(raw, missing)

    def repair_checkpoint(self, raw, missing):
        for block in missing:
            self.writes[block] += 1
            self.put(block, raw)

    def replica_blocks(self, index, bank):
        return tuple(base + index * self.banks + bank for base in self.tables)

    def checkpoint_data(self):
        return pack('<6I', self.head, self.tail, *self.roots)

    encode_page = staticmethod(encode)

    def read(self, index, token):
        version, bank = divmod(token, self.banks)
        for block in self.replica_blocks(index, bank):
            raw = self.get(block)
            if valid(raw) and unpack_from('<II', raw) == (index, version):
                return raw[8:-4]
        raise ValueError("lost all page copies")

    def page(self, index):
        if index not in self.cache:
            kind = 'H' if index < LEAVES // 2 else 'I'
            data = self.read(index, self.selectors[index])
            self.cache[index] = array(kind, data[:SLOTS * array(kind).itemsize])
        return self.cache[index]

    def update(self, index, offset, value):
        self.page(index)[offset] = value
        self.dirty.add(index)

    def format(self):
        self.gen = 0
        self.roots = [0] * DIRS
        self.selectors = [0] * LEAVES
        self.head = self.tail = 0
        self.cache = {i: array('H', [1]) * SLOTS if i < LEAVES // 2
                      else array('I', [0]) * SLOTS for i in range(LEAVES)}
        self.dirty = set()
        # Perfectly packed breadth-first binary tree. Last leaf also has a live owner.
        self.update((self.size-1)//SLOTS, (self.size-1)%SLOTS, 2)
        self.dirty = set(self.cache)
        self.commit()
        self.commit()
        assert self.head == self.tail and self.free_count() == 0

    def free_count(self):
        return sum(self.page(i).count(0) for i in range(LEAVES // 2))

    def enqueue(self, node):
        assert self.tail < self.size
        self.update(LEAVES//2 + self.tail//SLOTS, self.tail%SLOTS, node)
        self.tail += 1

    def batch(self, limit=None):
        # Each entry owns an edge. Children enter the FIFO only on final release.
        for _ in range(min(BATCH if limit is None else limit, self.tail - self.head)):
            node = self.page(LEAVES//2 + self.head//SLOTS)[self.head%SLOTS]
            assert node == self.head
            self.head += 1
            i, j = divmod(node, SLOTS)
            refs = self.page(i)[j]
            assert refs > 0
            self.update(i, j, refs - 1)
            if refs == 1:
                for child in (2 * node + 1, 2 * node + 2):
                    if child < self.size:
                        self.enqueue(child)

    def probe_wrap(self, gen, cp):
        # Branch from the actual pre-publication image. Restore both target
        # banks after each branch. Exclude probe writes from workload counters.
        targets = self.targets(self.bases, gen)
        old = [self.get(b) for b in targets]
        assert all(valid(r) and unpack_from('<I', r, 4)[0] == gen-8 for r in old)
        previous = [self.get(b) for b in pair(self.bases, gen-1)]
        assert previous[0] == previous[1]
        for i in range(2):
            for outcome in (old[i], cp[:PAGE//2]+old[i][PAGE//2:], cp):
                for j, block in enumerate(targets):
                    self.put(block, cp if j < i else outcome if j == i else old[j])
                expected = cp if i or outcome == cp else previous[0]
                _, raw = self.select()
                assert raw == expected
                assert all(self.get(b) == previous[0] for b in pair(self.bases, gen-1))
                # Check selected directory pages and all changed descendants.
                for d, token in enumerate(unpack_from('<4I', raw, 16)):
                    directory = self.read(LEAVES+d, token)
                    for index in self.dirty:
                        if index // FANOUT == d:
                            self.read(index, unpack_from('<I', directory, 4*(index % FANOUT))[0])
                # After the first complete copy, tear the repair of its
                # partner. The intact winner must still be selected.
                if i == 0 and outcome == cp:
                    self.put(targets[1], cp[:512] + old[1][512:])
                    assert self.select() == (gen, cp)
                    self.repair_cuts += 1
                self.probes += 1
        for b, raw in zip(targets, old):
            self.put(b, raw)

    def commit(self, cut=None):
        gen = self.gen + 1
        ops = []

        def stage(index, old, data):
            # Over two retained generations, a changed page can only have
            # its current and immediately preceding bank protected.
            bank = (old % self.banks + 1) % self.banks
            raw = self.encode_page(index, gen, data)
            for block in self.replica_blocks(index, bank):
                ops.append((block, raw))
            return gen * self.banks + bank

        for i in sorted(self.dirty):
            self.selectors[i] = stage(i, self.selectors[i], self.cache[i].tobytes())
        for d in sorted({i // FANOUT for i in self.dirty}):
            row = self.selectors[d*FANOUT:(d+1)*FANOUT]
            self.roots[d] = stage(LEAVES+d, self.roots[d], pack('<132I', *row))
        cp = encode(0xffffffff, gen, self.checkpoint_data())
        first_checkpoint = len(ops)
        targets = self.targets(self.bases, gen)
        ops.extend((b, cp) for b in targets)
        for n, (block, raw) in enumerate(ops):
            if len(targets) == 2 and n == first_checkpoint and gen > 8 and gen not in self.probed:
                self.probed.add(gen)
                self.probe_wrap(gen, cp)
            self.writes[block] += 1
            if cut is not None and n == cut % len(ops):
                self.put(block, raw[:PAGE//2] + self.get(block)[PAGE//2:])
                break
            self.put(block, raw)
        self.mount()
        if cut is None:
            assert self.gen == gen
        else:
            assert self.gen == gen - (cut % len(ops) <= first_checkpoint)


def run(banks, inject):
    with TemporaryFile() as file:
        image = Image(file, banks)
        image.format()
        image.writes.clear()
        image.enqueue(0)
        image.commit()
        peak = rounds = 0
        while image.head < image.tail:
            peak = max(peak, image.tail - image.head)
            old = image.gen
            image.batch()
            image.commit(rounds if inject else None)
            if image.gen == old:
                image.batch()
                image.commit()
            rounds += 1
            assert rounds < 600
            assert image.tail == min(image.size, image.head * 2 + 1)
        # Rotate past the last generation with pending work.
        image.commit()
        assert image.head == image.tail == image.size
        assert image.free_count() == image.size - 1
        assert image.page((image.size-1)//SLOTS)[(image.size-1)%SLOTS] == 1
        for b in (0, BLOCKS-1):
            assert image.get(b) == image.vpb
            image.put(b, bytes(PAGE))
            image.mount()
            image.put(b, image.vpb)
        # Same byte length and ring addresses, conflicting sector geometry.
        alternate = prefix(4096, BLOCKS, banks * (LEAVES + DIRS))
        image.put(0, alternate.ljust(PAGE, b'\0'))
        try:
            image.mount()
        except ValueError:
            pass
        else:
            raise AssertionError("accepted conflicting VPBs")
        image.put(0, image.vpb)
        for gen in (image.gen, image.gen-1):
            for b in pair(image.bases, gen):
                raw = image.get(b)
                assert valid(raw) and unpack_from('<I', raw, 4)[0] == gen
                assert unpack_from('<II', raw, 8) == (image.size, image.size)
                for d, token in enumerate(unpack_from('<4I', raw, 16)):
                    directory = image.read(LEAVES + d, token)
                    for j, selector in enumerate(unpack_from('<132I', directory)):
                        index = d * FANOUT + j
                        assert selector == image.selectors[index]
                        image.read(index, selector)
        assert image.probed == set(range(9, image.gen + 1))
        assert image.probes == 6 * image.repair_cuts == 6 * len(image.probed)
        file.flush()
        stats = fstat(file.fileno())
        assert stats.st_size == BLOCKS * PAGE
        print(f"image bytes={stats.st_size}, allocated bytes={stats.st_blocks * 512}")
        hot = max(v for k, v in image.writes.items() if k not in image.slots)
        print(f"{banks} banks, cuts={inject}: reserved={image.reserve}, "
              f"released={image.size-1}, peak at boundary={peak}, batches={rounds}, "
              f"attempts={sum(image.writes.values())}, hottest page={hot}, "
              f"hottest checkpoint={max(image.writes[b] for b in image.slots)}, wrap probes={image.probes}, repair cuts={image.repair_cuts}")


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--large', action='store_true',
                        help='place the same tree in a sparse 16 TiB volume')
    if parser.parse_args().large:
        BLOCKS = (16 << 40) // PAGE
    for count in (3, 4):
        run(count, False)
        run(count, True)
