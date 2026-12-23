// Co-authored by Mega-DOS contributors and OpenAI Codex.
// One thread only. Count payload copies, excluding headers, ARC and Swift boxes.
#import "ByteStore.h"
#ifdef NDEBUG
#error "Run this fixture with assertions enabled"
#endif
#include <assert.h>
#include <stdlib.h>
#include <string.h>

enum { length = 65536 };
typedef struct { size_t owners; uint8_t bytes[]; } Block;
static size_t copied, live;
static size_t failureCountdown;
size_t copiedBytes(void) { return copied; }
size_t liveBlocks(void) { return live; }
void resetCounts(void) { copied = 0; failureCountdown = 0; }
void failBlockCopyNumber(size_t ordinal) { failureCountdown = ordinal; }
void failNextBlockCopy(void) { failBlockCopyNumber(1); }

static Block *fresh(size_t size)
{
    Block *block = calloc(1, sizeof *block + size);
    if (block) {
        block->owners = 1;
        live++;
    }
    return block;
}

@implementation ByteStore {
    Block **_blocks;
    size_t _width;
}
- (instancetype)initWithBlockSize:(size_t)n
{
    // Setup failures are fatal to this fixture. Writes handle a failed payload allocation.
    assert(n == length || n == 4096);
    if ((self = [super init])) {
        _width = n;
        _blocks = calloc(length / n, sizeof *_blocks);
        assert(_blocks);
        for (size_t j = 0; j < length / n; ++j) {
            _blocks[j] = fresh(n);
            assert(_blocks[j]);
        }
    }
    return self;
}
- (ByteStore *)branch
{
    ByteStore *copy = [ByteStore new];
    copy->_width = _width;
    copy->_blocks = calloc(length / _width, sizeof *_blocks);
    assert(copy->_blocks);
    for (size_t j = 0; j < length / _width; ++j) {
        copy->_blocks[j] = _blocks[j];
        ++_blocks[j]->owners;
    }
    return copy;
}
- (uint8_t)byteAt:(size_t)i
{
    assert(i < length);
    return _blocks[i / _width]->bytes[i % _width];
}
- (bool)writeByte:(uint8_t)b at:(size_t)i
{
    assert(i < length);
    Block **slot = &_blocks[i / _width];
    Block *old = *slot;
    if (old->owners > 1) {
        if (failureCountdown && --failureCountdown == 0) return false;
        Block *owned = fresh(_width);
        if (!owned) return false;
        memcpy(owned->bytes, old->bytes, _width);
        copied += _width;
        --old->owners;
        *slot = owned;
    }
    (*slot)->bytes[i % _width] = b;
    return true;
}
- (void)dealloc
{
    if (!_blocks) return;
    for (size_t j = 0; j < length / _width; ++j) {
        if (--_blocks[j]->owners == 0) {
            --live;
            free(_blocks[j]);
        }
    }
    free(_blocks);
}
@end
