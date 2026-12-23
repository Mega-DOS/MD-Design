# Is 1 MiB a typical flash write or discard unit?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Keep 1 MiB as a candidate for batching contiguous writes.** Neither source below establishes how common that size is across shipping devices. Neither justifies requiring every small file to occupy 1 MiB. This is a source review. No hardware was measured.

## What the host can learn

- **SD cards.** SD Status exposes an allocation unit through `AU_SIZE`. The [SD Association’s Physical Layer Simplified Specification 6.00, tables 4-47 and 4-48](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver6.00.pdf#page=124) lists sizes from 16 KB to 64 MB, including 1 MB, with capacity-dependent limits. Zero means undefined. The table describes allocation for speed-class operations. It gives no guarantee that one allocation unit corresponds to a NAND erase block or a minimum write.
- **Block devices.** The [Linux block device ABI](https://docs.kernel.org/admin-guide/abi-stable.html) separates logical block size, preferred minimum and optimal I/O sizes, discard granularity, discard alignment and maximum discard length. A driver can expose distinct values for each. Treat write preferences as performance hints. Check discard support and limits independently.

## Proposed fallback experiment

When hints are missing, keep small allocations and compare unbatched writes with 64 KiB, 1 MiB and 4 MiB batches on disposable media. Include a device-specific batch size where reported. Replay identical small-file edits and large sequential copies at the same fill level, with the same flush points. Measure throughput, 99th-percentile flush latency, host bytes written and unused allocated space. Verify live files after reopening.

Repeat with discard enabled only where supported. Send only confirmed free ranges, trimming inward for alignment and splitting at the reported limit. Skip discard when constraints are unknown. Keep 1 MiB as a default only if repeated trials show a benefit without delaying interactive saves. Host write counts alone cannot establish NAND wear.
