# MD-Design

Design documentation for [Mega-DOS](https://mega-dos.dev/). Browse the [specifications and architecture decisions](https://mega-dos.dev/design/) on the project website.

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

## What we are building

| Stage | What counts |
| --- | --- |
| [0 · Self-hosting tools](docs/first-run-review.md#what-counts-as-a-first-run) | Use a serial monitor on the HAL and microkernel. Read and write files. Replace the C compiler, assembler and linker. Use them to [build and boot the first workstation](docs/specs/09-native-tools.md#building-the-first-workstation) on Mega-DOS. |
| [1 · Self-hosting DOS](docs/specs/02-reference-machine.md#from-the-bootstrap-system-to-stage-1) | Work at a protected prompt, edit, build and run programs. Rebuild and boot the whole base system twice offline. Continue development here without Stage 0. |
| [2 · Complete text system](docs/future-goals.md#stage-2--complete-text-system) | Improve the shell and utilities. Add the installer, object browsers and a reusable TUI library. |
| [3 · First windows](docs/future-goals.md#stage-3--first-windows) | Open several independent prompts using a basic GUI library and a minimal window manager. |
| [4 · Full window system](docs/future-goals.md#stage-4--full-window-system) | Finish the GUI and windowing facilities. Plan desktop services. |
| [5 · Basic desktop](docs/future-goals.md#stage-5--basic-desktop) | Assemble a usable desktop on the window system. |

[Wayfinder](https://github.com/Mega-DOS/MD-Design/issues/1) ends at the Stage 1 handoff on the 128 MiB x86-64 reference machine. **Stages 2–5 are provisional.** Release trust, updates and recovery apply to the software a distribution ships, whether the user works at a prompt or in a desktop.

## Draft specifications

Start with [the glossary](GLOSSARY.md) and the three foundations, 01–03. The execution ABI and boot policy can then be reviewed in parallel. They meet when the loader hands the selected image to the microkernel.

See the [current implementation review](docs/first-run-review.md#where-we-stand) for measured results, open tickets and the next boot test. The [first-run design review](docs/first-run-review.md#what-counts-as-a-first-run) traces the path from the serial monitor through both self-hosting tests. Settle the interfaces that must survive the bootstrap now and implement only what the current tools need.

| Draft | Question it answers | Informs |
| --- | --- | --- |
| [01 · Jobs and memory](docs/specs/01-jobs-and-memory.md) | What must a build be able to allocate, share and revoke? | 04 Execution ABI |
| [02 · Reference machine](docs/specs/02-reference-machine.md) | What must fit and what must the hardware enforce? | 04 Execution ABI and 05 Boot policy |
| [03 · Installation trust](docs/specs/03-installation-trust.md) | Which software may this installation boot, update and recover? | 05 Boot policy |
| [04 · Execution ABI](docs/specs/04-execution-abi.md) | How do the loader, microkernel and programs exchange control, data and grants? | 06 Base languages, 07 Microkernel and HAL, 08 Disk and recovery |
| [05 · Boot policy](docs/specs/05-boot-policy.md) | Which image gets control after a normal boot, failed trial or interrupted repair? | 07 Microkernel and HAL, 08 Disk and recovery |
| [06 · Base languages](docs/specs/06-base-languages.md) | Where do C23, Objective-C23 and assembly belong, and which builds require stack proofs? | [09 Native tools](docs/specs/09-native-tools.md) |
| [07 · Microkernel and HAL](docs/specs/07-microkernel-and-hal.md) | How does the kernel start isolated services, enforce grants and decide when a driver fault requires a system stop? | [10 Executive and DOS](docs/specs/10-executive-and-dos.md) |
| [08 · Disk and recovery](docs/specs/08-disk-and-recovery.md) | What must the loader and filesystem preserve across saves, updates and recovery? | [09 Native tools](docs/specs/09-native-tools.md) and [10 Executive and DOS](docs/specs/10-executive-and-dos.md) |
| [09 · Native tools](docs/specs/09-native-tools.md) | How can the workstation build and check its own system and tools within 128 MiB? | [P1 Self-hosting](docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) |
| [10 · Executive and DOS](docs/specs/10-executive-and-dos.md) | How do Executive services, a replaceable shell and everyday tools make a usable personal system? | [P1 Self-hosting](docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) |
| [11 · Datasets and RAM volumes](docs/specs/11-datasets.md) | Which file operations do the first tools need and which dataset features can wait? | [The fog](docs/future-goals.md#the-fog) |
| [12 · Streams and pipes](docs/specs/12-streams-and-pipes.md) | Can the linker use the object if the compiler loses its log? How do aliases and live pipes behave? | [09 Native tools](docs/specs/09-native-tools.md) and [10 Executive and DOS](docs/specs/10-executive-and-dos.md) |
| [13 · Kernel mechanisms and machine ports](docs/specs/13-kernel-and-ports.md) | Who owns a wakeup, a safe return to a process and the evidence from each UEFI boot? | [02 Reference machine](docs/specs/02-reference-machine.md) and [07 Microkernel and HAL](docs/specs/07-microkernel-and-hal.md) |

The acceptance cases describe work to verify. Track design decisions in [MD-Design issues](https://github.com/Mega-DOS/MD-Design/issues) and implementation work in [MD-Core issues](https://github.com/Mega-DOS/MD-Core/issues). Link measured results back to the corresponding decision. Specification numbers identify documents independently of issue numbers.

## Design research

- [Fedora and FreeBSD updates](research/release-updates.md) compares how each project tests a release and delivers changes to installed systems.
- [File records and snapshots](research/filesystem-formats.md) compares APFS, Btrfs and NTFS. The [plain file experiment](research/plain-file-costs.md) measures how attribute packing and inline contents affect a proposed layout.
- [AArch64 checksum options](research/filesystem-formats.md#aarch64-checksum-options) compares scalar CRCs on 4 KiB blocks and measures code size for the Cortex-A53.
- [What do four x86 rings buy Mega-DOS?](research/x86-protection.md) tests page and I/O permissions at each ring and examines the remaining controls for drivers and IPC.
- [Can the Stage 0 monitor detect a serial BREAK?](research/serial-break.md) tests both QEMU input paths and the return to a busy ring 3 loop with a [reproducible probe](scripts/probe-uefi/serial-break.py) under the [MIT License](scripts/LICENSE).
- [Small 64-bit UEFI machines](research/small-uefi.md) measures disk boot and loader memory on QEMU Q35 and Arm virt, with a repeatable probe for each.
- The [QEMU Arm virt storage review](research/virt-storage.md) compares DMA isolation on the PCI and MMIO paths and proposes a first-read experiment.
- [Scheduling priorities](research/scheduling-priorities.md) compares Linux, Windows, macOS and QNX for interactive work, audio and window composition.
- [C coding guides](research/restricted-c-guides.md) examines candidate restrictions for the core and ways to measure memory use in userland.
- [TinyCC or a new native C compiler?](research/native-compiler.md) compares porting effort, host self-compilation, language probes and call cycles.
- The [ARM64 COFF and PE study](research/arm64-coff.md) traces a statically linked command from assembler output through archive lookup and image relocation.
- [Objective-C runtime](research/objc-runtime.md) compares fixed dispatch tables, manual ownership and ARC on AArch64, including two experiments with iterative destruction.
- [Inspection without Foundation](scripts/probe-base/README.md) checks one shared header with a C23 client and an Objective-C service.
- [Kernel state for open files](research/open-grants.md) compares two grant layouts and tests when the file service can release an open.
- [Swift inspection experiment](scripts/probe-inspection/README.md) exercises the same inspection contract via C and an Objective-C proxy.
- [Opaque collection indices](scripts/probe-indices/README.md) tests an Objective-C value index and a Swift collection over variable-length records.
- [Copy-on-write experiment](scripts/probe-cow/README.md) measures payload copies across Swift and Objective-C for sparse and widespread edits.

## Architecture decisions

[0001 · Serialize program units as PE32+ and applications as ZIP](docs/adr/0001-program-units-and-applications.md) explains why the minimal system can run standalone programs before it supports application packages.

[0002 · Start with C23 and justify each restriction](docs/adr/0002-restricted-c.md) explains when a risk or measured cost warrants restricting a feature for a given target.

[0003 · Apply extra checks according to the program being built](docs/adr/0003-core-and-userland.md) explains why a compiler can use recursion while forbidding it in the microkernel.

[0004 · Keep privileged C small and admit Objective-C23 in the Executive](docs/adr/0004-executive-languages.md) adopts ARC for Executive Objective-C instances and separates language choice from stack proofs.

[0005 · The owner controls installed software](docs/adr/0005-owner-control-of-installed-software.md) limits the publisher to advising owners, withdrawing support and controlling future distribution. Installed copies remain usable.

[0006 · Start on an x86-64 PC with UEFI and NVMe](docs/adr/0006-first-reference-machine.md) sets the reference budget at 128 MiB and the stretch goal at 64 MiB.

[0007 · Let drivers exercise grants directly in hardware](docs/adr/0007-hardware-enforced-grants.md) keeps drivers in ring 3 and allows direct I/O within the authority the hardware can enforce.

[0008 · Build the first DOS workstation on Mega-DOS](docs/adr/0008-bootstrap-handoff.md) gives the disk loader and monitor a common kernel handoff and defines when the private bootstrap record expires.

[0009 · Use one native filesystem with two backing stores](docs/adr/0009-native-filesystem.md) separates a published RAM file from a durable save.

[0010 · Keep bytes, presentation and publication separate](docs/adr/0010-streams-and-presentation.md) explains independent stream outcomes and the switchable text layer.

[0011 · Keep waiting in the kernel and machine state in the port](docs/adr/0011-kernel-boundary.md) brings forward an Arm boot test while preserving Q35 as the reference machine.

## License and attribution

OpenAI Codex co-authored the draft specifications, glossary, architecture decisions, [C research notes](research/restricted-c-guides.md), [compiler study](research/native-compiler.md), [Objective-C study](research/objc-runtime.md), [agent instructions](AGENTS.md) and [GitHub issue workflow](docs/agents/issue-tracker.md).

Original design documentation and artwork are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). See [LICENSE.txt](LICENSE.txt).

Suggested attribution: “Mega-DOS design materials by Mega-DOS contributors,” with a link to [this repository](https://github.com/Mega-DOS/MD-Design) and the license. Indicate changes when sharing adaptations.

Third-party materials retain their own licenses and attribution notices.

## Storage experiments

The [disk draft](docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) compares [four checkpoint copies and doubled metadata](research/quad-checkpoints.md) with [three checkpoint copies](research/triple-checkpoints.md) and [selective metadata replication](research/metadata-redundancy.md). Both use [background scrubbing and adaptive reclamation](research/selective-scrubbing.md). See the [flash fault assessment](research/flash-replica-risk.md) for what one device can lose. Run these Python 3 host models from the repository root. The scripts use the [MIT License](scripts/LICENSE).

Compare the original two-copy checkpoint design with the three-copy baseline on sparse 1 GiB images. The scrub model also projects write counts through 8 TiB.

```sh
python3 -B scripts/model-ring-faults.py
python3 -B scripts/model-triples.py
python3 -B scripts/model-scrub.py
```

The earlier [reclamation](research/reclamation.md), [volume discovery](research/filesystem-entry-points.md) and [flash placement](research/flash-allocation.md) experiments explain the original ownership and layout choices.

```sh
python3 -B scripts/model-reclamation.py
python3 -B scripts/model_rings.py
python3 -B scripts/model-banks.py
```

These commands require a host filesystem supporting 16 TiB sparse files. The four-copy experiment also tests a 32 GiB image, rejects the wider placement on undersized partitions and [reopens both layouts without either VPB](research/quad-checkpoints.md#entry-without-either-vpb). The sparse runs move the small workload to large offsets. The large and metadata models also calculate full-image reclamation by ranges.

```sh
python3 -B scripts/model-banks.py --large
python3 -B scripts/model-large.py
python3 -B scripts/model-ring-faults.py --large
python3 -B scripts/model-triples.py --large
python3 -B scripts/model-metadata.py
python3 -B scripts/model-quads.py
```

Compare [depth-first reclamation and reader pressure](research/depth-first-reclamation.md) on sparse 1 GiB and 16 TiB images. The first command also uses a C11 compiler (`cc`) to count writes for the full 16 TiB tree. Both commands remove their scratch files on exit.

```sh
python3 -B scripts/model-depth.py
python3 -B scripts/model-pins.py
```

Follow [one file block into swap and back](research/block-reuse.md) on both sparse geometries. Interrupt each ordered write, reopen the image and check both retained generations. The experiment needs only Python 3 and the same sparse-file support.

```sh
python3 -B scripts/model-block-reuse.py
```

Repeat the sparse workload against an in-memory page map or compare [per-job pin limits and protected Executive capacity](research/depth-first-reclamation.md#protecting-essential-work).

```sh
python3 -B scripts/model-depth.py --memory
python3 -B scripts/model-pin-budget.py
```

## Logo artwork

The canonical artwork is the [horizontal logo](assets/mega-dos-logo.svg) and [square mark](assets/mega-dos-mark.svg). The [avatar SVG](assets/mega-dos-avatar.svg) adds a plum background. The [512 px PNG](assets/mega-dos-avatar.png) is for GitHub's profile picture upload.

The bars use identical dimensions and shared horizontal alignment. The SD-card inset is part of the mark. Earlier raster explorations are in [assets/concepts](assets/concepts).

Original artwork is offered under CC BY 4.0 to the extent rights exist. Credit Mega-DOS contributors, link to this repository and the license, and indicate changes when sharing adaptations.

## Regenerating assets

Run `python3 scripts/build-logos.py assets` to regenerate the SVGs. On macOS, run `swift scripts/render-svg.swift assets/mega-dos-avatar.svg assets/mega-dos-avatar.png 512 512` to regenerate the GitHub avatar.

The generator, renderer, [storage model](scripts/model-storage.py), [identifier experiment](scripts/measure-identifiers.c), [checksum experiment](scripts/measure-checksums.c), [stack experiment](scripts/measure-stack.c), [TinyCC probe](scripts/probe-tinycc.py), [Readable probe](scripts/probe-readable.m), [Objective-C probe](scripts/probe-objc-runtime.m), [C dispatch example](scripts/probe-objc-dispatch.c), [ARC measurement](scripts/measure-arc.m), [release model](scripts/probe-release.c), [C and Objective-C inspection example](scripts/probe-base/README.md), [Swift inspection example](scripts/probe-inspection/README.md), [collection index example](scripts/probe-indices/README.md) and [copy-on-write example](scripts/probe-cow/README.md) are available under the [MIT License](scripts/LICENSE).
