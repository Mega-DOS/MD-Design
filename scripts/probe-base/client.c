// Co-authored by Mega-DOS contributors and OpenAI Codex.
#include "Report.h"

int main(void)
{
    constexpr unsigned capacity = 2;
    Field fields[capacity] = {};
    unsigned count = 0;
    if (inspect_job(1, fields, capacity, &count) != ok ||
        count != 1 || fields[0].key != job_number || fields[0].value != 7 ||
        fields[1].key != 0) return 1;
    if (inspect_job(2, fields, capacity, &count) != ok ||
        count != 2 || fields[1].key != resident_bytes ||
        fields[1].value != 5 * 1024 * 1024) return 2;

    fields[0] = (Field){ 99, 99 };
    if (inspect_job(2, fields, 1, &count) != too_small || count != 0 ||
        fields[0].key != 99) return 3;
    if (inspect_job(0, fields, capacity, &count) != denied || count != 0 ||
        fields[0].key != 99) return 4;
    if (inspect_job(1, nullptr, capacity, &count) != too_small || count != 0)
        return 5;
    return 0;
}
