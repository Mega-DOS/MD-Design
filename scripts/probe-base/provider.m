// Co-authored by Mega-DOS contributors and OpenAI Codex.
#include "Report.h"

@protocol Inspectable
+ (int)inspect:(unsigned)grant into:(Field *)out
      capacity:(unsigned)capacity count:(unsigned *)count;
@end

__attribute__((objc_root_class))
@interface JobReport <Inspectable>
@end

@implementation JobReport
+ (int)inspect:(unsigned)grant into:(Field *)out
      capacity:(unsigned)capacity count:(unsigned *)count
{
    // The grant numbers stand in for two authorized views in this fixture.
    if (count == nullptr) return too_small;
    *count = 0;
    if (grant != 1 && grant != 2) return denied;
    bool detailed = grant == 2;
    unsigned needed = detailed ? 2 : 1;
    if (out == nullptr || capacity < needed) return too_small;
    out[0] = (Field){ job_number, 7 };
    if (detailed) out[1] = (Field){ resident_bytes, 5 * 1024 * 1024 };
    *count = needed;
    return ok;
}
@end

int inspect_job(unsigned grant, Field *out, unsigned capacity, unsigned *count)
{
    return [JobReport inspect:grant into:out capacity:capacity count:count];
}
