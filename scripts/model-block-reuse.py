#!/usr/bin/env python3
"""08-BP. Follow an actual payload block through both sparse ring layouts.

Co-authored by Mega-DOS contributors and OpenAI Codex.
Host experiment only. Run python3 -B scripts/model-block-reuse.py.
"""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from os import fstat
from pathlib import Path
from struct import Struct, pack
from tempfile import TemporaryFile
from typing import NamedTuple

spec = spec_from_file_location('pins', Path(__file__).with_name('model-pins.py'))
pins = module_from_spec(spec)
spec.loader.exec_module(pins)
d = pins.d
PAGE = d.m.PAGE
TEARS = tuple(range(512, PAGE, 512))
# Four one-block objects in a test window at the end of each partition.
TRACKED, REPLACEMENT, SAVED_SIBLING, EDITED_SIBLING = range(245760, 245764)
DATA = (TRACKED, REPLACEMENT, SAVED_SIBLING, EDITED_SIBLING)
OLD, NEW, ORIGINAL, CHANGED, SWAP1, SWAP2 = (bytes([i])*PAGE for i in range(1, 7))
SHORT = b'New file\n'
ENCODING = Struct('<6Q')


class Roots(NamedTuple):
    file: int
    snapshot: int
    sibling: int
    saved_sibling: int
    reservation: int
    fresh: int


def expected(gen):
    # Independent oracle for the two retained generations, including the
    # detached snapshot at 42 and the deferred reference at 43.
    return Roots(TRACKED if gen <= 40 else REPLACEMENT, TRACKED if gen <= 41 else 0,
                 EDITED_SIBLING if 41 <= gen <= 46 else SAVED_SIBLING, SAVED_SIBLING,
                 TRACKED if 46 <= gen <= 47 else 0, TRACKED if gen == 50 else 0)


class History:
    def address(self, node):
        return self.blocks - d.m.WORKLOAD + node if node else 0

    def descriptor(self):
        return super().descriptor()[:-4] + pack('<I', 2)

    def checkpoint_data(self):
        assert not self.stack
        return super().checkpoint_data() + ENCODING.pack(*map(self.address, self.names))

    def load_checkpoint(self, gen, raw):
        super().load_checkpoint(gen, raw)
        fields = ENCODING.unpack_from(raw, d.START + d.HEADER.size)
        addresses = {self.address(node): node for node in (0, *DATA)}
        self.names = Roots(*(addresses[field] for field in fields))

    def refs(self, node):
        leaf, slot = divmod(node, d.m.SLOTS)
        return self.page(leaf)[slot]

    def charge(self, *changes):
        counts = {node: self.refs(node) for node, _ in changes}
        for node, updated in revised(counts, changes, 65535).items():
            self.update(*divmod(node, d.m.SLOTS), updated)

    def prepare(self):
        self.names = Roots(TRACKED, TRACKED, SAVED_SIBLING, SAVED_SIBLING, 0, 0)
        reserved = self.slots | set(self.header_locations())
        for index in d.ACTIVE:
            for bank in range(self.banks):
                reserved.update(self.replica_blocks(index, bank))
        assert not reserved.intersection(map(self.address, DATA))
        self.put(self.address(TRACKED), OLD)
        self.put(self.address(SAVED_SIBLING), ORIGINAL)
        self.format_walk(False, ((node, self.names.count(node)) for node in DATA))
        self.start()
        while self.gen < 40:
            self.commit()
        assert self.acquire(TRACKED)
        self.transfer = False

    def release_old(self):
        if self.transfer or self.count[TRACKED]:
            return False
        self.release([TRACKED])
        return True

    def audit_history(self):
        assert self.names == expected(self.gen)
        queued = self.page(d.COUNTERS)[0]
        assert queued == (TRACKED if self.gen == 42 else 0)
        pending = self.pending_records()
        assert pending == ({TRACKED: 0} if self.gen == 43 else {})
        claims = Counter((*self.names, queued, *pending))
        for node in DATA:
            assert self.refs(node) == claims[node]
        # Validate payloads through both the selected and predecessor roots.
        for node in (self.names.file, self.names.snapshot, self.names.sibling,
                     self.names.saved_sibling, queued, *pending):
            if node:
                assert self.get(self.address(node)) == {
                    TRACKED: OLD, REPLACEMENT: NEW,
                    SAVED_SIBLING: ORIGINAL, EDITED_SIBLING: CHANGED}[node]
        if self.names.fresh:
            raw = self.get(self.address(self.names.fresh))
            assert raw[:len(SHORT)] == SHORT and not any(raw[len(SHORT):])


class Small(History, pins.SmallReaders):
    pass


class Wide(History, pins.WideReaders):
    pass


class Access(NamedTuple):
    reusable: bool
    paging: bool


