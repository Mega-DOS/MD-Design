// Co-authored by Mega-DOS contributors and OpenAI Codex.
import Foundation

struct Bytes {
    private final class Owner {
        let buffer: ByteStore
        init(_ buffer: ByteStore) { self.buffer = buffer }
    }
    private var storage: Owner
    init(width: Int) { storage = Owner(ByteStore(blockSize: width)) }
    func read(_ i: Int) -> UInt8 { storage.buffer.byte(at: i) }
    mutating func write(_ b: UInt8, at i: Int) -> Bool {
        if isKnownUniquelyReferenced(&storage) {
            return storage.buffer.writeByte(b, at: i)
        }
        let changed = storage.buffer.branch()
        guard changed.writeByte(b, at: i) else { return false }
        storage = Owner(changed)
        return true
    }
}

func check(width: Int) {
    let base = ByteStore(blockSize: width)
    let alias = base
    resetCounts()
    precondition(alias.writeByte(7, at: 0))
    precondition(base.byte(at: 0) == 7 && copiedBytes() == 0)
    let other = base.branch()
    precondition(copiedBytes() == 0)
    precondition(other.writeByte(8, at: 0))
    precondition(alias.byte(at: 0) == 7 && other.byte(at: 0) == 8 && copiedBytes() == width)
    resetCounts()
    let a = Bytes(width: width)
    var b = a
    precondition(copiedBytes() == 0)
    failNextBlockCopy()
    precondition(!b.write(9, at: 0))
    precondition(a.read(0) == 0 && b.read(0) == 0 && copiedBytes() == 0)
    precondition(b.write(1, at: 0))
    let first = copiedBytes()
    precondition(first == width && a.read(0) == 0)
    precondition(b.write(2, at: 10))
    let repeatSame = copiedBytes()
    precondition(first == repeatSame)
    // The Swift owner has already separated. A different block can still be shared.
    if width == 4096 {
        failNextBlockCopy()
        precondition(!b.write(3, at: 4096))
        precondition(b.read(0) == 1 && b.read(4096) == 0 && a.read(4096) == 0)
        precondition(copiedBytes() == repeatSame)
    }
    precondition(b.write(3, at: 4096))
    let second = copiedBytes()
    precondition(second == min(65536, width * 2))
    for p in 2..<16 { precondition(b.write(4, at: p * 4096)) }
    precondition(copiedBytes() == 65536)
    for i in 0..<65536 {
        precondition(a.read(i) == 0)
        let expected: UInt8 = i == 0 ? 1 : i == 10 ? 2 : i == 4096 ? 3 : i % 4096 == 0 ? 4 : 0
        precondition(b.read(i) == expected)
    }
    print("block", width, "copied on first / same / two / all:", first, repeatSame, second, copiedBytes())
}

for width in [65536, 4096] {
    autoreleasepool { check(width: width) }
    precondition(liveBlocks() == 0)
}
