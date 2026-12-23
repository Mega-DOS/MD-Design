# C coding guides for Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research.** Which restrictions can protect the core, and how can we tell when a user program needs a tighter memory budget on the [16 MiB reference machine](../docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate)?

Start by evaluating stack use, checked sizes and explicit failure paths. [ADR 0004](../docs/adr/0004-executive-languages.md) requires stack proofs for privileged code and selected critical programs, including designated Executive services. The compiler can use a recursive parser. Measure its stack and heap alongside the running system.

## How mature is C23?

[ISO published C23 in October 2024](https://www.iso.org/standard/82075.html). [WG14](https://open-std.org/jtc1/sc22/wg14/www/projects.html) lists C2y as the successor under development. [GCC 15](https://gcc.gnu.org/gcc-15/porting_to.html) made GNU C23 the default for C. [Clang’s status table](https://clang.llvm.org/c_status.html) lists partial support for both C17 and C23. Check the facilities we rely on individually. Keep the ISO target distinct from a compiler’s default extensions.

**AArch64 check.** Apple Clang 21.0.0 compiled six separate probes with `--target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 -Oz -S` under both `-x c` and `-x objective-c`. They exercised bare `bool` and `true`, an integer `constexpr` in `static_assert`, an enum with fixed underlying type, `nullptr`, unsigned `ckd_add` from `<stdckdint.h>` and the `202311L` version check. This covers translation of those cases. The [native compiler study](native-compiler.md#language-and-output) shows how much can vary between toolchains.

**Two consequences for ports.** Clang accepted `int f();` followed by a call with one argument in C17 mode and rejected that call in C23 mode. An empty parameter list now specifies zero arguments. Check prototypes in imported C. For an existing non-null allocation, [C23 §7.24.3.7](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3220.pdf#page=379) makes `realloc(p, 0)` undefined. [WG14 discussed the compatibility problems](https://open-std.org/jtc1/sc22/wg14/www/docs/n3684.pdf#page=26) when considering another change. Use `free(p)` explicitly when the intent is to release storage.

## What NASA and JPL actually published

[NASA NPR 7150.2D §§4.4.3–4](https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7150_002D_&page_name=Chapter4) requires applicable projects to choose and follow coding standards (SWE-061) and use static analysis (SWE-135). [NASA’s handbook §9.03](https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695794/9.03%2BCoding%2BStandards) describes project tailoring and lists both JPL’s standard and Gerard Holzmann’s paper as resources. Neither is a universal NASA C mandate.

[The Power of Ten](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf) (2006) proposes ten checkable rules for critical code. [JPL D-60411 v1.0](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf) (2009, external edition mirrored by LDRA) targets flight software. Its [first four levels](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=7) cover 31 rules. The public edition omits the MISRA C:2004 material for levels 5–6 and most of the ISO appendix. JPL distinguishes requirements from preferences that permit justified deviations.

| Topic | Power of Ten | JPL D-60411 |
| --- | --- | --- |
| Control flow | [Rule 1](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=1) excludes recursion, `goto` and nonlocal jumps. [Rule 2](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=2) calls for provable bounds on terminating loops. Early returns are allowed. | [Rules 3–4](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=10) permit one annotated, perpetual server loop per task or thread and prohibit recursion. [Rule 11](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=12) bars `goto`, `setjmp` and `longjmp`. |
| Resources | [3](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=2) bars dynamic allocation after initialization. | [5](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=10) applies that limit after task initialization. [6–9](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=11) favor messages and explicit write ownership, reject delay-based synchronization and require consistent nested lock ordering. |
| Function contracts | [4–7](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=2) favor short functions, an average of at least two assertions per function, narrow scope and checked inputs and results. | [13–16](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=13) allow callers to validate private inputs, permit explicit discard of irrelevant results and suggest one or more assertions in functions over ten lines. |
| Preprocessing and pointers | [8–9](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=3) restrict macros, favor one dereference level and exclude function pointers. | [20–23](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=16) restrict macros. [26–29](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=17) recommend at most two levels and discourage nonconstant function pointers. |
| Verification | [10](https://spinroot.com/gerard/pdf/Power_of_Ten.pdf#page=3) calls for warning-free builds and daily static analysis. | [1–2](https://ldra.com/wp-content/uploads/2021/06/JPL_Coding_Standard_C.pdf#page=8) specify C99, strict warnings and a JPL-approved analyzer. |

## Where systems practice differs

- **Cleanup.** [Linux kernel style §7](https://docs.kernel.org/process/coding-style.html#centralized-exiting-of-functions) and the [CERT MEM12-C recommendation](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/recommendations/memory-management-mem/mem12-c/) support shared cleanup paths. [BARR-C §1.7.c](https://barrgroup.com/embedded-systems/books/embedded-c-coding-standard/general-rules/keywords-auto-register-goto-continue-break) prefers avoiding `goto`, permitting only forward jumps in the same or an enclosing block.
- **Memory.** Linux discourages [variable-length stack arrays](https://docs.kernel.org/process/deprecated.html#variable-length-arrays-vlas) and [unchecked calculations in allocation arguments](https://docs.kernel.org/process/deprecated.html#open-coded-arithmetic-in-allocator-arguments). CERT covers [unsigned wrap, lossy conversions and signed overflow (INT30–32-C)](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/rules/integers-int/), [bounds (ARR30-C)](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/rules/arrays-arr/arr30-c/) and [lifetime and allocation size (MEM30, 31, 35-C)](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/rules/memory-management-mem/).
- **Porting costs.** TinyCC 0.9.27 [recurses when parsing unary operators](https://github.com/TinyCC/tinycc/blob/release_0_9_27/tccgen.c#L4400-L4570) and [uses nonlocal jumps for errors](https://github.com/TinyCC/tinycc/blob/release_0_9_27/libtcc.c#L500-L610). A strict ban requires changes to both mechanisms. Linux’s [file operations table](https://docs.kernel.org/filesystems/vfs.html#struct-file-operations) illustrates the dispatch model lost under a blanket function-pointer ban.

## Comparing memory use in the core and compiler

[NASA’s core Flight Executive, §5.10.1](https://github.com/nasa/cFE/blob/dev/docs/cFE%20Application%20Developers%20Guide.md#5101-memory-pool) illustrates a useful compromise. An application supplies a region of memory. The pool hands out blocks within it and accepts them back. Bookkeeping and alignment consume part of that region, and small returned blocks cannot always satisfy a larger request.

The bootstrap core can often use fixed buffers. In the compiler, compare an ordinary heap with a reserved workspace split among parsing, symbol storage and code generation. Reuse storage between passes. Try both approaches with optional memory grants denied.

Test the choice with the compiler’s own sources. Count stack space, pool metadata, the running OS and any simultaneous buffers. Try a deeply nested declaration and a link that exhausts the workspace. [SQLite’s allocation tests](https://www.sqlite.org/malloc.html) suggest a second check. Force one allocation at a time to fail, then check that the caller reports the problem, leaves the last bootable image intact and can try again.

## Candidate rules to evaluate

These are research proposals. [06 Base languages](../docs/specs/06-base-languages.md) records the adopted rules and which builds must pass them. None implies conformance to an external standard. Handwritten AArch64 assembly needs its own review of register use, stack bounds and the C calling convention.

| Candidate | How to check it and what it costs |
| --- | --- |
| Exclude variable-length arrays, `alloca`, nonlocal jumps and recursion. Permit typed, immutable dispatch tables with known targets. | Reject forbidden constructs in the front end. Check the linked call graph for cycles, including indirect calls. Flag unresolved targets. Try a bounded explicit parser stack and test one level beyond capacity. |
| Bound each request, traversal or retry. Keep long-lived service loops explicit. | Review progress conditions and exercise cyclic inputs and stalled devices. JPL rule 3 additionally requires a checker to verify the bound on iterations. A timeout alone cannot establish it. |
| Allow fallible allocation against declared budgets. | Track peak live memory across the OS and compiler. Compare bounded pools and per-pass arenas. Try explicit temporary files for intermediate data. Inject allocation failure, short writes, full storage and [close failures](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/rules/error-handling-err/err33-c/). Verify cleanup and preserve earlier output. |
| Check lengths before arithmetic or pointer formation. Allow forward `goto` only for cleanup. | Test zero, exact fit, one past capacity and integer limits. Check label direction and scope mechanically. Review resource ownership and fail each acquisition in turn. Keep input checks active when assertions are off. |
| Limit the preprocessor to includes, guards and simple constants initially. | Reject unsupported directives and macro forms before expansion. Measure rewrites needed for ports. [BARR-C §6.3](https://barrgroup.com/embedded-systems/books/embedded-c-coding-standard/procedure-rules/preprocessor-macros) favors functions when they suffice. Keep function length and assertion counts as review prompts. |

### Checks available without purchasing a standard

The linked guides are publicly readable. SEI distinguishes its [evolving web guidance](https://cmu-sei.github.io/secure-coding-standards/sei-cert-c-coding-standard/) from the [free 2016 edition available after registration](https://www.sei.cmu.edu/forms/secure-coding-form/). Barr Group [describes how to adopt selected rules](https://barrgroup.com/content/customization).

On a development host, try [GCC warnings](https://gcc.gnu.org/onlinedocs/gcc/Warning-Options.html) including `-Wvla -Walloca -Wconversion -Wshadow` and [`-fanalyzer`](https://gcc.gnu.org/onlinedocs/gcc/Static-Analyzer-Options.html), which can miss defects and report false positives. [`-fstack-usage`](https://gcc.gnu.org/onlinedocs/gcc/Developer-Options.html) reports individual functions. Establish stack budgets using the actual target compiler’s frames, reachable call paths and interrupt overhead. Run the same acceptance and rejection examples through the bootstrap and self-hosted builds.
