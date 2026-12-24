#!/usr/bin/env python3
"""Pathological simultaneous reader holds in the depth-first sparse fixture.

Co-authored by Mega-DOS contributors and OpenAI Codex.
This is a host admission and storage model, not a guest handle benchmark.
"""
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryFile

spec = spec_from_file_location('depth', Path(__file__).with_name('model-depth.py'))
d = module_from_spec(spec)
spec.loader.exec_module(d)
READERS = 65536


class Readers:
    """A distinct leaf stands for the root of one single-block revision."""
    def start(self):
        # Reboot loses live readers, but their durable obligations still own
        # the same records. Rebuild the pool before admitting any new pins.
        self.count = Counter()
        self.credit = self.pending_records()
        self.parked = set(self.credit)
        occupied = set(self.credit.values())
        self.free = [i for i in reversed(range(d.PINS)) if i not in occupied]
        assert len(self.free)+len(self.parked) == d.PINS

    def acquire(self, node):
        if node in self.parked and not self.count[node]:
            return False
        if node not in self.credit:
            if not self.free:
                return False
            self.credit[node] = self.free.pop()
        self.count[node] += 1
        return True

    def close(self, node):
        assert self.count[node] > 0
        self.count[node] -= 1
        if not self.count[node] and node not in self.parked:
            self.free.append(self.credit.pop(node))

    @staticmethod
    def record_location(index):
        # Use 32 bytes per reserved entry. The fixture needs just one word.
        page, entry = divmod(index, d.PER_PAGE)
        return d.COUNTERS+1+page, 8*entry

    def record(self, node, present):
        self.update(*self.record_location(self.credit[node]), node+1 if present else 0)

    def drop(self, node, leaf, slot, refs):
        if self.count[node] and refs == 1:
            assert 2*node+1 >= self.size and node not in self.parked
            self.parked.add(node)
            self.record(node, True)
        else:
            super().drop(node, leaf, slot, refs)

    def recover_work(self):
        # Read from a new instance. No surviving in-memory credit map needed.
        reader = self.reopen()
        assert not reader.successor_damage(reader.gen)
        return reader.pending_records()

    def pending_records(self):
        result = {}
        for i in range(d.PINS):
            page, offset = self.record_location(i)
            word = self.page(page)[offset]
            if word:
                node = word-1
                assert node not in result
                leaf, slot = divmod(node, d.m.SLOTS)
                assert self.page(leaf)[slot] == 1
                result[node] = i
        return result

    def release(self, pending):
        for node in pending:
            assert self.count[node] == 0 and node in self.parked
            leaf, slot = divmod(node, d.m.SLOTS)
            assert self.page(leaf)[slot] == 1
            self.update(leaf, slot, 0)
            self.record(node, False)
        self.commit()
        # Release the admission charge only after the durable change.
        for node in pending:
            self.free.append(self.credit.pop(node))
            self.parked.remove(node)

    def check_first_release(self, node):
        # 08-BO. Sponsorship changes admission, not the on-disk record.
        assert not self.free and len(self.parked) == d.PINS
        before = self.credit.copy()
        with d.record_writes(self) as log:
            self.release([node])
        assert self.free == [before[node]]
        leaf, slot = divmod(node, d.m.SLOTS)
        outcomes = Counter()
        for cold, complete in d.publication_cuts(self, log):
            cold.start()
            assert cold.credit == (self.credit if complete else before)
            assert cold.free == ([before[node]] if complete else [])
            assert cold.page(leaf)[slot] == (0 if complete else 1)
            assert cold.free_count() == self.size-1-d.PINS+complete
            outcomes[complete] += 1
        assert outcomes[False] and outcomes[True]
        print(self.blocks*d.m.PAGE//d.GIB, 'GiB, first drop cuts, pending',
              outcomes[False], 'settled', outcomes[True], flush=True)


class SmallReaders(Readers, d.Small):
    pass


class WideReaders(Readers, d.Wide):
    pass


