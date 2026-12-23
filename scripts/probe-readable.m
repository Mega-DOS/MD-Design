// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Server-side only. All pointers refer to memory in this process.
@protocol Readable
- (int)readInto:(unsigned char *)dst
       capacity:(unsigned)capacity
          count:(unsigned *)count;
@end

int read_chunk(id<Readable> source, unsigned char *dst,
               unsigned capacity, unsigned *count)
{
    constexpr unsigned limit = 128;
    if (source == nullptr || dst == nullptr || count == nullptr ||
        capacity > limit)
        return -1;
    return [source readInto:dst capacity:capacity count:count];
}
