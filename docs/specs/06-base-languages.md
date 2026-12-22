# 06 · Base languages

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [04 Execution ABI](04-execution-abi.md) · Informs [09 Native tools](09-native-tools.md)

Mega-DOS targets the full C23 standard. A compiler can translate a recursive function for an application and reject that same function when building the microkernel. The distinction is which program we are building.

**Must** identifies a requirement. **Proposed** identifies a mechanism to test. [ADR 0002](../adr/0002-restricted-c.md) explains when a risk or resource cost justifies a restriction. See the [glossary](../../GLOSSARY.md) and [coding guide research](../../research/restricted-c-guides.md).

## C1 · What the bootstrap must build

The bootstrap uses C23 and AArch64 assembly. The bootstrap core starts the first isolated services and stays resident as the microkernel. Include a facility there only when bootstrapping depends on it. The kernel can reclaim retired loader storage under A3.

[ADR 0003](../adr/0003-core-and-userland.md) separates the rebuild inventory from the scope of restricted C. Choose the checks by the role of the output.

| Target | Required checks |
| --- | --- |
| Privileged code | The HAL, microkernel, any nanokernel or hypervisor and any other kernel-mode code must pass all restrictions, static stack proofs and explicit link budgets. No recursion exceptions. Apply the same checks to privileged startup code before isolation, including its statically linked helpers. |
| Executive services | Apply the restrictions and stack checks even at EL0. C6 describes the evidence needed to consider an exceptional use of recursion. No exception is currently approved. |
| Selected critical user programs | A build may explicitly designate a critical program for the full restricted profile. Once selected it must pass every required check. |
| Ordinary user programs | The compiler, assembler, librarian, linker, checkers, build driver and image tools run here by default. Ordinary C23 permits recursion, callbacks and heap allocation. Require no static stack proof. |

A **restricted build** is a build of a target in the first three rows. Apply its rules to every linked component, including imported code, runtime helpers and selected archive members. A library used by a compiler and the Executive must meet the Executive’s rules in the Executive build. A program’s presence in a verified release or a bootstrap image does not by itself select this profile.

