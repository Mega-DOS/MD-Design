# Can one SSD fault take out several metadata copies?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Yes. How often it defeats a second or third copy on a consumer SSD up to 8 TiB remains unknown.** The [metadata model](metadata-redundancy.md) counts distinct 4 KiB locations. To estimate the benefit of a third copy, we need to know how often two copies of the *same* page fail before repair while the third remains usable. None of the studies below measures that event.

## What recurred in production

| Study | Observation | What the count means |
|---|---|---|
| [Schroeder, Lagisetty and Merchant, Google, FAST 2016, §§3 and 5.6, Fig. 7](https://files.usenix.org/s3fs-public/cdn/fast16-papers-schroeder.pdf#page=11) | About 2% of random drive-months had an uncorrectable read. The figure rose to nearly 30% for months immediately following one with such an error on that drive. | The ten SLC, MLC and eMLC models counted errors beyond the drive’s correction capability during both host reads and internal garbage collection. A repeat month gives no address or timing within the month. |
| [Meza et al., Facebook, SIGMETRICS 2015, §§2–3, Fig. 3](https://people.inf.ethz.ch/omutlu/pub/flash-memory-failures-in-the-field-at-facebook_sigmetrics15.pdf#page=5) | In one two-week comparison, 99.8% of drives reporting an error in week one reported one in week two. | These PCIe MLC drives counted errors the **host could still correct**. The denominator is the drives affected in week one. The study gives no count of distinct unreadable host blocks in that comparison. |
| [Lu et al., Alibaba, ATC 2022, §§2–3 and 4.3](https://www.usenix.org/system/files/atc22-lu.pdf#page=4) | Over a million enterprise NVMe SSDs, including 3D TLC models. The study reports cumulative media error counters and correlated failures within nodes and racks. | Its correlation statistic counts sets of drive failures in a time window relative to failures of that model. One failure can enter several sets. The addresses of affected pages within one SSD are outside that analysis. |

[Google’s monthly analysis, §5.1](https://files.usenix.org/s3fs-public/cdn/fast16-papers-schroeder.pdf#page=9) found no evidence that more reads predicted more uncorrectable errors in that fleet. Multiplying an uncorrectable bit error rate by the bits in a full-volume read cannot tell us which pages fail together. Squaring or cubing a page error probability would assume independence between copies.

## What a power cut can damage

[Zheng et al., FAST 2013, Tables 3–5 and §§5.3–5.6](https://www.usenix.org/system/files/conference/fast13/fast13-final80.pdf#page=9) cut power under load over 3,000 times across 15 SSDs from ten 2009–2012 models, with unequal exposure. They used direct synchronous writes and checked that the kernel issued flushes. Thirteen drives showed at least one anomaly. This fraction counts tested drives, with no estimate of the chance per outage on current NVMe hardware.

* Three drives produced 72 torn 4 KiB writes across 441 trials. A tear within a page counts as one damaged location.
* Two drives showed hundreds of write-order violations per cut. The checker detected missing or misordered writes. Its counts cannot identify how many distinct copies of one page were affected.
* After eight cuts, one 256 GB drive hung on access to a contiguous range covering 30.5% of its records. The authors suspected internal metadata damage. Another drive became undetectable after 136 cuts.

## Implication for Mega-DOS

Separate logical addresses can put copies outside one short damaged range. [Samsung’s description of conventional SSD placement](https://semiconductor.samsung.com/news-events/tech-blog/a-brief-history-of-data-placement-technologies/) explains how the controller remaps writes. Logical distance cannot guarantee separate NAND erase blocks or dies. Treat the [three-copy result](triple-checkpoints.md) as protection against two lost locations, with no numerical reliability multiplier. Test whole-range loss, stale writes across a publication and an unavailable drive separately.

To measure the missing rate, record all publication and repair intervals on identified consumer models and firmware. Check every replica against an off-device record of acknowledged generations. For each incident, count distinct copies lost per page before repair, deduplicating retries. Report two-copy losses with a usable third separately from loss of all copies and whole-drive failures. Keep deliberate power cuts separate from ordinary field exposure.
