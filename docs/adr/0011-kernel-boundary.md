# Keep waiting in the kernel and machine state in the port

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** Keep the [privileged core](../specs/13-kernel-and-ports.md#where-behavior-belongs) small enough to enforce authority, isolate work and make progress with services down. Put exact event data and policy with the source. A coalesced notification and a deadline can wake a thread without a kernel object for every kind of signal, pipe or timer. This requires careful registration and rechecking by consumers.

A CPU port owns the saved frame and the checks needed to restore it safely. Common code owns permission to resume. A second architecture makes the distinction testable. We pay for two builds, two firmware setups and separate evidence now to catch assumptions while they are still small.

**Scope change to [ADR 0006](0006-first-reference-machine.md).** Bring the first AArch64 UEFI [serial checkpoint](../specs/13-kernel-and-ports.md#two-uefi-demonstrations) forward. Keep x86-64 Q35 as the first workstation and the only required Stage 0 self-hosting target. A full Arm port remains future work.
