#!/usr/bin/env python3
"""Small exhaustive cut-point experiment for D8. Run with python3, assertions on.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from collections import Counter
from dataclasses import dataclass, replace
from typing import Tuple

# Two groups of four logical blocks. 0 and 1 share subtree 2.
# Each logical tree node stands for a verified metadata pair.
EDGES = ((2, 3), (2, 4), (5,), (), (6, 7), (), (), ())
GROUP = 4
ALL = set(range(len(EDGES)))


@dataclass(frozen=True)
class State:
    roots: Tuple[int, ...]
    pending: Tuple[int, ...]
    refs: Tuple[int, ...]


def verify(state):
    # Independent walk: each physical parent's outgoing edges count once.
    counts = Counter(state.roots + state.pending)
    todo = list(counts)
    seen = set()
    while todo:
        node = todo.pop()
        if node not in seen:
            seen.add(node)
            counts.update(EDGES[node])
            todo.extend(EDGES[node])
    assert tuple(counts[i] for i in range(len(EDGES))) == state.refs
    return seen


def release(state):
    # One queued edge per batch. Move outgoing edges to the queue on last drop.
    node, *rest = state.pending
    refs = list(state.refs)
    assert refs[node] > 0
    refs[node] -= 1
    if not refs[node]:
        rest.extend(EDGES[node])
    return State(state.roots, tuple(rest), tuple(refs))


@dataclass(frozen=True)
class Checkpoint:
    generation: int
    roots: tuple
    pending: tuple
    pages: tuple  # (group, bank, expected version) per group


def read(disk, cp):
    refs = ()
    for group, bank, version in cp.pages:
        copies = {disk.get((group, bank, i)) for i in range(2)}
        valid = [row for row in copies if row and row[0] == version]
        if len(valid) != 1:
            raise ValueError("cannot establish ownership")
        refs += valid[0][1]
    state = State(cp.roots, cp.pending, refs)
    verify(state)
    return state


def checkpoints(disk):
    return {disk[k] for k in range(4) if disk.get(k)}


def free(disk, pins=(), transfers=(), vm=()):
    held = set(pins) | set(transfers) | set(vm)
    for cp in checkpoints(disk):
        state = read(disk, cp)
        counted = {i for i, count in enumerate(state.refs) if count}
        assert counted == verify(state)
        held.update(counted)
    return ALL - held


def recover(disk):
    # Only interrupted ordered writes here. Arbitrary loss is a D14 decision.
    cp = max(checkpoints(disk), key=lambda c: c.generation)
    state = read(disk, cp)
    # Complete the winning pair before scheduling another transaction.
    for i in range(2):
        disk[2 * (cp.generation % 2) + i] = cp
    return cp, state


def writes(disk, new):
    verify(new)
    latest = max(checkpoints(disk), key=lambda c: c.generation)
    gen = latest.generation + 1
    pages = []
    for group, bank, version in latest.pages:
        start = group * GROUP
        row = new.refs[start:start + GROUP]
        if disk[group, bank, 0][1] != row:
            busy = {c.pages[group][1] for c in checkpoints(disk)}
            bank = next((bank + d) % 4 for d in range(1, 5) if (bank + d) % 4 not in busy)
            version = gen
            for i in range(2):
                yield (group, bank, i), (version, row)
        pages.append((group, bank, version))
    for i in range(2):
        yield 2 * (gen % 2) + i, Checkpoint(gen, new.roots, new.pending, tuple(pages))


def drain(disk):
    # Resume after a cut. Rotate once if the previous generation still holds space.
    for step in range(32):
        _, state = recover(disk)
        if state.pending:
            new = release(state)
        elif free(disk) != ALL - verify(state):
            new = state
        else:
            return state
        disk.update(writes(disk, new))
    raise AssertionError("failed to quiesce")


def run():
    original = State((0, 1), (), (1, 1, 2, 1, 1, 1, 1, 1))
    disk = {}
    for gen in (0, 1):
        pages = tuple((g, gen, gen) for g in range(2))
        for i in range(2):
            for g, bank, v in pages:
                disk[g, bank, i] = (v, original.refs[g * GROUP:g * GROUP + GROUP])
            disk[2 * gen + i] = Checkpoint(gen, original.roots, (), pages)
    before = disk.copy()
    assert drain(disk) == original and disk == before and not free(disk)
    print("Full, all live: stopped without writes")
    cuts = batches = 0
    state = original
    while True:
        if state == original:
            new = replace(state, roots=(0,), pending=(1,))
        elif state.pending:
            new = release(state)
        elif free(disk) != ALL - verify(state):
            new = state
        else:
            break
        ops = list(writes(disk, new))
        for n, (key, value) in enumerate(ops):
            for outcome in (disk.get(key), None, value):  # old, detected tear, durable
                trial = dict(disk)
                trial[key] = outcome
                expected = new if n == len(ops)-1 or (
                    n == len(ops)-2 and outcome == value) else state
                assert recover(trial)[1] == expected
                final = drain(trial)
                assert final.roots == expected.roots
                assert free(trial) == (set() if final == original else {1, 4, 6, 7})
                cuts += 1
            disk[key] = value
        batches += 1
        state = new
        assert batches < 32
        print("Publication", batches, "pending", state.pending, "eligible", sorted(free(disk)))
    assert free(disk, pins=(6,), transfers=(7,), vm=(4,)) == {1}
    assert free(disk) == {1, 4, 6, 7}
    cp, _ = recover(disk)
    g, b, _ = cp.pages[0]
    disk[g, b, 0] = None
    assert read(disk, cp) == state
    disk[g, b, 1] = None
    try:
        free(disk)
    except ValueError:
        print("Both allocator copies lost: allocation refused")
    else:
        raise AssertionError("unknown ownership treated as free")
    print(cuts, "write outcomes passed")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    run()