def access(current, previous, durable, busy=False):
    # The allocator does not consult the scenario's expected generations.
    return Access(durable and not busy and not current.refs(TRACKED) and not previous.refs(TRACKED),
                  durable and current.names.reservation == TRACKED and current.refs(TRACKED) == 1)


def inspect(cold):
    """Reconstruct authority from disk, with no repair and no warm writer state."""
    previous = type(cold)(cold.file, existing=True)
    choices = previous.candidates()
    previous.load_checkpoint(cold.gen-1, choices[cold.gen-1])
    for view in (previous, cold):
        view.audit_history()
    complete = all(cold.get(b) == choices[cold.gen] for b in cold.targets(cold.bases, cold.gen))
    durable = complete and not cold.successor_damage(cold.gen)
    return access(cold, previous, durable), previous, durable


class Pager:
    """A grant and a validity bit held only during this boot."""
    def __init__(self, permission):
        self.grant = object() if permission.paging else None
        self.valid = False

    def read(self, image, grant):
        if grant is None or grant is not self.grant or not self.valid:
            return None
        return image.get(image.address(TRACKED))

    def write(self, image, grant, data):
        if grant is None or grant is not self.grant:
            return False
        self.valid = False
        image.put(image.address(TRACKED), data)
        self.valid = True
        return True


def check_boot(cold, old_grant, durable):
    rights, previous, observed = inspect(cold)
    assert durable == observed
    assert rights == Access(durable and cold.gen in (45, 49),
                            durable and cold.gen in (46, 47))
    if durable and cold.gen == 43:
        # Rebuild the live table from the durable drop. A reader of the
        # replacement must not take the old revision's deferred slot.
        cold.start()
        assert cold.credit == {TRACKED: 0} and TRACKED in cold.parked
        assert cold.acquire(REPLACEMENT) and cold.credit[REPLACEMENT] != 0
        cold.close(REPLACEMENT)
        assert cold.credit == {TRACKED: 0} and 0 not in cold.free
    boot = Pager(rights)
    assert boot.read(cold, old_grant) is None
    assert boot.read(cold, boot.grant) is None
    return rights, previous


def check_publication(image, log, grant, stats):
    # The first whole copy can win selection. Only the final whole copy
    # completes the publication. A torn first target blocks mutation.
    targets = image.targets(image.bases, image.gen)
    assert [b for b, _, _ in log[-len(targets):]] == list(targets)
    assert len({b for b, _, _ in log}) == len(log)
    width = len(TEARS)+2
    first = len(log)-len(targets)
    for i, (cold, _) in enumerate(d.publication_cuts(image, log, TEARS)):
        page, part = divmod(i, width)
        finished = part == width-1
        selected = page > first or (page == first and finished)
        assert cold.gen == image.gen-1+selected
        damaged = page == first and 0 < part < width-1
        durable = (not selected and not damaged) or (page == len(log)-1 and finished)
        rights, previous = check_boot(cold, grant, durable)
        stats['publication'] += 1
        stats['torn first'] += damaged
        if not cold.refs(TRACKED) and previous.refs(TRACKED):
            assert not rights.reusable
            stats['predecessor'] += 1
        if selected and not durable:
            stats['incomplete'] += 1
            if image.gen in (45, 49):
                assert not cold.refs(TRACKED) and not previous.refs(TRACKED) and not rights.reusable
                stats[f'early reuse at {image.gen}'] += 1
            if image.gen == 46:
                assert cold.names.reservation == TRACKED and not rights.paging
                stats['early grant'] += 1
    assert i+1 == width*len(log)


def swap_write(image, pager, data, stats):
    before = image.get(image.address(TRACKED))
    assert pager.write(image, pager.grant, data)
    assert pager.read(image, pager.grant) == data
    for n in (0, *TEARS, PAGE):
        image.put(image.address(TRACKED), data[:n]+before[n:])
        cold = image.reopen()
        rights, _ = check_boot(cold, pager.grant, True)
        assert rights.paging and cold.get(cold.address(TRACKED)) == data[:n]+before[n:]
        stats['swap'] += 1
    assert pager.read(image, pager.grant) == data


def revised(counts, changes, maximum):
    # Validate the batch before mutating any page. Preserve repeated increments.
    result = {}
    for node, change in changes:
        old = result.get(node, counts[node])
        if change < -old or change > maximum-old:
            raise OverflowError
        result[node] = old+change
    return result


def reference_limits():
    for bits in (16, 32, 64):
        maximum = (1 << bits)-1
        original = {TRACKED: maximum-1, REPLACEMENT: 1}
        adds = ((REPLACEMENT, 1), (TRACKED, 1), (TRACKED, 1))
        for batch in (adds, ((REPLACEMENT, -2),)):
            counts = original.copy()
            try:
                counts.update(revised(counts, batch, maximum))
            except OverflowError:
                assert counts == original
            else:
                raise AssertionError('invalid count admitted')
        counts.update(revised(counts, ((TRACKED, -1),), maximum))
        counts.update(revised(counts, adds, maximum))
        assert counts == {TRACKED: maximum, REPLACEMENT: 2}
    print('Checked 16, 32 and 64 bit count boundaries')


