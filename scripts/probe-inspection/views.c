// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host model of one stream contract. Identity and liveness are fixture inputs.
#include <stdint.h>

typedef struct {
    uint32_t handle, target, rights, flags, job, parent;
} Grant;

typedef struct {
    uint32_t role, handle, rights, flags;
} Attachment;

typedef struct {
    uint32_t header[4];
    uint8_t bytes[256];
    Attachment attachments[4];
} Record;

static_assert(sizeof(Grant) == 24);
static_assert(sizeof(Attachment) == 16);
static_assert(sizeof(Record) == 336);

enum {
    delegate = 1, descriptor = 0x0100, read_v1 = 1u << 16,
    read_v2 = 2u << 16, seek_v1 = 4u << 16, write_v1 = 8u << 16,
    can_read = 1, can_write = 2, can_seek = 4, can_inspect = 8
};

#if __STDC_HOSTED__
#include <assert.h>
#include <stdio.h>

// The parent is already valid. All other transfer checks are assumed to pass.
static bool permits(Grant parent, uint32_t rights, uint32_t flags)
{
    return (parent.flags & delegate) && (flags & 0xff00) == descriptor
        && !(rights & ~parent.rights) && !(flags & ~parent.flags);
}

static void check_delegation(void)
{
    // Every combination of three rights and three optional versions per side.
    unsigned allowed = 0;
    for (unsigned p = 0; p < 64; ++p) {
        Grant parent = {.rights = p & 7, .flags = descriptor | delegate | ((p >> 3) << 16)};
        for (unsigned c = 0; c < 64; ++c) {
            bool ok = permits(parent, c & 7, descriptor | ((c >> 3) << 16));
            assert(ok == ((p | c) == p));
            allowed += ok;
        }
    }
    assert(allowed == 729); // Three valid parent/child states per bit.
}

typedef struct {
    Grant grant;
    uint64_t endpoint, identity;
    bool live;
} Binding;

typedef struct {
    uint64_t endpoint, identity;
    uint32_t target, rights, view;
} Received;

static Received receive(Binding b)
{
    // Model an already resolved target index and authenticated receive metadata.
    assert(b.live);
    Grant g = b.grant;
    return (Received){b.endpoint, b.identity, g.target, g.rights, g.flags & 0xffffff00u};
}

enum Operation { read1, read2, seek1, private_method };
enum Result { unsupported, denied, malformed, ok };

typedef struct {
    uint32_t operation, claimed_view, offset;
    bool bad_arguments;
} Request;

static enum Result dispatch(Received call, Request raw, uint32_t *cursor)
{
    // Only the service's declared operations can reach the implementation.
    uint32_t version, right;
    switch (raw.operation) {
    case read1: version = read_v1; right = can_read; break;
    case read2: version = read_v2; right = can_read; break;
    case seek1: version = seek_v1; right = can_seek; break;
    default: return unsupported;
    }
    if ((call.view & 0xff00) != descriptor || !(call.view & version)) return unsupported;
    if (!(call.rights & right)) return denied;
    if (raw.bad_arguments) return malformed;
    if (raw.operation == seek1) *cursor = raw.offset;
    else ++*cursor;
    return ok;
}

// One visible optional interface per page. Bind the continuation on the server.
typedef struct {
    Received original;
    unsigned position;
} Report;

static uint32_t next_page(Report *report, Binding b)
{
    if (!b.live) return 0;
    Received c = receive(b), saved = report->original;
    if (!(c.rights & can_inspect) || c.endpoint != saved.endpoint
        || c.identity != saved.identity || c.target != saved.target
        || c.view != saved.view || c.rights != saved.rights) return 0;
    for (uint32_t bit = read_v1; bit <= write_v1; bit <<= 1) {
        if (!(c.view & bit) || bit <= report->position) continue;
        report->position = bit;
        return bit;
    }
    return 0;
}

static void check_streams(bool reverse)
{
    Grant stream = {11, 91, can_read | can_inspect, descriptor | read_v1 | delegate, 1, 0};
    Binding a = {stream, 17, reverse ? 2 : 1, true};
    Binding b = {stream, 17, reverse ? 1 : 2, true};
    b.grant.handle = 12;
    b.grant.flags = descriptor | read_v2 | seek_v1 | delegate;
    Received first = receive(a), second = receive(b);
    assert(first.target == second.target && first.rights == second.rights);
    assert(first.view == 0x00010100 && second.view == 0x00060100);
    assert(!permits(a.grant, stream.rights, b.grant.flags));
    assert(!permits(b.grant, stream.rights, 0x0200 | read_v2));
    assert(!permits(b.grant, stream.rights, read_v2));
    Binding child = b;
    child.grant.handle = 13;
    child.identity = 3;
    child.grant.flags = descriptor | read_v2;
    assert(permits(b.grant, child.grant.rights, child.grant.flags));
    assert(!permits(child.grant, stream.rights, child.grant.flags));
    assert(receive(b).view == second.view);

    uint32_t cursor = 0;
    Request seek = {seek1, second.view, 42, false};
    Received absent = first, hidden = first, allowed = second;
    absent.target = 92; // A different stream with no seek implementation.
    hidden.rights |= can_seek;
    allowed.rights |= can_seek;
    for (unsigned i = 0; i < 2; ++i) {
        seek.bad_arguments = i;
        enum Result missing = dispatch(absent, seek, &cursor);
        assert(missing == unsupported);
        assert(dispatch(first, seek, &cursor) == missing);
        assert(dispatch(hidden, seek, &cursor) == missing);
        assert(dispatch(receive(child), seek, &cursor) == unsupported);
        assert(dispatch(second, seek, &cursor) == denied);
        Request guess = seek;
        guess.operation = read2;
        assert(dispatch(first, guess, &cursor) == missing);
        guess.operation = private_method;
        assert(dispatch(second, guess, &cursor) == missing);
        guess.operation = UINT32_MAX;
        assert(dispatch(second, guess, &cursor) == missing);
        assert(cursor == 0);
    }
    assert(dispatch(allowed, seek, &cursor) == malformed && cursor == 0);
    seek.bad_arguments = false;
    assert(dispatch(allowed, seek, &cursor) == ok && cursor == 42);
    assert(dispatch(first, (Request){.operation = read1}, &cursor) == ok && cursor == 43);

    Report limited = {first, 0}, full = {second, 0};
    assert(next_page(&limited, a) == read_v1 && next_page(&limited, a) == 0);
    assert(next_page(&full, b) == read_v2);
    Binding twin = b, replacement = b;
    twin.identity = 4;
    twin.grant.handle = 14;
    replacement.endpoint++;
    assert(!next_page(&full, a) && !next_page(&full, twin));
    assert(!next_page(&full, replacement));
    Report pending = full;
    assert(next_page(&full, b) == seek_v1 && !next_page(&full, b));
    b.live = false;
    assert(!next_page(&pending, b));
    Report independent = {first, 0};
    assert(next_page(&independent, a) == read_v1);
}

int main(void)
{
    check_delegation();
    check_streams(false);
    check_streams(true);
    puts("4096 delegation combinations, raw calls and inspection pages passed");
}
#endif
