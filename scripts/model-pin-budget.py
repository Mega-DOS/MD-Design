#!/usr/bin/env python3
"""Compare job limits and protected capacity for concurrent revision pins.

Co-authored by Mega-DOS contributors and OpenAI Codex.
Illustrative admission rules for #7. Arithmetic budgets only, no guest.
"""
from collections import Counter

TOTAL = 1024
PER_JOB = 128
RESERVE = 64
ESSENTIAL = object()  # Only trusted, independently authorized operations.


class Budget:
    def __init__(self, limit=PER_JOB, reserve=RESERVE, total=TOTAL):
        assert 0 <= reserve <= total
        self.total = total
        self.limit = limit
        self.ordinary_limit = total-reserve
        self.owners = {}  # Revision identity -> independent opens by charging job.
        self.charged = Counter()
        self.ordinary = 0
        self.pending = {}  # Last charge waits for durable deferred work.

    @staticmethod
    def ordinary_users(row):
        return len(row) - int(ESSENTIAL in row)

    def acquire(self, job, key):
        # One serialized decision. A helper acts for its originating job.
        if key in self.pending:
            return False
        row = self.owners.get(key, Counter())
        if not row and len(self.owners) == self.total:
            return False
        if not row[job]:
            if job is not ESSENTIAL:
                if self.charged[job] >= self.limit:
                    return False
                # Sharing a revision held only by essential work must fit
                # ordinary capacity before it can outlive the essential hold.
                if not self.ordinary_users(row):
                    if self.ordinary == self.ordinary_limit:
                        return False
                    self.ordinary += 1
            self.charged[job] += 1
        row[job] += 1
        self.owners[key] = row
        return True

    def retire(self, job, key, deferred=False):
        # Called after the final delegate and in-flight use of this open.
        row = self.owners[key]
        assert row[job] and key not in self.pending
        row[job] -= 1
        if row[job]:
            return
        if deferred and len(row) == 1:
            self.pending[key] = job
        else:
            self.release(job, key)

    def release(self, job, key):
        row = self.owners[key]
        assert row[job] == 0
        del row[job]
        self.charged[job] -= 1
        if not self.charged[job]:
            del self.charged[job]
        if job is not ESSENTIAL and not self.ordinary_users(row):
            self.ordinary -= 1
        if not row:
            del self.owners[key]

    def cleaned(self, key):
        self.release(self.pending.pop(key), key)


def compare():
    for limit, reserve in ((TOTAL, 0), (PER_JOB, 0), (TOTAL, RESERVE), (PER_JOB, RESERVE)):
        def admitted(jobs):
            b = Budget(limit, reserve)
            accepted = sum(b.acquire(i%jobs, i) for i in range(65536))
            essential = sum(b.acquire(ESSENTIAL, TOTAL+i) for i in range(RESERVE))
            return accepted, essential
        one, many = admitted(1), admitted(64)
        assert one[0] == min(limit, TOTAL-reserve)
        assert one[1] == min(RESERVE, TOTAL-one[0])
        assert many == (TOTAL-reserve, reserve)
        print('per job', limit, 'protected', reserve, '(ordinary, essential) one job', one, '64 jobs', many)


def sharing():
    b = Budget()
    for i in range(RESERVE):
        assert b.acquire(ESSENTIAL, i)
    for i in range(TOTAL-RESERVE):
        assert b.acquire(i//PER_JOB, RESERVE+i)
    assert len(b.owners)==TOTAL and b.ordinary==TOTAL-RESERVE
    # Sharing within ordinary capacity is possible even at saturation.
    assert b.acquire('editor', RESERVE)
    assert b.charged['editor']==1 and b.ordinary==TOTAL-RESERVE
    assert not b.acquire('editor', 0)
    for i in range(RESERVE):
        b.retire(ESSENTIAL, i)
    assert all(b.acquire(ESSENTIAL, TOTAL+i) for i in range(RESERVE))
    print('full pool: ordinary share accepted, reserve capture refused, 64 essential slots reusable')


def churn():
    b = Budget()
    for i in range(PER_JOB):
        assert b.acquire('build', i)
        assert b.acquire('build', i)
        b.retire('build', i)
        assert b.charged['build']==i+1
        b.retire('build', i, deferred=True)
    assert not b.acquire('build', PER_JOB)
    assert b.acquire('editor', PER_JOB)
    for i in range(64):
        b.cleaned(i)
    assert sum(b.acquire('build', TOTAL+i) for i in range(PER_JOB)) == 64
    assert b.charged['build']==PER_JOB
    print('close/reopen: 128 outstanding deferred drops, editor admitted, 64 credits restored')


def saturated_cleanup():
    b = Budget()
    # Each final close leaves an obligation in the slot it already owns.
    for key in range(TOTAL):
        job = key // PER_JOB if key < b.ordinary_limit else ESSENTIAL
        assert b.acquire(job, key)
        b.retire(job, key, deferred=True)
    assert len(b.pending) == len(b.owners) == TOTAL
    assert not b.acquire(ESSENTIAL, TOTAL)

    # A cleanup that needs a fresh pin could never start. Model the durable
    # completion of one protected drop using its existing record instead.
    first = b.ordinary_limit
    b.cleaned(first)
    assert not b.acquire('editor', TOTAL)
    assert b.acquire(ESSENTIAL, TOTAL)
    b.retire(ESSENTIAL, TOTAL)
    for key in list(b.pending):
        b.cleaned(key)
    assert not b.owners and not b.charged and not b.pending and not b.ordinary
    print('saturated cleanup:', TOTAL, 'deferred, first protected slot reused, all charges cleared')


def capacity(*requirements):
    """Each triple gives capacity after other commitments, protected part, unit cost."""
    return min(max(0, available-protected)//cost for available, protected, cost in requirements)


def scaling():
    # Illustrative inputs only. Leave 1/256 of RAM for the test, use 64 bytes
    # per pin and one deferred slot each. No table sized to the ceiling.
    for mib in (16, 1024, 16384, 1 << 20, 4 << 20):
        available = (mib << 20)//256
        memory = (available, RESERVE*64, 64)
        for slots in (TOTAL, 1 << 30):
            ordinary = capacity(memory, (slots, RESERVE, 1))
            assert ordinary == min(slots, available//64)-RESERVE
            # Match the earlier example's per-job limit of 1/8 of total
            # capacity. The independent ordinary ceiling protects the reserve.
            total = ordinary+RESERVE
            b = Budget(limit=min(ordinary, total//8), total=total)
            assert not b.owners and b.acquire('editor', 1) and len(b.owners) == 1
            assert b.limit >= PER_JOB
            print(mib, 'MiB, slots', slots, 'ordinary', ordinary, 'job limit', b.limit)
    assert capacity((4096, 4096, 64), (TOTAL, RESERVE, 1)) == 0


def delete_at_capacity():
    # The protected 8 blocks include scratch for one serialized deletion.
    # Its two new directory replicas are permanent. The snapshot holds all
    # prior contents. No credit for potential future reclamation.
    for free, queue, allowed in ((8, 1, False), (9, 1, False), (10, 0, False), (10, 1, True)):
        live, snapshot = {'file'}, {'file'}
        if capacity((free, 8, 2), (queue, 0, 1)):
            live.remove('file')
            free -= 2
        assert ('file' not in live) == allowed
        assert 'file' in snapshot and free >= 8
    print('Deletion with a retained snapshot: three safe refusals and one success')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    compare()
    sharing()
    churn()
    saturated_cleanup()
    scaling()
    delete_at_capacity()
