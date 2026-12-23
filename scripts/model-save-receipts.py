#!/usr/bin/env python3
"""Exercise D12 receipt semantics with immutable candidate checkpoints.

Run python3 scripts/model-save-receipts.py from the repository root.
The fixture assumes one filesystem, preauthorized publication, unique IDs and
a known recovery choice. It models neither device writes nor checkpoint selection.

Co-authored by Mega-DOS contributors and OpenAI Codex.
"""
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class Version:
    tree: str
    object_id: str
    revision: int


@dataclass(frozen=True)
class Receipt:
    save_id: int
    base: Version
    result: Version
    operation: str


@dataclass(frozen=True)
class Checkpoint:
    head: Version
    data: bytes
    receipts: tuple = ()


class Service:
    """A single outstanding save and two retained results force early expiry."""

    def __init__(self, checkpoint):
        self.current = checkpoint
        self.pending = None
        self.rejected = set()
        self.offered = set()

    def offer(self):
        # Fixture input stands in for a filesystem allocator outside tree history.
        number = next(self.ids)
        self.offered.add(number)
        return number

    ids = iter(range(1, 1000))

    def prepare(self, number, base, data, operation="close", room=True):
        if number not in self.offered or self.pending is not None:
            raise ValueError("invalid or busy transaction")
        self.offered.remove(number)
        if not room or base != self.current.head:
            self.rejected.add(number)
            return
        result = replace(base, revision=base.revision + 1)
        receipt = Receipt(number, base, result, operation)
        history = self.current.receipts[-1:] + (receipt,)
        self.pending = Checkpoint(result, data, history)

    def publish(self):
        if self.pending is None:
            raise ValueError("no accepted save")
        self.current, self.pending = self.pending, None

    def query(self, number, *, authorized):
        if not authorized:
            raise PermissionError
        for record in self.current.receipts:
            if record.save_id == number:
                return "COMMITTED", record
        if self.pending and self.pending.receipts[-1].save_id == number:
            return "PENDING", None
        if number in self.rejected:
            return "ABORTED", None
        return "UNKNOWN", None


X7 = Version("A", "X", 7)
INITIAL = Checkpoint(X7, b"before")


class LostReply(unittest.TestCase):
    def test_interrupted_publication(self):
        service = Service(INITIAL)
        attempt = service.offer()
        service.prepare(attempt, X7, b"edit")
        self.assertEqual(service.query(attempt, authorized=True), ("PENDING", None))
        # Exercise both possible complete recovery choices. No reply is delivered.
        for selected in (service.current, service.pending):
            restarted = Service(selected)
            state, proof = restarted.query(attempt, authorized=True)
            if selected.data == b"edit":
                self.assertEqual(state, "COMMITTED")
                self.assertEqual(proof, Receipt(attempt, X7, selected.head, "close"))
            else:
                self.assertEqual((state, proof), ("UNKNOWN", None))
            self.assertIs(restarted.current, selected)
            self.assertIsNone(restarted.pending)
            with self.assertRaises(ValueError):
                restarted.prepare(attempt, selected.head, b"replay")

    def test_alternative_writers(self):
        for editor_won in (False, True):
            service = Service(INITIAL)
            editor, other = service.offer(), service.offer()
            service.prepare(editor if editor_won else other, X7, b"identical")
            service.publish()
            service = Service(service.current)
            x8 = service.current.head
            self.assertEqual(x8, Version("A", "X", 8))
            service.prepare(service.offer(), x8, b"later", "commit")
            service.publish()
            # None of the later objects found by path can supply this link's output.
            state, proof = service.query(editor, authorized=True)
            self.assertEqual(state, "COMMITTED" if editor_won else "UNKNOWN")
            replacement = Version("A", "Y", 1)
            restored = replace(service.current, head=Version("B", "X", 8), data=b"restored")
            if proof:
                self.assertEqual(proof.result, x8)
                self.assertNotIn(proof.result, (service.current.head, replacement, restored.head))
            with self.assertRaises(PermissionError):
                service.query(editor, authorized=False)
            service = Service(restored)
            self.assertEqual(service.query(editor, authorized=True), (state, proof))
            service.prepare(service.offer(), restored.head, b"evict")
            service.publish()
            self.assertEqual(service.query(editor, authorized=True), ("UNKNOWN", None))

    def test_continuing_commit_and_close(self):
        service = Service(INITIAL)
        first = service.offer()
        service.prepare(first, X7, b"edit A", "commit")
        service.publish()
        x8 = service.current.head
        with self.assertRaises(ValueError):
            service.prepare(first, x8, b"edit B")
        second = service.offer()
        service.prepare(second, x8, b"edit B")
        self.assertEqual(service.query(first, authorized=True),
                         ("COMMITTED", Receipt(first, X7, x8, "commit")))
        self.assertEqual(service.query(second, authorized=True), ("PENDING", None))
        self.assertEqual(service.current.data, b"edit A")
        service.publish()
        self.assertEqual(service.query(second, authorized=True),
                         ("COMMITTED", Receipt(second, x8, service.current.head, "close")))

    def test_rejection_is_positive_evidence(self):
        service = Service(INITIAL)
        for room, base in ((False, X7), (True, Version("B", "X", 7))):
            attempt = service.offer()
            service.prepare(attempt, base, b"edit", room=room)
            self.assertEqual(service.query(attempt, authorized=True), ("ABORTED", None))
            with self.assertRaises(ValueError):
                service.prepare(attempt, X7, b"retry")
            self.assertIs(service.current, INITIAL)
            self.assertIsNone(service.pending)
            restarted = Service(service.current)
            self.assertEqual(restarted.query(attempt, authorized=True), ("UNKNOWN", None))


if __name__ == "__main__":
    unittest.main()
