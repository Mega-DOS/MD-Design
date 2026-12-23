// Co-authored by Mega-DOS contributors and OpenAI Codex.
#include "Inspection.h"

// Fixture grants 1 and 2 see the job. Only 2 may see memory use.
static bool revoked;
static_assert(sizeof(Page) <= 256);

void revoke_detail(void)
{
    revoked = true;
}

int inspect_page(uint32_t grant, uint32_t page, Page *out)
{
    *out = (Page){};
    if (grant == 2 && revoked) return 3;
    if (grant != 1 && grant != 2) return 4;
    if (page == 0) {
        *out = (Page){.first = {1, 7}, .second = {2, 1},
                      .count = 2, .more = grant == 2};
        return 0;
    }
    if (grant != 2) return 4;
    // Job 7 in 10 E3. Report the guarantee separately from actual use.
    constexpr uint32_t mib = 1024 * 1024;
    if (page == 1) {
        *out = (Page){.first = {3, 4 * mib}, .second = {4, 7 * mib},
                      .count = 2, .more = 1};
        return 0;
    }
    if (page != 2) return 1;
    *out = (Page){.first = {5, 5 * mib}, .second = {6, 6 * mib}, .count = 2};
    return 0;
}

#if defined(__OBJC__) && defined(WITH_OBJC)
@implementation JobProxy {
    uint32_t _grant;
}
- (instancetype)initWithGrant:(uint32_t)grant
{
    self = [super init];
    if (self) _grant = grant;
    return self;
}

- (int)inspectPage:(uint32_t)page into:(Page *)out
{
    return inspect_page(_grant, page, out);
}
@end
#endif
