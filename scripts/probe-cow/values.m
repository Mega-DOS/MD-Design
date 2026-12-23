// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Single-threaded Objective-C host experiment. Keep mutable storage private.
#import "ByteStore.h"
#include <assert.h>
#include <stdio.h>

#ifdef NDEBUG
#error "Run this fixture with assertions enabled"
#endif

typedef struct { ByteStore *__strong storage; } Bytes;
typedef struct { size_t index; uint8_t byte; } Edit;

// The caller gives exclusive access to one variable for the entire edit.
// No uniqueness test. Each batch starts with an independent descriptor.
static bool edit(Bytes *value, const Edit changes[], size_t count)
{
    if (!count) return true;
    ByteStore *next = [value->storage branch];
    for (size_t i = 0; i < count; ++i) {
        if (![next writeByte:changes[i].byte at:changes[i].index]) return false;
    }
    value->storage = next;
    return true;
}

static uint8_t readByte(Bytes value, size_t index)
{
    return [value.storage byteAt:index];
}

static void check(size_t width)
{
    ByteStore *original = [[ByteStore alloc] initWithBlockSize:width];
    ByteStore *alias = original;
    assert([alias writeByte:7 at:0]);
    assert([original byteAt:0] == 7);

    Bytes a = { [[ByteStore alloc] initWithBlockSize:width] };
    resetCounts();
    Bytes b = a;
    Bytes c = {};
    c = a;
    assert(copiedBytes() == 0);
    const Edit changes[] = { { 0, 1 }, { 10, 2 } };
    failNextBlockCopy();
    assert(!edit(&b, changes, 2));
    assert(readByte(a, 0) == 0 && readByte(b, 0) == 0 && copiedBytes() == 0);
    if (width == 4096) {
        // Fault the second allocation after a change to the candidate's first block.
        const Edit across[] = { { 0, 7 }, { 4096, 8 } };
        size_t before = liveBlocks();
        failBlockCopyNumber(2);
        @autoreleasepool { assert(!edit(&b, across, 2)); }
        assert(copiedBytes() == width && liveBlocks() == before);
        assert(readByte(b, 0) == 0 && readByte(b, 4096) == 0);
        assert(edit(&b, across, 2));
        assert(readByte(b, 0) == 7 && readByte(b, 4096) == 8);
        assert(readByte(a, 0) == 0 && readByte(a, 4096) == 0);
        b = a;
        resetCounts();
    }
    assert(edit(&b, changes, 1));
    assert(edit(&b, changes + 1, 1));
    size_t separate = copiedBytes();
    assert(separate == 2 * width);

    resetCounts();
    assert(edit(&c, changes, 2));
    size_t batched = copiedBytes();
    assert(batched == width);
    for (size_t i = 0; i < 65536; ++i) {
        uint8_t expected = i == 0 ? 1 : i == 10 ? 2 : 0;
        assert(readByte(a, i) == 0);
        assert(readByte(b, i) == expected && readByte(c, i) == expected);
    }
    printf("block %zu, separate edits %zu, batched %zu bytes copied\n",
           width, separate, batched);
}

int main(void)
{
    @autoreleasepool { check(65536); }
    assert(liveBlocks() == 0);
    @autoreleasepool { check(4096); }
    assert(liveBlocks() == 0);
    return 0;
}
