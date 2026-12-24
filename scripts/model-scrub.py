#!/usr/bin/env python3
"""Count selective metadata writes and exercise bounded scrubbing.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from struct import pack, unpack_from
from tempfile import TemporaryFile

spec = spec_from_file_location('metadata', Path(__file__).with_name('model-metadata.py'))
meta = module_from_spec(spec)
spec.loader.exec_module(meta)
model = meta.model
PAGE = model.PAGE
POLICIES = ('double', 'selective', 'triple')


def adaptive_limit(previous, pending, interactive, budget):
    """Budget is a precomputed admission bound in references, including time to yield."""
    if budget <= 0:
        return 0
    target = 512 if interactive or not previous else previous
    if previous and not interactive and pending > previous:
        target = min(4096, previous * 2)
    return min(target, budget)


def next_limit(fixed, previous, head, tail, nodes):
    if fixed:
        return fixed
    # Repeatable trace indexed by completed work. No inference about real latency.
    phase = 8 * head // nodes
    return adaptive_limit(previous, tail - head, interactive=phase in (0, 6),
                          budget=1024 if phase == 5 else 4096)


def counts(size, batch):
    """Same FIFO tree for all policies. Count the union of two dirty paths per batch."""
    def choose(previous, head, tail, nodes):
        return next_limit(batch, previous, head, tail, nodes)
    commits, leaves, selectors = meta.page_counts(size, choose)
    double = 3 * commits + 2 * (leaves + selectors)
    return commits, leaves, selectors, (double, double + selectors, double + selectors + leaves)


def project():
    for gib in (1, 32, 64, 128, 1024, 8192):
        for batch in (512, 4096, None):
            print(gib, 'GiB', batch or 'adaptive', 'edges', counts(gib << 30, batch), flush=True)


TOTAL = model.LEAVES + model.DIRS
FORMAT = 409
STAMP = PAGE - 4 - 8 - 8  # body, after the index and generation


class ScrubImage(meta.ReplicaImage):
    """Keep a third table of just the selectors for the selective policy."""
    incarnation = FORMAT

    def __init__(self, file, policy):
        self.policy = policy
        self.cursor = 0
        self.reads = self.repairs = self.host_writes = 0
        super().__init__(file, 2 if policy == 'double' else 3)
        if policy == 'selective':
            self.reserve -= self.banks * model.LEAVES

    def put(self, block, data):
        self.host_writes += 1  # Count every host page written, including fault injections.
        super().put(block, data)

    def replica_blocks(self, index, bank):
        blocks = super().replica_blocks(index, bank)
        if self.policy != 'selective':
            return blocks
        if index < model.LEAVES:
            return blocks[:2]
        return blocks[:2] + (blocks[2] - self.banks * model.LEAVES,)

    def encode_page(self, index, gen, data, incarnation=None):
        if incarnation is None:
            incarnation = self.incarnation
        assert len(data) <= STAMP
        return model.encode(index, gen, data.ljust(STAMP, b'\0') + pack('<Q', incarnation))

    def checkpoint_data(self):
        return super().checkpoint_data() + pack('<I', self.cursor)

    def mount(self):
        super().mount()
        raw = self.get(self.targets(self.bases, self.gen)[0])
        self.cursor = unpack_from('<I', raw, 32)[0]
        assert self.cursor < TOTAL

    def token(self, index):
        return self.selectors[index] if index < model.LEAVES else self.roots[index-model.LEAVES]

    def matches(self, raw, index, version):
        return (model.valid(raw) and unpack_from('<II', raw) == (index, version)
                and unpack_from('<Q', raw, 8+STAMP)[0] == self.incarnation)

    def read(self, index, token):
        version, bank = divmod(token, self.banks)
        for block in self.replica_blocks(index, bank):
            raw = self.get(block)
            if self.matches(raw, index, version):
                return raw[8:8+STAMP]
        raise ValueError('no matching replica')

    def inspect(self, index):
        token = self.token(index)
        version, bank = divmod(token, self.banks)
        good, bad = set(), []
        for b in self.replica_blocks(index, bank):
            raw = self.get(b)
            self.reads += 1
            if self.matches(raw, index, version):
                good.add(raw)
            else:
                bad.append((b, raw))
        if len(good) != 1:
            raise ValueError('conflict or no surviving copy')
        return index, token, good.pop(), bad

    def repair(self, plan):
        # Single-threaded. Real service must hold exclusion through readback.
        index, token, source, bad = plan
        if self.token(index) != token or (bad and self.inspect(index) != plan):
            return False
        for b, _ in bad:
            self.put(b, source)
            self.repairs += 1
            if self.get(b) != source:
                raise OSError('repair readback failed')
        return True

    def scrub(self, limit):
        for _ in range(limit):
            if not self.repair(self.inspect(self.cursor)):
                return
            self.cursor = (self.cursor + 1) % TOTAL


def check_repairs(image):
    # Test stale, foreign, torn and conflicting replicas on both page classes.
    for index in (0, model.LEAVES):
        version, bank = divmod(image.token(index), 4)
        blocks = image.replica_blocks(index, bank)
        source = image.get(blocks[0])
        start = image.repairs
        image.put(blocks[0], image.encode_page(index, version, b'old format', FORMAT-1))
        if len(blocks) == 3:
            image.put(blocks[1], image.encode_page(index, version-1, b'stale'))
        plan = image.inspect(index)
        if index == model.LEAVES:
            image.put(blocks[0], source[:512] + bytes(PAGE-512))
            # A changed destination must not be blindly overwritten.
            assert not image.repair(plan)
            image.put(blocks[0], source)
            assert not image.repair(plan)
            image.put(blocks[0], source[:512] + bytes(PAGE-512))
        before = image.host_writes
        assert image.repair(image.inspect(index))
        assert image.host_writes - before == len(blocks)-1
        assert image.repairs - start == len(blocks)-1
        assert all(image.get(b) == source for b in blocks)
        for b in blocks:
            image.put(b, bytes(PAGE))
        for failure in ('lost', 'conflict'):
            if failure == 'conflict':
                image.put(blocks[0], source)
                image.put(blocks[1], image.encode_page(index, version, b'different'))
            try:
                image.inspect(index)
            except ValueError:
                pass
            else:
                raise AssertionError(failure)
        for b in blocks:
            image.put(b, source)
        # A stale repair plan cannot overwrite an intervening revision.
        image.update(0, 0, image.page(0)[0])
        image.commit()
        assert not image.repair(plan)


def sparse(policy, batch, chunk):
    model.BLOCKS = model.WORKLOAD
    with TemporaryFile() as file:
        image = ScrubImage(file, policy)
        image.format()
        image.writes.clear()
        image.host_writes = 0
        image.enqueue(0)
        image.commit()
        limit = 512
        if batch is None:
            before = image.host_writes
            limit = adaptive_limit(limit, image.tail-image.head, False, 0)
            if limit:
                image.batch(limit)
                image.commit()
            assert image.head == 0 and image.host_writes == before
            limit = adaptive_limit(limit, image.tail-image.head, False, 4096)
            assert limit == 512
        limits = set()
        while image.head < image.tail:
            limit = next_limit(batch, limit, image.head, image.tail, image.size)
            limits.add(limit)
            image.batch(limit)
            if chunk:
                image.scrub(chunk)
            position = image.cursor
            image.commit()
            assert image.cursor == position
        image.commit()
        if batch is None:
            assert limits == {512, 1024, 2048, 4096}
        assert image.free_count() == image.size-1
        assert image.page((image.size-1)//model.SLOTS)[(image.size-1)%model.SLOTS] == 1
        writes = sum(image.writes.values())
        assert writes == counts(meta.GIB, batch)[-1][POLICIES.index(policy)]
        assert image.repairs == 0
        image.reads = 0
        image.scrub(TOTAL)
        assert image.reads == {'double': 1064, 'selective': 1068, 'triple': 1596}[policy]
        assert image.repairs == 0 and image.host_writes == writes
        saved = image.cursor
        image.scrub(7)
        image.mount()
        assert image.cursor == saved and image.host_writes == writes
        if chunk:
            check_repairs(image)
        print(policy, batch or 'adaptive', 'scrub chunk', chunk, 'writes', writes, 'repair writes', image.repairs)
        return writes


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    assert adaptive_limit(4096, 8192, True, 4096) == 512
    assert adaptive_limit(4096, 8192, False, 0) == 0
    assert adaptive_limit(0, 8192, False, 4096) == 512
    assert adaptive_limit(1024, 8192, False, 40) == 40
    for policy in POLICIES:
        for batch in (512, 4096, None):
            baseline = sparse(policy, batch, 0)
            active = sparse(policy, batch, 16)
            assert baseline == active
    # Illustrative file publication, independent of allocator traversal.
    for payload in (1, 16, 256):
        print('payload KiB', 4*payload, 'host amplification',
              [(payload + overhead)/payload for overhead in (2*7+3, 2*4+3*3+3, 3*7+3)])
    project()
