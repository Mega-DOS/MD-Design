// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Hand lowering of just FileOpen, StreamSlice and observe in probe-objc-runtime.m.
typedef struct FileOpen FileOpen;
typedef struct {
    unsigned (*position)(const FileOpen *);
} Methods;

struct FileOpen {
    const Methods *methods;
    unsigned cursor;
};

typedef struct {
    FileOpen base;
    unsigned offset;
} StreamSlice;

static unsigned open_position(const FileOpen *self)
{
    return self->cursor;
}

static unsigned slice_position(const FileOpen *self)
{
    // Only the first member of a StreamSlice may carry the slice table.
    const StreamSlice *slice = (const StreamSlice *)self;
    return slice->offset + open_position(self);
}

const Methods open_methods = {open_position};
const Methods slice_methods = {slice_position};

unsigned observe(const FileOpen *source)
{
    return source ? source->methods->position(source) : 0;
}

#if defined(TEST)
int main(void)
{
    FileOpen file = {&open_methods, 5};
    StreamSlice slice = {{&slice_methods, 5}, 30};
    return observe(nullptr) != 0 || observe(&file) != 5 ||
           observe(&slice.base) != 35;
}
#endif
