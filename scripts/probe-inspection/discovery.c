// Co-authored by Mega-DOS contributors and OpenAI Codex.
// Host-only model. Each open is followed by four interface checks.
// Hold the request and reply sizes fixed so only call counts change.
#include <assert.h>
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

enum { count = 4096, options = 4, all = 15 };
enum mode { separate, together, attached };
typedef struct { uint32_t object, bits; } Message;
static_assert(sizeof(Message) == 8);

static uint32_t offered(uint32_t id) {
    return (id * 7u) & all;
}

static void transfer(int fd, Message *m, bool send) {
    unsigned char *p = (unsigned char *)m;
    size_t left = sizeof(*m);
    while (left) {
        ssize_t n = send ? write(fd, p, left) : read(fd, p, left);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) _exit(2);
        left -= (size_t)n;
        p += n;
    }
}

static void serve(int fd) {
    for (;;) {
        Message m;
        transfer(fd, &m, false);
        if (!m.object) _exit(0);
        m.bits &= offered(m.object);
        transfer(fd, &m, true);
    }
}

static unsigned calls;
static uint32_t exchange(int fd, uint32_t object, uint32_t bits) {
    Message m = {object, bits};
    transfer(fd, &m, true);
    transfer(fd, &m, false);
    assert(m.object == object);
    ++calls;
    return m.bits;
}

static double milliseconds(void) {
    struct timespec t;
    int status = clock_gettime(CLOCK_MONOTONIC, &t);
    assert(status == 0);
    return 1000.0 * t.tv_sec + t.tv_nsec / 1000000.0;
}

static void run(int fd, enum mode mode, unsigned objects) {
    calls = 0;
    double start = milliseconds();
    for (uint32_t id = 1; id <= objects; ++id) {
        uint32_t mask = exchange(fd, id, mode == attached ? all : 0);
        if (mode == together) mask = exchange(fd, id, all);
        for (unsigned i = 0; i < options; ++i) {
            uint32_t bit = 1u << i;
            uint32_t answer = mode == separate ? exchange(fd, id, bit) : mask & bit;
            assert(answer == (offered(id) & bit));
        }
    }
    double elapsed = milliseconds() - start;
    assert(calls == objects * (mode == separate ? 5 : mode == together ? 2 : 1));
    if (objects == count) printf("%u %u %.3f\n", (unsigned)mode, calls, elapsed);
}

int main(void) {
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair)) return 1;
    pid_t child = fork();
    if (child < 0) return 1;
    if (child == 0) {
        close(pair[0]);
        serve(pair[1]);
    }
    close(pair[1]);
    for (unsigned i = 0; i < 3; ++i) run(pair[0], i, 128);
    for (unsigned round = 0; round < 9; ++round)
        for (unsigned j = 0; j < 3; ++j)
            run(pair[0], (round + j) % 3, count);
    Message stop = {};
    transfer(pair[0], &stop, true);
    close(pair[0]);
    int status;
    return waitpid(child, &status, 0) != child ||
           !WIFEXITED(status) || WEXITSTATUS(status) != 0;
}
