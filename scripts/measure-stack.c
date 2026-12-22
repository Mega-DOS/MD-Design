/* Host compiler experiment. Co-authored by Mega-DOS contributors and OpenAI Codex.
 * Compile to AArch64 assembly only. The arrays exercise stack accounting.
 * The last function deliberately has no checked input limit.
 */
static __attribute__((noinline)) unsigned read_block(unsigned n)
{
    volatile unsigned char scratch[3072];
    unsigned i = n % sizeof scratch;
    scratch[i] = (unsigned char)n;
    return scratch[i];
}

static __attribute__((noinline)) unsigned write_block(unsigned n)
{
    volatile unsigned char scratch[2048];
    unsigned i = n % sizeof scratch;
    scratch[i] = (unsigned char)n;
    return scratch[i];
}

unsigned copy_entry(unsigned n)
{
    unsigned a = read_block(n);
    unsigned b = write_block(a);
    return a + b;
}

unsigned flush_entry(unsigned n)
{
    return 1 + write_block(n);
}

unsigned variable_entry(unsigned n)
{
    if (n == 0) return 0;
    volatile unsigned char scratch[n];
    scratch[n - 1] = 1;
    return scratch[n - 1];
}
