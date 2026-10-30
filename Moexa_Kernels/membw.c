/* Measure achievable memory read bandwidth (ADR 0016).
 *
 * Decode speed is memory-bound, so the share of peak bandwidth a machine
 * actually delivers ("efficiency") decides tok/s. Orion O6 llama.cpp results
 * imply only 35-45% of peak during decode; this tool measures what plain
 * multi-threaded streaming reads reach on the same machine, which is the
 * ceiling our kernels should approach.
 *
 * Each thread sums its own slice of a large array (read-only, like weight
 * reads). The best of several passes is reported.
 *
 * Usage: membw [size_mb=2048] [threads=1,2,4,8] [passes=5] [peak_gbs]
 * With peak_gbs (the theoretical peak of the memory system), it also prints
 * efficiency. Results describe the machine it runs on only.
 */
#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    const uint64_t *data;
    size_t count;
    uint64_t sum;
} job_t;

static double now_s(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void *reader(void *arg) {
    job_t *job = (job_t *)arg;
    const uint64_t *p = job->data;
    /* Four independent accumulators keep several loads in flight. */
    uint64_t a = 0, b = 0, c = 0, d = 0;
    size_t i = 0;
    for (; i + 4 <= job->count; i += 4) {
        a += p[i];
        b += p[i + 1];
        c += p[i + 2];
        d += p[i + 3];
    }
    for (; i < job->count; ++i) a += p[i];
    job->sum = a + b + c + d;
    return NULL;
}

/* Returns GB/s for one pass with `threads` threads over `count` words. */
static double one_pass(const uint64_t *data, size_t count, int threads, uint64_t *checksum) {
    pthread_t tid[256];
    job_t jobs[256];
    size_t per = count / (size_t)threads;
    double t0 = now_s();
    for (int t = 0; t < threads; ++t) {
        jobs[t].data = data + (size_t)t * per;
        jobs[t].count = (t == threads - 1) ? count - (size_t)t * per : per;
        jobs[t].sum = 0;
        pthread_create(&tid[t], NULL, reader, &jobs[t]);
    }
    for (int t = 0; t < threads; ++t) pthread_join(tid[t], NULL);
    double dt = now_s() - t0;
    for (int t = 0; t < threads; ++t) *checksum += jobs[t].sum;
    return (double)count * sizeof(uint64_t) / dt / 1e9;
}

int main(int argc, char **argv) {
    size_t size_mb = argc > 1 ? (size_t)strtoull(argv[1], NULL, 10) : 2048;
    const char *thread_list = argc > 2 ? argv[2] : "1,2,4,8";
    int passes = argc > 3 ? atoi(argv[3]) : 5;
    double peak = argc > 4 ? atof(argv[4]) : 0.0;
    if (size_mb == 0 || passes < 1) {
        fprintf(stderr, "usage: membw [size_mb] [threads,...] [passes] [peak_gbs]\n");
        return 2;
    }
    size_t count = size_mb * 1024 * 1024 / sizeof(uint64_t);
    uint64_t *data = malloc(count * sizeof(uint64_t));
    if (!data) {
        fprintf(stderr, "cannot allocate %zu MB\n", size_mb);
        return 1;
    }
    for (size_t i = 0; i < count; ++i) data[i] = i * 2654435761u; /* touch every page */

    printf("measured on this machine only; buffer %zu MB, best of %d passes\n", size_mb, passes);
    printf("threads   read GB/s%s\n", peak > 0 ? "   efficiency" : "");
    char list[256];
    strncpy(list, thread_list, sizeof(list) - 1);
    list[sizeof(list) - 1] = '\0';
    uint64_t checksum = 0;
    for (char *tok = strtok(list, ","); tok; tok = strtok(NULL, ",")) {
        int threads = atoi(tok);
        if (threads < 1 || threads > 256) {
            fprintf(stderr, "threads must be 1..256\n");
            return 2;
        }
        double best = 0.0;
        for (int p = 0; p < passes; ++p) {
            double gbs = one_pass(data, count, threads, &checksum);
            if (gbs > best) best = gbs;
        }
        if (peak > 0) printf("%7d %11.2f %12.1f%%\n", threads, best, 100.0 * best / peak);
        else printf("%7d %11.2f\n", threads, best);
    }
    fprintf(stderr, "checksum %llu\n", (unsigned long long)checksum); /* keeps reads from being optimized out */
    free(data);
    return 0;
}
