// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Single-threaded C model of a runtime that owns the reference count.
// No weak slots, resurrection, callbacks or user-defined dealloc methods.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct Node Node;
struct Node {
    union {
        size_t owners;
        Node *pending;
    };
    Node *left, *right;
};

typedef struct {
    Node *head;
    size_t waiting, peak, freed;
} Drain;

// Transfer one existing reference for each non-null child.
static Node *make(Node *left, Node *right)
{
    Node *node = malloc(sizeof *node);
    if (!node) abort();
    *node = (Node){.owners = 1, .left = left, .right = right};
    return node;
}

static void drop(Drain *drain, Node *node)
{
    if (!node || --node->owners != 0) return;
    // Nobody can retain this node again. Its children still need releasing.
    node->pending = drain->head;
    drain->head = node;
    if (++drain->waiting > drain->peak) drain->peak = drain->waiting;
}

static Drain release(Node *root)
{
    Drain drain = {};
    drop(&drain, root);
    while (drain.head) {
        Node *node = drain.head;
        drain.head = node->pending;
        --drain.waiting;
        drop(&drain, node->left);
        drop(&drain, node->right);
        free(node);
        ++drain.freed;
    }
    return drain;
}

static void check(Node *root, size_t freed, size_t peak)
{
    Drain d = release(root);
    assert(!d.head && !d.waiting && d.freed == freed && d.peak == peak);
    printf("%5zu freed, %5zu pending at peak\n", d.freed, d.peak);
}

int main(void)
{
    constexpr size_t count = 10000;
    check(nullptr, 0, 0);

    Node *tail = make(nullptr, nullptr);
    Node *shared = make(nullptr, tail);
    ++shared->owners;
    Node *head = shared;
    for (size_t i = 0; i < count; ++i) head = make(nullptr, head);
    check(head, count, 1);
    assert(shared->owners == 1 && shared->right == tail && tail->owners == 1);
    check(shared, 2, 1);

    Node *join = make(nullptr, nullptr);
    ++join->owners;
    check(make(make(join, nullptr), make(nullptr, join)), 4, 2);

    // Right children run first. Each left leaf waits for the spine to drain.
    Node *tree = nullptr;
    for (size_t i = 0; i < count; ++i) tree = make(make(nullptr, nullptr), tree);
    check(tree, 2 * count, count);
    return 0;
}
