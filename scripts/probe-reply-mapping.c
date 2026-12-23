// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host model for A6 and K5. Each event below runs to completion.
// See research/open-grants.md for the build and host checks.
#include <stddef.h>
#include <stdint.h>

enum { page_size = 4096, payload_limit = 256, slots = 4 };
typedef struct {
    uint32_t role, handle, rights, flags;
} Entry;

typedef struct {
    uint8_t bytes[payload_limit];
    Entry grants[slots];
} Reply;

static_assert(sizeof(Entry) == 16);
static_assert(offsetof(Reply, grants) == 256 && sizeof(Reply) == 320);
static_assert(page_size % 512 == 0 && sizeof(Reply) <= 512);

#if __STDC_HOSTED__
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifdef NDEBUG
#error Enable assertions for the reply mapping probe.
#endif

// A span is a translated fragment within one page. The input list can
// include fragments from both request bytes and outgoing grants.
typedef struct {
    unsigned frame, generation, pins;
    bool private_writable;
    uint8_t data[page_size];
} Mapping;

typedef struct {
    Mapping *page;
    size_t offset, size;
} Span;

static bool fits(Span s)
{
    if (!s.size) return !s.page && !s.offset;
    return s.page && s.offset < page_size && s.size <= page_size - s.offset;
}

static bool overlaps(Span a, Span b)
{
    return a.size && b.size && a.page->frame == b.page->frame &&
           a.offset < b.offset + b.size && b.offset < a.offset + a.size;
}

static bool layout(Span data, Span entries, const Span *inputs, size_t count)
{
    if (!fits(data) || !fits(entries) || overlaps(data, entries)) return false;
    if (data.size > payload_limit || entries.size > slots * sizeof(Entry) ||
        entries.size % sizeof(Entry)) return false;
    if (data.page && entries.page && data.page != entries.page) return false;
    Mapping *page = data.page ? data.page : entries.page;
    if (page && !page->private_writable) return false;
    for (size_t i = 0; i < count; ++i)
        if (!fits(inputs[i]) || overlaps(inputs[i], data) ||
            overlaps(inputs[i], entries)) return false;
    return true;
}

static void check_layout(void)
{
    Mapping p = {.frame = 12, .private_writable = true};
    Mapping alias = {.frame = 12}, other = {.frame = 13, .private_writable = true};
    Span empty = {}, bytes = {&p, 0, 256}, grants = {&p, 256, 64};
    for (size_t i = 0; i <= page_size; ++i) {
        Span a = {&p, i, 256}, b = {&p, i + 256, 64};
        assert(layout(a, b, NULL, 0) == (i + sizeof(Reply) <= page_size));
    }
    assert(layout(empty, empty, NULL, 0));
    assert(layout(empty, grants, NULL, 0) && layout(bytes, empty, NULL, 0));
    assert(!layout(bytes, (Span){&p, 252, 64}, NULL, 0));
    assert(!layout(bytes, (Span){&alias, 0, 64}, NULL, 0));
    assert(!layout(bytes, (Span){&other, 256, 64}, NULL, 0));
    assert(!layout((Span){&p, SIZE_MAX, 1}, empty, NULL, 0));
    Span inputs[] = {{&other, 0, 32}, {&p, 320, 16}};
    assert(layout(bytes, grants, inputs, 2));
    inputs[1] = (Span){&alias, 319, 16};
    assert(!layout(bytes, grants, inputs, 2));
    p.private_writable = false;
    assert(!layout(bytes, empty, NULL, 0));
}

enum State { queued, delivered, committed, cancelled, uncertain };
typedef struct {
    Mapping *pinned;
    unsigned generation, reserved, installed;
    size_t offset;
    enum State state;
} Call;

// Exercise a full-capacity reply. The caller supplies the admission decision.
static int admit(Call *c, Mapping *p, size_t offset, bool capacity)
{
    if (!layout((Span){p, offset, 256}, (Span){p, offset + 256, 64}, NULL, 0))
        return 6;
    if (!capacity) return 5;
    ++p->pins;
    *c = (Call){p, p->generation, slots, 0, offset, queued};
    return 0;
}

static void finish(Call *c, enum State result)
{
    assert(c->pinned && c->pinned->pins && c->generation == c->pinned->generation);
    --c->pinned->pins;
    c->pinned = NULL;
    c->reserved = 0;
    c->state = result;
}

// Invalidation visits every dependent call before reuse of the mapping slot.
static void invalidate(Mapping *p, Call *calls, size_t count)
{
    p->private_writable = false;
    for (size_t i = 0; i < count; ++i) {
        Call *c = &calls[i];
        if (c->pinned == p)
            finish(c, c->state == queued ? cancelled : uncertain);
    }
    assert(!p->pins);
    ++p->generation;
}

static int publish(Call *c, const Reply *staged, size_t length)
{
    Mapping *p = c->pinned;
    if (c->state != delivered || !p || p->generation != c->generation ||
        !p->private_writable) return 3;
    if (length > payload_limit || c->reserved < slots) return 5;
    memcpy(p->data + c->offset, staged->bytes, length);
    memcpy(p->data + c->offset + payload_limit, staged->grants, sizeof(staged->grants));
    c->installed = slots;
    finish(c, committed);
    return 0;
}

static void check_order(enum State cut, bool remap)
{
    Mapping p = {.frame = 12, .generation = 1, .private_writable = true};
    Call c = {};
    Reply staged = {.bytes = {42}, .grants = {{.handle = 9}, {.handle = 10},
                                            {.handle = 11}, {.handle = 12}}};
    assert(admit(&c, &p, page_size - sizeof(Reply) + 1, true) == 6);
    assert(admit(&c, &p, 0, false) == 5 && !p.pins && !c.reserved);
    assert(!admit(&c, &p, 0, true));
    if (cut != queued) c.state = delivered;
    if (cut == committed) {
        assert(publish(&c, &staged, 257) == 5 && !c.installed && p.pins == 1);
        assert(!memcmp(p.data, &(Reply){}, sizeof(Reply)));
        assert(!publish(&c, &staged, 256));
        assert(!memcmp(p.data, &staged, sizeof(Reply)));
    }
    invalidate(&p, &c, 1);
    assert(c.state == (cut == committed ? committed : cut == delivered ? uncertain : cancelled));
    assert(!c.reserved && !p.pins && c.installed == (cut == committed ? slots : 0));
    if (cut != committed) assert(!memcmp(p.data, &(Reply){}, sizeof(Reply)));
    if (remap) {
        // Same simulated address and physical frame, different installation.
        p.private_writable = true;
        memset(p.data, 0xa5, sizeof(p.data));
    }
    Mapping before = p;
    assert(publish(&c, &staged, 256) == 3);
    assert(!memcmp(before.data, p.data, sizeof(p.data)) && !p.pins);
}

int main(void)
{
    check_layout();
    for (enum State cut = queued; cut <= committed; ++cut) {
        check_order(cut, false);
        check_order(cut, true);
    }
    Mapping p = {.frame = 7, .private_writable = true};
    Call calls[2];
    assert(!admit(&calls[0], &p, 0, true));
    assert(!admit(&calls[1], &p, 512, true) && p.pins == 2);
    calls[0].state = delivered;
    assert(!publish(&calls[0], &(Reply){}, 256) && p.pins == 1);
    invalidate(&p, calls, 2);
    assert(calls[0].state == committed && calls[1].state == cancelled && !p.pins);
    puts("Reply layout, six invalidation orderings and disjoint calls passed.");
}
#endif
