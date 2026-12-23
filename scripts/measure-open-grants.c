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

// A serialized fixture, separate from the candidate ABI records. One worker
// handles a call on 91, another handles the retirement of 92. Both ordinary
// queue slots are occupied. The setup drops the last grant on each target.
typedef struct {
    Service service;
    uint32_t held, workers;
    uint32_t waiting[2], caller_status;
    unsigned completions, final_drops, unlocks;
    bool reserved, provisional, published, locked;
} Instance;

static Instance start(uint32_t endpoint)
{
    Instance p = {
        .service.endpoint = endpoint, .workers = 2, .held = 1,
        .reserved = true, .provisional = true, .locked = true
    };
    p.service.targets[1] = (Target){.target_id = 91, .endpoint = endpoint, .references = 1};
    p.service.targets[2] = (Target){.target_id = 92, .endpoint = endpoint, .references = 1};
    assert(acquire(&p.service.targets[1]));
    assert(!drop(&p.service, 1));
    assert(drop(&p.service, 2));
    return p;
}

// Cancelling a caller consumes its completion slot but leaves the worker's use.
static void complete(Instance *p, bool publish)
{
    if (!p->reserved) return;
    assert(p->provisional);
    p->reserved = p->provisional = false;
    p->published = publish;
    p->caller_status = publish ? 0 : 8;
    ++p->completions;
}

static void release_use(Instance *p)
{
    if (!p->held) return;
    assert(finish_call(&p->service, &p->held));
    ++p->final_drops;
}

static uint32_t reply(Instance *p, uint32_t endpoint)
{
    if (!p->workers || endpoint != p->service.endpoint || !p->held) return 3;
    bool live = p->reserved;
    complete(p, true);
    release_use(p);
    return live ? 0 : 3;
}

static void unlock(Instance *p)
{
    assert(p->locked);
    p->locked = false;
    ++p->unlocks;
}

static void teardown(Instance *p)
{
    p->workers = 0;
    for (unsigned i = 0; i < 2; ++i) {
        assert(!p->waiting[i]);
        p->waiting[i] = 7;
    }
    complete(p, false);
    release_use(p);
    // No external I/O in this fixture. In a real recovery K6 and K7 must
    // establish safety before releasing the remaining resources.
    if (p->locked) unlock(p);
    for (unsigned i = 1; i <= slots; ++i)
        assert(!p->service.targets[i].references);
    p->service = (Service){};
}

enum CallCut { outstanding, cancelled, stale_finished, committed };
enum NoticeCut { queued, received, cleaned };

static void check_worker_loss(enum CallCut call, enum NoticeCut notice)
{
    Instance p = start(7);
    uint64_t id = 0;
    if (notice != queued) {
        assert(receive_notice(&p.service, false, &id) && id == 92);
        if (notice == cleaned) unlock(&p);
    }
    if (call == cancelled || call == stale_finished) {
        complete(&p, false);
        assert(p.held && p.service.targets[1].references == 1);
        if (call == stale_finished) assert(reply(&p, 7) == 3);
    } else if (call == committed) {
        assert(reply(&p, 7) == 0);
    }

    teardown(&p);
    assert(reply(&p, 7) == 3);
    assert(!p.workers && p.waiting[0] == 7 && p.waiting[1] == 7);
    assert(p.completions == 1 && p.final_drops == 1 && p.unlocks == 1);
    assert(!p.held && !p.reserved && !p.provisional && !p.locked);
    assert(p.published == (call == committed));
    assert(p.caller_status == (call == committed ? 0 : 8));
    assert(!receive_notice(&p.service, false, &id));

    // Same target numbers, fresh instance. A late completion from 7 cannot
    // consume the new call. Only the new retirement should be waiting.
    p = start(8);
    assert(reply(&p, 7) == 3 && p.held && p.reserved && !p.completions);
    assert(receive_notice(&p.service, false, &id) && id == 92);
    assert(!receive_notice(&p.service, false, &id) && p.locked);
    unlock(&p);
    assert(reply(&p, 8) == 0);
    assert(receive_notice(&p.service, false, &id) && id == 91);
    assert(!receive_notice(&p.service, false, &id));
}

int main(void)
{
    check_lifetime(false);
    check_lifetime(true);
    check_transaction(false);
    check_transaction(true);
    for (enum CallCut call = outstanding; call <= committed; ++call)
        for (enum NoticeCut notice = queued; notice <= cleaned; ++notice)
            check_worker_loss(call, notice);
    Target full = {.references = UINT32_MAX};
    assert(!acquire(&full) && full.references == UINT32_MAX);
    printf("grants  direct  shared (bytes for one open)\n");
    for (size_t n = 1; n <= 4; ++n)
        printf("%6zu  %6zu  %6zu\n", n, n * sizeof(DirectGrant),
               sizeof(Target) + n * sizeof(Grant));
}
#endif
