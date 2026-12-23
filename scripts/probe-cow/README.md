# Who copies the bytes?

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This is a host experiment for [Executive collections](../../docs/specs/10-executive-and-dos.md#collection-indices). The storage policy remains open.

## One edit through two languages

Assigning an Objective-C reference to another variable leaves two aliases. An explicit `branch` creates a separate collection that initially shares the original blocks. The [Objective-C store](ByteStore.m) keeps a count of collection descriptors using each block. It copies a shared block before writing to it. A second write to a private block changes it in place.

The [Swift value](main.swift) keeps one descriptor inside a private class. On assignment the values can share that owner. Before mutation, [Swift’s uniqueness check](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/ManagedBuffer.swift) tells the wrapper whether it can use that descriptor exclusively. If ownership is uncertain, it branches the descriptor and installs the replacement only after the write succeeds. The Objective-C store alone copies payload bytes.

A private Swift owner can still hold a descriptor whose blocks are shared. The experiment tests failure on the first shared write and again when the newly private descriptor touches a second shared block. Neither failure changes the bytes of either value. The wrapper never hands out its mutable descriptor. A wrapper around a caller’s already aliased mutable object would first need an independent branch or explicitly shared semantics.

## A 64 KiB buffer

Starting with two Swift values, edit byte 0, byte 10, byte 4,096 and then one byte in each remaining 4 KiB region. The numbers below are cumulative payload bytes passed to `memcpy`.

| Step | One 64 KiB block | Sixteen 4 KiB blocks |
| --- | --- | --- |
| Assignment | 0 | 0 |
| First write | 65,536 | 4,096 |
| Second write in the same region | 65,536 | 4,096 |
| First write in the next region | 65,536 | 8,192 |
| All regions touched | 65,536 | 65,536 |

The second layout also needs sixteen block references per descriptor and separate block headers. The experiment counts neither metadata nor zero filling, allocation overhead, peak RAM or elapsed time. Small collections may be cheaper to copy directly. A 4 KiB block is a test parameter. The best size for a collection can differ from a filesystem leaf.

## Relation to a saved document

Under [08 D8](../../docs/specs/08-disk-and-recovery.md#d8--proposed-copy-on-write-layout) an edit can share unchanged file blocks and rewrite affected metadata paths. Keep large edits in bounded chunks. A local collection copy can preserve an undo state without creating another file or writable open. Only the [authorized owner’s commit or explicit close](../../docs/specs/08-disk-and-recovery.md#d12--atomic-saves-by-default) can publish an atomic draft. Changing one byte can leave its local index valid while the save advances the file revision. Never use the index generation as a content key.

## Reproduce on macOS

Run from this directory. Both layouts passed on arm64 with Apple Clang 21.0.0 and Apple Swift 6.4.4. The fixture checks aliasing, independent writes, failed payload copies, all resulting bytes and final block reclamation. It runs single-threaded with Apple’s Objective-C runtime. Setup and descriptor allocation are assumed to succeed. There is no disk I/O, concurrency test or measurement of the 16 MiB workstation.

```sh
set -eu
out=$(mktemp -d)
clang -Wall -Wextra -Werror -O2 -std=c23 -fobjc-arc -c ByteStore.m -o "$out/bytes.o"
swiftc -swift-version 6 -warnings-as-errors -O -module-cache-path "$out/cache" \
    -import-objc-header ByteStore.h main.swift "$out/bytes.o" -framework Foundation -o "$out/check"
"$out/check"
```
