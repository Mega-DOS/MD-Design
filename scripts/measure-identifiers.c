/* Host experiment only. Co-authored by Mega-DOS contributors and OpenAI Codex. */
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include <uuid/uuid.h>

enum { files = 100000, rounds = 12, variants = 3 };
static uint64_t local[files];
static uuid_t document[files];
static uint64_t next_id = 1;
static volatile uint64_t observed;

/* Simulate one allocation from a range already reserved for a single writer. */
static __attribute__((noinline)) uint64_t allocate_local(void)
{
    return next_id++;
}

static double sample(unsigned stride)
{
    struct timespec start, end;
    if (clock_gettime(CLOCK_MONOTONIC, &start) != 0)
        return -1;
    for (unsigned i = 0; i < files; ++i) {
        local[i] = allocate_local();
        if (stride && i % stride == 0)
            uuid_generate_random(document[i]);
    }
    if (clock_gettime(CLOCK_MONOTONIC, &end) != 0)
        return -1;
    uint64_t sum = 0;
    for (unsigned i = 0; i < files; ++i) {
        if (local[i] != next_id - files + i)
            return -1;
        sum += local[i];
        if (stride && i % stride == 0)
            sum += document[i][0];
    }
    observed = sum;
    return (end.tv_sec - start.tv_sec) * 1000.0 + (end.tv_nsec - start.tv_nsec) / 1e6;
}

int main(void)
{
    const unsigned step[variants] = {0, 100, 1};
    for (unsigned i = 0; i < variants; ++i)
        if (sample(step[i]) < 0)
            return 1;
    puts("round,files,uuids,milliseconds");
    for (unsigned r = 0; r < rounds; ++r) {
        for (unsigned i = 0; i < variants; ++i) {
            unsigned stride = step[(r + i) % variants];
            double ms = sample(stride);
            if (ms < 0)
                return 1;
            printf("%u,%u,%u,%.6f\n", r, files, stride ? files / stride : 0, ms);
        }
    }
    return 0;
}
