# From COPY.OBJ to a statically linked ARM64 command

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[Which standard ARM64 COFF and PE records cover a statically linked command?](https://github.com/Mega-DOS/MD-Design/issues/22) Standard COFF records cover the call, archive lookup and data references. PE base relocations cover a pointer that moves with the image. Mega-DOS still needs to specify how tools recognize its ABI and interpret restricted builds’ call evidence. [04 A1–A2](../docs/specs/04-execution-abi.md#a1--calls-between-c-and-assembly) and [09 N2–N3](../docs/specs/09-native-tools.md#n2--from-source-to-a-program-unit) set the scope.

## What the assembler emits

Apple Clang 21.0.0 assembled this probe with `clang --target=aarch64-pc-windows-msvc -c COPY.s -o COPY.OBJ`. Apple LLVM 21.0.0 `llvm-objdump -h -r -t -s COPY.OBJ` reported the following [ARM64 relocation types](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#arm64-processors). Offsets are hexadecimal within each section. The example uses zero addends.

| Site | Operand | `IMAGE_REL_ARM64_` suffix and type | Linker operation |
| --- | --- | --- | --- |
| `.text+08`, `.text+10` | `adrp x0, slot` and `adrp x1, slot` | `PAGEBASE_REL21` (4) | Encode the difference between target and instruction page numbers in 4 KiB units. |
| `.text+0c` | `add x0, x0, :lo12:slot` | `PAGEOFFSET_12A` (6) | Add the byte offset within the page. |
| `.text+14` | `ldr x1, [x1, :lo12:slot]` | `PAGEOFFSET_12L` (7) | Encode the aligned offset divided by eight for this 64-bit load. |
| `.text+18` | `bl read_block` | `BRANCH26` (3) | Encode the signed displacement from this instruction in four-byte units. |
| `.data+00` | `slot: .quad read_block` | `ADDR64` (14) | Write the preferred virtual address of the routine. |

Each [10-byte relocation](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#coff-relocations-object-only) gives the site, zero-based symbol index and type. The probe’s [symbol table](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#coff-symbol-table) contained `copy` at 8, `slot` at 9 and undefined external `read_block` at 10. Auxiliary records occupy slots. The ten-byte name uses the string table.

[LLVM 20.1.8’s COFF writer](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.8/llvm/lib/Target/AArch64/MCTargetDesc/AArch64WinCOFFObjectWriter.cpp#L101-L143) and [LLD](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.8/lld/COFF/Chunks.cpp#L218-L316) explain the encodings. One discrepancy concerns `ADR`. Microsoft describes `REL21` as 12 bits. LLVM emits it for a 21-bit immediate and LLD processes 21 bits. The probe uses `ADRP` and leaves `ADR`, nonzero addends and out-of-range branches untested.

## Which member contributes

The [first archive index](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#first-linker-member) pairs each name with a big-endian 32-bit member-header offset. The [second](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#second-linker-member) uses sorted names, little-endian 16-bit one-based indexes and a little-endian 32-bit offset table. Both members are named `/`. For one definition of `read_block`, either lookup leads to `IO.LIB(READ.OBJ)`. Its definition satisfies both the branch and the pointer. Index requirements, inconsistent directories, duplicate definitions and extraction order need a Mega-DOS contract. [A2](../docs/specs/04-execution-abi.md#a2--object-files-static-libraries-and-program-units) leaves import libraries, implicit directives and COMDAT selection outside the proposed bootstrap subset.

For a restricted build, [N3](../docs/specs/09-native-tools.md#proposed-assembler-directives-and-coff-records) proposes `.mdcall` with [`IMAGE_SCN_LNK_INFO` and `IMAGE_SCN_LNK_REMOVE`](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-flags). In the probe, `.section .mdcall,"in"` followed by `.symidx copy` and `.symidx read_block` stored 8 and 10 with no relocations. Those numbers belong to this object alone. The flags allow build-only information. The Mega-DOS contract still needs to define versioning, identifiers for optimized-away calls, leaf versus missing evidence and validation of selected members. Diagnostic edges alone must never select a member. This pair tests storage only.

## What survives into COPY.EXE

Suppose the [PE32+](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#optional-header-image-only) preferred base is `0x400000`, `read_block` has relative virtual address (RVA) `0x1200` and `slot` has RVA `0x3018`. The linker writes `0x401200` into the slot. For a rebasable image, [LLD maps ARM64 ADDR64 to DIR64](https://github.com/llvm/llvm-project/blob/llvmorg-20.1.8/lld/COFF/Chunks.cpp#L493-L505). A [base relocation block](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#base-relocation-block) can encode page RVA `0x3000`, block size 12, word `0xA018` (type 10, offset `0x018`) and zero padding. At base `0x500000` the loader adds `0x100000` to the pointer at `0x503018`, giving `0x501200`. All the instruction displacements above survive that page-aligned move unchanged. The input COFF relocations stay out of the image.

[UEFI 2.11 §2.1.1](https://uefi.org/specs/UEFI/2.11/02_Overview.html#uefi-images) assigns AArch64 machine `0xAA64` and EFI application subsystem 10 to the disk loader. Firmware applies needed fix-ups before its EFI entry. [A2–A3](../docs/specs/04-execution-abi.md#a3--disk-loader-entry-and-kernel-entry) separately describe a fixed physical kernel and user commands at virtual addresses. The arithmetic above assumes no particular Mega-DOS placement policy.

## Compatibility check still open

[Arm AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst) describes both LP64 and LLP64. Clang’s `-dM -E -x c /dev/null` reported eight-byte pointers on both targets, with four-byte `long` on `aarch64-pc-windows-msvc` and eight-byte `long` on `aarch64-none-elf`. The [machine field](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#machine-types) cannot establish A1’s LP64, register rules or entry contract. ABI identification and rejection of mismatches remain open.

A cross-tool check could exchange objects and archives with LLVM, compare selected members and disassembled targets, then inspect [`llvm-readobj --coff-basereloc`](https://llvm.org/docs/CommandGuide/llvm-readobj.html#pe-coff-specific-options) and apply the example delta independently. Test wrong-ABI input and missing restricted evidence separately. Only the object and width probes ran here. Archive selection, image linking, loading and the Mega-DOS checks remain unverified.
