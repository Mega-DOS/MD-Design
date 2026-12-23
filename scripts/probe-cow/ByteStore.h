// Co-authored by Mega-DOS contributors and OpenAI Codex.
#import <Foundation/NSObject.h>
#include <stdint.h>
#include <stddef.h>

size_t copiedBytes(void);
size_t liveBlocks(void);
void resetCounts(void);
void failNextBlockCopy(void);
void failBlockCopyNumber(size_t ordinal);
@interface ByteStore : NSObject
- (nonnull instancetype)initWithBlockSize:(size_t)n;
- (nonnull ByteStore *)branch;
- (uint8_t)byteAt:(size_t)i __attribute__((swift_name("byte(at:)")));
- (bool)writeByte:(uint8_t)b at:(size_t)i;
@end
