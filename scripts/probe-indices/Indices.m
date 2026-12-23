// Co-authored by Mega-DOS contributors and OpenAI Codex.
#include "Indices.h"

static_assert(sizeof(RecordIndex) == 16);

// Three length-prefixed records. These are the only valid record boundaries.
static const uint8_t records[] = {1, 'A', 2, 'B', 'B', 3, 'C', 'C', 'C'};

static bool valid(uint64_t space, RecordIndex i)
{
    uint64_t offset = i.opaque[1];
    return i.opaque[0] == space && (offset == 0 || offset == 2 || offset == 5);
}

// Both pointers borrow caller storage. A failed step leaves output alone.
int advanceIndex(uint64_t space, const RecordIndex *input, RecordIndex *output)
{
    if (!input || !output || !valid(space, *input)) return -1;
    uint64_t offset = input->opaque[1];
    *output = (RecordIndex){{space, offset + 1 + records[offset]}};
    return 0;
}

@implementation RecordPage
#if defined(__APPLE__)
- (instancetype)initWithSpace:(uint64_t)space
{
    self = [super init];
    if (self) _space = space;
    return self;
}
#endif

- (RecordIndex)startIndex { return (RecordIndex){{_space, 0}}; }
- (RecordIndex)endIndex { return (RecordIndex){{_space, sizeof records}}; }

// Like Collection, these internal operations require a valid element index.
- (RecordIndex)indexAfter:(RecordIndex)i
{
    RecordIndex result;
    if (advanceIndex(_space, &i, &result) != 0) __builtin_trap();
    return result;
}

- (uint8_t)lengthAt:(RecordIndex)i
{
    if (!valid(_space, i)) __builtin_trap();
    return records[i.opaque[1]];
}
@end
