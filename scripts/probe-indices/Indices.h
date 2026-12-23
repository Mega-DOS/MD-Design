// Co-authored by Mega-DOS contributors and OpenAI Codex.
#pragma once
#include <stdint.h>

typedef struct {
    uint64_t opaque[2];
} RecordIndex;

// Local comparison needs no live collection. Only related positions are meaningful.
static inline int compareIndices(RecordIndex lhs, RecordIndex rhs)
{
    for (unsigned i = 0; i < 2; ++i) {
        if (lhs.opaque[i] != rhs.opaque[i])
            return lhs.opaque[i] < rhs.opaque[i] ? -1 : 1;
    }
    return 0;
}

#ifdef __OBJC__
int advanceIndex(uint64_t space, const RecordIndex *input, RecordIndex *output);

#if defined(__APPLE__)
#import <Foundation/NSObject.h>
@interface RecordPage : NSObject
#else
// Compile just the methods for inspection on the freestanding target.
__attribute__((objc_root_class))
@interface RecordPage
#endif
{
#if !defined(__APPLE__)
    Class isa;
#endif
    uint64_t _space;
}

#if defined(__APPLE__)
- (instancetype)initWithSpace:(uint64_t)space;
#endif
- (RecordIndex)startIndex;
- (RecordIndex)endIndex;
- (RecordIndex)indexAfter:(RecordIndex)i __attribute__((swift_name("index(after:)")));
- (uint8_t)lengthAt:(RecordIndex)i __attribute__((swift_name("length(at:)")));
@end
#endif
