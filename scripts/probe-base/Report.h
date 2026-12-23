// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host fixture only. The caller owns the output buffer in this process.
#ifndef REPORT_H
#define REPORT_H

typedef struct {
    unsigned key;
    unsigned value;
} Field;

enum { job_number = 1, resident_bytes = 2 };
enum { ok, denied, too_small };

int inspect_job(unsigned grant, Field *out, unsigned capacity, unsigned *count);

#endif
