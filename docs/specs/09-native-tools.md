# 09 · Native tools

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Opening draft** · Requires [06 Base languages](06-base-languages.md) and [08 Disk and recovery](08-disk-and-recovery.md) · Informs [P1 Self-hosting](02-reference-machine.md#p1--two-workloads-to-demonstrate)

You save `COPY.C`, start a build with the optional restricted profile and keep editing. The linker finds a call back into `COPY.OBJ` through a member of `IO.LIB`. If that call closes a cycle in this build, the tools must show the path and leave the last working `COPY.EXE` intact. The editor still holds your unsaved changes.

**Must** identifies a requirement. **Proposed** identifies a design to test. Tool roles describe work that has to happen. The number of commands, their names and their process boundaries remain open.

## Stage 0 · Replacing the tools

Develop the C compiler, assembler and linker one component at a time. For an early test the compiler can emit assembly directly to a bounded memory buffer. A serial monitor can export the exact bytes for inspection before a filesystem is available. Feed the same bytes to the assembler on the target when it is ready. Test object and executable output the same way. Buffering changes where the bytes go. The assembly and object formats in N2 still apply.

**Tool handoff.** Use [independent completion results](12-streams-and-pipes.md#independent-results). Request raw transfers for binary objects. Run tools sequentially with named intermediates until [live pipes](12-streams-and-pipes.md#live-pipes) are available. With either method, collect every required result before replacing the working program.

**Proposed test.** Launch the tool through [`run`](07-microkernel-and-hal.md#running-tools-from-memory) with an output stream backed by a named monitor buffer and separate diagnostics. After tool exit, compare the [exported bytes](07-microkernel-and-hal.md#commands-and-serial-transfer) with the assembler’s input. Try an empty artifact, an exact fit, one byte too little and interrupted extraction. A partial result must never be mistaken for a usable next input.

**Stage 0 exit.** From local sources use the running tools to compile, assemble and link replacements for all three tools and any indispensable support. Repeat the build in a clean workspace with only the replacement tools and the original sources and build instructions. Withhold seed binaries, previous intermediate files and prebuilt libraries from the build. Track what actually ran and which inputs it consumed. Reopening saved artifacts must work across reset. Extracting results for comparison is useful. Sending them to a host to finish the build fails this test.

The starting boot program, HAL and microkernel may remain cross-built. Keep the checks appropriate to their outputs. Only require a build driver, librarian, generator or other helper at this stage if the toolchain actually needs it. The following step establishes that these tools can take us all the way to DOS.

## Building the first workstation

**[Prove the connection once](https://github.com/Mega-DOS/MD-Design/issues/41).** Start with the successful Stage 0 replacements, the running bootstrap system, local sources and build instructions. From here through the first working Stage 1 boot, every required transformation must run on Mega-DOS. Day-to-day development can continue on the host for as long as that is more productive.

1. Inventory the inputs and actual programs used at every step. Build any necessary intermediate tools, runtime support, libraries, generators and checkers before relying on them. Add language support before compiling sources that require it. Avoid a circular dependency on a tool available only in the finished workstation.
2. Provide a small line editor in the spirit of EDLIN. The operator must be able to list, change and save source lines locally. The first toolchain self-build can precede the editor. The full-screen editor belongs to Stage 1.
3. Build the loader, HAL, microkernel, startup modules and remaining workstation inventory from source. Include the required stack checks and every step that constructs, places, verifies and selects the bootable image on the guest disk. Account for peak live RAM at each step. A host packaging script, prebuilt missing helper or hand-edited disk breaks the demonstration.
4. Exercise a deliberately bad boot under [the development policy](02-reference-machine.md#when-the-test-kernel-fails). Recover the working system after reset, use the last available diagnostic or known failing change, correct one source line, rebuild and boot the corrected candidate. Record the selected option, actual image identities and independent read. A successful `go` is useful while debugging.
5. Start the first developer DOS workstation from disk. Verify it can start the [N5 proof](#n5--proving-independence) with Stage 0 unavailable. That first workstation is the starting system. Both clean Stage 1 rebuilds still lie ahead.

This exercise proves capability. The first usable text editor, the first build of the workstation and the two later generations can be separate milestones.

## N1 · A build on the workstation

The [02 reference machine](02-reference-machine.md#m3--physical-accounting) has **128 MiB of physical RAM** for the entire workstation. After storage startup, [reserved swap](01-jobs-and-memory.md#enabling-reserved-swap) can back ordinary commitments. Run the native tools as user programs. Give the build a job with one [memory guarantee](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). Keep the editor outside that job. Both P1 workloads must finish when every increase and optional allocation is denied.

**Proposed first build.** Run one translation at a time. Give each process explicit grants for its inputs, outputs, diagnostics and any scratch space it needs. Grant launch and delegation separately under [04 A5](04-execution-abi.md#a5--program-launch). An input name in a build instruction confers no authority to open it. Explicit intermediate files on disk are permitted. Count their I/O buffers in RAM and report their disk space separately.

| Role | Work in the example |
| --- | --- |
| Build driver | Read plain-text build instructions, arrange grants and run the requested steps. Stop on failure. |
| C compiler | Translate the saved revision of `COPY.C` with the target headers. Emit `COPY.ASM` with the call information required by N3. |
| x86-64 assembler | Assemble the generated `COPY.ASM` and hand-written `READ.ASM` into `COPY.OBJ` and `READ.OBJ`, preserving each routine’s call information. |
| Librarian | Put `READ.OBJ` and other I/O routines into an indexed static `IO.LIB`. |
| Linker and native checks | Resolve `COPY.OBJ` against the selected members of `IO.LIB`. Check the linked program unit before publishing `COPY.EXE`. |
| Image tools | For a system build, prepare the disk loader and a bootable set of units on the developer installation. A command build needs no authority to alter boot state. |

## N2 · From source to a program unit

Follow [04 A1–A2](04-execution-abi.md#a2--object-files-static-libraries-and-program-units). Use little-endian x86-64 with the proposed Mega-DOS LP64 ABI, relocatable COFF `.OBJ` files, indexed static `.LIB` archives and statically linked PE32+ `.EXE` units. Reject incompatible ABIs even when the machine tags match. The disk loader must also meet its platform entry contract.

**Assembly first.** The first native C compiler must emit x86-64 assembly text. The same assembler handles compiler output and hand-written sources. It owns instruction encoding, relocations and COFF emission. Both compiler candidates in N4 must demonstrate this path.

```text
COPY.C    → compiler → COPY.ASM → assembler → COPY.OBJ ─┐
                                                        ├→ linker and checks → COPY.EXE
READ.ASM → assembler → READ.OBJ → librarian → IO.LIB ───┘
```

The compiler can exit after saving `COPY.ASM`. The assembler can then reuse the released memory within the same job. Give it the exact saved revision. Measure the peak memory at the handoff and the cost of writing, reading and parsing the text. Direct COFF output can be evaluated later against this baseline.

A build must work with [plain streams](08-disk-and-recovery.md#d2--what-the-bootstrap-must-understand), without a type registry, named streams or package services. The detailed COFF records, AMD64 relocation set, archive lookup rules and ABI identification remain open.

### Generating service interfaces

Use an interface compiler to translate the [interface definition language (IDL)](10-executive-and-dos.md#interface-definition-language) into ordinary source. A C-only build can generate just the C headers, client routines and service dispatch it needs. Generate Objective-C protocols and proxy methods for clients that use them. Apply the target’s usual checks to every generated call under N3. The proposed tool can run as a separate step before compilation, releasing its memory before the language compiler starts.

Generate shared read-only descriptors and a dispatcher accepting only documented IDL operations. Assign each interface version and optional bit a stable meaning under its [descriptor](10-executive-and-dos.md#local-interface-discovery) across independent builds. Require an unambiguous mapping from each wire operation to its declaring interface version. Reject conflicting assignments or a view that cannot fit the selected ABI. Private implementation methods have no wire entry.

When a required component uses generated bindings, both offline generations must regenerate them from the IDL and rebuild the interface compiler locally. An installed interface compiler may create temporary bindings from the original IDL to build its successor. Use the successor to regenerate the final bindings. Include the generator, its inputs and any helper libraries in N5. A C client must be able to build without compiling a proxy or linking an Objective-C runtime.

### When a service needs Objective-C23

Add [Objective-C23](06-base-languages.md#objective-c23-in-the-executive) as the Executive grows. At Stage 1 both offline builds must reproduce its language tools and runtime and translate all required Objective-C23 sources locally. Either use an integrated front end or run a native Objective-C23-to-C23 translator before the C compiler. Both options must implement the service’s ARC ownership conventions, including cleanup on error. Both paths still emit x86-64 assembly. Count translation, intermediate files, runtime libraries and any metadata generation. Rebuild those tools and runtime components on the workstation. Supplying pretranslated C from a host fails the independence test.

**Dispatch experiment without ARC.** Compile [a local Readable protocol call](../../scripts/probe-readable.m) with no framework headers.

```sh
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -Oz -x objective-c -std=c23 -fobjc-runtime=gcc -S scripts/probe-readable.m -o -
```

Apple Clang 21.0.0 emitted a call to `objc_msg_lookup`, an indirect tail branch to the implementation and a registration routine referencing `__objc_exec_class`. This legacy GNU mode cannot compile ARC. The [ownership experiments](../../research/objc-runtime.md#what-arc-adds) use an ARC-capable ABI. The probe stops at assembly. It does not link a runtime, select the Mega-DOS ABI or establish the total memory cost.

## N3 · What must pass before publication

Select the checks by the target’s role under [06 C1](06-base-languages.md#c1--what-the-bootstrap-must-build). Every build checks the target ABI, input formats and symbol resolution. A failed build before publication preserves the last working output. A lost publication reply leaves the outcome uncertain. The remaining call-graph and stack-proof requirements in N3 apply to **restricted builds**.

For a restricted target, include imported code, runtime helpers and selected library members. An ordinary object lacking the required evidence cannot satisfy a restricted link. Rebuild it under the correct profile or fail. Record possible source calls before optimization can erase them. Include generated calls, every possible indirect target and assembly transfers back into C.

For a selected critical Objective-C service, preserve the possible destinations of each send through translation, along with the source location. For the probe above, accounting for the lookup routine alone misses the actual method. Include registration, lookup, target implementations, runtime helpers and cleanup. Trace each generated release through possible last-reference paths, including destruction of strong fields. A loop that calls a helper which re-enters the same destruction routine still fails C6. Reject missing evidence or any runtime change that invalidates the proof. Unselected services still need valid ABI, memory and grant checks.

Suppose `copy` calls `read_block` in `IO.LIB(READ.OBJ)`. A return instruction in `read_block` is ordinary control flow. A new call from `read_block` to `copy` creates a cycle. Report `copy → read_block → copy` with the contributing object and member. An unselected member contributes no edges. A missing target description in a selected member must fail the check.

### Proposed assembler directives and COFF records

The compiler records calls before optimization and writes them as assembler directives alongside the generated code. Here the directive describes a possible source call. In this earlier AArch64 example only `bl` emits a branch. Repeat the check for x86-64 `call` instructions and tail jumps. The directive still matters if the optimizer inlines the call.

```asm
        .md.calls copy, read_block
copy:
        stp x29, x30, [sp, #-16]!
        mov x29, sp
        bl  read_block
        ldp x29, x30, [sp], #16
        ret
```

1. **Compiler.** Describe each routine, including leaves with no outgoing calls. Record each direct source call and all allowed targets of each indirect call site. Keep source locations for diagnostics. Account separately for calls introduced during code generation.
2. **Assembler.** Check actual direct calls and tail transfers against declared targets. Require an explicit target set for every indirect call site. Distinguish local branches and ordinary returns from calls. Hand-written routines supply the declarations, stack costs and interface information required by [06 C6](06-base-languages.md#c6--recursion-and-assembly). The assembler can check visible transfers but cannot reconstruct source calls erased by optimization.
3. **Object and archive.** Encode the declarations as versioned data in a dedicated `.mdcall` section of each restricted `.OBJ`. Use object-local COFF symbol indexes for emitted symbols and local identifiers for functions optimized away. Mark the section `IMAGE_SCN_LNK_INFO` and `IMAGE_SCN_LNK_REMOVE`. Keep it separate from [COFF `.drectve` linker options](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#the-drectve-section-object-only). The librarian preserves each object’s records and symbol numbering together.
4. **Linker.** Select archive members by the program’s link requirements. Resolve each index in its own object before joining calls across definitions. A diagnostic record alone must never pull another member into the program. Reject missing, malformed or unsupported records, unresolved required targets and cycles before publication. Omit `.mdcall` from the executable.

The directive spelling and binary layout are proposals. Preserve the distinction between a declared leaf and a routine whose records are missing.

**Host experiment.** Apple Clang 21.0.0 assembled two ARM64 COFF objects with `.section .mdcall,"in"` and two [LLVM `.symidx` directives](https://github.com/llvm/llvm-project/blob/main/llvm/lib/MC/MCParser/COFFAsmParser.cpp). The same index pair, 8 and 9, meant `copy → read_block` in one object and `read_block → copy` in the other. A test archive preserved the second object byte for byte. Its synthetic reverse edge survived even though the routine contained only `ret` and no code relocation. This tests the COFF container. The Mega-DOS directives and linker checks remain to be implemented.

### Source checks and publication

**Why final instructions alone are insufficient.** This ordinary C23 function deliberately violates [06 C6](06-base-languages.md#c6--recursion-and-assembly).

```c
unsigned sum_bytes(const unsigned char *p, unsigned n, unsigned total)
{
    if (n == 0)
        return total;
    return sum_bytes(p + 1, n - 1, total + *p);
}
```

Apple Clang 21.0.0 targeting `aarch64-none-elf` with `-mcpu=cortex-a53 -ffreestanding -std=c23 -S` emitted `bl sum_bytes` at `-O0`. At `-Oz` it emitted a loop with no call. A restricted build must diagnose `sum_bytes → sum_bytes` in either case. A compiler can reject this local cycle immediately. Calls across objects need information that survives until the linker selects the definitions.

**Proposed publication rule.** Write the candidate into a private draft under [08 D12](08-disk-and-recovery.md#d12--atomic-saves-by-default). Check the same inputs used to produce it. Request publication only after all required steps succeed. On a build error, exhaustion or cancellation before publication, abort the draft. Explicit close requests a save, so an error path must never close an unfinished draft as if it succeeded. If cancellation races a commit, reconcile the outcome under D12. A single atomic file save cannot publish a whole bootable system.

**Volatile output.** A complete monitor buffer or [published RAM revision](11-datasets.md#publication-and-service-restart) may feed the next in-memory step. Report that it is volatile. Withhold success for any step that requires survival across reset until its storage contract is met.

**When a native disk publication reply is lost**, the publication owner may automatically query the [save receipt](08-disk-and-recovery.md#save-receipts) for that attempt. Withhold build success until durable publication of the checked candidate is established. Report an unresolved result as unconfirmed. Never close again, restore the previous output or publish another candidate automatically. A new publication requires an explicit build decision and fresh checks.

A receipt for `COPY.EXE` at X/8 proves that this build published X/8. Before running it or using it in another stage, obtain the authorized, pinned revision or verify the exact filesystem, history, object and revision while opening it under [08 D13](08-disk-and-recovery.md#d13--access-sharing-and-visibility). Stop the dependent step if that output is unavailable. A replacement at the same path cannot stand in for it.

### Required stack bounds

Under [06 C6](06-base-languages.md#static-stack-bounds), the linker must statically prove a finite upper bound in bytes for every execution stack of each restricted image. **An unknown bound fails that link.** Enforce this in both offline generations. The linker and checker run as ordinary user programs. They can process recursive code and use recursion themselves.

**Entry coverage.** Start at the actual entry stubs for the disk loader, kernel bootstrap, processes, threads and handlers. Check every permitted target of a shared startup stub. Identify stack switches and account for work on both sides. Report the bound for each entry and the path that determines it. Each live thread needs its own provision even when several threads share one entry.

**Two independent checks.** Reject source call cycles using the records captured before optimization. A finite stack bound never authorizes recursion. This applies to the microkernel without exception and to Executive services selected for the current proof. For stack sizing, use the final code, including compiler helpers, assembly, indirect calls and linker-generated routines. An inlined function’s storage is already part of its caller’s frame. A blocked client retains its stack during IPC. The service runs on a different stack. Its own designation determines whether it needs a proof.

**Proposed calculation for synchronous calls.** Give each routine a verified upper bound on the stack it uses during one activation, excluding callees. Include saved registers, spills, locals, alignment, outgoing arguments and temporary adjustments. Check hand-written assembly against its declared bound. Process the acyclic graph iteratively from leaves to entries, using checked arithmetic.

```text
bound(f) = own_peak(f) + max(bound(g) for each same-stack callee g)
```

Use zero for the maximum over an empty set. Sequential calls reuse space. This simple calculation can overestimate when the caller’s peak occurs away from the deepest call. A later refinement could record the bytes held at each call site.

**Cortex-A53 example.** Apple Clang 21.0.0 compiled the [stack fixture](../../scripts/measure-stack.c) with `--target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 -Oz -fstack-usage -S`. The table combines the reported frames with calls observed in the assembly. These synthetic routines omit startup and interrupt handling.

| Entry | Own bytes | Callees in order | Synchronous bound |
| --- | --- | --- | --- |
| `copy_entry` | 32 | `read_block` uses 3,088 bytes, then `write_block` uses 2,064 | 32 + max(3,088, 2,064) = 3,120 bytes |
| `flush_entry` | 16 | `write_block` uses 2,064 bytes | 16 + 2,064 = 2,080 bytes |
| `variable_entry` | 16 fixed plus an input-sized array | None | The frame report alone gives no upper bound. Linking with only this evidence fails. |

**Nesting.** Include every permitted same-stack re-entry and the maximum nested exception or interrupt work that can overlap the interrupted code. Include context saves and any platform or firmware work on that stack. Prove separate kernel and interrupt stack bounds independently under [07 K3](07-microkernel-and-hal.md#k3--memory-and-authority).

**Developer builds.** Include the monitor’s normal and panic entries and all work through the [explicit handoff](06-base-languages.md#c6--recursion-and-assembly). The evidence format must distinguish the terminal `go` transfer from a missing indirect target. How to verify that distinction remains open. Consumer builds contain neither the transfer nor the monitor.

**Failure.** Fail the link on incomplete entry coverage, an unresolved transfer, an unverified frame or nesting limit, arithmetic overflow or checker exhaustion. Identify the affected entry and the first unproved step where known. Never substitute a default stack size, a partial frame report or observed usage for missing evidence.

[Arm’s linker](https://support.arm.com/documentation/dui0803/l/armlink-Command-line-Options/--callgraph----no-callgraph?lang=en) reports call-chain stack use and gaps. [GCC’s stack usage reports](https://gcc.gnu.org/onlinedocs/gcc-14.1.0/gnat_ugn/Static-Stack-Usage-Analysis.html) distinguish fixed frames, bounded dynamic frames and dynamic frames with only a partial size.

### Explicit stack budgets

Every stack in a restricted build must have an explicit, positive budget in bytes supplied as a build input. Cover privileged startup, bootstrap, kernel and separate handler stacks, threads of selected critical Executive services and any other explicitly selected critical programs. A shared entry stub must cover the most demanding permitted target. Every simultaneous instance needs its own allocation.

**At link time.** Compare the complete proven bound to the declared budget **before page rounding**. An exact fit passes. A missing, zero or unrepresentable budget, an unknown bound or a bound above budget must fail the link and preserve the previous output. Never enlarge the budget automatically. Report the entry, limiting path, required bytes and declared budget. When a larger allocation would be needed, show the extra pages per instance.

**At image creation.** Round the approved budget up to whole target pages with checked arithmetic. Reject overflow. For the initial user thread, write the size to both [04 A2 stack fields](04-execution-abi.md#initial-stack-size). For additional threads in restricted builds, generate a size constant bound to each worker entry and check that its creation site uses the matching value. Supply boot and kernel stack sizes to the code that reserves them. The [04 A5 guard page](04-execution-abi.md#stack-allocation-and-guard-pages) is outside every usable allocation.

**At launch.** The Executive validates the allocation request and charges the stack. It needs neither the build records nor a runtime check on each call. A caller-supplied size conveys no authority to exceed a job’s guarantee. Programs outside the proof requirement, including unselected Executive services, choose a size without a proof. The same allocation limits, guard pages and fault handling apply to them.

For example, a worker has a 4,096-byte budget on a machine with 4 KiB pages. A change raises its proven requirement from 3,840 to 4,144 bytes. The link fails by 48 bytes. Raising the budget to 4,144 would charge one more page per worker. Four such workers would need another 16 KiB of committed capacity, all resident if those stacks must stay in RAM.

## N4 · Choosing the bootstrap compiler

The working direction is a new compiler informed by existing implementations. Give a TinyCC adaptation and the new compiler one engineer-week each for the first comparison before committing to either architecture. Use the same target, sources, required diagnostics and available memory under [06 C7](06-base-languages.md#c7--enforcement-and-compiler-selection).

The [TinyCC study](../../research/native-compiler.md) describes the trial and host measurements. Both candidates may use recursive descent, callbacks and a heap. Compare their ability to emit assembly, enforce restricted builds and compile their own sources. Start with a privileged routine, a parser and hand-written assembly. Measure the compiler before the DOS shell exists. Revisit the comparison with the example command and an Executive service as those components become available. Record any changes required to meet P1 and the measurements that justified them.

| Evidence | Record for each candidate |
| --- | --- |
| Language | C23 facilities implemented, support for any required Objective-C inputs, gaps, target choices, implementation limits and required inputs blocked by each gap. Apply [ADR 0002](../adr/0002-restricted-c.md) before proposing any new source restriction. |
| Tools and outputs | Compiler and checker sizes, emitted code and data, linked runtime helpers, intermediate bytes written and read, and peak scratch space. |
| Workstation | Peak RAM use, outstanding commitments, reserved swap, peak swap use and paging traffic at each stage, including any overlap between processes. Record elapsed time, editor response and cancellation under load. |
| Independence | Which tools, libraries, generated inputs and checks each generation rebuilt locally. Identify every remaining dependency on an earlier generation or another machine. |

## N5 · Proving independence

Run both [02 P1 workloads](02-reference-machine.md#p1--two-workloads-to-demonstrate) on the Stage 1 system. The [later assembly of the desktop](../future-goals.md) is a separate demonstration. Keep the editor and DOS prompt responsive during an ordinary build. The full system rebuild may close other programs to recover their workspace.

1. Use a developer installation with the network device absent. Keep the retired Stage 0 platform unavailable throughout P1. From the DOS prompt, use the installed Stage 1 native tools and local sources to rebuild the disk loader, boot I/O and libraries, HAL, kernel, required drivers and services, DOS environment and every tool needed to repeat the build. Include the full-screen editor, C23 and Objective-C23 language tools, generators, pager, any swap setup tools used by the run, headers, runtime support, checkers and image tooling.
2. Boot the rebuilt disk through its named EFI option without host intervention. Verify the running loader, kernel, storage driver and any active pager identities. Make the original tools, runtime archives and previous intermediate outputs unavailable to the next build.
3. Use the replacement tools to perform a clean second rebuild and boot its result. Exercise the required diagnostics in both generations, including rejection of invalid core inputs and successful translation of recursive userland code. Run the rebuilt editor. Report C23 and Objective-C23 coverage separately from success on these inputs. Verify that the next development build needs nothing from the retired Stage 0 environment.

**One-shot loader test.** During each developer rebuild, write the candidate alongside the working loader in a separate vendor subdirectory. Verify it from disk. Register a distinct active `Boot####` option outside `BootOrder`, then set [`BootNext`](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#boot-manager-programming) to that number. Preserve the complete working boot set, its ordinary option and the default-file fallback. A successful one-shot test still needs an explicit decision to become the new default. The candidate must run from the guest disk. Check the actual loader identity and path even if the machine reaches a working prompt.

Firmware consumes `BootNext` before transferring control. [The Q35 experiment](../../research/small-uefi.md#trying-a-replacement-once) covers both a missing file and an interrupted replacement. Following a crash the machine may need a reset. A return to the ordinary loader is a successful recovery and a failed candidate test. Keep [05 B2–B4](05-boot-policy.md#b2--stage-and-arm-one-trial) responsible for the system and state pair. No ordinary distribution update needs to replace the loader or set `BootNext`.

**Bootstrap verification data.** Compare against an independent expectation. One proposed fixture embeds the generation and expected digest in the corresponding test build, separate from the test extent. Record the namespace, block address, length, fresh buffer, actual NVMe command and completion, and comparison result under the running driver’s build identity. Fail on stale bytes, a missing request or a result supplied by the loader or cache. This test adds no distribution build or release boot requirement.

**Retain evidence for all three boots.** For the starting system and each newly booted generation, retain the selected firmware option, resolved image path, loader, kernel and driver build identities, controller, namespace, disk, installation and requester identities, firmware retirement evidence, fresh queue ownership, active DMA restrictions and the first known-block comparison. Match every result to the boot that produced it. Demonstrate permitted and forbidden DMA with disposable test buffers and record the fault and unchanged destination on denial. Record continuous protection through the rebuilds. A timeout or discovery of an IOMMU alone proves nothing. Apply [P1](02-reference-machine.md#p1--two-workloads-to-demonstrate) even if the starting release has an exception available.

Repeat the interactive workload and rebuild sequence under the [P1 swap-off comparison](02-reference-machine.md#p1--two-workloads-to-demonstrate). If either runs out of memory, record where it stopped and verify that the last working outputs survived. Preserve the successful run’s results separately.

Building a local image grants no distribution authority and cannot convert an installation to developer status under [03 T2](03-installation-trust.md#t2--release-and-developer-status).

## Acceptance cases

Apply the restricted profile to the call-graph and stack-proof fixtures unless a case explicitly requests ordinary C.

| Case | Exercise | Required observation |
| --- | --- | --- |
| 09-A · N1–N2 | Build the saved command with all optional memory denied. Continue typing, inspect the job at the prompt and run the result. | The command uses the saved input. The editor retains unsaved text. Report peak RAM, scratch space and input response. |
| 09-B · N1, N3 | Cancel the build before publication, then repeat with the checker out of workspace. | The previous executable still runs. No draft becomes visible. Derived grants expire when the job ends. |
| 09-C · N2–N3 | Link the example with an incompatible ABI, a missing assembly target description and a cycle in separate runs. Then leave the cyclic member unselected and supply a valid definition. | Identify each failure before publication, including the path for the cycle. The valid selection links and runs without the archive present. |
| 09-D · N3–N4 | Compile `sum_bytes` as ordinary C and in a restricted build with each candidate. Repeat at every supported optimization level. | The ordinary build accepts the source. The restricted build diagnoses the self-call even if optimization would remove it. Record an implementation gap if a candidate cannot perform the test. |
| 09-E · N4–N5 | Run both offline builds from clean work areas. Repeat mandatory negative cases in each generation. | Both generations build and boot within the limit. The second uses only replacement tools. Report any missing language features and actual dependencies. |
| 09-F · N1–N3 | Exit the compiler after saving assembly. Assemble that revision, archive a callee and link with the compiler absent. Inspect the object, archive member and executable. | The assembler needs no compiler memory. Call records survive archiving and reach the checker. The executable contains no `.mdcall` section. |
| 09-G · N2–N3 | Use the same symbol indexes in two objects with opposite call directions. Remove the reverse branch but keep its source declaration. Then try a declared leaf, a missing record and an undeclared call in separate runs. | Report the cycle through the selected member even without the reverse instruction. Accept a genuine leaf. Reject incomplete descriptions and undeclared transfers. |
| 09-H · N3 | Feed the example frame sizes and calls to the checker. Then replace the two calls in `copy_entry` with one dispatch site allowing either target, keeping the frame sizes fixed. | Report 3,120 bytes via `read_block` for `copy_entry` and 2,080 via `write_block` for `flush_entry` in both runs. |
| 09-I · N3 | Try the dynamic leaf first without a provable ceiling, then with a verified 512-byte total frame limit. Separately overflow a path sum. | The first and third links fail before publication. Identify the offending path. Report 512 bytes for the bounded leaf. |
| 09-J · N3 | Allow two nested interrupts at the 3,120-byte peak. Each adds 256 bytes including saved state. Repeat with a separate interrupt stack, switching before saving state. Then remove the nesting limit. | The shared bound is 3,632 bytes. Separate bounds are 3,120 and 512 bytes. Unknown nesting fails the link. |
| 09-K · N3, N5 | Understate a hand-written routine’s frame, omit a startup target and remove a selected critical Executive worker’s frame record in separate restricted builds. Repeat in both generations. | Each build fails with a diagnostic. No incomplete result replaces the working image. |
| 09-L · N3 | Link with a 3,840-byte budget and bounds of 3,840 and 3,856 bytes. Repeat with an absent budget, zero and a value that overflows page rounding. | Only the exact fit passes. The 16-byte overrun fails even though both sizes round to 4 KiB. Failed links preserve the previous executable. |
| 09-M · N2–N3 | Raise the example worker’s requirement to 4,144 bytes. After the failed link, explicitly raise its budget to 4,144. Leave the initial thread’s budget at 4,096. Then substitute the initial thread’s size at the worker creation site. | Report the path, 48-byte overrun and one extra page per worker. The approved rebuild emits 4,096 in both PE fields and 8,192 for the worker. The mismatched creation site fails the restricted build. |
| 09-N · N1, N3–N5 | Build a recursive parser as a user tool, an ordinary Executive service and a service selected for the current proof. Repeat with the replacement compiler. | Only the selected service fails the cycle check. Both generations enforce the selection. Record peak whole-machine usage in P1. |
| 09-O · N2–N3 | Reuse an ordinary library object with no call records in a restricted link. Then rebuild the library with the required checks. | The first link fails before publication. The second can succeed only with complete evidence for every selected member. |
| 09-P · N2–N3, N5 | At Stage 1 remove generated C, binaries and metadata before each clean rebuild. Rebuild the translator or front end and runtime. Compile an Objective-C23 program from original source with each generation’s tools. | Both boots run the program. The second rebuild requires no original translator, host-generated C or old runtime library. |
| 09-Q · N2–N3 | In a selected service, account for a message lookup and omit its indirect target. Restore both implementations, then exceed the budget in one. | The incomplete link fails. With complete records, the bound includes the more expensive destination even if a test calls only the cheaper one. The overrun blocks publication. |
| 09-R · N1, N4–N5 | Run the interactive build and two offline generations with a declared swap reservation. Repeat both workloads with swap disabled. | Record the same measurements for both configurations, including any incomplete comparison. Verify each generation rebuilt its own paging dependencies. P1 requires successful completion only in the acceptance configuration. |
| 09-S · N2–N3, N5 | When a required component uses IDL, remove generated bindings before each offline build. Regenerate a C inspection client and any required Objective-C proxy. Inspect their call graphs for a selected critical target. | The second generation uses the rebuilt interface compiler. The C client links alone without an Objective-C dependency. Each proof includes the generated calls. |
| 09-T · N2 | Generate the same interface from reordered declarations in two builds. Add a private method in one implementation. Try conflicting version bits and an overflowing descriptor. | Both builds agree on descriptors and operation numbers. Neither dispatches the private method. Both invalid descriptors fail generation. |
| 09-U · N3 | Lose the linker’s close reply. Have another build replace the output before lookup. Repeat with a retained receipt, an expired receipt and a different writer’s matching bytes. | Only this link’s receipt confirms its publication. Without proof, withhold success. Never launch the replacement, roll it back or publish a second time to resolve the first attempt. |
| 09-V · Stage 0 | Compile to memory. Extract the assembly over COM1 with an exact fit, then retry one byte short and interrupt a transfer. | The successful export preserves the exact bytes. Diagnostics are separate. Neither incomplete result can pass as a complete input. |
| 09-W · Stage 0 | Rebuild the three tools, withhold all seed tools and old intermediate files, and run the replacements on their own sources. Separately omit the replacement assembler. | The complete set repeats the build on target within RAM. The incomplete set reports a missing tool without falling back to the seed or relying on host processing. |
| 09-X · Stage 1 | Use the installed interface compiler to generate temporary inputs for its successor. Build the successor, then withhold the temporary files and original compiler before final generation. | Rebuild final bindings from the IDL using the replacement. A stale binding or dependence on the retired Stage 0 environment fails the test. |
| 09-Y · Stage 0 to 1 | Start with the replacement tools. Withhold one image helper, then build it locally. Boot a faulty kernel once, reset and fix it with the line editor. | Missing support stops the build. The working system boots again without host repair. The corrected developer workstation boots from the guest disk before either P1 rebuild. |