The bootstrap compiler must rebuild the entire base system. Both it and a richer production compiler must enforce the required profile for each target. For ordinary userland, impose a coding restriction for memory use only after a reproducible failure of the [02 P1 workloads](02-reference-machine.md#p1--two-workloads-to-demonstrate) identifies the cause. Prefer a local fix. The 16 MiB physical limit, job accounting, protection and safe failure requirements still apply.

## C2 · C23 by default

Implement [C23 (ISO/IEC 9899:2024)](https://www.iso.org/standard/82075.html). Standard constructs retain their standard meaning. Any C23 facility is available to a target unless a rule in this specification restricts its use. An ordinary C23 compiler for the target ABI must be able to translate those sources with the project headers. Require no Mega-DOS syntax or annotations.

| Question | Governing rule |
| --- | --- |
| What does the compiler implement? | Target full C23. Track missing features, target choices and implementation limits explicitly in 09 Native tools. |
| Which checks apply? | C1 selects the profile. C3 applies to every program. The restrictions on allocation, dispatch, recursion and stack bounds in C4–C6 apply to restricted builds. |
| What can run at a particular stage? | Use the [freestanding and hosted environment rules](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=27). Early boot can depend only on services and runtime support available at that point. |
| What crosses a public boundary? | Follow [04 A1](04-execution-abi.md#a1--calls-between-c-and-assembly). Passing a structure by value between C functions does not change the public C and assembly interface. |

### Restrictions for core and selected critical programs

| Restricted use | Reason | Rule |
| --- | --- | --- |
| Dynamic allocation without an explicit bounded pool or arena, including silent heap fallback | A request could consume the workspace needed to complete an operation or report failure. | C4 |
| Function pointers outside typed, immutable dispatch tables with known targets | A runtime-installed target defeats complete call analysis. | C5 |
| Direct or indirect recursion, including tail recursion | Untrusted input could determine call depth. Restricted code must not depend on tail-call optimization for stack safety. | C6 |
| Stack use without a statically provable upper bound | Even a leaf routine can exhaust its stack on a single input. The system must be able to reserve enough memory before execution. | C6 |

These rules apply after preprocessing and across translation units. A macro that expands to a prohibited call must receive the same diagnostic as a handwritten call. Code that uses a macro safely remains legal.

### Usage guidance and examples

The examples below illustrate useful C23 behavior and tests for 09. They impose no additional language exclusions. In particular, the first headers we implement, the size of a structure used in a test and the features exercised by the first rebuild do not limit the language.

#### Integer types

Follow A1. A byte is 8 bits, `int` is 32 bits, and `long`, pointers and `size_t` are 64 bits on the AArch64 target. Keep the standard signed and unsigned integer types available.

| Role | Type | Example |
| --- | --- | --- |
| Stored or exchanged integer field | Exact-width type from `<stdint.h>` matching the format | A launch record carries a `uint32_t` handle even on a 64-bit machine. |
| Object size, byte count or array index | `size_t` from `<stddef.h>` | The number of bytes available in an arena. |
| Local arithmetic or status | An ordinary integer type with adequate range | A reader returns an `int` status. |

Check the range before narrowing a value. Converting a byte count to a 32-bit field must reject a value above `UINT32_MAX` before the cast. Decode fields at checked offsets. C structure padding never defines a disk format.

For example, a record writer can accept a native byte count and prepare a field for encoding. The caller provides a valid output slot. Failure preserves its previous value.

```c
#include <stddef.h>
#include <stdint.h>

static_assert(sizeof(uint32_t) == 4);

bool encode_count(size_t count, uint32_t *field)
{
    if (count > UINT32_MAX) {
        return false;
    }
    *field = (uint32_t)count;
    return true;
}
```

#### Constants and enumerations

Use typed constants for values such as `constexpr size_t max_records = 64;`. The same constant can supply an array bound and a check such as `static_assert(max_records <= UINT8_MAX);`. Includes, guards and simple build switches suffice for many base headers. Full C23 preprocessing remains in scope. A compiler targeting a small workspace can process one expansion at a time and diagnose exhausted resources.

An ordinary enum works for a parser’s internal state. A [fixed underlying type](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=126) makes the representation explicit in `enum opcode : uint8_t { op_read = 1, op_write = 2 };`. A value of 256 cannot be an enumerator in that declaration. The reader must still check each decoded byte. A value of 3 fits the type and names no operation.

#### Pointers, unions and structures

C23 supports [`nullptr`](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3096.pdf#page=69) alongside ordinary null pointer constants, including `0` and `(void *)0`. C5 forbids null dispatch entries in any spelling. The restriction applies to the contents of the table.

A compiler token can use a general C23 union. In a layout test, a token held a one-byte kind and either a 64-bit integer or a text span made of two 32-bit fields. Apple Clang 21.0.0 targeting `aarch64-none-elf` gave 24 bytes per token with separate fields and 16 bytes with a union after the kind, including padding. At 4,096 tokens the difference is 32 KiB. Repeat this comparison with the actual compiler.

A pointer and a length make a useful example of passing and returning a structure by value. On AArch64 the pair occupies 16 bytes. Test it with enough argument registers and again with just one register remaining under [AAPCS64 sections 6.8–6.9](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst). The pointer still borrows the same storage. Copying the structure confers no additional ownership.

## C3 · Control flow and hostile inputs

Keep ordinary `for`, `while` and `do … while` loops. The bootstrap compiler accepts a service loop that runs for the life of a process. Production analysis examines loop bounds and progress. The native tools need no proof that a loop terminates. For restricted builds, C6 still requires a bound on the stack space held across iterations.

A request handler must still defend itself against hostile input. Check lengths, indices and rights before use. Validate arithmetic before forming a pointer. For a range of `length` bytes at `offset`, first check `offset <= size`, then `length <= size - offset`. When a sender can change shared data, work from a stable copy of the fields checked or hold suitable protection through use. Keep these checks active in release builds.

**Checked arithmetic.** Support [`ckd_add`, `ckd_sub` and `ckd_mul`](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf#page=326) from `<stdckdint.h>` for every eligible combination of two operand types and a destination type. All three may differ in width and signedness. Include signed and unsigned `char`, `short`, `int`, `long` and `long long`. Reject plain `char`, `bool`, enumerated types and bit-precise integers in these roles.

Compute as if the operands retained their mathematical values. Test representability in the destination type. For example, subtracting unsigned 2 from unsigned 1 into an `int` produces −1 with no overflow. The same operation into a `uint32_t` stores `UINT32_MAX` and reports overflow.

The macros return `true` on overflow and still write a wrapped result. Compute into a temporary when failure must leave existing state intact. For example, check `ckd_mul(&bytes, count, width)` before reserving storage. Even a representable result must fit the remaining arena capacity.

For example, a reader following links in a table of `max_records` entries can reject a chain that would visit a 65th record. Check each index before reading. A two-record cycle then fails with a small counter and no visited set. The service can accept its next request.

## C4 · Allocation and failure

In a restricted build, every dynamic allocation must name a bounded pool or arena with an owner, capacity and lifetime. A pool returns individual slots to use. An arena reclaims its allocations together on reset. No reference may survive release or reset. Callers must handle failure. Never fall back to a general heap.

[01 Jobs and memory](01-jobs-and-memory.md) governs the job’s physical guarantee. An Executive service’s request arena can fill even when the job has spare pages. An approved increase can fund another arena. Protected temporary space and purgeable caches remain optional. Both reference workloads must work when all extras and increases are denied.

This example reserves a byte range in an existing buffer. The owner supplies a valid arena and a separate output slot. Its policy rejects empty requests. Failure leaves both the cursor and output unchanged.

```c
#include <stddef.h>

struct arena {
    size_t capacity;
    size_t used;
};

int reserve_bytes(struct arena *a, size_t count, size_t *offset)
{
    if (count == 0 || a->used > a->capacity ||
        count > a->capacity - a->used) {
        return -1;
    }
    *offset = a->used;
    a->used += count;
    return 0;
}
```

Account for alignment and metadata before reserving storage for typed objects. For `n` elements of positive size `width`, check `n <= available / width` before multiplication. Keep enough space to report exhaustion and release acquired resources.

## C5 · Typed, immutable dispatch

In a restricted build, C function pointers may appear only in immutable dispatch tables. Each entry must name a function of the declared type, known at build time. Runtime selection is permitted. Reject mutable slots, null entries, target casts, callback parameters and returning a function pointer. Keep tables read-only after relocation on protected mappings.

**Proposed form.** Use a file-local array of constant pointers and call directly through a checked index. Here the caller supplies a writable destination of the stated length. Each reader borrows it under A1.

```c
#include <stddef.h>
#include <stdint.h>

typedef int reader(uint8_t *dst, size_t length);

extern int read_disk(uint8_t *dst, size_t length);
extern int read_image(uint8_t *dst, size_t length);

static reader *const readers[] = { read_disk, read_image };

int read_from(size_t source, uint8_t *dst, size_t length)
{
    if (source >= sizeof readers / sizeof readers[0]) {
        return -1;
    }
    return readers[source](dst, length);
}
```

Both readers belong to the call graph. Removing `const` makes the slots writable. An ordinary C compiler can accept that change. A restricted build must reject it even if no assignment occurs.

## C6 · Recursion and assembly

Direct and indirect recursion, including tail recursion, are forbidden in restricted builds. The microkernel admits no exceptions. The native tools must check the complete set of possible calls in each such program unit. A program that passes translation one file at a time can still fail here.

1. Record direct calls and every permitted target of each dispatch site before optimizations can hide a source cycle. Include calls introduced by compiler helpers.
2. Resolve references across the selected COFF `.OBJ` files and selected `.LIB` members. Include assembly paths back into C. Reject unresolved targets and missing or incompatible call information.
3. Reject every cycle and identify a path. If `read_image` calls `read_from`, report `read_from → read_image → read_from` even when a test only selects `read_disk`. Two readers calling the same leaf are legal.

For example, a restricted parser can push one record per open parenthesis and diagnose the first push beyond capacity. A compiler in ordinary userland may instead use recursive descent. Test its peak memory and handling of excessive nesting on the reference machine.

**Future Executive exception.** No exception is currently authorized. A proposal for a specific Executive routine would need a compelling reason to prefer recursion over iteration, a statically provable maximum depth on every path and a bound on the total stack at that depth. It must explain how the native tools would enforce both limits and test the boundary with hostile inputs. A depth argument alone grants no permission to recurse. The stack requirement below would still apply.

### Static stack bounds

For every restricted program unit, the linker must establish a finite, conservative upper bound in bytes for every execution stack before publishing the image. **If the linker cannot establish a bound, the build fails.** This includes assembly and imported code. All threads, including ordinary user threads, still receive the allocation and guard protection described in [04 A5](04-execution-abi.md#stack-allocation-and-guard-pages).

An acyclic call graph bounds call depth. It cannot establish the size of a local array or the stack needed for interrupts. A variable-size local object is permitted when the tools can prove its maximum contribution to the frame on every path. A measured high-water mark or an unchecked size declaration cannot supply that proof. [09 N3](09-native-tools.md#required-stack-bounds) defines the link check.

**Proposed assembly boundary.** Give each callable assembly routine a matching C prototype where applicable, a stack cost and its possible outgoing calls. Follow A1 register and stack rules. Have the assembler check direct branches against the declared destinations. Require explicit accounting for indirect transfers. 09 defines how these facts accompany each object.

The A3 firmware adapter needs to call services supplied at boot. Expose each such service to C through a named assembly entry with a fixed prototype. Limit the adapter to the designated firmware operation. Account for any permitted synchronous re-entry into Mega-DOS in the graph. Reject unknown re-entry and arbitrary caller-supplied branch targets. 07 covers exceptions and thread switches separately.

## C7 · Enforcement and compiler selection

| Stage | Responsibility |
| --- | --- |
| Native translation | Distinguish C23 diagnostics, implementation gaps and restricted-C violations. Identify the source location and applicable rule for illegal dispatch and unbounded allocation interfaces. |
| Native link | Check ABI compatibility and symbol resolution for all builds. For restricted outputs, also check all possible calls, reject cycles and prove every stack fits its budget, including interrupt nesting. Identify the offending entry, object or path. |
| All running code | Validate inputs, check allocation and operation results, preserve ownership and handle exhaustion. Exercise these paths with malformed data and injected failures. |
| Supplementary production analysis | Cross-check the native stack bounds against observed usage. Examine loop progress, arithmetic, concurrency and references retained after arena reset. Run more expensive tests on larger machines. |

Both offline generations must enforce every check applicable to the output. A userland checker may recurse internally while rejecting recursion in a microkernel input. Missing inputs, skipped checks or exhaustion during checking must fail the build and preserve the last working output. The tools may use bounded memory and temporary disk files. The entire [02 P1](02-reference-machine.md#p1--two-workloads-to-demonstrate) workstation shares **16 MiB of physical RAM with no swap**.

[09 N4](09-native-tools.md#n4--choosing-the-bootstrap-compiler) compares a TinyCC adaptation and a new compiler against the same sources and diagnostics. Measure compiler and checker sizes, peak live RAM during compilation and linking, emitted code and data sizes, runtime helpers and changes needed to compile their own sources.

Report C23 coverage separately from the two offline rebuilds. A successful rebuild establishes self-hosting for those inputs. Record any missing standard behavior as implementation work. If a missing facility prevents a required build or check, that build fails. Neither a compiler limitation nor the order of implementation creates a new restriction.

**Reproducing the arithmetic test.** For each type combination in 06-L, start with four operand pairs. Use the maximum of each type, the left minimum with the right maximum, one with negative one (positive one for an unsigned right operand), and the left minimum with zero. This gives 12,000 cases. Compute the exact mathematical result independently, test it against the destination range and compare the low destination bits even on overflow.

## Acceptance cases

Use a restricted build for tests of C4–C6 unless the case specifies ordinary userland.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 06-A · C1–C2 | Compile the examples in freestanding C23 mode and with the native tools for A1. Repeat the ABI checks with a 32-bit `long`. | The same source works on the matching target. The incompatible data model fails before linking. |
| 06-B · C3 | Run a service loop over a valid 64-record chain, a cycle, an invalid index and a new valid request. Try a length that would wrap on addition. | The loop compiles without a bound annotation. Invalid requests fail before unsafe access. The final request succeeds. |
| 06-C · C4 | Start with 4 of 16 bytes used. Independently request 12, 13 and `SIZE_MAX` bytes. Deny all extra memory. | Exact fit returns offset 4. Both failures preserve the original cursor and output. |
| 06-D · C5 | Select each reader, then index 2. Separately remove `const`, change a signature and pass a callback parameter. | Both readers work. The bad index calls neither. Each forbidden declaration fails translation. |
| 06-E · C5–C6 | Try a direct tail call to self, a cycle through a selected archive member, a table cycle and a return path through assembly. Then share a leaf without a cycle. | Each cycle fails with a path. The shared leaf passes. An unselected archive member adds no calls. |
| 06-F · C3–C4, C6 | Use a restricted parser to process valid input at the declared nesting limit, then one level deeper. Retry the first input. | One useful error at the limit violation. No stack overrun, leaked workspace or damage to earlier output. The retry succeeds. |
| 06-G · C6–C7 | Remove one assembly target description, then exhaust the checker workspace in a separate run. | Both builds stop before replacing the working image. The failed check is identified. |
| 06-H · C1, C5, C7 | In both offline generations, compile a writable dispatch table into an ordinary tool, an Executive service and a critical driver explicitly selected for restricted C. | The tool accepts the table. Both restricted builds reject it. Repeat both clean rebuilds and boots without production analyzers and record memory and sizes. |
| 06-I · C2–C3 | Call `encode_count` with `UINT32_MAX`, then `(size_t)UINT32_MAX + 1`. | The first call stores the maximum. The second returns `false` and leaves that field unchanged. |
| 06-J · C2–C3 | Use `max_records` for a fixed array and an assertion. Compile a local enum and the C2 opcode enum. Try a new enumerator of 256, then decode byte 3 with the original reader. | The array has 64 entries. Both enum forms compile. The compiler rejects 256. The reader rejects 3 before dispatch. |
| 06-K · C3–C4 | Use `size_t` operands to add one to `SIZE_MAX`, subtract one from zero and multiply `SIZE_MAX` by two. Try a representable product one byte larger than the free space. | Each overflow is reported. The last multiplication succeeds and the reservation fails. None of the four requests advances the arena cursor. |
| 06-L · C3, C7 | Exercise all 3,000 combinations of three operations and ten standard types in each of three positions. Include negative operands, limits, narrowing and widening. Stream the cases in batches. | Both the overflow flag and stored value agree with independent mathematical results for each case. No large test table needs to reside in RAM. |
| 06-M · C2, C5 | Compile a union with no tag and the token layout example. Compare an object pointer with `nullptr`, `0` and `(void *)0`. Then try each as a dispatch entry. | Both unions compile. All three comparisons agree. The native tools reject all three null entries. |
| 06-N · C2–C3, C6 | Include a guarded header twice. Toggle a build switch. Use a function-like macro to call `ckd_add`, then a macro that expands into a recursive call. | The guard and switch work. The first macro passes. The restricted build identifies the cycle in the second case. |
| 06-O · C1–C2, C5–C7 | Compile a recursive function and a writable dispatch table as ordinary C23, then in a restricted build. Repeat the restricted build with iteration and a constant table. | Ordinary C23 accepts both examples. The restricted build rejects each violation by rule and accepts both replacements. |
| 06-P · C2 | Pass and return a pointer-length structure between C functions on AArch64. Repeat after seven integer arguments. | The first call uses two argument registers. The second passes the complete pair on the stack. Both return the pair in `x0` and `x1`. |
| 06-Q · C1–C3, C6–C7 | Link an Executive service loop that releases its temporary frame on every iteration. Then allow the stack to grow across iterations without a proven limit. Repeat in both offline generations. | The bounded version passes without a termination proof. The second link fails with a path to the growth site and preserves the working image. |
| 06-R · C6–C7 | Build a recursive routine with a proven depth of two in the microkernel and in an Executive service. Replace it with a bounded iteration. | Both recursive builds fail under the current profile even if the frames fit. The iterative replacements pass. |
| 06-S · C1, C4–C7 | Use a recursive parser with callbacks and heap storage in a compiler. Link the same helper into the HAL, then an Executive service. | The ordinary tool may use all three. The restricted outputs reject violations even in imported code. A measured P1 failure prompts a focused investigation of the tool. |

**Next evidence.** Build representative loader, parser and service routines. Measure the cost of the largest inputs and identify any C23 facilities the candidates lack. Evaluate a new restriction only if a specific risk or cost warrants it under ADR 0002.
