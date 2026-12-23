# Opaque collection indices by value

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This [10 E1](../../docs/specs/10-executive-and-dos.md#collection-indices) experiment reads the lengths of three records. Each starts with a one-byte length. The containing page owns the storage. The [index](Indices.h) contains only two integers. In this fixture one identifies the view and the other locates a record. The current working size is 16 bytes. Only the implementation interprets the offset.

```text
contents   1 A   2 B B   3 C C C   end
offset     0     2       5         9
```

The [Objective-C method](Indices.m) accepts a valid element position by value. Its checked C helper instead borrows caller storage and returns status under [04 A1](../../docs/specs/04-execution-abi.md#a1--calls-between-c-and-assembly). On failure it leaves the destination unchanged. The fixture knows its three valid boundaries in advance. The internal method traps on a broken precondition. Use the checked path before accepting positions from outside the collection.

The [Swift wrapper](main.swift) supplies a distinct `Comparable` index type. Its comparison helper can order values without retaining the page or looking it up. The test advances a copy, reads through the original, checks a slice and traverses twice. It also exercises the checked path with a different view identifier, an interior byte and the end position. The fixture uses fixed identifiers and immutable data.

The [mutable C fixture](generations.c) uses the same 16-byte type for a generation and a slot. A process-local counter issues a unique value when a view is created or its positions change. The test saves the second slot of `AB`, overwrites it with `X`, and copies the view to preserve a snapshot. Inserting `Z` at the front makes the old position and old end invalid even though both numbers now fall inside the live view. The snapshot retains the original position. Independent views, reuse of the same memory and a simulated exhausted counter exercise rejection paths. This is a single-threaded model. It does not measure contention or implement concurrency control.

## Reproduce on macOS

With Apple Clang 21.0.0 at `-O2` for AArch64, the compiled method reads the input in `x2` and `x3` and returns the result in `x0` and `x1`, consistent with [AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst). Neither step function calls an allocator or adjusts the stack pointer. This evidence covers the method body and C helper only. The second build uses the host Objective-C runtime and Apple Swift 6.4.4. Run from this directory.

```sh
set -eu
out=$(mktemp -d)
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 \
    -fobjc-runtime=gnustep-2.0 -fobjc-arc -O2 -Wall -Wextra -Werror \
    -S Indices.m -o "$out/indices.s"
sed -n '/^advanceIndex:/,/^\.Lfunc_end/p; /^_i_RecordPage__indexAfter_:/,/^\.Lfunc_end/p' "$out/indices.s"
clang -std=c23 -fobjc-arc -Wall -Wextra -Werror -O2 -c Indices.m -o "$out/indices.o"
swiftc -swift-version 6 -warnings-as-errors -O -module-cache-path "$out/cache" \
    -import-objc-header Indices.h main.swift "$out/indices.o" -framework Foundation -o "$out/run"
"$out/run"
clang -std=c23 -O2 -Wall -Wextra -Werror generations.c -o "$out/generations"
"$out/generations"
```
