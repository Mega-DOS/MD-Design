// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Single-threaded fixture. Each value is a complete view, including its data.
#include "Indices.h"
#ifdef NDEBUG
#error "Run this fixture with assertions enabled"
#endif
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    uint64_t generation;
    size_t count;
    uint8_t slots[4];
} View;

static_assert(sizeof(RecordIndex) == 16);
static uint64_t lastIssued;

static bool renew(View *view)
{
    if (lastIssued == UINT64_MAX) return false;
    view->generation = ++lastIssued;
    return true;
}

static RecordIndex position(const View *view, size_t i)
{
    assert(view->generation && i <= view->count);
    return (RecordIndex){{view->generation, i}};
}

typedef enum { Element, End, Stale, Invalid } ReadResult;

static ReadResult readSlot(const View *view, RecordIndex i, uint8_t *out)
{
    if (!view->generation || i.opaque[0] != view->generation) return Stale;
    if (i.opaque[1] == view->count) return End;
    if (i.opaque[1] > view->count) return Invalid;
    *out = view->slots[i.opaque[1]];
    return Element;
}

static bool insert(View *view, size_t at, uint8_t value)
{
    if (at > view->count || view->count == sizeof view->slots) return false;
    View next = *view;
    if (!renew(&next)) return false;
    memmove(next.slots + at + 1, next.slots + at, next.count - at);
    next.slots[at] = value;
    ++next.count;
    *view = next;
    return true;
}

int main(void)
{
    View live = {.count = 2, .slots = {'A', 'B'}};
    View other = live;
    assert(renew(&live) && renew(&other));
    RecordIndex saved = position(&live, 1);
    RecordIndex end = position(&live, 2);
    RecordIndex independent = position(&other, 1);
    uint8_t value = 0;
    assert(readSlot(&live, end, &value) == End && value == 0);
    RecordIndex outside = end;
    outside.opaque[1] = UINT64_MAX;
    assert(readSlot(&live, outside, &value) == Invalid && value == 0);
    assert(readSlot(&other, saved, &value) == Stale && value == 0);

    live.slots[1] = 'X';
    assert(readSlot(&live, saved, &value) == Element && value == 'X');
    const View snapshot = live;
    assert(insert(&live, 0, 'Z'));
    // Both old offsets are in bounds. Only the generation distinguishes them.
    assert(readSlot(&live, saved, &value) == Stale && value == 'X');
    assert(readSlot(&live, end, &value) == Stale && value == 'X');
    assert(readSlot(&live, position(&live, 1), &value) == Element && value == 'A');
    assert(readSlot(&live, position(&live, 2), &value) == Element && value == 'X');
    assert(readSlot(&snapshot, end, &value) == End);
    assert(readSlot(&snapshot, saved, &value) == Element && value == 'X');
    assert(readSlot(&other, independent, &value) == Element && value == 'B');

    // Reuse the same storage and contents for a fresh, unrelated view.
    other = snapshot;
    assert(renew(&other) && readSlot(&other, saved, &value) == Stale);
    lastIssued = UINT64_MAX - 1;
    assert(insert(&other, 2, 'Y'));
    RecordIndex final = position(&other, 2);
    assert(!insert(&other, 0, 'Z'));
    assert(other.count == 3 && readSlot(&other, final, &value) == Element && value == 'Y');
    puts("Replacement, stale position and end, snapshot, independent view, reuse and exhaustion passed.");
}