def run_case(size, distinct, group):
    d.m.BLOCKS = size//d.m.PAGE
    with TemporaryFile() as f:
        image = (SmallReaders if size == d.GIB else WideReaders)(f)
        image.format_walk(False)
        image.start()
        image.host_writes = 0
        # Spread selected leaves across the tree. Avoid the permanently shared leaf.
        start = image.size//2
        width = image.size-start-1
        assert width >= READERS
        if distinct > d.PINS:
            # A permutation of 65,536 distinct positions, no colliding requests.
            requests = [start + (i*65537)%width for i in range(READERS)]
        else:
            requests = [start + (i%distinct)*width//distinct for i in range(READERS)]
        assert len(set(requests)) == distinct
        opens = [n for n in requests if image.acquire(n)]
        assert len(opens) == min(distinct, d.PINS)*(READERS//distinct)
        assert image.host_writes == 0
        image.stack, image.tail = [(0, 0)], image.size
        image.commit()
        for count in d.trace(image.size):
            for _ in image.advance(count):
                pass
            image.audit(16)
            image.commit()
        image.commit()
        parked_writes = image.host_writes
        held = len(image.parked)
        assert held == min(distinct, d.PINS)
        assert image.recover_work() == image.credit
        assert image.free_count() == image.size-1-held
        # Sharing an existing pin must still succeed when new distinct pins cannot.
        assert image.acquire(opens[0])
        image.close(opens[0])
        for node in reversed(opens):
            image.close(node)
        assert not any(image.count.values()) and image.host_writes == parked_writes
        assert len(image.free) == d.PINS-held
        if held == d.PINS:
            # Concurrent interest in another, still reachable object. Reader
            # departure alone cannot make its parked slot available.
            new = image.shared
            assert not image.acquire(new)
            assert not image.acquire(opens[0])
        # Continue cleanup on a new mount. Only the on-disk records tell the
        # new instance which slots are occupied. Check the actual pool too.
        cold = image.reopen()
        assert not cold.successor_damage(cold.gen)
        gen, raw = cold.select()
        assert gen == cold.gen and all(cold.get(b) == raw for b in cold.targets(cold.bases, gen))
        cold.start()
        assert cold.credit == image.credit and len(cold.free) == d.PINS-held
        if held == d.PINS:
            assert not cold.acquire(new)
        elif held:
            assert cold.acquire(image.shared)
            assert cold.credit[image.shared] not in image.credit.values()
            cold.close(image.shared)
        cold.read_only = False
        cold.size = cold.tail
        image = cold
        todo = sorted(image.parked, key=image.credit.get)
        for i in range(0, len(todo), group):
            if i == 0 and held == d.PINS and group == 1:
                image.check_first_release(todo[0])
            else:
                image.release(todo[i:i+group])
            if i == 0 and held == d.PINS:
                assert image.acquire(new)
                image.close(new)
                assert image.recover_work() == image.credit
        image.commit()  # displace the final protecting predecessor
        assert len(image.free) == d.PINS and not image.parked and not image.credit
        assert not image.recover_work() and image.free_count() == image.size-1
        image.audit(len(d.ACTIVE))
        print(size//d.GIB, 'GiB, distinct', distinct, 'admitted', len(opens), 'refused',
              READERS-len(opens), 'parked', held, 'released despite holds', image.size-1-held,
              'through park', parked_writes, 'close group', group,
              'drain writes', image.host_writes, flush=True)


def overlapping():
    # One long-lived root plus 1,023 descendant pins. A parent counts every
    # child even when there is no separate RAM pin for that child.
    for size in (d.GIB, d.LARGE):
        n = size//d.m.PAGE - d.meta.fixed(size, 3)
        for reverse in (False, True):
            # Each pin below an already held ancestor has credit but no
            # separate on-disk obligation until that ancestor is processed.
            holds = set(range(1, d.PINS+1))
            parked = {1:n}
            peak = 1
            processed = 0
            for node in sorted(holds, reverse=reverse):
                holds.remove(node)
                stack = [(node, parked.pop(node))] if node in parked else []
                while stack:
                    x, total = stack.pop()
                    if x in holds:
                        assert x not in parked
                        parked[x] = total
                    elif x > d.PINS//2:
                        # No deeper pins possible. Account an unpinned whole subtree.
                        processed += total
                    else:
                        processed += 1
                        bottom = 1 << (total.bit_length()-1)
                        left = bottom//2-1 + min(bottom//2, total-bottom+1)
                        stack.extend(((x*2, left), (x*2+1, total-1-left)))
                assert processed + sum(parked.values()) == n
                assert set(parked) <= holds
                peak = max(peak, len(parked))
            assert not parked and processed == n
            print(size//d.GIB, 'GiB nested, nodes', n, 'root last' if reverse else 'root first',
                  'peak deferred', peak, 'final releases', processed-1)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    overlapping()
    for size in (d.GIB, d.LARGE):
        for distinct, group in ((1, 1), (d.PINS, 1), (d.PINS, 64), (d.PINS, d.PINS), (READERS, d.PINS)):
            run_case(size, distinct, group)
