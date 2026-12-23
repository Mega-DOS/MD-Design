# TinyCC or a new native C compiler?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Planning research.** TinyCC’s recursive parser is an asset we can keep. Under [ADR 0003](../docs/adr/0003-core-and-userland.md) the compiler runs as ordinary user software. It must reject recursion in a microkernel build and accept it when compiling its own parser. The relevant cost of recursion in the compiler is the stack it actually needs during a build.

**Working direction.** Try a new compiler with assembly output and use TinyCC as a serious competing implementation. A new compiler can produce symbolic assembly and call records from the start. A port starts with a substantial C front end. Give each approach one engineer-week on the same first exercise before choosing which to pursue.

## Effort estimate

The earlier estimates of 7–16 person-months for a port and 9–16 for a new compiler assumed both compilers had to satisfy the core’s restrictions themselves. Retire those estimates. Removing the proposed parser rewrite particularly improves the case for a port. Counting recursive functions cannot tell us how many months that saves.

| Work | Adapt TinyCC | New compiler |
| --- | --- | --- |
| C23 front end | Test the existing preprocessor, parser, type rules and layout. Fill the gaps that block real inputs first. | Implement those semantics and diagnose incorrect programs. Verify translations as the compiler grows large enough to compile itself. |
| AArch64 output | Retain useful instruction selection and ABI logic. Replace in-place binary patching with [09 N2’s assembly output](../docs/specs/09-native-tools.md#n2--from-source-to-a-program-unit). | Implement instruction selection, ABI lowering and symbolic output together. |
| Restricted targets | Locate checks and call records in an existing front end and code generator. | Collect the same evidence while designing both stages. |

For both approaches, measure the work to compile the required sources, including the compiler itself, and run the mandatory checks. Report the remaining work for full C23 separately under [06 C7](../docs/specs/06-base-languages.md#c7--enforcement-and-compiler-selection). No candidate has reached self-hosting on Mega-DOS.

## What survives a port?

This review uses [upstream TinyCC](https://repo.or.cz/tinycc.git) [0.9.28rc](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/VERSION) at [`3d75aa81765c`](https://repo.or.cz/tinycc.git/commit/3d75aa81765c1231b00a54249e3febb3619f0fb0) on `mob`. Consider a compiler-only port. Leave the JIT, host linker and unrelated targets out of the estimate.

| Area | What we could keep | Work to budget |
| --- | --- | --- |
| C semantics | [Literal parsing](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccpp.c#l2243), [constant folding](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l2359), [structure layout](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l4261) and [ABI tests](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tests/abitest.c). | Check retained behavior against C23. TinyCC understands [`typeof_unqual`](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l4996), but its [standard switch](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/libtcc.c#l2006) only selects C11 or GNU11 over the [C99 default](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/libtcc.c#l886). Test [06-I–P](../docs/specs/06-base-languages.md#acceptance-cases), including fixed enums and all 12,000 checked arithmetic cases. |
| Parsing | Keep recursive [macro substitution](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccpp.c#l3352), [declarators](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l5381) and [unary expressions](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l5828). | Measure stack use on nested inputs. Test a depth limit or an explicit work stack if necessary. The compiler must still enforce [06 C6](../docs/specs/06-base-languages.md#c6--recursion-and-assembly) for restricted targets. |
| Workspace | TinyCC already has a [fixed value stack](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l49) and [reusable symbol slots](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l625). | Measure [heap growth and the mutable allocation hook](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/libtcc.c#l245) during a rebuild. Test recovery after allocation failure. Keep callbacks such as the [switch sorter’s comparator](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l6997) in the compiler. |
| AArch64 | The [argument classifier](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l913) already puts the whole 16-byte pointer and length pair on the stack when only one argument register remains. | Test the [recursive aggregate walk](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l746). Keep [A1’s 64-bit `long`](../docs/specs/04-execution-abi.md#a1--calls-between-c-and-assembly). TinyCC’s [PE setting](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tcc.h#l416) makes it 32 bits. |
| Assembly | Reuse instruction selection where practical. | TinyCC [writes instruction words](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l115) and patches [stack setup](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1591) and [branch chains](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1640) in place. Emit symbolic labels, data and references instead. Try buffering one function until its frame is known. |

**A stack cost worth measuring.** TinyCC’s [ordinary prologue](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1301) reserves 224 bytes before locals and [outgoing arguments](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1073). Ten simultaneous such activations would cost at least 2,240 bytes. This is a reason to test smaller frames even if we retain the argument classifier.

## What the host experiments showed

I built the pinned source on arm64 macOS with Apple Clang 21.0.0. The [probe](../scripts/probe-tinycc.py) runs the following comparisons. These measurements cover the unmodified Darwin compiler. Neither a Mega-DOS port nor a new compiler exists for a direct target comparison yet.

### Self-compilation

The Clang-built driver was 427,360 bytes. It built a new compiler, which built the next, which built a third. The second and third emitted byte-identical objects for the same compiler input. All generations used the same configured headers, SDK, initial runtime library and host facilities.

Using generation two, I alternated five builds of the combined source with five builds compiling twelve files separately and then linking. Each of the ten resulting drivers compiled the combined source again and matched the reference object byte for byte.

| Build | Median of peak process RSS | Range |
| --- | --- | --- |
| Combined source and link | 9.55 MiB | 9.19–9.94 MiB |
| Separate compilation and link, largest step in each build | 6.08 MiB | 5.92–6.28 MiB |
| Final link alone in the separate builds | 4.88 MiB | 4.39–5.14 MiB |

The probe takes each compiler process’s [maximum resident size](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_resource.c) from `wait4`. The results favor separate compilation. They exclude the rest of the workstation and cannot establish fit on the 16 MiB reference machine. The equality check covers the emitted object for one input. It says nothing about the correctness of every translation.

### Where the recursion lives

I used Clang’s unoptimized LLVM IR with debug locations to count named direct calls whose caller and callee both belong to `tccpp.c` or `tccgen.c`. This removes the host linker, integrated assembler and AArch64 emitter from the graph. A function is on a cycle if a nonempty sequence of calls leads back to it.

| Configuration | Functions | Call themselves directly | On any cycle |
| --- | --- | --- | --- |
| Configured Darwin build | 292 | 24 | 98 |
| TinyCC bounds checking and backtraces disabled | 287 | 24 | 96 |

The default graph has twelve groups of mutually reachable functions with cycles. The two largest contain 49 and 36 functions. Use the 24 self-calling functions to select deeply nested inputs for stack measurement. Examples include `unary`, `type_decl`, `decl_initializer` and `type_size`. The preprocessor also has a cycle from [macro substitution](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccpp.c#l3441) [back to substitution](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccpp.c#l3352). These counts describe possible calls. They give no runtime depth or memory cost. The probe omits indirect calls, paths through other files and calls removed before IR emission.

### Language and output

Of 21 deliberately selected ordinary-C translation probes, TinyCC accepted 12 and Apple Clang accepted all 21. The Clang-built TinyCC and its second generation agreed. The recursion and writable dispatch examples are valid in ordinary userland. The microkernel must reject recursion. For the writable table, the proof must cover every reachable target under [06 C5](../docs/specs/06-base-languages.md#c5--typed-immutable-dispatch). These results measure acceptance only. They cannot be converted into a C23 coverage percentage.

- TinyCC accepted an LP64 assertion, a small structure passed after seven integers, a fixed-underlying-type enum, `typeof_unqual` and a typed constant dispatch table.
- It rejected the probes for bare `bool` and `true`, `constexpr`, `static_assert`, `nullptr`, `_BitInt`, `__VA_OPT__`, a digit separator in a binary constant and the C23 version assertion. The ninth failure was a missing `<stdckdint.h>` in the tested setup. Supplying a header and implementing all checked arithmetic combinations are separate tasks.
- The driver rejected `-S`. Its `-c` output here was AArch64 ELF. In a separate disassembly of `unsigned inc(unsigned n) { return n + 1; }`, the first instruction reserved 224 bytes on the stack. A replacement emitter can choose a smaller leaf frame.

## If we write our own

Keep the unit of work small. Stream preprocessing tokens into a parser. Recursive descent is a reasonable starting point. Measure the stack consumed by nested declarations, expressions and macro expansions before deciding which need explicit work stacks. Keep the current function’s typed operations until its frame and outgoing calls are known, emit assembly, then reclaim its workspace. Keep file-scope declarations, deferred definitions and symbol identities for as long as the translation unit requires. Measure the largest function and the largest set of live declarations separately.

Three precedents offer different lessons. [lcc’s arenas](https://github.com/drh/lcc/blob/master/src/alloc.c) and [lifetime categories](https://github.com/drh/lcc/blob/master/src/c.h) illustrate how to reclaim compiler storage in groups. [SQLite’s Lemon](https://www.sqlite.org/lemon.html) illustrates feeding tokens to a parser with explicit state. Requiring a parser generator in either offline build would add it to the bootstrap. [chibicc](https://github.com/rui314/chibicc#readme) demonstrates growing a compiler through small end-to-end language increments. None of these choices requires adopting a whole compiler or changing 06.

## Work shared by both candidates

Either approach can reuse selected algorithms and tests. Review the [front end](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l1) and [AArch64 generator](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1) separately before importing code. Their license notices differ.

Both compilers must distinguish ordinary C errors from violations specific to restricted builds. For restricted targets, capture possible calls before code disappears, then describe generated helpers and actual stack use. In TinyCC, inspect [source calls](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/tccgen.c#l6400) and [generated arithmetic calls](https://repo.or.cz/tinycc.git/blob/3d75aa81765c1231b00a54249e3febb3619f0fb0:/arm64-gen.c#l1978) separately. [09 N3](../docs/specs/09-native-tools.md#n3--what-must-pass-before-publication) gives both candidates the same assembler, librarian, linker and checks. Count these once when comparing project costs.

## What would change the estimate?

**Proposed first experiment.** Give each approach one engineer-week. Use the same nested macro, declarator and AArch64 function. Emit assembly for the function, record its calls in a restricted build and establish its frame size. Try a recursive helper as ordinary code and as microkernel code. Require a useful diagnostic on exhausted workspace and a successful retry. List remaining host dependencies and any unfinished steps. Compare the changes needed to TinyCC’s existing code with the new compiler’s unimplemented semantics.

**Next comparison.** Use [09 N4’s command, loader, parser and service](../docs/specs/09-native-tools.md#n4--choosing-the-bootstrap-compiler) with the same headers and available memory. Exercise the argument pair and a deeply nested input. Test an indirect call cycle and a one-byte stack overrun in a restricted build. Record engineering time, retained code, generated bytes, helpers, scratch I/O and peak memory. Prefer a port if it retains a substantial tested front end and reaches the same outputs and diagnostics with less work. Prefer a new compiler if adapting the emitter and checks erases that advantage. If neither candidate meets the checks, identify the missing work before choosing.

Neither trial establishes [P1](../docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate). Measure interactive editing during a build and two clean offline rebuilds and boots within the whole machine’s 16 MiB of RAM. Deny optional grants. Allow reserved swap after storage startup and repeat with swap disabled for comparison. Track full C23 coverage separately under [ADR 0002](../docs/adr/0002-restricted-c.md). If a required service uses Objective-C23, test both candidates with the same service and include any native translator in [both rebuilds](../docs/specs/09-native-tools.md#when-a-service-needs-objective-c23). The C probes here cover neither Objective-C syntax nor runtime behavior.

## Reproduction on arm64 macOS

Run from the MD-Design root with Python 3.9 or later and Apple’s command-line developer tools. The optional `--rebuild` step runs newly compiled TinyCC binaries in a temporary directory. Nothing is installed. The pinned revision can be inspected locally if the upstream web viewer is unavailable.

```sh
work=$(mktemp -d)
git clone --no-checkout https://repo.or.cz/tinycc.git "$work/upstream"
git -C "$work/upstream" checkout --detach 3d75aa81765c1231b00a54249e3febb3619f0fb0
mkdir "$work/native"
(cd "$work/native" && ../upstream/configure --cc=clang --disable-doc && make -j2 tcc libtcc1.a)
python3 scripts/probe-tinycc.py "$work/upstream" "$work/native" --rebuild
```
