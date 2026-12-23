// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host fixture only. Two fields per page, one object, no IPC.
#pragma once
#include <stdint.h>

typedef struct {
    uint32_t key, value;
} Field;

typedef struct {
    Field first, second;
    uint32_t count, more;
} Page;

int inspect_page(uint32_t grant, uint32_t page, Page * _Nonnull out);
void revoke_detail(void);

#if defined(__OBJC__) && defined(WITH_OBJC)
#import <Foundation/NSObject.h>
@protocol Inspectable
- (int)inspectPage:(uint32_t)page into:(Page * _Nonnull)out
    __attribute__((swift_name("inspect(page:into:)")));
@end

@interface JobProxy : NSObject <Inspectable>
- (nonnull instancetype)initWithGrant:(uint32_t)grant;
@end
#endif
