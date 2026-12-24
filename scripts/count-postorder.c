/* Host experiment for model-depth.py. Co-authored by Mega-DOS contributors
 * and OpenAI Codex. Stream a breadth-first numbered binary tree in postorder.
 * The batch sizes on stdin are native uint16_t values from the FIFO trace.
 */
#include <assert.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

enum { DEPTH = 32 };
typedef struct { uint64_t first, last; } Run;

/* Every batch visits at most one contiguous interval per depth. Merge the
 * page intervals, counting a shared ancestor just once per publication. */
static uint64_t dirty(const Run rows[], unsigned levels, uint64_t stride) {
    uint64_t count = 0, next = 0;
    for (unsigned i = 0; i < levels; ++i) {
        if (!rows[i].first) continue;
        uint64_t lo = (rows[i].first - 1) / stride;
        uint64_t end = (rows[i].last - 1) / stride + 1;
        if (lo < next) lo = next;
        if (lo < end) count += end - lo;
        next = end;
    }
    return count;
}

/* Sensitivity test. Pack adjacent traversal ranks in a run, then scatter
 * complete runs by a coprime stride. Leave the final partial run in place. */
static uint64_t step_for(uint64_t count) {
    if (count <= 1) return 1;
    uint64_t step = count * 618 / 1000;
    for (;;) {
        uint64_t a = count, b = step;
        while (b) { uint64_t t = a % b; a = b; b = t; }
        if (a == 1) return step;
        ++step;
    }
}

static void scatter(uint64_t *pages, unsigned levels, uint64_t stride,
                    unsigned fanout, uint64_t lo, uint64_t end, uint64_t nodes,
                    unsigned run, uint64_t step) {
    uint64_t groups = nodes / run;
    uint64_t ids[40];
    unsigned count = 0;
    assert(end - lo <= 4096);
    while (lo < end) {
        uint64_t g = lo / run, stop = (g+1)*run;
        if (stop > end) stop = end;
        uint64_t start = g == groups ? lo : (g*step % groups)*run + lo%run;
        uint64_t last = start+stop-lo-1;
        assert(last < nodes);
        for (uint64_t i = start/stride; i <= last/stride; ++i) {
            assert(count < 40);
            ids[count++] = i;
        }
        lo = stop;
    }
    for (unsigned l = 0; l < levels; ++l) {
        unsigned distinct = 0;
        for (unsigned i = 0; i < count; ++i) {
            unsigned j = 0;
            while (j < distinct && ids[j] != ids[i]) ++j;
            if (j == distinct) ids[distinct++] = ids[i];
        }
        pages[l] += distinct;
        count = distinct;
        for (unsigned i = 0; i < count; ++i) ids[i] /= fanout;
    }
}

int main(int argc, char **argv) {
    if (argc != 5) return 2;
    uint64_t nodes = strtoull(argv[1], NULL, 10);
    unsigned levels = (unsigned)strtoul(argv[2], NULL, 10);
    unsigned slots = (unsigned)strtoul(argv[3], NULL, 10);
    unsigned fanout = (unsigned)strtoul(argv[4], NULL, 10);
    assert(nodes && nodes <= UINT32_MAX && slots && fanout && levels <= 8);
    uint64_t node = 1, done = 0, pages[8] = {0}, batches = 0;
    uint64_t scattered[3][8] = {{0}}, steps[3];
    for (unsigned k = 0; k < 3; ++k) steps[k] = step_for(nodes / (256U << (2*k)));
    unsigned depth = 0;
    while (node * 2 <= nodes) { node *= 2; ++depth; }
    unsigned height = depth + 1;
    uint16_t batch;
    while (fread(&batch, sizeof batch, 1, stdin) == 1) {
        Run rows[DEPTH] = {{0,0}};
        assert(batch && batch <= nodes - done);
        for (unsigned i = 0; i < batch; ++i) {
            assert(node && node <= nodes && depth < height);
            Run *r = &rows[depth];
            if (!r->first) r->first = node;
            else assert(r->last + 1 == node);
            r->last = node;
            if (node % 2 == 0 && node < nodes) {
                ++node; /* Right sibling, then its leftmost descendant. */
                while (node * 2 <= nodes) { node *= 2; ++depth; }
            } else {
                node /= 2;
                if (depth) --depth;
            }
        }
        uint64_t stride = slots;
        for (unsigned l = 0; l < levels; ++l) {
            pages[l] += dirty(rows, height, stride);
            stride *= fanout;
        }
        for (unsigned k = 0; k < 3; ++k)
            scatter(scattered[k], levels, slots, fanout, done, done+batch,
                    nodes, 256U << (2*k), steps[k]);
        done += batch;
        ++batches;
    }
    assert(!ferror(stdin) && !node && done == nodes);
    printf("%" PRIu64 " %" PRIu64, done, batches);
    for (unsigned l = 0; l < levels; ++l) printf(" %" PRIu64, pages[l]);
    for (unsigned k = 0; k < 3; ++k)
        for (unsigned l = 0; l < levels; ++l) printf(" %" PRIu64, scattered[k][l]);
    putchar('\n');
}
