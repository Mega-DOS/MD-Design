# 12 · Streams and pipes

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

[ADR 0010](../adr/0010-streams-and-presentation.md) · [Launch record](04-execution-abi.md#launch-record) · [Monitor buffers](07-microkernel-and-hal.md#running-tools-from-memory) · [Glossary](../../GLOSSARY.md#objects-and-types)

An assembler writes its last output byte. Its log fills up. Can the linker use the object? **Yes**, if the assembler exits successfully and the object is complete. The launcher must still report the lost diagnostics, even when it has nowhere to print them.

**Stage 0** needs bounded streams, independent results and sequential tools. Supply named intermediates until live pipes earn their cost. The command examples below describe the intended interface. The developer monitor can use positional arguments and reject shared destinations. Shell syntax, concurrent jobs, enhanced formats and a network terminal are outside the first monitor.

## Standard roles

**Q68–Q71.** The native program gets opaque stream references backed by its grants. The launcher binds each role at most once, independently. These numbers identify purposes in the A5 record. A process resolves the supplied handle. Its value can differ from the role number.

| A5 role | Shell | Required operation | Example |
| --- | --- | --- | --- |
| 1 · input | `i` | Read | Source buffer |
| 2 · output | `o` | Write | Object under construction |
| 3 · diagnostics | `e` | Write | Assembler log |

A missing role is unavailable. Supply no implicit parent stream, console, permanent log or fallback to another role. A present, empty input returns EOF on a positive read. An explicit discard sink accepts bytes. A zero-length request consumes nothing and cannot establish EOF. Check authority even for a zero-length operation.

A library can wrap a reference in a C `FILE *` or offer small integer descriptors. The kernel needs no descriptor table for this convention. The IDL descriptor in A5 describes interfaces. It has no role in choosing standard input.

- **Retain locally.** Each alias keeps the same open alive, including its position and any shared wrapper state. Closing one releases that reference. Independent opens can have independent positions. Keep the underlying grant until its last local use ends, subject to revocation.
- **Delegate explicitly.** A child receives a fresh local handle only through authorized transfer. Preserve or narrow rights, interface view, scope and lifetime. A local retain never creates delegation rights, a new open or a second publication owner.
- **Retire.** A stale handle must fail even after another open. An adapter offering checked references must detect retirement. This does not make a freed C pointer safe. After revocation or service replacement, acquire a new authorized binding explicitly. Never redirect an old handle to the replacement or replay a possibly delivered write.

## Byte operations

**Q72, Q74, Q77, Q79–Q80.** A byte is an eight-bit octet. Preserve all values, including NUL, CR, LF, `0x1a` and invalid UTF-8. For a serialized bit sequence use the most significant bit first within an octet unless the format specifies otherwise. Each format specifies multibyte order separately. Prefer little-endian storage where appropriate. Keep the existing little-endian A4 and A5 layouts. Native working representation and physical transmission order are independent choices.

Return the exact count known to have transferred and a status. A short transfer is ordinary. Distinguish progress, EOF, capacity exhausted, would-block, cancellation, failure and an uncertain outcome. A bounded write can accept a prefix and report insufficient room. A fixed buffer never grows on its own. A wait for pipe space can make progress. Offer seek or replay only through an explicit capability.

A write-all helper advances by confirmed progress. Retry only a known remainder when the status permits. Stop on uncertainty and report it. Avoid spinning on zero progress. Accepted bytes can still be volatile.

**Buffering.** Basic operations are unbuffered. A library can add buffering above them. Diagnostics normally go out immediately. Output may accumulate. Aliases of one buffered wrapper share its pending bytes and errors. Serialize access to a shared destination and flush in the required order when switching wrappers. A flush failure counts against the affected transfer. Check the final flush before reporting success. Releasing a borrowed reference, flushing or exiting cannot publish a file. Only the publication owner can request a commit, including an [explicit close with save](08-disk-and-recovery.md#open-and-transaction-lifetimes).

## Independent results

**Q73, Q78–Q79.** Keep process outcome and transfer results separately. Apply the following to distinct, supplied destinations after all required writes and flushes settle. A completed zero-byte result is valid. An absent destination has no result. If service loss prevents confirmation, report the affected result as incomplete or uncertain and never certify missing bytes.

| Process outcome | Artifact `o` | Log `e` | Launcher observation |
| --- | --- | --- | --- |
| Exit 0, both transfers complete | Complete | Complete | Success |
| Exit 0, only log fails | Complete | Incomplete | Success with diagnostic loss |
| Exit 0, only artifact fails | Incomplete | Complete | Artifact unusable |
| Orderly nonzero exit, both transfers complete | Incomplete | Complete | Tool failed, log available |
| Orderly exit, both transfers fail | Incomplete | Incomplete | Both losses visible |
| Fault, forced stop or `abort` | Incomplete | Incomplete | No orderly completion |

For every other combination, require orderly exit **and** status zero **and** successful artifact transfer for `o`. Require orderly exit and successful diagnostic transfer for `e`. Latch each failure independently through suspension and continuation. Keep diagnostic loss observable in the result even if the logger disappears. A job may explicitly require a log before publishing. When the caller chooses a shared destination, it gets one mixed sequence. A launcher that requires a separate binary artifact must give it a distinct destination.

**Monitor test.** Give the producer a three-byte output and a two-byte log. Have it write three bytes to each and exit zero. Inspect the two log bytes with `exam` or export with `dump`, retaining the incomplete mark. Allow `save` and subsequent input for the object alone. Repeat with capacities reversed, an empty result, nonzero exit, BREAK followed by `cont`, then a separate run with `abort`. Partial bytes remain inspectable after safe teardown. No launcher may promote them to executable input.

## Names and redirection

**Q75–Q76, Q81, Q92.** Q92 settles the earlier case question for all native names. Compare exact spelling everywhere, including monitor commands and buffers, built-ins, options, role letters, external programs, paths and named streams. Use lowercase by default. `info.exe`, `Info.exe` and `INFO.EXE` are distinct. Preserve arguments. The first monitor uses ASCII. Defer Unicode normalization and locale rules. Existing firmware paths, protocol literals and numeric grammars retain their own spelling.

The DOS interpreter evaluates explicit redirections left to right. `<` and `>` default to `i` and `o` respectively. `>>` requests append. `e>&o` retains the current output binding. Later redirections do not retarget that reference.

| Command | Effect |
| --- | --- |
| `asm i<source o>object e>log` | Three distinct bindings. |
| `asm <source >object e>>log` | Append diagnostics to the log. |
| `report >listing e>&o` | Both writers share the listing open and position. Closing one leaves the other usable. |
| `report e>&o >listing` | Diagnostics retain the original output. Only ordinary output moves to the listing. |

In the shared listing, write `A` through `o`, release that reference, then write `B` through `e` and flush. Expect `AB` at the original open. Repeat with a failing final flush. Report the loss and withhold publication. After the last release, try the retired handle against a fresh open and expect refusal.

Reject a copy from an absent binding. Validate the plan before starting children or mutating destinations. A diagnostic-only launch can leave both other roles absent. The monitor may reject a request for two writers on one buffer before changing either binding.

## Presentation

**Q80–Q81, Q85, Q90–Q91, Q95–Q96.** Standard roles default to the library’s **Virtual Network Terminal (VNT)** behavior. A launcher or tool can select raw operation on each connection. Carry that choice with the binding, including on a pipe. Binary producers and consumers must do so for binary data, including `copy`, executable images and monitor transfers. No content sniffing. The raw stream never changes bytes.

Use UTF-8 with LF for native text. Put terminal functions and conversions such as CRLF at the chosen boundary, once per direction. Preserve partial text sequences across calls. A logical end in a text protocol can occur while transport bytes remain. Keep it distinct from physical EOF. A prompt must be able to flush without waiting for a newline. Use the same library for a local prompt and eventually a remote session. Protocol negotiation and SSH can wait.

Enhanced transport requires explicit agreement at both ends. Metadata can describe a format. An object transfer still requires authorized grants. Utilities offering richer output must also support the plain VNT text form. Refuse incompatible merged formats before starting work unless the user chooses a common representation or converter. Raw merging is an explicit choice and preserves no implicit record or origin information.

## Live pipes

**Q82–Q89.** An Executive service owns a bounded, ordered, one-way byte queue. The launcher arranges a read grant and one or more write grants. Charge storage and pending work to the sponsoring job at admission. Establish the budget before starting the group. No hidden spool, unbounded growth, seek, replay or record boundaries. Running one tool to completion with a named intermediate remains a distinct operation.

| Connection | Writers feeding the next stage’s `i` |
| --- | --- |
| `a \| b` or `a o\| b` | Only `o`. Diagnostics remain separate. |
| `a e\| b` | Only `e`. Ordinary output keeps its binding. |
| `a oe\| b` | Distinct `o` and `e` writers feed one queue. |

A merged pipe combines accepted bytes. Copying a binding does not duplicate the bytes into two sinks. Preserve order within each writer. Order between writers follows acceptance. Check that every intended edge still has a reader and a writer. Reject orphaned ends, contradictory connections and incompatible formats before launch or file mutation. For example, `a | b <other` would strand the producer.

**Open syntax detail.** One option is to connect pipes before applying each command’s explicit redirections. Keep the precedence of `a e>&o | b` open until tested. Use `a oe| b` for the unambiguous request to merge both roles.

### Backpressure and atomic writes

**Q83, Q87, Q93–Q96.** A full queue blocks a willing writer. An empty queue with a live writer blocks a willing reader. Wake on progress, closure or cancellation. Nonblocking operations return confirmed progress or would-block. A blocked client must leave a path for another client to drain, fill, close or cancel the pipe. Parking every service worker in a blocked request would deadlock it.

Advertise an atomic write limit no larger than capacity. **Trial value** 4 KiB where space permits. A write within the limit enters contiguously or waits for the entire request. Nonblocking insufficient space means zero bytes and would-block. Larger writes may interleave at partial transfers. Report any accepted prefix on interruption. The VNT layer keeps a split UTF-8 character together across calls from a writer and can submit a complete short line atomically. Raw writers receive only the byte guarantee.

### Closure and failure

**Q85–Q86, Q97–Q98.** Release the launcher’s spare endpoints after wiring. The service holds no accidental writer. Count duplicates and resolve transfers of grants in flight before declaring an end gone. Readers drain accepted bytes before physical EOF on the last writer’s disappearance. A retained duplicate delays EOF.

When the final reader goes away, wake writers with broken pipe and the accepted count. For the primary output, default to a catchable request to terminate the producer. A handler can choose orderly recovery. An auxiliary diagnostic write reports loss without terminating the producer. Closing a reader conveys no authority to kill another process. [Supervisor action](13-kernel-and-ports.md#notifications-and-signals) remains separate.

**Build test.** Run a compiler against a queue smaller than its write. Let the assembler consume a valid prefix and exit. Verify the writer wakes. Repeat with a duplicate writer held by the launcher, then release it. Finally let the assembler see EOF and succeed just before the compiler reports failure. Report every stage’s outcome. Preserve the last good executable until all required stages and transfers succeed and the publication owner commits. Treat intentional early consumption according to the pipeline’s stated success policy. EOF alone proves no such thing.

[Wayfinder #33](https://github.com/Mega-DOS/MD-Design/issues/33) retains the launch, unwind and worker-progress tests that depend on [#15](https://github.com/Mega-DOS/MD-Design/issues/15). The byte contract can be exercised now with memory and file redirection.
