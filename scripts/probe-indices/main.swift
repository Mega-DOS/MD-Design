// Co-authored by Mega-DOS contributors and OpenAI Codex.
struct Lengths: Collection {
    struct Index: Comparable {
        fileprivate let value: RecordIndex
        static func == (a: Self, b: Self) -> Bool { compareIndices(a.value, b.value) == 0 }
        static func < (a: Self, b: Self) -> Bool { compareIndices(a.value, b.value) < 0 }
    }

    let page: RecordPage
    var startIndex: Index { Index(value: page.startIndex()) }
    var endIndex: Index { Index(value: page.endIndex()) }
    func index(after i: Index) -> Index { Index(value: page.index(after: i.value)) }
    subscript(i: Index) -> UInt8 { page.length(at: i.value) }
}

let lengths = Lengths(page: RecordPage(space: 1))
let saved = lengths.index(after: lengths.startIndex)
var cursor = saved
lengths.formIndex(after: &cursor)
precondition(saved < cursor && lengths[saved] == 2 && lengths[cursor] == 3)
precondition(lengths.index(after: cursor) == lengths.endIndex)
precondition(lengths.dropFirst().startIndex == saved)
precondition(Array(lengths) == [1, 2, 3] && Array(lengths) == [1, 2, 3])
precondition(MemoryLayout<Lengths.Index>.size == 16)
var input = saved.value
var output = lengths.startIndex.value
precondition(advanceIndex(1, &input, &output) == 0 && compareIndices(output, cursor.value) == 0)
precondition(advanceIndex(2, &input, &output) != 0)
// Deliberately forge a position in the middle of a record.
input.opaque.1 = 1
precondition(advanceIndex(1, &input, &output) != 0)
input = lengths.endIndex.value
precondition(advanceIndex(1, &input, &output) != 0)
precondition(compareIndices(output, cursor.value) == 0)
print("16-byte value, repeat traversal, saved index, slice, checked advance and rejection passed.")
