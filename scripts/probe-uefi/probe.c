// Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
// QEMU-only EFI application. Firmware tables and addresses are trusted here.
// Compile as freestanding Windows COFF for the matching 64-bit EFI calling ABI.
typedef unsigned long long U64;
typedef unsigned int U32;
typedef unsigned char Byte;
#define INLINE static inline __attribute__((always_inline))

typedef struct {
    U32 type, pad;
    U64 base, virt, pages, attributes;
} Descriptor;

typedef struct { U64 low, high; } Guid;
typedef struct { Guid id; Byte *table; } Config;
typedef struct {
    U64 header_and_early_services[7];
    U64 (*get_map)(U64 *, Byte *, U64 *, U64 *, U32 *);
    U64 (*allocate_pool)(U32, U64, Byte **);
    U64 through_unload_image[20];
    U64 (*exit_boot_services)(void *, U64);
    U64 through_locate_handle_buffer[10];
    U64 (*locate_protocol)(Guid *, void *, void **);
} BootServices;
typedef struct {
    U64 through_runtime_services[12];
    BootServices *boot;
    U64 count;
    Config *config;
} SystemTable;
_Static_assert(__builtin_offsetof(BootServices, exit_boot_services) == 232, "EFI exit");
_Static_assert(__builtin_offsetof(BootServices, locate_protocol) == 320, "EFI locate");
_Static_assert(__builtin_offsetof(SystemTable, boot) == 96, "EFI system table");

typedef struct { U32 version, width, height, format; } ModeInfo;
typedef struct {
    U32 count, current;
    ModeInfo *info;
    U64 info_size, base, size;
} Mode;
typedef struct { U64 query, set, blt; Mode *mode; } Graphics;

enum {
    ACPI = 1, DT = 2, DMAR = 4, IORT = 8, MCFG = 16, GOP = 32, FRAMEBUFFER = 64
};

// Unaligned little-endian fields in the RSDP and the XSDT.
INLINE U64 read64(const Byte *p) {
    U64 v;
    __builtin_memcpy(&v, p, sizeof(v));
    return v;
}
INLINE U32 read32(const Byte *p) {
    U32 v;
    __builtin_memcpy(&v, p, sizeof(v));
    return v;
}

INLINE U32 discover(SystemTable *system) {
    U32 result = 0;
    for (U64 i = 0; i < system->count; i++) {
        Config *c = &system->config[i];
        if (!c->table) continue;
        if (c->id.low == 0x41a5f19cb1b621d5 && c->id.high == 0xe0aa692c15d90b83)
            result |= DT;
        if (c->id.low != 0x11d3e4f18868e871 || c->id.high != 0x81883cc7800022bc)
            continue;
        result |= ACPI;
        Byte *xsdt = (Byte *)read64(c->table + 24);
        if (!xsdt || read32(xsdt) != 0x54445358) continue; // XSDT
        U32 length = read32(xsdt + 4);
        if (length > 65536) continue;
        for (U32 j = 36; j + 8 <= length; j += 8) {
            Byte *table = (Byte *)read64(xsdt + j);
            if (!table) continue;
            U32 name = read32(table);
            if (name == 0x52414d44) result |= DMAR;
            if (name == 0x54524f49) result |= IORT;
            if (name == 0x4746434d) result |= MCFG;
        }
    }

    // EFI_GRAPHICS_OUTPUT_PROTOCOL and its current mode. No mode changes.
    Guid graphics;
    graphics.low = 0x4a3823dc9042a9de;
    graphics.high = 0x6a5180d0de7afb96;
    void *interface;
    if (!system->boot->locate_protocol(&graphics, 0, &interface)) {
        result |= GOP;
        Mode *mode = ((Graphics *)interface)->mode;
        if (mode && mode->info && mode->base && mode->size && mode->info->format < 3)
            result |= FRAMEBUFFER;
    }
    return result;
}

// Post-exit witness on the two fixed QEMU boards. No firmware I/O.
INLINE void put(Byte ch) {
#if defined(__x86_64__)
    Byte status;
    do {
        __asm__ volatile("inb %w1, %0" : "=a"(status) : "d"(0x3fd));
    } while (!(status & 32));
    __asm__ volatile("outb %0, %w1" :: "a"(ch), "d"(0x3f8));
#elif defined(__aarch64__)
    volatile U32 *uart = (volatile U32 *)0x09000000;
    while (uart[6] & 32) {}
    uart[0] = ch;
#else
#error Unsupported board
#endif
}

INLINE void field(Byte label, U64 value) {
    put(' '); put(label); put('=');
    for (int i = 28; i >= 0; i -= 4) {
        Byte digit = (value >> i) & 15;
        put(digit < 10 ? digit + '0' : digit - 10 + 'A');
    }
}

U64 entry(void *image, SystemTable *system) {
    BootServices *boot = system->boot;
    U32 flags = discover(system);
    enum { LoaderCode = 1, LoaderData, BootCode, BootData, Conventional = 7 };
    enum { Capacity = 32768 };
    Byte *map;
    U64 status = boot->allocate_pool(LoaderData, Capacity, &map);
    if (status) return status;

    for (int attempt = 0; attempt < 2; attempt++) {
        U64 bytes = Capacity, key, stride;
        U32 version;
        status = boot->get_map(&bytes, map, &key, &stride, &version);
        if (status || stride < sizeof(Descriptor)) break;
        U64 available = 0, largest = 0, services = 0, loader = 0;
        for (U64 i = 0; i + sizeof(Descriptor) <= bytes; i += stride) {
            Descriptor *d = (Descriptor *)(map + i);
            if (d->attributes >> 63) continue; // EFI_MEMORY_RUNTIME
            if (d->type == Conventional) {
                available += d->pages;
                if (d->pages > largest) largest = d->pages;
            }
            if (d->type == BootCode || d->type == BootData) services += d->pages;
            if (d->type == LoaderCode || d->type == LoaderData) loader += d->pages;
        }
        if (boot->exit_boot_services(image, key)) continue;
        put('\n'); put('M'); put('D'); put('6'); put('4');
        field('C', available); field('M', largest);
        field('B', services); field('L', loader); field('F', flags);
        put('\r'); put('\n');
        break;
    }
    // A failed exit may already have shut down some boot services.
    for (;;) __asm__ volatile("" ::: "memory");
}
