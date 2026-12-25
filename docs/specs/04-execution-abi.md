# 04 · Execution ABI

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Draft for review** · Requires [01 Jobs and memory](01-jobs-and-memory.md) and [02 Reference machine](02-reference-machine.md) · Informs 06, 07, 08 and 09

The loader hands one physical image to the kernel. The assembler starts with a private address space and two file grants. This specification traces how the machine gets from the first boundary to the second.

**Must** identifies an invariant. The file formats and extensions in A2 are settled. The v1 layouts, values and limits are proposals. [ADR 0006](../adr/0006-first-reference-machine.md) selects x86-64 first. The general native calling convention, trap registers and user entry stubs are open. [A3](#a3--disk-loader-entry-and-kernel-entry) fixes the kernel entry separately. A v1 producer and consumer must agree on them. [05 Boot policy](05-boot-policy.md) decides which image can run. The [glossary](../../GLOSSARY.md) defines the shared terms.

## A1 · Calls between C and assembly

Keep little-endian LP64 as the proposed native model on x86-64. A byte is 8 bits. See [serialized bit order](12-streams-and-pipes.md#byte-operations) for the convention within a byte. C `int` is 32 bits. `long`, pointers and `size_t` are 64 bits. Shared records use explicitly sized unsigned fields. Keep compiler-specific layouts, bit fields and native pointers out of serialized records.

| Boundary | Proposed rule |
| --- | --- |
| Public C function | Fixed prototype, integer and pointer arguments, scalar results or caller-provided output buffers. Specify argument registers, spill order and aggregate returns before linking independent tools. |
| Assembly helper | Document clobbers, preserve the native callee-saved set, align the stack for each call and keep no live data below the stack pointer. Account for return addresses, padding and outgoing arguments. |
| Floating-point and vector state | Keep the initial public interfaces integer-only. Preserve all enabled user state across a thread switch or deny access until restored. Include any state used implicitly by generated code. |
| Other language runtimes | Export a C entry point. Keep object ownership, unwinding and runtime metadata on the originating side. Translate failures into explicit status values. |

Use the [UEFI x64 calling convention](https://uefi.org/specs/UEFI/2.11/02_Overview.html#x64-platforms) at firmware boundaries. Test the adapter separately from ordinary C calls and kernel entry. A future Arm binding can use [AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst) without changing the records.

A pointer passed within one process borrows the stated byte range until return. A callee that queues work must copy the data or acquire an explicit longer-lived grant before returning. A pointer from one process has no meaning in another.

## A2 · Object files, static libraries and program units

Mega-DOS uses the [PE/COFF formats](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format) for the following stages of a build.

| Extension | Format | Role |
| --- | --- | --- |
| `.OBJ` | Relocatable COFF object | The compiler or assembler emits sections, symbols and link-time relocations. |
| `.LIB` | Static COFF archive | The librarian indexes `.OBJ` members by symbol. The linker selects the members needed by the program. |
| `.EXE` | PE32+ image | The linker emits one serialized Mega-DOS program unit. |

For example, the linker can resolve a call from `COPY.OBJ` to a routine in `IO.LIB` and produce `COPY.EXE`. It resolves the COFF symbol references at link time and emits only the image base relocations needed at load time. The command runs without either build input. Renaming an object or archive to `.EXE` cannot make it executable.

**Compatibility boundary.** A1 governs data widths and calling conventions. An AMD64 COFF machine tag alone cannot establish ABI compatibility. Reuse standard encodings where they serve Mega-DOS. Omit unused features and give any Mega-DOS extension an explicit identifier and version so tools can reject unsupported requirements. Preserve the meaning of standard fields.

**Proposed bootstrap subset.** Start with ordinary sections, symbol and string tables, AMD64 relocations and indexed static archives. Read selected members within a bounded workspace. Leave import libraries, implicit linker directives, COMDAT selection and Windows debugging records outside the initial requirements. Diagnose unsupported features that affect the link, including the archive member and relocation site where applicable.

**The loadable unit.** A native program unit has a manifest and typed streams for code, immutable data, writable data, relocations and its own resources. Flattening that unit produces a single [PE32+ image](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format). A self-contained command can run from that stream alone. An application can own multiple units and shared resources. Its [ZIP representation](../adr/0001-program-units-and-applications.md) belongs to application interchange.

**Minimum for self-hosting.** The only file types the base system needs to understand are executable units and text files. Basic properties are optional. The proposed first implementation stores each linked unit directly as a PE32+ stream and uses plain text for sources, headers and build instructions. The filesystem handles `.OBJ` and `.LIB` as ordinary byte streams. Only the build tools interpret their contents.

At Stage 0 the tools can exchange the same byte streams through memory or files and need only the formats their own build uses. Both Stage 1 offline builds must work without extended properties, a type registry, ZIP, a general serialization service or a filesystem that can split a unit into named streams. At Stage 1 the native toolchain must also produce every executable required for the next boot, including the platform loader.

**Proposed x86-64 loader.** Derive one bounded description of the image from the PE headers and section table. Later, a native unit manifest can supply that same description directly. The same validation and mapping rules apply to both forms.

- Check architecture, ABI, entry point, image size, section count, bounds and alignment before mapping. For each region distinguish initialized bytes, memory extent and permissions. [PE file alignment](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-table-section-headers) can round the raw size above the virtual size. Exclude padding, zero the uninitialized tail and clear unused bytes on exposed pages.
- Statically link the bootstrap units. Reject unsupported directories or fix-ups that affect loading, unresolved imports, overlapping mapped pages, writable executable aliases and entry points outside aligned, initialized executable code. Reject out-of-range relocations before applying them. Keep the firmware loader’s relocation requirements separate from the fixed placement of the first kernel.
- Link the kernel for a physical address reserved by the machine profile. Reject placement conflicts. User units link at virtual addresses in separate address spaces. Two drivers may use identical virtual addresses with distinct private backing pages.

06 defines source restrictions. [09 Native tools](09-native-tools.md) will specify the supported COFF records, AMD64 relocation set, archive lookup and ABI compatibility checks. For restricted builds, its call graph checks must cover selected library members, assembly and immutable dispatch tables. Dynamic linking, plug-ins and application packaging are outside the bootstrap demonstration.

### Initial stack size

For [restricted builds](06-base-languages.md#c1--what-the-bootstrap-must-build), the linker checks the explicit stack budget under [09 N3](09-native-tools.md#explicit-stack-budgets). Programs outside the proof requirement, including unselected Executive services and the native tools, supply a stack allocation size without a static proof. Both use the same launch interface. The call graph and proof stay in the build.

For a Mega-DOS user program, round the initial thread’s requested size up to a whole target page. Write that same byte count into both [PE32+ optional header fields](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#optional-header-windows-specific-fields-image-only), `SizeOfStackReserve` at offset 72 and `SizeOfStackCommit` at offset 80. Both are little-endian `u64` values relative to the optional header. A native unit manifest supplies the same size. Exclude the guard page.

The loader must reject truncated fields, zero, unequal or unaligned sizes, and any size that cannot be represented or mapped safely with its guard. A user module selected during boot carries the validated size in its A4 startup recipe so it can start after the loader retires. A5 uses this size for the initial thread only.

## A3 · Disk loader entry and kernel entry

The first Mega-DOS instruction belongs to a platform adapter. On x64 UEFI, emit the disk loader as a PE32+ [EFI application](https://uefi.org/specs/UEFI/2.11/02_Overview.html) with machine `0x8664` and subsystem `10`. Use the installed [named boot option](02-reference-machine.md#m2--x86-64-reference-configuration). The [removable-media default](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html#removable-media-boot-behavior) is `EFI/BOOT/BOOTX64.EFI`. Accept the [EFI image handle and system table](https://uefi.org/specs/UEFI/2.11/04_EFI_System_Table.html#efi-image-entry-point) through `EFIAPI`. A native adapter documents its reset state and source of hardware information. Both supply the loader with a memory map, hardware description, boot I/O and the ability to finish that I/O. An adapter unable to persist an attempt must report that limitation to 05.

**Boot source.** Record `BootCurrent` when present and the actual [loaded image device and path](https://uefi.org/specs/UEFI/2.11/09_Protocols_EFI_Loaded_Image.html#efi-loaded-image-protocol). Resolve the device handle before leaving boot services. Copy the relevant device path, controller and namespace evidence, GPT disk GUID, ESP partition number and unique partition GUID into bounded handoff data alongside the selected installation identity. Keep the values needed to match the disk independently of firmware handles. A boot option number provides context only. Recovery may have a different source from the installation it inspects.

Finish policy selection and all boot storage operations before retiring platform services. On UEFI, obtain the current memory map and call [ExitBootServices](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html#efi-boot-services-exitbootservices). If the map key is stale, refresh the map and retry within a fixed bound using only permitted services. Recheck placement. On exhaustion stop or reset. Never branch on a failed exit. A successful exit allows trusted startup code to take control. Keep potentially reachable memory reserved until the HAL has contained inherited device access under [07 K2](07-microkernel-and-hal.md#k2--from-handoff-to-the-first-independent-read).

**Early stacks.** Check the loader’s entry budget against the platform’s stack contract. The loader must reserve the kernel’s separately budgeted bootstrap stack in the A4 physical map before handoff. Neither stack depends on the Executive reading a user program header. The link checks apply even before installing our page tables. Guard pages take effect only once Mega-DOS controls the active mappings.

**x86-64 kernel entry.** Keep paging active in 64-bit mode on one bootstrap CPU. [UEFI supplies initial mappings](https://uefi.org/specs/UEFI/2.11/02_Overview.html#x64-platforms). Reserve all live page tables, exception state and stacks until replaced. Apply [02 M4](02-reference-machine.md#m4--from-disk-loader-to-independent-operation) to firmware device queues and buffers before releasing any boot services memory. Keep fault handling available through the change of mappings.

- Enter at ring 0 in long mode with maskable interrupts disabled and the direction flag clear. Use the following x64 call sequence on the dedicated bootstrap stack. Align the stack to 16 bytes before the call and provide 32 bytes of home space. Pass the physical directory address in `RCX` and its exact byte length in `RDX`. No other register conveys a boot fact. The entry must never return.
- Identity-map the kernel entry, handoff pages and bootstrap stack. Keep live transfer code, translation tables and exception state reachable until replaced. The kernel can build the rest of its mappings from the physical inventory.
- The kernel must install its exception vectors and protected mappings before enabling interrupts or starting user code. Check the directory before using it to free memory or issue grants. Stop or reset on failure. A reset after a recorded trial consumes that attempt.
- Retire loader memory only after the last reference and outstanding transfer end. Keep the bootstrap stack reserved through the stack switch. No peripheral driver retains a firmware callback.

## A4 · Handoff directory

### Bootstrap handoff

The [single linked Q35 image](https://github.com/Mega-DOS/MD-Core/blob/e46a9f7040a20d675a0869a3505f91d42da279e1/boot/README.md) can use private `QMD0` v2 internally. End that exception when the first startup process is loaded **or** the first independently built kernel is tried, whichever comes first. A later `run` or a built-in driver probe alone does not start the service chain.

**One entry.** The disk loader and [monitor go](07-microkernel-and-hal.md#placing-and-starting-a-replacement) use the same image checks, placement rules, fresh `MDBH` directory, A3 machine state and kernel entry. Identify every loaded module and its live extents. Use the same format even if one EFI file contains the whole set. A raw address experiment can ignore the directory.

On a warm transfer build the map from current ownership. Reserve the old execution path until the last instruction that needs it. Carry forward verified boot-source facts and still valid platform data, including the ACPI root and optional display description. Never pass an obsolete free list, a firmware handle or a live grant. Boot services have already ended. Reevaluate device state. Origin is diagnostic. A monitor transfer cannot select an installed pair, start or confirm a trial, or count as a disk boot.

**Proposed v1 encodings.** The selection rules apply independently of the final numbers. [Startup recipes](https://github.com/Mega-DOS/MD-Design/issues/13) still need a byte layout and validation fixtures.

| Selected path | Required modules | Monitor |
| --- | --- | --- |
| Installed or recovery, 1–4 | One kernel and one initial process, plus selected modules | Only an explicitly armed developer boot may enter. Developer status alone is insufficient. Consumer images omit it. |
| Temporary kernel only, 5 | Exactly one kernel with its built-in monitor | Always armed |
| Temporary with startup modules, 6 | One kernel, one initial process and the other required modules | Always armed |

Select the profile before checking inventory. Missing or malformed modules fail that selection. Never infer path 5 from missing data. Paths 5 and 6 have no installation, policy generation, installed image, checkpoint or attempt references. Set those fields and the selection reason to zero. Keep the developer installation flag clear on these temporary paths. Describe the actual loaded modules separately. Every user module needs a valid recipe, even in the temporary package.

### Directory layout

**Common v1 header.** Both records in A4 and A5 begin on an 8-byte boundary. Bytes 0–3 are the four ASCII magic bytes in order. Bytes 4–5 hold version 1, 6–7 the fixed header size, 8–11 the entire record size in bytes and 12–15 zero. All numbers are little-endian. Limit each record to 65,536 bytes. Reject unknown versions, flags, nonzero reserved fields, truncation, trailing bytes or a mismatch with the supplied record length. Check each count against remaining bytes before multiplication.

**Boot header `MDBH`, 96 bytes.** Installation, image, checkpoint and attempt references are opaque numbers. A reference conveys no authority. Physical addresses use the suffix `_pa`.

| Byte offset | Fields in order | Meaning |
| --- | --- | --- |
| 16, 20 | `u32 region_count, module_count` | Region table follows the header. Module table follows the regions. |
| 24, 26, 28 | `u16 path, flags` and `u32 reason` | Path 1 accepted pair, 2 trial, 3 recovery, 4 local developer image, 5–6 [bootstrap](#bootstrap-handoff). Bits 0–4 report developer installation, reduced protection, armed independent watchdog, armed monitor and monitor origin respectively. Only paths 5–6 may report monitor origin. |
| 32, 40 | `u64 installation, policy_generation` | Current installation and accepted trust policy. |
| 48, 56, 64 | `u64 image, checkpoint, attempt` | Selected image and matching state. Recovery identifies its own image and has checkpoint zero. Only a trial carries a nonzero attempt. |
| 72, 80, 88 | `u64 platform_pa, platform_bytes, watchdog_deadline` | Bounded platform description and absolute timer deadline in platform ticks, zero if unarmed. |

Reason 0 means normal selection, 1 interrupted trial, 2 rejected candidate, 3 unavailable boot record, 4 no permitted pair, 5 failed recovery copy and 6 attempt write failed. Record the immediate cause in the header. Additional diagnostic history belongs to the boot log. Path 4 requires the developer flag. A developer installation keeps its flag even when running ordinary binaries.

| Table | 32-byte entry in field order | Validation |
| --- | --- | --- |
| Region | `u64 physical, bytes, virtual`, `u32 owner`, `u16 kind, rights` | Nonempty whole pages in physical order, disjoint across all banks. Cover every RAM frame once. Exclude device registers. |
| Module | `u32 id, role`, `u64 entry, recipe_pa, recipe_bytes` | Unique nonzero image-local ID. Role 1 kernel, 2 initial process, 3 driver, 4 service. Check the selected path’s inventory above. |

Region kinds are 1 free, 2 reserved, 3 loader workspace, 4 bootstrap stack, 5 handoff data and 6 module segment. Only segments carry a nonzero owner and a virtual address for that owner. Rights bits 0–2 mean read, write and execute. For other kinds set owner, virtual and rights to zero. Require exactly one bootstrap stack. Check each module’s entry point against its own executable segment. The kernel’s initial virtual address equals its physical address.

Place the directory, platform description and startup recipes wholly inside reserved handoff data, in disjoint ranges. Identify the description format explicitly. Include the copied A3 boot source, the module build identities and any validated [display information](02-reference-machine.md#first-local-display) in the versioned platform description. Associate identities with the image-local module IDs. On the PC capture the [ACPI root](https://uefi.org/specs/UEFI/2.11/04_EFI_System_Table.html) and reserve the external tables still needed. Validate each extent and checksum before use. Copying the root alone does not preserve those tables. A future port may pass a device tree. The description encoding remains open. A recipe records the allowed device bindings, resources and initial connections for a user component selected by the bootstrap inventory or under 05. The kernel entry uses a zero recipe address and length. 07 defines how the initial process redeems these descriptions for restricted grants. Device discovery alone must confer no access.

**Early display.** Before leaving boot services, copy the active [UEFI graphics mode](https://uefi.org/specs/UEFI/2.11/12_Protocols_Console_Support.html#efi-graphics-output-protocol) into the platform description. Record the framebuffer physical base and byte extent, visible width and height, pixels per scan line, pixel format and any required channel masks. Pass values independent of firmware pointers. Represent an absent or unusable linear framebuffer explicitly. This adds no field to the fixed `MDBH` header. The HAL validates the description and establishes a bounded mapping under [02 M2](02-reference-machine.md#first-local-display).

**Encoding example for 04-D.** Eight regions and four modules require `96 + 8 × 32 + 4 × 32 = 480` bytes for the directory alone. Charge backing frames, recipes, platform data and page tables separately where they occupy distinct RAM. Use these synthetic values to compare encoders. They do not describe a bootable release.

- Use 4 KiB frames starting at `0x40000000`. The first seven regions occupy one frame each, in order — reserved, handoff data, stack, kernel, initial process, storage driver and file service. The eighth region contains the remaining 32,761 free frames. This contiguous fixture deliberately omits the real PC memory holes.
- Module IDs and roles are both 1, 2, 3 and 4 respectively. Each module has a single read-execute segment with its entry at the start. Use the physical address for the kernel and `0x10000` in each user address space.
- Put the directory at the start of the handoff frame. A placeholder for platform data occupies 128 bytes at offset `0x200` in that frame. Each user module has a 16-byte recipe at offsets `0x300`, `0x310` and `0x320` respectively.
- Use trial path 2, installation 1, policy 3, image 2, checkpoint 8 and attempt 41. Set flags, reason and deadline to zero.

## A5 · Program launch

After admission, create a private address space and install only the explicitly granted handles. Validate the complete record before making the process runnable. On failure unwind the partial launch and its new charges. Enter unprivileged code with a private aligned stack, a pointer to the read-only launch record in that process and its length. Clear unused general registers. Initialize or disable all other user-visible state. No loader addresses, parent handles or stale stack contents may leak. The startup stub calls C and exits through A6. The record remains valid until process exit.

### Stack allocation and guard pages

The Executive takes the initial stack size from A2. For an additional thread, the creation request supplies an entry point and an explicit page-rounded size. Restricted builds use the linker-generated constant for that entry. Other programs can choose their worker stack sizes. No per-thread table or stack analysis is required at launch. The job guarantee in `MDLP` is unchanged.

Before the thread runs, validate its entry point, positive whole-page size and address range, including room for the guard. Allocate the entire usable stack and charge it once against the job’s available guarantee under [01 J5](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). If the allocation or guard cannot be provided, fail creation and unwind the new charges. Never shrink the allocation to make a thread fit. Keep the stack until the thread has stopped.

Where Mega-DOS controls the active page tables, each downward-growing stack must have one unmapped virtual page immediately below its usable range. Keep that page unavailable for other mappings for the lifetime of the stack. It consumes no backing frame. Account for any page-table storage separately. A guard access takes the [07 K4 fault path](07-microkernel-and-hal.md#waits-and-faults) without growing the stack. A large adjustment can skip the guard entirely, so restricted builds still require the link check.

### Launch record

**Launch header `MDLP`, 48 bytes.** Offsets 16 and 24 hold the [resident minimum and approved committed maximum](01-jobs-and-memory.md#j5--admission-and-ordinary-allocation) as two `u64` values in bytes for the entire job at launch. Check both against the admitted job. Offsets 32 and 36 hold `u32` grant and argument counts. Offset 40 holds a reserved zero `u64`. A later increase changes the live job guarantee. A launch record is a snapshot.

1. Each 16-byte grant entry contains four `u32` fields in order — role, local handle, rights and flags. Initial stream roles are 1 input, 2 output and 3 diagnostics. Rights bits 0 and 1 allow read and write. The flags encode delegation and the interface view below. 10 assigns additional roles and type-specific rights. Reject unrecognized combinations.
2. Each argument follows as a `u32` byte length and that many UTF-8 bytes, without embedded NUL or a terminator. Pad each argument with zeros to a multiple of four bytes. Supply no implicit arguments or environment.
3. A handle is a nonzero 32-bit identifier resolved against the recipient’s live grants. Never reuse a retired value in the same process. Exhaustion must fail cleanly. Bound storage by the number of live grants. Treat the delivered rights and view as a local description. Editing that copy cannot change the grant. Recheck the live grant, scope and lifetime on every operation.

**Stage 0.** The [machine monitor’s `run` operation](07-microkernel-and-hal.md#running-tools-from-memory) uses this same `MDLP` record. A role can refer to a stream backed by a monitor buffer before any file service exists. The monitor resolves the name and installs a grant for that stream. The program receives a process-local handle.

**Private object kinds.** Assign explicit numbers as the microkernel adds kinds. Zero is invalid and one identifies a monitor buffer internally. Keep these numbers out of launch records, persistent data and the Executive type registry. A kind confers no authority.

**Standard streams.** Accept each [standard role](12-streams-and-pipes.md#standard-roles) at most once. All three are optional. Use an opaque reference to the granted stream. The role selects its purpose independently of the local handle, any library descriptor and the IDL view. Apply [per-destination results](12-streams-and-pipes.md#independent-results) before handing a result to another tool. See [live pipes](12-streams-and-pipes.md#live-pipes) for concurrent producers and consumers.

**Proposed flags layout.** Bit 0 permits delegation. Bits 1–7 must be zero. Bits 8–15 identify an agreed, versioned [IDL descriptor](10-executive-and-dos.md#local-interface-discovery) and bits 16–31 select optional interface versions in it. Reserve descriptor zero and an empty mask for grants without service interfaces. Reject unknown encodings and unrepresentable views. Never truncate a view or reinterpret it by changing the role.

For the examples, descriptor 1 requires Inspectable v1. Its first four optional bits designate Readable v1, Readable v2, Seekable v1 and Writable v1 in that order. This allocation tests whether the existing word suffices. Measure the real contracts before fixing its widths.

**Assembler example.** A build requests 4–10 MiB and receives 7 MiB. Give the compiler a separate handle for launching the assembler in the same job. The compiler submits two grants with the launch request, one input and one output without onward delegation. The launch service installs them directly in the child. With no text arguments the assembler receives 80 bytes. Example grant entries are `(1, 11, 1, 0x00010100)` and `(2, 12, 2, 0x00080100)`. The assembler shares the same 7 MiB commitment. It can still use 11 after compiler exit. Cancelling the job expires both grants, including any derived mappings in surviving services. The output grant in this example permits writes alone. It cannot publish an atomic draft.

## A6 · Service calls and buffer lifetime

A service may implement operations in C23 or Objective-C23. The [interface contract](10-executive-and-dos.md#proposed-interface-contracts) uses the same handles, operations and bounded data in either case. Keep object pointers, selectors, class layouts, ownership conventions and exceptions within the process.

**A call must support up to four grants in the request and up to four in the reply, independently.** The caller chooses how many reply grants it will accept, including zero. A successful exchange delivers the reply bytes and all returned grants together. A transport failure delivers neither. A handle number in message bytes carries no authority. Request delivery and reply publication are separate atomic events. Losing a reply cannot undo work already performed by the service.

### Shared targets

**A service grant must name a shared target.** A target binds one service endpoint instance to an opaque ID for one live object. The kernel obtains the target, effective rights and immutable interface view from the invoked grant. The caller supplies its handle and operation as before. It cannot select another target by copying an ID into the request. Keep the ID out of the A5 transfer record. Two grants to the same target can have different views, rights, lifetimes and delegation rules.

The service assigns an ID when issuing the first grant. In the proposed v1 layout use increasing nonzero 64-bit IDs per endpoint instance. Reject reuse and exhaustion. Delegation refers to the same target. Two independent opens of one file have different targets. A persistent file ID cannot identify an open.

For an [atomic writable open](08-disk-and-recovery.md#d12--atomic-saves-by-default), return the open and its transaction as two grants to distinct targets in the same reply. Only the open can be delegable. Budget two of the four reply slots. A read-only open still needs one. No partial pair may escape on failure.

**Proposed receive results.** Extend [07 K5](07-microkernel-and-hal.md#shared-target-lifetime) with kernel-supplied results outside the caller-controlled bytes. The receiving service knows the endpoint from its receive handle. The named results below specify order and meaning. Their x86-64 register or memory placement is open. Zero-extend 32-bit results. Preserve the user stack pointer and all registers designated as preserved by the trap ABI.

| Receive outcome | Status | Reply handle | Capacity | Target | Rights | View | Grant identity | 336-byte record |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Call | 0 | Nonzero reply handle | Reply grant capacity | Target ID | Effective rights | View | Grant identity | Request and attachments |
| Last reference | 0 | 0 | 0 | Retiring target ID | 0 | 0 | 0 | All zero |
| Failure | Status | 0 | 0 | 0 | 0 | 0 | 0 | Unchanged |

In this proposal the view carries `flags & 0xffffff00` from the invoked grant. Two grants can have identical views. To bind [inspection pages](10-executive-and-dos.md#inspection-and-info) to the original grant, try a server-only opaque 64-bit identity in the last result. Keep it stable for that grant and distinct within the endpoint instance while a stale continuation could refer to it. It confers no authority. Measure its storage separately before fixing the representation.

A successful receive with no reply handle is a kernel retirement notice. It grants no authority, consumes no grant slot and takes no reply. Only the kernel can produce that result. An ordinary message containing the same bytes still arrives with a reply handle. Receipt transfers cleanup to the service instance under [07 K5](07-microkernel-and-hal.md#worker-loss-and-service-teardown).

### Calling a service

**Proposed synchronous trap.** Selector 0 exits with a 32-bit code and never returns. Selector 1 makes a call. A6 specifies ten ordered input values in addition to the selector. Zero-extend all 32-bit inputs. The [x86 entry study](../../research/x86-protection.md) compares entry instructions. Specify the binding, clobbers and return checks together. If a binding uses a memory descriptor, snapshot and validate it before using any address from it.

| Input positions | Call input |
| --- | --- |
| 0, 1 | Local handle and service operation, both 32-bit |
| 2, 3 | Request address in the caller and byte length |
| 4, 5 | Reply address in the caller and byte capacity |
| 6, 7 | Address of outgoing request grants in A5 format and entry count |
| 8, 9 | Address of writable reply grant entries in A5 format and capacity in entries |

Limit request and reply to 256 bytes each, excluding attachments. Each grant vector occupies 16 bytes per entry, at most 64 bytes in each direction. A zero length, count or capacity uses address zero.

**One reply page per call.** All nonempty inline outputs, including the full capacity for incoming grants, must fit in one private writable page of the caller. Either range may be empty. If both are empty, the call needs no reply page. Supply the two addresses separately. They need not be adjacent. The caller keeps these bytes private to the waiting call until return, including against access by sibling threads. Bulk data still uses explicit shared regions.

Check address arithmetic and the entire requested capacities before delivery. Reject any byte shared by the two outputs or by an input and an output, including through distinct virtual addresses that name the same backing bytes. Adjacent ranges are valid. A second user mapping of the output page, shared backing or device access would defeat its privacy. Resolve a private copy-on-write mapping before use and preserve that privacy for the call. Disjoint ranges in the same private mapping may coexist.

**Proposed library layout.** On the 4 KiB reference machine, aligning the start to 512 bytes leaves room for 256 reply bytes followed by four 16-byte grant entries even at the last such offset in a page. The [layout and cancellation probe](../../scripts/probe-reply-mapping.c) checks the 320-byte example. No dedicated page, fixed offset or 512-byte alignment is required by the ABI.

Return 6 for invalid ranges and 5 for insufficient reservation capacity before dispatch. Snapshot inputs and protect the output mapping under [07 K5](07-microkernel-and-hal.md#keeping-the-reply-page-stable). Removal of an admitted mapping cancels the affected call with 7 before delivery or 8 after delivery unless publication has already won.

**In either direction**, the kernel resolves each source handle in the sender, validates authority and publishes all attachments together with fresh recipient-local handles. Populate each delivered A5 entry from the resulting protected grant, including at launch. Delegation keeps its descriptor and may clear optional bits. Reject the whole transfer if any entry widens the view or changes the descriptor. Preserve or narrow rights, scope, delegation and lifetime under [01 J2](01-jobs-and-memory.md#j2--delegation). For launch, install the request grants directly in the child. The launcher never acquires a transferable copy. The original caller receives any reply grants. [07 K5](07-microkernel-and-hal.md#k5--calls-delivery-and-replies) defines how a service returns a new grant and how cancellation competes with publication.

**Call result.** Return status, reply byte count and returned grant count in that order. Both counts are zero on transport failure. Write only the returned entries in sender order. Apply the same stack and register preservation rules as on receive. The caller treats condition flags as unspecified. A service refusal can be a successful exchange with an error in the payload and no grants. On a valid exchange, hidden and unknown service operations give the same [service result](10-executive-and-dos.md#local-interface-discovery). Codes 2 and 4 below concern the transport operation and authority to perform it.

The kernel must finish or abandon access to all caller buffers before returning. On failure after delivery, report that the operation may have taken effect. Never retry a write automatically. A queued operation needs its own copy or grant. For bulk data use a bounded shared region and check `offset ≤ size` and `length ≤ size − offset` before access. J4 in 01 governs revocation and outstanding DMA.

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 1, 2 | Malformed input or unsupported version/operation, respectively |
| 3, 4 | Absent or expired handle, or insufficient rights, respectively |
| 5, 6 | Capacity unavailable, or invalid memory range, respectively |
| 7, 8 | Cancelled before delivery, or outcome uncertain after delivery, respectively |

## Earlier AArch64 proposal

Retain the [original Arm binding](https://github.com/Mega-DOS/MD-Design/blob/fa7ffe482e4b0db1eb65d33e9dbf15e9b6c21323/docs/specs/04-execution-abi.md) for a future port. It used AAPCS64 for C, a privileged EL1 kernel and EL0 processes. The loader and user entry stubs passed their respective record address and length in `x0` and `x1`.

The proposed `svc #0` used `x8` for the selector, `x0–x7` and `x9–x10` for the ten call inputs, and `x0–x2` for the results. Receive returned all seven values in `x0–x6`. The stack pointer and the registers above the last result were preserved. This illustrates one binding of A6 and places no register requirement on x86-64.

## Acceptance cases

| Case | Exercise | Required observation |
| --- | --- | --- |
| 04-A · A1–A2 | Check the x86-64 data model, including `static_assert(sizeof(size_t) == 8);`. Call assembly from C with nine integer arguments and call back into a distinct C helper. Check preserved registers, stack alignment and object relocations. | Both directions agree. An unsupported relocation names its input and fails the link. |
| 04-B · A2 | Load two drivers at the same virtual address. Test a valid padded PE section, then a truncated section, an executable alias of writable data and an entry in zero-fill. | Private backing differs. File padding stays outside the logical section. Each malformed image fails before execution. |
| 04-C · A3–A4 | Retire boot services and start the storage driver. Try a stale map key, overlapping frames, invalid counts and an unsupported header version separately. | Refresh a stale map within bounds. Reject unsafe handoffs. A valid boot reads a known block without loader I/O. |
| 04-D · A4–A5 | Encode the two examples independently in C and assembly. Truncate a record, set a role to an unknown value and set a reserved byte on separate runs. | Sizes are 480 and 80 bytes. Producers agree byte for byte. Invalid variants grant no access. |
| 04-E · A5–A6 | Run the assembler example. In a second run supply a test channel to a separate process. Send 11 as plain data, try onward delegation, then cancel during a call. | No new authority by copying. Delegation fails. Cancellation distinguishes undelivered work from uncertain completion. |
| 04-F · A1, A6 | Queue a borrowed buffer, return, overwrite the source and expire a separate shared grant during I/O. | Queued work uses a copy or a live grant. Expired access stops. Physical pages stay charged until device access ends. |
| 04-G · A2–A3 | Repeat both offline builds from 02 using only single-stream executable and text support. Omit optional properties and all package services. | A command copied as bytes still runs with explicit grants. The rebuilt disk loader starts the replacement system. |
| 04-H · A1–A2 | Link `COPY.OBJ` against `IO.LIB` containing one required member and one unrelated member. Run `COPY.EXE` with neither input present. Repeat the link with an unsupported relocation in the required member. | The link map includes only the required archive member. The command runs independently. The failed link identifies the member and fix-up without replacing the working executable. |
| 04-I · A2, A4–A5 | On the reference machine with 4 KiB pages, launch a user module with both stack fields set to 4,096. Repeat via a startup recipe. Try zero, unequal, unaligned and truncated fields separately. | Both valid launches give the initial thread one usable page. Malformed sizes fail before execution. |
| 04-J · A2, A5 | Start two workers requesting 8 KiB each alongside a 4 KiB initial thread. Repeat with only 4 KiB remaining for the second worker. | The three stacks use 20 KiB of backing plus three unmapped guard pages. In the second run, creation fails without changing existing stacks or charges. |
| 04-K · A3–A5 | Inspect the bootstrap stack before switching to kernel mappings. With protected mappings active, attempt to map the guard beneath a user stack, then write one byte below its usable range. | The physical bootstrap stack fits its budget without relying on a guard. The live guard stays unmapped. The write faults and adds no stack pages. |
| 04-L · A5–A6 | Exchange 256 bytes and four grants each way. Repeat with space for four reply grants and only one returned. Send a handle number in a payload with both grant counts zero. | The first call returns (0, 256, 4). Each vector uses at most 64 bytes. Only one output entry changes on the second call. The last exchange transfers no authority. |
| 04-M · A6 | Request five reply slots, alias the reply bytes and grant vector, then try four valid slots with only three handles available. | Reject the invalid layouts. The capacity shortage returns (5, 0, 0). No request reaches the service or changes either output. |
| 04-N · A5–A6 | Deliver requests through two differently authorized grants to one target and a grant to another target on the same endpoint. Put the other ID and stronger rights in the payload. | The first two receives report the same ID with their respective rights. The third has a different ID. Request bytes cannot choose either result. |
| 04-O · A6 | Send an empty request, receive a last-reference notice, then fail a receive. Inspect the results and the record each time. | Only the notice succeeds with a zero reply handle. It delivers the retiring ID and a zeroed record. Failure leaves the record untouched. |
| 04-P · A6 | Request an atomic writable open with one reply slot, then two. Try to use the open to commit and to delegate the transaction. | The first request yields neither grant and retains no lock or name reservation. The second delivers both together. Only the transaction authorizes commit and it cannot be delegated. |
| 04-Q · A5–A6 | Launch with two equal-rights grants to target 91. Repeat by request and reply. Use descriptor 1 with masks 1 and 6. Copy the second entry into ordinary request bytes on the first call. | Each delivered entry carries its own view. The receives agree on target and rights, report views 0x00010100 and 0x00060100 respectively and distinguish the two grant identities. Forged bytes change none of these results. |
| 04-R · A6 | Terminate the service handling a call with attachments before delivery, after delivery and after reply commitment. | The receiver sees either the entire request with its grants or nothing. The caller gets status 7, 8 or the committed result respectively. Only the last case changes its reply buffers. |
| 04-S · A6 | Place both outputs exactly at the end of a private page. Try bytes alone, grants alone, neither, a one-byte spill, two separate pages and two aliases of the same bytes. Include an alias between input and output. | The valid layouts use at most one pin. Zero output capacity needs none. Invalid ranges return (6, 0, 0) before dispatch with no writes or new handles. |
| 04-T · A3–A4 | Enter the same kernel from disk and from the monitor with different reserved pages. Compare the entry trace, module identities and two maps. | One decoder and entry work in both cases. Each map covers its own live ranges. Only disk entry uses firmware services before transfer. |
| 04-U · A4 | Boot path 5 deliberately. Omit the initial process on paths 1–4 and 6, and omit a driver recipe on path 6. | Only the deliberate kernel-only image reaches the monitor. Invalid inputs cannot downgrade into a working bootstrap. |

06 defines the C types and permitted declarations. 07 specifies service receive and reply operations, blocked threads, startup recipes and teardown. 08 defines persistent formats separately. 10 assigns service operations and defines how larger launches are prepared within bounded storage.
