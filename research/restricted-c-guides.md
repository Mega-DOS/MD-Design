# C coding guides for Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research.** Which restrictions could the operating system, its self-hosting compiler and imported C ports all live with on an AArch64 machine with 16 MiB of RAM and no swap?

Start by evaluating predictable stack use, checked sizes and explicit failure paths. A tiny bootstrap core can get by with very little state. The compiler still has to handle its own largest input on the same 16 MiB machine. A rule that works in both places is a better candidate for the common profile.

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

## How a tiny core could share rules with a compiler

[NASA’s core Flight Executive, §5.10.1](https://github.com/nasa/cFE/blob/dev/docs/cFE%20Application%20Developers%20Guide.md#5101-memory-pool) illustrates a useful compromise. An application supplies a region of memory. The pool hands out blocks within it and accepts them back. Bookkeeping and alignment consume part of that region, and small returned blocks cannot always satisfy a larger request.

For Mega-DOS, consider a single rule that forbids growing a task’s memory budget once it starts. The bootstrap core could use fixed buffers alone. The compiler could divide a reserved workspace among parsing, symbol storage and code generation, then reuse it between passes. This would adapt JPL rule 5 by permitting allocation inside the reservation. It gives no guarantee that the compiler will fit.

Test the choice with the compiler’s own sources. Count stack space, pool metadata, the running OS and any simultaneous buffers. Try a deeply nested declaration and a link that exhausts the workspace. [SQLite’s allocation tests](https://www.sqlite.org/malloc.html) suggest a second check. Force one allocation at a time to fail, then check that the caller reports the problem, leaves the last bootable image intact and can try again.

## Candidates to test under one Mega-DOS profile

These are proposals for C in the base system, including its compiler and ports. None implies conformance to an external standard. Handwritten AArch64 assembly needs its own review of register use, stack bounds and the C calling convention.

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
