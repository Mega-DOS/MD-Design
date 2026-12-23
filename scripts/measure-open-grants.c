// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Candidate kernel records. All indices refer to protected kernel tables.
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint32_t handle, endpoint, rights, flags, job, parent;
    uint64_t target_id;
} DirectGrant;

typedef struct {
    uint32_t handle, target, rights, flags, job, parent;
} Grant;

typedef struct {
    uint64_t target_id;
    union {
        uint32_t endpoint;
        uint32_t next;
    };
    uint32_t references;
} Target;

static_assert(sizeof(DirectGrant) == 32);
static_assert(sizeof(Grant) == 24);
static_assert(sizeof(Target) == 16);
static_assert(offsetof(Target, next) == offsetof(Target, endpoint));

// Independent checks of the proposed A5 and K5 message layouts.
typedef struct {
    uint32_t role, handle, rights, flags;
} Attachment;

typedef struct {
    uint32_t operation, length, reply_bytes, count;
    uint8_t bytes[256];
    Attachment grants[4];
} Receive;

static_assert(sizeof(Attachment) == 16);
static_assert(offsetof(Receive, bytes) == 16);
static_assert(offsetof(Receive, grants) == 272);
static_assert(sizeof(Receive) == 336);

#if __STDC_HOSTED__
#include <assert.h>
#include <stdio.h>
#ifdef NDEBUG
#error The host checks require assertions.
#endif

// Serialized model of one live endpoint. Index zero is the end of the queue.
// Each nonzero array slot starts with one grant. No allocation on the last drop.
enum { slots = 3 };
typedef struct {
    Target targets[slots + 1];
    uint32_t endpoint, head, tail;
} Service;

static bool acquire(Target *target)
{
    if (!target->references || target->references == UINT32_MAX) return false;
    ++target->references;
    return true;
}

static bool drop(Service *s, uint32_t index)
{
    assert(index && index <= slots);
    Target *t = &s->targets[index];
    if (!t->references || t->endpoint != s->endpoint) return false;
    if (--t->references) return false;

    // The queue now identifies the endpoint. Reuse its word for linkage.
    t->next = 0;
    if (s->tail) s->targets[s->tail].next = index;
    else s->head = index;
    s->tail = index;
    return true;
}

static bool receive_notice(Service *s, bool interrupted, uint64_t *id)
{
    if (!s->head || interrupted) return false;
    Target *target = &s->targets[s->head];
    assert(!target->references && target->target_id);
    *id = target->target_id;
    s->head = target->next;
    if (!s->head) s->tail = 0;
    *target = (Target){};
    return true;
}

// A matching completion consumes only the worker's own reference.
static bool finish_call(Service *s, uint32_t *held)
{
    uint32_t slot = *held;
    if (!slot) return false;
    *held = 0;
    return drop(s, slot);
}

static void check_lifetime(bool worker_last)
{
    Service s = {.endpoint = 7};
    for (uint32_t i = 1; i <= slots; ++i)
        s.targets[i] = (Target){.target_id = 90 + i, .endpoint = 7, .references = 1};

    Target *t = &s.targets[1];
    assert(acquire(t));               // Delegated grant.
    assert(acquire(t));               // Delivered call.
    uint32_t held = 1;
    assert(!drop(&s, 1));             // Original grant closes.
    // Cancelling the wait leaves the worker's use intact.
    if (worker_last) {
        assert(!drop(&s, 1));         // Delegate closes.
        assert(!s.head);
        assert(finish_call(&s, &held));
    } else {
        assert(!finish_call(&s, &held));
        assert(!finish_call(&s, &held) && t->references == 1);
        assert(!s.head);
        assert(drop(&s, 1));          // Delegate closes.
    }
    assert(drop(&s, 3) && drop(&s, 2));
    assert(!drop(&s, 1) && !acquire(t));
    uint64_t id = 0;
    assert(!receive_notice(&s, true, &id) && id == 0 && s.head == 1);
    assert(receive_notice(&s, false, &id) && id == 91);
    assert(receive_notice(&s, false, &id) && id == 93);
    assert(receive_notice(&s, false, &id) && id == 92);
    assert(!receive_notice(&s, false, &id) && !s.head && !s.tail);

    // Never forward the old instance's backlog to its replacement.
    *t = (Target){.target_id = 94, .endpoint = 7, .references = 1};
    assert(!finish_call(&s, &held) && t->references == 1);
    assert(drop(&s, 1));
    s = (Service){.endpoint = 8};
    assert(!receive_notice(&s, false, &id));
}

// Model only the lifetime of the targets. Holding a call delays its own
// retirement notice, even when the grant used for delivery is already gone.
static void check_transaction(bool commit_in_flight)
{
    Service s = {.endpoint = 7};
    s.targets[1] = (Target){.target_id = 91, .endpoint = 7, .references = 1};
    s.targets[2] = (Target){.target_id = 92, .endpoint = 7, .references = 1};
    uint64_t id = 0;
    assert(acquire(&s.targets[1]));    // First helper leaves while the owner lives.
    assert(!drop(&s, 1) && !s.head && s.targets[2].references == 1);
    assert(acquire(&s.targets[1]));    // Helper's read grant.
    assert(acquire(&s.targets[1]));    // Delivered read.
    uint32_t read = 1;
    if (commit_in_flight) assert(acquire(&s.targets[2]));
    uint32_t commit = commit_in_flight ? 2 : 0;

    // The owner exits. The helper and its read outlive both owner grants.
    assert(!drop(&s, 1));
    assert(drop(&s, 2) == !commit_in_flight);
    if (commit_in_flight) {
        assert(!receive_notice(&s, false, &id));
        assert(finish_call(&s, &commit));
        assert(!finish_call(&s, &commit));
    }
    assert(receive_notice(&s, false, &id) && id == 92);
    assert(!acquire(&s.targets[2]));
    assert(!finish_call(&s, &read) && s.targets[1].references == 1);
    assert(drop(&s, 1));
    assert(receive_notice(&s, false, &id) && id == 91);
    assert(!receive_notice(&s, false, &id));
}

int main(void)
{
    check_lifetime(false);
    check_lifetime(true);
    check_transaction(false);
    check_transaction(true);
    Target full = {.references = UINT32_MAX};
    assert(!acquire(&full) && full.references == UINT32_MAX);
    printf("grants  direct  shared (bytes for one open)\n");
    for (size_t n = 1; n <= 4; ++n)
        printf("%6zu  %6zu  %6zu\n", n, n * sizeof(DirectGrant),
               sizeof(Target) + n * sizeof(Grant));
}
#endif