def run(size, kind):
    d.m.BLOCKS = size//PAGE
    stats = Counter()
    with TemporaryFile() as file:
        image = kind(file)
        image.prepare()
        assert fstat(file.fileno()).st_size == size
        pager = Pager(Access(False, False))
        for gen in range(41, 51):
            cold = image.reopen()
            rights, previous, durable = inspect(cold)
            assert durable and cold.gen == gen-1
            # Request the same extent before every step. An outstanding
            # transfer or submitted discard would independently exclude it.
            assert rights.reusable == (gen in (46, 50))
            assert not access(cold, previous, durable, busy=True).reusable
            assert rights.paging == (gen in (47, 48))
            if gen <= 44:
                assert image.get(image.address(TRACKED)) == OLD and image.count[TRACKED]
            with d.record_writes(image) as log:
                if gen == 41:
                    image.put(image.address(REPLACEMENT), NEW)
                    image.put(image.address(EDITED_SIBLING), CHANGED)
                    image.charge((TRACKED, -1), (SAVED_SIBLING, -1),
                                 (REPLACEMENT, 1), (EDITED_SIBLING, 1))
                    image.names = image.names._replace(file=REPLACEMENT, sibling=EDITED_SIBLING)
                elif gen == 42:
                    image.update(d.COUNTERS, 0, image.names.snapshot)
                    image.names = image.names._replace(snapshot=0)
                elif gen == 43:
                    node = image.page(d.COUNTERS)[0]
                    image.drop(node, *divmod(node, d.m.SLOTS), image.refs(node))
                    image.update(d.COUNTERS, 0, 0)
                elif gen == 44:
                    assert not image.release_old()
                    image.transfer = True
                    image.close(TRACKED)
                    assert not image.release_old() and not log
                    assert image.get(image.address(TRACKED)) == OLD
                    image.transfer = False
                    assert image.release_old()  # publishes 44 itself
                elif gen == 46:
                    assert rights.reusable and image.get(image.address(TRACKED)) == OLD
                    image.charge((TRACKED, 1))
                    image.names = image.names._replace(reservation=TRACKED)
                elif gen == 47:
                    # Restore only the sibling from its saved root. No allocator rollback.
                    image.charge((image.names.sibling, -1), (image.names.saved_sibling, 1))
                    image.names = image.names._replace(sibling=image.names.saved_sibling)
                elif gen == 48:
                    # No commitments or transfers remain. Retire the fresh grant.
                    pager.valid = False
                    pager.grant = None
                    assert not pager.write(image, old_grant, SWAP1)
                    image.charge((TRACKED, -1))
                    image.names = image.names._replace(reservation=0)
                elif gen == 50:
                    assert rights.reusable and image.get(image.address(TRACKED)) == SWAP2
                    image.put(image.address(TRACKED), SHORT.ljust(PAGE, b'\0'))
                    image.charge((TRACKED, 1))
                    image.names = image.names._replace(fresh=TRACKED)
                if gen != 44:  # 45 and 49 rotate without changing counts.
                    image.commit()
            assert image.gen == gen
            check_publication(image, log, pager.grant, stats)
            if gen == 46:
                permission, _, _ = inspect(image.reopen())
                pager = Pager(permission)
                assert pager.grant is not None and pager.read(image, pager.grant) is None
                swap_write(image, pager, SWAP1, stats)
            elif gen == 47:
                assert pager.read(image, pager.grant) == SWAP1
                old_grant = pager.grant
                # Continue from a cold mount, with no writer caches or live grants.
                image = image.reopen()
                permission, _, durable = inspect(image)
                assert durable and permission.paging and not image.pending_records()
                image.read_only = False
                image.start()
                image.transfer = False
                pager = Pager(permission)
                assert image.get(image.address(TRACKED)) == SWAP1
                assert pager.read(image, pager.grant) is None
                swap_write(image, pager, SWAP2, stats)
                assert pager.read(image, old_grant) is None
                assert not pager.write(image, old_grant, SWAP1)
                assert pager.read(image, pager.grant) == SWAP2
            print(' ', gen, 'writes', len(log), 'tracked refs', image.refs(TRACKED),
                  'cuts', len(log)*(len(TEARS)+2))
        assert stats['predecessor']
        assert stats['early grant'] == stats['early reuse at 45'] == stats['early reuse at 49'] > 0
        assert stats['swap'] == 18 and stats['torn first'] == 70
        print(size//d.GIB, 'GiB, block', image.address(TRACKED), dict(stats),
              'total', stats['publication']+stats['swap'], flush=True)
        return stats['publication']+stats['swap']


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    reference_limits()
    print('Ordered outcomes passed:', run(d.GIB, Small)+run(d.LARGE, Wide))
