# How much kernel state does an open need?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[04 A6](../docs/specs/04-execution-abi.md#shared-targets) and [07 K5](../docs/specs/07-microkernel-and-hal.md#shared-target-lifetime) share a target across grants to one open. An endpoint can serve many targets. The kernel routes calls, enforces each grant and tells the service when it can release an open. The file service owns the revision, cursor, sharing agreement, locks and pending edits.

## What identifies an open?

Open the same file twice. The file service assigns opaque IDs 91 and 92 within one service instance. Give the editor read and seek rights on 91. Delegate read alone to a compiler. Both calls reach the same cursor through different grants. Open 92 has its own cursor. A persistent file ID cannot distinguish these opens.

A service with issuance authority binds the ID to its endpoint when it prepares a grant. The proposed receive ABI supplies the target ID, rights and interface view in `x3` through `x5`. For inspection continuations, it tries a distinct grant identity in `x6`. Ignore any claimed authority in the payload. [seL4 endpoint badges](https://docs.sel4.systems/Tutorials/ipc.html) illustrate kernel delivery of a label associated with the invoked capability. A shared endpoint also shares queueing and scheduling effects. Test a busy open alongside unrelated interactive reads.

Use an instance-specific endpoint and a 64-bit counter for this experiment. Never reuse an ID in that instance. Refuse exhaustion and reject grants for a dead instance even if its replacement uses the same number. A restarted service must receive fresh bindings under [10 E5](../docs/specs/10-executive-and-dos.md#e5--when-a-service-fails).

## Two candidate layouts

The [C model](../scripts/measure-open-grants.c) uses ordinary AArch64 layout. Both designs keep the process-local handle, rights, flags, job and parent grant index as five 32-bit fields. The enclosing handle table identifies the process. A grant can name only one open in this model.

The [view experiment](../scripts/probe-inspection/README.md#grant-views) uses the flags word for a descriptor and mask. These sizes exclude any additional state needed to distinguish grant identities, prevent reuse and hold inspection continuations.

| Kernel storage | Direct | Shared |
| --- | --- | --- |
| Additional fields per grant | 32-bit endpoint index and 64-bit open ID | 32-bit target index |
| Total bytes per grant | 32 | 24 |
| Separate bytes per open | 0 | 16 for the open ID, endpoint index and a 32-bit reference count |
| One open with one grant | 32 bytes | 40 bytes |
| One open with two grants | 64 bytes | 64 bytes |
| One open with four grants | 128 bytes | 112 bytes |
| 4,096 independent opens with one grant each | 128 KiB | 160 KiB |

These are field sizes. Budget separately for the endpoint, handle lookup, retained revocation ancestry, synchronization, notification delivery, calls in flight and allocator overhead. In particular, [01 J2](../docs/specs/01-jobs-and-memory.md#j2--delegation) lets descendants outlive the original holder. Preserve the ancestry needed to revoke them even after releasing the original handle. The 16-byte A5 attachment describes the transfer alone.

## Who tells the service to release the lock?

The direct layout has no count. To detect the last reference it would need a scan of grants and outstanding calls or additional accounting. The shared layout can count grants and hold a reference for each call that can still touch the open. Release that reference when access actually ends. Cancellation of a waiting thread alone cannot establish this.

At zero, the shared record becomes the retirement notice. The queue belongs to the endpoint, so the endpoint word can hold the next record’s index. Keep the ID and zero count intact. This layout adds two 32-bit indices per endpoint for the queue head and tail. A backlog of 128 notices holds 2 KiB of existing records. Bound and charge those records until receipt or endpoint teardown. No new allocation is needed. Releasing the final reference must never publish a draft. The [atomic save rules](../docs/specs/08-disk-and-recovery.md#d12--atomic-saves-by-default) still require an explicit authorized decision.

## An atomic writer holds two grants

The [publication owner](../docs/specs/08-disk-and-recovery.md#open-and-transaction-lifetimes) holds the open and the sole transaction grant. In this layout the transaction adds one 24-byte grant and one 16-byte target. That gives 80 bytes for the pair, or 104 bytes with one additional reader of the same open. These figures exclude the service’s draft and lock state.

The host model keeps a helper and its read on open 91 alive while transaction 92 retires. A second run holds a delivered call on 92. Only that call delays the transaction notice. The model tests reference counts and notice order. It cannot establish the live authority check at acceptance, the surviving reader’s revision or the file service’s sharing decisions. See [07 K5](../docs/specs/07-microkernel-and-hal.md#shared-target-lifetime) and [08 D13](../docs/specs/08-disk-and-recovery.md#d13--access-sharing-and-visibility).

## What if a worker disappears?

One worker holds a delivered call on 91. A second handles the retirement of 92. Fill both ordinary queue slots. The [host model](../scripts/measure-open-grants.c) crosses four points in the call (outstanding, cancelled, final stale reply made, reply committed) with three in retirement (queued, received, lock released). Stop the service process in each of the twelve combinations under [07 K5](../docs/specs/07-microkernel-and-hal.md#worker-loss-and-service-teardown).

Check that the caller completes once, the last reference drops once, the lock releases once and no uncommitted reply grant escapes. A fresh instance uses the same local target numbers. An old reply cannot consume the new call. Only the new instance’s notices arrive. The fixture assumes access has stopped and models the lock with a flag. It exercises no device or persistent storage.

## How much does a stalled reply hold?

The [A6 output layout](../docs/specs/04-execution-abi.md#calling-a-service) puts up to 256 bytes and four 16-byte entries in one private page. On the reference machine 32 outstanding calls with distinct reply pages can keep up to 128 KiB resident, including up to 10 KiB of result storage. Unrestricted placement could touch four pages per call if both ranges crossed different page boundaries. That would keep up to 512 KiB resident. These figures count the caller’s existing pages. Count staging and handle records separately.

The [reply model](../scripts/probe-reply-mapping.c) checks every start offset for the 320-byte layout on a 4 KiB page. It tries overlapping aliases, two disjoint calls sharing a page, and loss of write access or replacement at the same address and frame before delivery, after delivery and after commitment. The fixture supplies translated ranges and the admission decision. It tests serialized outcomes. Actual page faults, concurrent mapping changes, device isolation and memory pressure need guest tests.

## Reproduce

Run from the repository root. The freestanding build checks field reuse, record sizes and the unchanged 336-byte receive record. The host build checks both orders of final release and call completion, counter exhaustion, refusal to revive a retired target, an interrupted receive and ordered delivery with every slot awaiting retirement.

```sh
set -eu
out=$(mktemp -d)
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 -Wall -Wextra -Werror -fsyntax-only scripts/measure-open-grants.c
clang -std=c23 -O2 -Wall -Wextra -Werror scripts/measure-open-grants.c -o "$out/opens"
"$out/opens"
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 -Wall -Wextra -Werror -fsyntax-only scripts/probe-reply-mapping.c
clang -std=c23 -O2 -Wall -Wextra -Werror scripts/probe-reply-mapping.c -o "$out/replies"
"$out/replies"
```

The layout and host checks passed with Apple Clang 21.0.0 on arm64 macOS. The host model serializes drops and queue operations and simulates teardown by replacing the entire instance. It does not implement concurrent access, a revocation tree, real service recovery or scheduling. Those require testing under [07 K5](../docs/specs/07-microkernel-and-hal.md#shared-target-lifetime).
