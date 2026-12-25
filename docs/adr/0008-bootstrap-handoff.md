# Build the first DOS workstation on Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** The [Stage 0 toolchain](../specs/09-native-tools.md#stage-0--replacing-the-tools) must be able to build its way to the first Stage 1 workstation. Otherwise a host could supply the first DOS image between two successful self-hosting tests and conceal a missing native capability. Keep host development convenient. Demonstrate [one uninterrupted native path](../specs/09-native-tools.md#building-the-first-workstation) through that gap.

## What is temporary?

Evolve the microkernel, HAL, drivers and service interfaces in place. Keep the developer monitor under [ADR 0007](0007-hardware-enforced-grants.md). Replace the disposable disk, boot component selection and packaging as the system grows. One EFI file may carry separately linked modules throughout Stage 0. The cost of changing one driver can be repacking the whole file. Each module still has its own identity, placement, grants and privilege boundary.

The private `QMD0` record belongs to the single linked experiment. Retire it at the **earlier** of loading the first startup process or testing an independently built replacement kernel. The disk loader and monitor then share image preparation and the [same kernel entry and handoff](../specs/04-execution-abi.md#bootstrap-handoff). A kernel-only bootstrap has to identify itself explicitly. A missing module must never turn a broken installed boot into an armed monitor.

## What counts as a boot?

[GO](../specs/07-microkernel-and-hal.md#placing-and-starting-a-replacement) lets the developer surrender the machine for a quick test. A firmware boot of the same kernel exercises discovery and takeover that an already running monitor cannot reproduce. Keep the [real disk boots](../specs/09-native-tools.md#n5--proving-independence) in both workstation generations. Retire Stage 0 as a build dependency when Stage 1 takes over.
