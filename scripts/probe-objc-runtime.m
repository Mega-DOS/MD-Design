// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Compile only. The root class and its ownership methods need no definitions here.
__attribute__((objc_root_class))
@interface Object {
    Class isa;
}
+ (instancetype)new;
#if !__has_feature(objc_arc)
- (instancetype)retain;
- (oneway void)release;
- (void)dealloc;
#endif
@end

@protocol Positioned
- (unsigned)position;
@end

@interface FileOpen : Object <Positioned> {
    unsigned _cursor;
}
@end

@implementation FileOpen
- (unsigned)position { return _cursor; }
@end

@interface StreamSlice : FileOpen {
    unsigned _offset;
}
@end

@implementation StreamSlice
- (unsigned)position { return _offset + [super position]; }
@end

unsigned observe(id<Positioned> source)
{
    return [source position];
}

#if defined(HOLDER)
@interface CursorHolder : Object {
#if defined(WEAK)
    __weak FileOpen *_source;
#else
    FileOpen *_source;
#endif
}
- (void)replace:(FileOpen *)value;
- (unsigned)position;
@end

@implementation CursorHolder
- (void)replace:(FileOpen *)value
{
#if __has_feature(objc_arc)
    _source = value;
#else
    [value retain];
    FileOpen *old = _source;
    _source = value;
    [old release];
#endif
}

- (unsigned)position { return [_source position]; }

#if !__has_feature(objc_arc)
- (void)dealloc
{
    [_source release];
    [super dealloc];
}
#endif
@end
#endif

#if defined(POOL)
void sample(id<Positioned> source)
{
    @autoreleasepool {
        [source position];
    }
}
#endif

#if defined(FACTORY)
#if defined(OWNED)
__attribute__((ns_returns_retained))
#endif
FileOpen *make_open(void)
{
    return [FileOpen new];
}
#endif
