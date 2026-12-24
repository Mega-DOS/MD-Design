# From a file to swap and back

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**All 1,485 interruption outcomes passed.** The important case in [#7](https://github.com/Mega-DOS/MD-Design/issues/7) occurs when both retained checkpoints already report zero references. The publication displacing the last owner still has to finish. The [experiment](../scripts/model-block-reuse.py) found 90 such interruption points across the two layouts, 45 on the way into swap and 45 on the way back. It also found 45 points where the new VM reservation was readable but could not yet authorize paging.

Run from MD-Design with Python 3 and a temporary directory that supports sparse 16 TiB files. Both scripts use assertions.

```sh
python3 -B scripts/model-block-reuse.py
python3 -B scripts/model-pin-budget.py
```

## One block, two retained generations

Start with occupied rings at generation 40. Use the existing [depth-first allocator and reader model](depth-first-reclamation.md), a small set of one-block files and a checkpoint extension with six 64-bit root addresses. Write distinct 4 KiB payloads at real image offsets. The tracked block is 245,760 on the 1 GiB image and 4,294,950,912 on the 16 TiB image.

| Publication | What the test checks |
| --- | --- |
| 40–43 | A viewer opens revision 7. A writer publishes 8 on another block. Deleting the snapshot moves the old root into the queue. A deferred record keeps the old block live for the viewer. On a cold restart at durable 43, a new reader of 8 cannot take the slot owed to 7. |
| 44 | Try cleanup with the viewer open, then after close with a read outstanding. Both attempts fail without writes. Complete the read against the old bytes and publish the final drop. The previous checkpoint still owns the block. |
| 45 | Rotate without changing the counts. Both retained generations report zero. Finish every checkpoint copy before allowing reuse. |
| 46 | Assign the block to the VM reservation. Wait for every copy again. Write and read back a distinctive page through the pager. |
| 47 | Restore a sibling using its saved root from 40. Verify the active paging grant can still read its page. Reopen the image without writer state. The bytes survive, while the slot starts invalid. Write a second page using the new grant. Reject both reads and writes using the old grant. |
| 48–49 | With no remaining commitments or transfers, retire the grant and publish an explicit release. Wait for the last protecting checkpoint to rotate out. |
| 50 | Write a nine-byte ordinary file to the same block with zero padding. Check the payload and every remaining byte after reopening. |

## Interrupting publication

For each 4 KiB write, keep the old page, substitute a new prefix ending at each of the seven interior 512-byte boundaries, or keep the entire new page. Include payloads, allocator banks, selectors, checkpoint copies and separate writes to the live paging slot. Each trial starts from the uninterrupted prefix of the same history.

Reopen read-only without repair. Select from the rings, decode both retained checkpoints and reconstruct the expected direct counts from their roots, queued work and deferred records. Compare those counts against the actual allocator pages and check reachable payloads. Separately check the selection and permissions against the planned sequence and write position. A torn first checkpoint copy leaves the history uncertain and prevents mutation. A complete first copy can win selection while other copies are pending.

| Sparse geometry | Publication outcomes | Paging outcomes | Total | Failures |
| --- | ---: | ---: | ---: | ---: |
| 1 GiB, three checkpoint copies | 720 | 18 | 738 | 0 |
| 16 TiB, four checkpoint copies | 729 | 18 | 747 | 0 |

| Conditions observed within those outcomes | 1 GiB | 16 TiB |
| --- | ---: | ---: |
| Latest count zero, predecessor still owns the block | 54 | 72 |
| Both counts zero during incomplete publication 45 | 18 | 27 |
| Reservation selected during incomplete publication 46 | 18 | 27 |
| Both counts zero during incomplete publication 49 | 18 | 27 |
| Torn first checkpoint copy, mutation refused | 70 | 70 |

**Negative controls.** In separate runs, change one decision at a time in memory. Ignore the predecessor, permit reuse before the last checkpoint copy, permit paging before the last copy, or let a stale grant read the new boot’s valid page. The assertions caught all four changes on each geometry. These eight deliberately failing runs are excluded from the table.

The numbers count tested write positions. Some yield identical bytes. They give no estimate of device failure rates. The same small workload runs at both geometries. The model uses ordered persistence, a simulated transfer fence, host checksums, synthetic roots and a one-slot pager. It does not run the guest, exercise actual DMA, test controller reordering, prove secure erasure or populate a 16 TiB filesystem. The [full-tree estimates](depth-first-reclamation.md) address scale separately.

## Sizing runtime budgets

The [admission model](../scripts/model-pin-budget.py) takes the smaller of the available RAM capacity and available deferred records after protecting essential work. For this arithmetic comparison, give the pool 1/256 of RAM, charge 64 bytes per pin and protect 64 pins. Keep the earlier illustrative per-job ceiling of one eighth of total slots, always subject to the ordinary limit. Compare 1,024 available records with a ceiling of 2³⁰ records. Allocate accounting entries on demand. These hypothetical values illustrate sensitivity to capacity. Selecting defaults requires measurements on the guest.

| Modeled RAM | Ordinary pins with 1,024 records | Ordinary pins with ample records |
| --- | ---: | ---: |
| 16 MiB | 960 | 960 |
| 1 GiB | 960 | 65,472 |
| 16 GiB | 960 | 1,048,512 |
| 1 TiB | 960 | 67,108,800 |
| 4 TiB | 960 | 268,435,392 |

The fixed record pool limits every larger machine to 960 ordinary pins. Raising that limit also requires space for the durable deferred records. A larger RAM budget cannot change the representable range of a volume’s stored counts.

**Reference counts.** The sparse fixture uses 16-bit counts. Separate arithmetic checks try 16, 32 and 64 bits. Two increments of the same nearly full counter cause the whole batch to fail with unrelated owners intact. A prior drop makes both increments fit. Underflow also fails. The final encoding remains open.

**Deletion at capacity.** The arithmetic test protects eight blocks including temporary workspace. A snapshot retains all old data. Deleting the live name costs two permanent directory copies and one queue entry. Eight or nine free blocks are insufficient. Ten blocks with no queue entry also fail admission. With ten blocks and a queue entry the name can disappear while the snapshot survives and all eight protected blocks remain. The actual minimum depends on the format and supported tree depths.
