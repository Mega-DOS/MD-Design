// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host experiment only. Each chain belongs exclusively to this single thread.
#import <Foundation/NSObject.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uintptr_t low, high;
static unsigned destroyed;

@interface ChainNode : NSObject {
@public
    ChainNode *next;
    unsigned index;
}
@end

@implementation ChainNode
- (void)dealloc
{
    uintptr_t frame = (uintptr_t)__builtin_frame_address(0);
    if (frame < low) low = frame;
    if (frame > high) high = frame;
    if (index != destroyed) abort();
    ++destroyed;
}
@end

// A strong global makes the root release explicit in both tests.
static ChainNode *head;

static void measure(unsigned count, bool detach)
{
    low = UINTPTR_MAX;
    high = 0;
    destroyed = 0;
    for (unsigned i = count; i > 0; --i) {
        ChainNode *node = [ChainNode new];
        node->index = i - 1;
        node->next = head;
        head = node;
    }
    if (destroyed != 0) abort();

    if (detach) {
        while (head != nil) {
            __attribute__((objc_precise_lifetime)) ChainNode *node = head;
            head = node->next;
            node->next = nil;
        }
    } else {
        head = nil;
    }

    if (head != nil || destroyed != count) abort();
    printf("%-8s %5u nodes  %7zu bytes between extreme dealloc frames\n",
           detach ? "detach" : "ordinary", count,
           destroyed ? (size_t)(high - low) : 0);
}

int main(void)
{
    @autoreleasepool {
        const unsigned sizes[] = {0, 1, 100, 1000, 10000};
        for (unsigned i = 0; i < sizeof sizes / sizeof sizes[0]; ++i) {
            measure(sizes[i], false);
            measure(sizes[i], true);
        }
    }
    return 0;
}
