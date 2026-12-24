# Can distant copies on an SD card fail together?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Treat one card as one failure domain.** Spacing the [D14 checkpoint rings](../docs/specs/08-disk-and-recovery.md#d14--checksums-and-redundant-metadata) apart protects against a contiguous range of bad logical blocks shorter than the gap between rings. The evidence below gives no probability that two or three distant addresses will fail together on commodity cards. Do not square or cube a sector error rate to predict loss of all copies. This is a source review. We tested no cards.

## What was observed

- **Endurance.** In Matt Cole’s [whole-card write and verification tests](https://www.bahjeez.com/the-great-microsd-card-survey/), [Inland Micro Center 64 GB sample 2](https://www.bahjeez.com/the-great-microsd-card-survey/micro-center-64gb/) first showed bit errors across eight contiguous sectors (4 KiB) and later became read-only. [PNY PRO Elite Prime 64 GB sample 2](https://www.bahjeez.com/the-great-microsd-card-survey/pny-pro-elite-prime-64gb/) reported a write failure spanning 128 contiguous sectors (64 KiB). A failed request does not establish permanent loss of all 128 sectors. Cole identifies the USB reader and host software as possible contributors. These were endurance runs without controlled power cuts.
- **Power cuts.** [Idein](https://note.com/idein/n/n68a025beab51?hl=en) repeatedly cut power to six Raspberry Pi systems. Two of three using 16 GB consumer cards failed with data corruption. All three using 16 GB industrial cards still worked at the end. This measures whole systems, with unequal reboot counts and smaller cards. It cannot isolate firmware damage from filesystem damage or locate lost sectors. [embeddedTS](https://support.embeddedts.com/support/solutions/articles/22000202866-sd-card-testing) separately reports permanent card failures after timed disconnections. Its 40-card endurance sample is a different test.

## What a host can rely on

The [SD Association’s Physical Layer Simplified Specification 7.10, §§4.3.3 and 4.17](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver7.10.pdf) excludes host writes and erases from its general protection against sudden removal. With Cache enabled, power loss before or during a flush can lose host data. Starting a flush is insufficient for durable acknowledgement.

[Apacer’s CH210-MSD specification, §5.5](https://armadillo.atmark-techno.com/sites/armadillo.atmark-techno.com/files/forum/2025-11/1764137540/Apacer_Industrial_microSD_5.1_CH210-MSD_BiCS5_TLC_Spec_v1.0.pdf#page=10) describes a controller free to map each logical page to any physical page on its 16–128 GB industrial microSD cards. Distance between logical block addresses therefore cannot establish separate erase blocks. [Apacer’s older H1-SL, §1.2.5](https://www.elvac.eu/ipc/download/APACER/datasheet/MicroSDHC3.0_H1-SL_15nm_AP-MSDxxGXA-2XTM_Spec_rev1.2.pdf#page=5) specifies up to 16 sectors of in-flight data loss at power-off. That limit belongs to that product alone.

## Proposed test

Repeat the [checkpoint](triple-checkpoints.md) and [metadata](metadata-redundancy.md) workloads on disposable cards through the intended host controller. Record the exact model, revision, usable sectors, fill level and cache settings. Keep expected sector contents and acknowledged generations off-card. Cut power during writes, during flush and just after acknowledgement. Check for residual power through SD signal lines as described in [Swissbit AN2109, §3.3](https://www.swissbit.com/files/public/Documents/TechNotes/AN2109en_Power_Failure_Testing.pdf#page=4).

After each restart, read before repair. Record the damaged ranges, changes to untouched sectors, stale generations and which copies failed together. Count cards that no longer initialize separately.
