/* Little-endian AArch64 host experiment. Co-authored by Mega-DOS contributors
 * and OpenAI Codex. Run only on a CPU with FEAT_CRC32.
 */
#include <arm_acle.h>
#include <stddef.h>
#include <stdint.h>

#if !defined(__aarch64__) || !defined(__ARM_FEATURE_CRC32) || defined(__AARCH64EB__)
#error "Build for little-endian AArch64 with the CRC extension"
#endif

/* Clang intrinsics here let us inspect code generation for Cortex-A53. */
__attribute__((noinline))
uint32_t crc32c_arm(const uint8_t *p, size_t n)
{
    uint32_t c = UINT32_MAX;
    while (n >= 8) {
        uint64_t word;
        __builtin_memcpy(&word, p, sizeof word);
        c = __crc32cd(c, word);
        n -= 8;
        p += 8;
    }
    for (size_t i = 0; i < n; ++i)
        c = __crc32cb(c, p[i]);
    return ~c;
}

__attribute__((noinline))
uint32_t crc32_arm(const uint8_t *p, size_t n)
{
    uint32_t c = UINT32_MAX;
    while (n >= 8) {
        uint64_t word;
        __builtin_memcpy(&word, p, sizeof word);
        c = __crc32d(c, word);
        n -= 8;
        p += 8;
    }
    for (size_t i = 0; i < n; ++i)
        c = __crc32b(c, p[i]);
    return ~c;
}

#if __STDC_HOSTED__
#include <stdio.h>
#include <time.h>

enum { page = 4096, pages = 64, blocks = 2048, rounds = 9 };
static uint8_t data[page * pages];
static uint32_t table[256];
static volatile uint64_t observed;

static void init_table(void)
{
    for (unsigned i = 0; i < 256; ++i) {
        uint32_t c = i;
        for (unsigned j = 0; j < 8; ++j)
            c = (c >> 1) ^ ((c & 1) ? UINT32_C(0x82f63b78) : 0);
        table[i] = c;
    }
}

__attribute__((noinline))
static uint32_t crc32c_table(const uint8_t *p, size_t n)
{
    uint32_t c = UINT32_MAX;
    for (size_t i = 0; i < n; ++i)
        c = table[(uint8_t)(c ^ p[i])] ^ (c >> 8);
    return ~c;
}

static int check(void)
{
    /* RFC 3720, appendix B.4. Interpret the four result bytes little-endian. */
    const uint32_t expected[] = {0x8a9136aa, 0x62a8ab43, 0x46dd794e, 0x113fdb5c};
    for (unsigned v = 0; v < 4; ++v) {
        uint8_t input[32];
        for (unsigned i = 0; i < 32; ++i)
            input[i] = v == 0 ? 0 : v == 1 ? 255 : v == 2 ? i : 31 - i;
        if (crc32c_arm(input, 32) != expected[v] || crc32c_table(input, 32) != expected[v])
            return 0;
    }
    const uint8_t digits[] = "123456789";
    if (crc32_arm(digits, 9) != 0xcbf43926 || crc32c_arm(digits, 9) != 0xe3069283)
        return 0;
    for (unsigned i = 0; i < sizeof data; ++i)
        data[i] = (uint8_t)(i * 131u + (i >> 8) + (i >> 12));
    for (unsigned offset = 0; offset < 8; ++offset)
        for (unsigned n = 0; n <= page; ++n)
            if (crc32c_arm(data + offset, n) != crc32c_table(data + offset, n))
                return 0;
    return 1;
}

typedef uint32_t (*checksum)(const uint8_t *, size_t);

static double sample(checksum fn)
{
    struct timespec start, end;
    uint64_t sum = 0;
    if (clock_gettime(CLOCK_MONOTONIC, &start))
        return -1;
    for (unsigned i = 0; i < blocks; ++i)
        sum += fn(data + (i % pages) * page, page);
    if (clock_gettime(CLOCK_MONOTONIC, &end))
        return -1;
    observed = sum;
    return ((end.tv_sec - start.tv_sec) * 1e9 + end.tv_nsec - start.tv_nsec) / blocks;
}

int main(void)
{
    const checksum methods[] = {crc32c_table, crc32c_arm, crc32_arm};
    const char *names[] = {"crc32c_table", "crc32c_arm", "crc32_arm"};
    init_table();
    if (!check()) {
        fputs("Checksum comparison failed\n", stderr);
        return 1;
    }
    for (unsigned i = 0; i < 3; ++i)
        if (sample(methods[i]) < 0)
            return 1;
    puts("round,method,ns_per_block");
    for (unsigned r = 0; r < rounds; ++r) {
        for (unsigned i = 0; i < 3; ++i) {
            unsigned index = (r + i) % 3;
            double ns = sample(methods[index]);
            if (ns < 0)
                return 1;
            printf("%u,%s,%.3f\n", r, names[index], ns);
        }
    }
    return 0;
}
#endif
