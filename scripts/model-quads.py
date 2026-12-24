#!/usr/bin/env python3
"""Compare sparse checkpoint layouts and host writes on identical workloads.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from collections import Counter
from errno import EIO
from importlib.util import module_from_spec, spec_from_file_location
from io import FileIO
from itertools import product
from math import comb
from pathlib import Path
from struct import Struct, pack_into, unpack_from
from tempfile import NamedTemporaryFile, TemporaryFile
from typing import NamedTuple
from zlib import crc32

from model_rings import (CLOSE_OFFSET, GUIDE_OFFSET, WIDE_MIN, DamagedPrefix, WriteGuide,
                         checkpoint_addresses, close_mark, discover, prefix, read_guide,
                         rings, write_guide)

spec = spec_from_file_location('scrub', Path(__file__).with_name('model-scrub.py'))
scrub = module_from_spec(spec)
spec.loader.exec_module(scrub)
meta = scrub.meta
model = scrub.model
PAGE = model.PAGE
GIB = meta.GIB
GAP = GIB // PAGE
ZERO = bytes(PAGE)


# Experimental checkpoint extension after the FIFO positions, roots and scrub cursor.
DESCRIPTOR = Struct('<8sIQIIQQQQI')
OFFSET = 36
VPB_ID = 400


class Discovery(NamedTuple):
    layout: int
    incarnation: int
    generation: int
    headers: int
    close_matches: bool
    successor_damage: bool


class Native(scrub.ScrubImage):
    """Both layouts use fixed geometry for entry and two advisory VPBs."""
    policy = 'selective'
    minimum = 0

    def __init__(self, file, sector=512, *, existing=False):
        self.sector = sector
        self.read_only = existing
        self.unreadable = set()
        if existing:
            # No formatting, remembered placement, volume ID or previous mount.
            self.file = file
            self.blocks = file.seek(0, 2) // PAGE
            self.banks = 4
            self.reads = self.repairs = self.host_writes = 0
            self.writes = Counter()
            self.incarnation = None
        else:
            self.blocks = model.BLOCKS
            super().__init__(file, self.policy)
            self.reserve = 2 + len(self.slots) + 2 * self.span
            if self.policy == 'selective':
                self.reserve += self.banks * model.DIRS

    def get(self, block):
        try:
            data = super().get(block)
        except OSError as error:
            if error.errno != EIO:
                raise
            data = b''
        if len(data) != PAGE:
            self.unreadable.add(block)
            return ZERO
        return data

    def put(self, block, data):
        if self.read_only:
            raise PermissionError('read-only discovery')
        super().put(block, data)

    @property
    def span(self):
        return self.banks * scrub.TOTAL

    def header_locations(self):
        return (0, self.blocks-1)

    def make_vpb(self, span):
        raw = prefix(self.sector, self.blocks*PAGE//self.sector, span, layout=self.layout)
        pack_into('<Q', raw, VPB_ID, self.incarnation)
        pack_into('<I', raw, 508, crc32(raw[:508]))
        header = raw.ljust(PAGE, b'\0')
        # Illustrative device preferences supplied at format, not defaults.
        guide = WriteGuide(4 << 20, 0, 1 << 20, 0, 1 << 20, 4 if self.layout == 1 else 8)
        write_guide(header, self.incarnation, guide)
        return header

    def locate(self):
        # Bounded search. No read of block zero or the last block.
        self.bases = checkpoint_addresses(self.blocks * PAGE, self.layout)
        self.index_slots()
        self.tables = (1, self.blocks//2)
        if self.policy == 'selective':
            self.tables += (3*self.blocks//4,)
        for start in self.tables:
            following = (b for b in self.slots if b >= start)
            if start + self.span > min(following, default=self.blocks-1):
                raise ValueError('allocator overlap')

    def descriptor(self):
        return DESCRIPTOR.pack(b'MD-RINGS', self.layout, self.blocks, self.sector, PAGE,
                               self.incarnation, *self.tables[:2], self.span, 0)

    def checkpoint_data(self):
        return super().checkpoint_data() + self.descriptor()

    def decode_checkpoint(self, block, raw, choices):
        # Locations from another candidate layout may hold ordinary pages.
        if raw[:4] != b'\xff' * 4:
            return 0
        return super().decode_checkpoint(block, raw, choices)

    def candidates(self):
        choices = super().candidates()
        for raw in choices.values():
            ident = DESCRIPTOR.unpack_from(raw, OFFSET)[5]
            if self.incarnation is None:
                self.incarnation = ident
            if not ident or raw[OFFSET:OFFSET+DESCRIPTOR.size] != self.descriptor():
                raise ValueError('conflicting format, geometry or unsupported features')
        return choices

    def headers(self):
        for block in self.header_locations():
            raw = self.get(block)
            try:
                _, _, span = discover(raw[:512], self.blocks * PAGE, layout=self.layout)
            except DamagedPrefix:
                continue
            if (span != self.span or unpack_from('<Q', raw, VPB_ID)[0] != self.incarnation
                    or unpack_from('<H', raw, 11)[0] != self.sector):
                raise ValueError('VPB disagrees with checkpoint')
            yield block, raw

    def successor_damage(self, gen):
        # An unused, zero-filled slot on a new volume is normal. After wrap,
        # even a zero slot is suspicious if a prior occupant was expected.
        for block in self.targets(self.bases, gen+1):
            page = self.get(block)
            if block in self.unreadable:
                return True
            prior = next((g for g in range(gen, max(0, gen-len(self.slots)), -1)
                          if block in self.targets(self.bases, g)), 0)
            if prior == 0 and page == ZERO:
                continue
            if not model.valid(page) or unpack_from('<II', page) != (0xffffffff, prior):
                return True
        return False

    def verify(self, choices, expected_id):
        if expected_id is not None and self.incarnation != expected_id:
            raise ValueError('unexpected volume')
        gen = self.newest(choices)
        self.load_checkpoint(gen, choices[gen])
        for index in range(scrub.TOTAL):
            self.inspect(index)
        headers = list(self.headers())
        mark = close_mark(self.incarnation, gen, choices[gen])
        matches = len(headers) == 2 and all(raw.startswith(mark, CLOSE_OFFSET) for _, raw in headers)
        return Discovery(self.layout, self.incarnation, gen, len(headers), matches,
                         self.successor_damage(gen))

    def check_current(self):
        # The sparse model has exclusive access. Validate through the same
        # fresh reader as recovery before repairing a slot or updating a VPB.
        result = probe(self.file, self.sector, self.incarnation)
        if (result.layout, result.generation) != (self.layout, self.gen) or result.successor_damage:
            raise ValueError('uncertain checkpoint')
        return result

    def repair_checkpoint(self, raw, missing):
        self.check_current()
        if not any(self.get(b) == raw for b in self.targets(self.bases, self.gen)):
            raise ValueError('lost checkpoint source')
        super().repair_checkpoint(raw, missing)

    def close_updates(self):
        """Called only after the final checkpoint and all I/O have drained."""
        if self.dirty:
            raise ValueError('pending changes')
        result = self.check_current()
        if result.headers != 2 or result.close_matches:
            return []
        gen, raw = self.select()
        if gen != self.gen or any(self.get(b) != raw for b in self.targets(self.bases, gen)):
            raise ValueError('incomplete publication')
        headers = list(self.headers())
        if len(headers) != 2:
            return []
        mark = close_mark(self.incarnation, gen, raw)
        updates = []
        for block, header in headers:
            if not header.startswith(mark, CLOSE_OFFSET):
                updated = bytearray(header)
                updated[CLOSE_OFFSET:CLOSE_OFFSET+len(mark)] = mark
                updates.append((block, bytes(updated)))
        return updates


class Quad(Native):
    """Four logical rings of eight individually addressed checkpoint blocks."""
    layout = 2
    run_length = 1
    policy = 'double'
    minimum = WIDE_MIN

    @staticmethod
    def targets(bases, gen):
        return bases[gen % 8::8]


def probe(file, sector, expected_id=None):
    """Fresh read-only discovery, given a partition device and logical sector size."""
    length = file.seek(0, 2)
    if length % PAGE or sector not in (512, 4096):
        raise ValueError('unsupported geometry')
    found = []
    for reader in (Native, Quad):
        if length < reader.minimum:
            continue
        image = reader(file, sector, existing=True)
        choices = image.candidates()
        if choices:
            found.append((image, choices))
    if len(found) != 1:
        raise ValueError('missing or competing ring layouts')
    image, choices = found[0]
    return image.verify(choices, expected_id)


def reject(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError('accepted invalid or missing input')


class Unreadable(FileIO):
    """Read-only partition device reporting local I/O errors."""
    def __init__(self, name, blocks):
        super().__init__(name, 'r')
        self.failed = blocks

    def read(self, size):
        if self.tell() // PAGE in self.failed:
            raise OSError(EIO, 'unreadable block')
        return super().read(size)


def cold_start(gib, reader, sector):
    model.BLOCKS = gib * GAP
    with NamedTemporaryFile() as file:
        image = reader(file, sector)
        image.format()
        image.enqueue(0)
        image.commit()
        while image.gen < 48:
            image.batch()
            image.commit()

        def reopen(expected_id=None, failed=(), unit=sector):
            file.flush()
            with Unreadable(file.name, failed) as source:
                return probe(source, unit, expected_id)[:4]

        def refuse_repair():
            before = image.host_writes
            reject(reopen)
            reject(image.mount)
            assert image.host_writes == before

        expected = (image.layout, image.incarnation, image.gen)
        headers = image.header_locations()
        targets = image.targets(image.bases, image.gen)
        current = image.get(targets[0])
        lost = [image.replica_blocks(i, image.token(i) % image.banks)[0]
                for i in (0, model.LEAVES)]
        assert len(headers) == 2
        assert reopen() == (*expected, 2)
        assert reopen(failed=(*headers, targets[0], *lost)) == (*expected, 0)
        for b in headers:
            image.put(b, ZERO)
            assert reopen() == (*expected, 1)
            assert not image.close_updates()
            image.put(b, image.vpb)
        image.put(targets[0], ZERO)
        foreign = bytearray(image.vpb)
        pack_into('<Q', foreign, VPB_ID, image.incarnation + 1)
        pack_into('<I', foreign, 508, crc32(foreign[:508]))
        image.put(0, foreign)
        refuse_repair()
        for b in headers:
            image.put(b, ZERO)
        assert reopen() == (*expected, 0)
        reject(lambda: reopen(image.incarnation+1))
        reject(lambda: reopen(unit=4096 if sector == 512 else 512))

        saved = image.get(lost[1])
        version = image.token(model.LEAVES) // image.banks
        image.put(lost[1], image.encode_page(model.LEAVES, version, b'conflict'))
        refuse_repair()
        image.put(lost[1], saved)
        image.mount()
        assert image.get(targets[0]) == current
        for survivor in targets:
            for b in targets:
                image.put(b, current if b == survivor else ZERO)
            assert reopen() == (*expected, 0)
        # A checksummed but unsupported descriptor must not cause fallback.
        invalid = bytearray(current)
        pack_into('<I', invalid, OFFSET + DESCRIPTOR.size - 4, 1)
        pack_into('<I', invalid, PAGE-4, crc32(invalid[:-4]))
        image.put(targets[-1], invalid)
        reject(reopen)
        image.put(targets[-1], current)
        if gib * GIB >= WIDE_MIN:
            # A previous format can leave valid checkpoints at other offsets.
            other = (Native if reader is Quad else Quad)(file, sector, existing=True)
            other.locate()
            other.incarnation = image.incarnation + 1
            b = other.targets(other.bases, image.gen)[0]
            original = image.get(b)
            image.put(b, model.encode(0xffffffff, image.gen, current[8:OFFSET] + other.descriptor()))
            reject(reopen)
            image.put(b, original)
        # A readable checkpoint cannot replace a lost child or a lost tree.
        for index in (model.LEAVES, 0):
            pages = image.replica_blocks(index, image.token(index) % image.banks)
            saved = image.get(pages[0])
            for b in pages:
                image.put(b, ZERO)
            refuse_repair()
            for b in pages:
                image.put(b, saved)
            image.load_checkpoint(image.gen, current)
        assert reopen() == (*expected, 0)
        for b in image.slots:
            image.put(b, ZERO)
        reject(reopen)
        for b in headers:
            image.put(b, image.vpb)
        reject(reopen)
        print('cold start', gib, 'GiB', sector, 'byte sectors', len(image.slots),
              'slots, no VPBs, sole survivors checked', len(targets))


def close_evidence(reader, sector):
    """An interrupted hint update cannot change the selected checkpoint."""
    model.BLOCKS = 32 * GAP
    with NamedTemporaryFile() as file:
        image = reader(file, sector)
        image.format()
        while image.gen < 40:
            image.commit()

        def observe(failed=()):
            file.flush()
            with Unreadable(file.name, failed) as source:
                result = probe(source, sector)
            assert result.generation == image.gen
            return result

        updates = image.close_updates()
        assert len(updates) == 2 and not observe().close_matches
        for i, (block, new) in enumerate(updates):
            old = image.get(block)
            guide = read_guide(old, image.incarnation)
            assert guide.banks_per_ring == len(image.slots) // 4
            assert read_guide(old, image.incarnation+1) is None
            cut = CLOSE_OFFSET + 16
            image.put(block, new[:cut] + old[cut:])
            assert not observe().close_matches
            image.put(block, new)
            assert observe().close_matches == (i == 1)
        assert not image.close_updates()
        damaged = bytearray(image.get(0))
        damaged[GUIDE_OFFSET+16] ^= 1
        assert read_guide(damaged, image.incarnation) is None
        image.put(0, damaged)
        assert observe().close_matches

        # A single damaged next slot matters even with two matching marks.
        first = image.targets(image.bases, image.gen+1)[0]
        assert not observe().successor_damage
        assert observe([first]).successor_damage
        prior = image.get(first)
        candidate = model.encode(0xffffffff, image.gen+1, image.checkpoint_data())
        image.put(first, candidate[:512] + prior[512:])
        result = observe()
        assert result.close_matches and result.successor_damage
        reject(image.close_updates)
        image.put(first, prior)
        image.commit()
        assert not observe().close_matches
        assert len(image.close_updates()) == 2
        image.update(0, 0, 2)
        reject(image.close_updates)
        image.mount()  # Discard the pending change before the separate damage test.
        # A damaged child forbids a new close mark even with all ring copies.
        for block in image.replica_blocks(0, image.token(0) % image.banks):
            image.put(block, ZERO)
        reject(image.close_updates)
        print('clean close', reader.__name__, sector, 'byte sectors, both marks and first tear checked')


def geometry():
    # A full allocator has larger tables than the small sparse workload.
    for length in (GIB, 4*GIB, 8*GIB, 16*GIB, 32_000_000_000, 32*GIB-PAGE,
                   32*GIB, 32*GIB+PAGE, 64*GIB, 128*GIB, 1024*GIB, 8192*GIB, meta.TIB16):
        span = 4 * sum(meta.levels(length))
        # Control: group eight adjacent banks at each old ring start.
        starts = rings(length)
        gap = min(b-a for a, b in zip(starts, starts[1:]))
        assert (gap >= GAP) == (length >= 4*GIB)
        if length < 32*GIB:
            reject(lambda: checkpoint_addresses(length, 2))
            print('bytes', length, '32 distinct GiB-spaced slots skipped, grouped gap KiB', gap*4)
            continue
        blocks = length // PAGE
        slots = checkpoint_addresses(length, 2)
        assert len(set(slots)) == 32 and slots[0] > 0 and slots[-1] < blocks - 1
        assert set(slots).isdisjoint((blocks//4, 3*blocks//4))
        assert min(b-a for a, b in zip(slots, slots[1:])) >= GAP
        assert {b for g in range(8) for b in Quad.targets(slots, g)} == set(slots)
        for gen in range(8):
            copies = Quad.targets(slots, gen)
            assert len(copies) == 4
            assert min(b-a for a, b in zip(copies, copies[1:])) >= blocks // 4
        for sector in (512, 4096):
            raw = prefix(sector, length // sector, span, layout=2)
            assert discover(raw, length, layout=2) == (slots, (1, blocks//2), span)
            reject(lambda: discover(raw, length))
            reject(lambda: discover(prefix(sector, length//sector, span), length, layout=2))
            reject(lambda: discover(raw, length + PAGE, layout=2))
            # Checksum-valid duplicate placement in the recorded map.
            pack_into('<Q', raw, 124, slots[0])
            pack_into('<I', raw, 508, crc32(raw[:508]))
            reject(lambda: discover(raw, length, layout=2))
        reject(lambda: discover(prefix(512, length//512, slots[0], layout=2), length, layout=2))


def compare(gen, stage, visible, stale, stats):
    """Count every choice of up to four locations, erased or one occupant stale.

    Group equivalent cases by how many copies of each recent generation fail.
    At worst all four predecessors vanish before any new copy lands. The next
    two older generations then survive intact. No stale return can outrank them.
    """
    counts = [visible.count(gen-i) for i in range(3)]
    assert counts == [stage//2, 4, 4] and len(visible) == 32
    assert visible.count(gen-3) == 4 and 0 < min(stale) <= max(stale) <= gen-8
    other = len(visible) - sum(counts)
    acknowledged = gen if stage == 8 else gen-1
    for losses in product(*(range(c+1) for c in counts)):
        lost = sum(losses)
        if lost > 4:
            continue
        survivors = [gen-i for i in range(3) if losses[i] < counts[i]]
        # Only consulted when gen-1 is entirely lost and gen is absent.
        survivors.append(gen-3)
        try:
            selected = Quad.newest(survivors)
        except ValueError:
            selected = None
        ways = 1
        for c, k in zip(counts, losses):
            ways *= comb(c, k)
        for n in range(lost, 5):
            cases = ways * comb(other, n-lost) * 2**n
            row = stats[n]
            row['cases'] += cases
            if selected is None:
                row['stop'] += cases
            elif selected < acknowledged:
                row['rewind'] += cases
            if stage == 6 and selected is not None and selected < gen:
                row['early ack rewind'] += cases


def replay_loss(image, before):
    """Try every erased/stale mix at the four most recently written slots."""
    targets = image.targets(image.bases, image.gen)
    current = image.get(targets[0])
    visible = 0
    for lost in product((False, True), repeat=4):
        for b, erased in zip(targets, lost):
            image.put(b, ZERO if erased else before[b])
        older, _ = image.select()
        assert older == image.gen-1
        suspect = image.successor_damage(older)
        assert suspect == any(lost)
        visible += suspect
    assert visible == 15
    assert all(image.get(b) == ZERO for b in targets)
    for b in targets:
        image.put(b, current)


def ingress(image):
    """Hold the checkpoints intact and damage each class needed to use them."""
    version = image.gen
    for index in (model.LEAVES, 0):
        token = image.token(index)
        blocks = image.replica_blocks(index, token % image.banks)
        assert len(blocks) == 2
        good = image.get(blocks[0])
        image.put(blocks[0], ZERO)
        assert image.inspect(index)[2] == good
        image.put(blocks[1], ZERO)
        assert image.select()[0] == version
        reject(lambda: image.read(index, token))
        reject(lambda: image.inspect(index))
        if index == model.LEAVES:
            reject(image.mount)
        for b in blocks:
            image.put(b, good)
        image.mount()
        assert image.gen == version


def faults(gib):
    model.BLOCKS = gib * GAP
    stats = [Counter() for _ in range(5)]
    with TemporaryFile() as file:
        image = Quad(file)
        image.format()
        image.enqueue(0)
        image.commit()
        saved = {}
        while image.gen < 48:
            gen = image.gen + 1
            before = {b: image.get(b) for b in image.slots}
            image.batch()
            image.commit()
            if gen >= 41:
                meta.triples.exercise(image, gen, before, saved, stats, compare)
                replay_loss(image, before)
            for b in image.targets(image.bases, gen):
                saved[b] = before[b]
        ingress(image)
    for n, row in enumerate(stats):
        assert row['cases'] == 8 * 9 * comb(32, n) * 2**n
        if n < 4:
            assert row['stop'] == row['rewind'] == 0
        print(gib, 'GiB, faults', n, dict(row))
    assert stats[3]['early ack rewind'] == 8 * 2**3
    assert stats[4]['rewind'] == 8 * 3 * 2**4
    return stats


def write_counts(length):
    commits, leaves, selectors, (_, baseline, _) = scrub.counts(length, None)
    quad = 4*commits + 2*(leaves+selectors)
    assert baseline - quad == selectors - commits
    return commits, leaves, selectors, baseline, quad


def sparse(gib, reader, storage=TemporaryFile):
    """Same logical tree and trace at small and large offsets. No repair traffic."""
    model.BLOCKS = gib * GAP
    with storage() as file:
        image = reader(file)
        quad = reader is Quad
        image.format()
        image.writes.clear()
        image.host_writes = 0
        image.enqueue(0)
        image.commit()
        limit = 512
        while image.head < image.tail:
            limit = scrub.next_limit(None, limit, image.head, image.tail, image.size)
            image.batch(limit)
            image.scrub(16)
            image.commit()
        image.commit()
        assert image.free_count() == image.size-1
        assert image.page((image.size-1)//model.SLOTS)[(image.size-1)%model.SLOTS] == 1
        image.scrub(scrub.TOTAL)
        writes = sum(image.writes.values())
        assert writes == image.host_writes and image.repairs == 0
        assert all(image.writes[b] == 0 for b in image.header_locations())
        commits, _, _, baseline, wide = write_counts(GIB)
        assert image.gen == commits+2
        assert writes == (wide if quad else baseline)
        per_slot = [image.writes[b] for b in image.slots]
        assert sum(per_slot) == (4 if quad else 3)*commits
        assert max(per_slot) - min(per_slot) <= 1
        slabs = Counter()
        for b in image.slots:
            slabs[b//256] += image.writes[b]
        print(gib, 'GiB', 'quad' if quad else 'selective', 'VPBs', len(image.header_locations()),
              'writes', writes, 'slot range', min(per_slot), max(per_slot),
              'peak checkpoint slab', max(slabs.values()),
              'peak allocator page', max(v for b, v in image.writes.items() if b not in image.slots))


def project():
    for gib in (32, 64, 128, 1024, 8192, 16384):
        commits, leaves, selectors, baseline, quad = write_counts(gib*GIB)
        saved_blocks = 4 * sum(meta.levels(gib*GIB)[1:]) - 16
        print(gib, 'GiB projected', commits, leaves, selectors, 'selective', baseline, 'quad', quad,
              f'saved {100*(1-quad/baseline):.1f}%', 'peak slot', meta.ceil(3*commits, 16),
              meta.ceil(commits, 8), 'reserved pages saved', saved_blocks, flush=True)
    for pages in (1, 16, 256):
        print(pages*4, 'KiB save', (pages+20)/pages, (pages+18)/pages)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    geometry()
    for unit in (512, 4096):
        for reader in (Native, Quad):
            close_evidence(reader, unit)
        for size, reader in ((1, Native), (32, Native), (32, Quad), (16384, Quad)):
            cold_start(size, reader, unit)
    sparse(1, Native)
    assert faults(32) == faults(16384)
    for size in (32, 16384):
        for reader in (Native, Quad):
            sparse(size, reader)
    project()
