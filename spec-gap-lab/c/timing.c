/* cc -O2 -o timing timing.c && ./timing
 *
 * S12: two token comparisons that satisfy the SAME functional contract
 *     ensures result == (memcmp(a, b, n) == 0)
 * One leaks the secret through time. A functional proof cannot tell them apart:
 * Rattle's threat model explicitly makes no claims about time.
 *
 * The demo recovers the first bytes of a secret token by timing alone.
 */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define N 16
static const unsigned char SECRET[N] = "k7Qz9xLm2Rt5Vw8Y";

/* early exit, made slow per byte so the effect is visible on a noisy VM */
__attribute__((noinline)) static int leaky_eq(const unsigned char *a, const unsigned char *b) {
    for (int i = 0; i < N; i++) {
        if (a[i] != b[i]) return 0;
        for (volatile int k = 0; k < 400; k++) {}
    }
    return 1;
}

__attribute__((noinline)) static int ct_eq(const unsigned char *a, const unsigned char *b) {
    unsigned char acc = 0;
    for (int i = 0; i < N; i++) {
        acc |= a[i] ^ b[i];
        for (volatile int k = 0; k < 400; k++) {}
    }
    return acc == 0;
}

static uint64_t now_ns(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000000u + t.tv_nsec;
}

static const char ALPHABET[] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";

static void attack(const char *name, int (*eq)(const unsigned char *, const unsigned char *), int bytes) {
    unsigned char guess[N];
    int A = (int)strlen(ALPHABET);
    memset(guess, '_', N);
    for (int pos = 0; pos < bytes; pos++) {
        uint64_t best[64];
        for (int c = 0; c < A; c++) best[c] = UINT64_MAX;
        /* interleave candidates across rounds so CPU frequency drift hits all equally;
           keep the minimum per candidate (robust against preemption) */
        for (int r = 0; r < 400; r++) {
            for (int c = 0; c < A; c++) {
                guess[pos] = (unsigned char)ALPHABET[c];
                uint64_t t0 = now_ns();
                eq(SECRET, guess);
                uint64_t dt = now_ns() - t0;
                if (dt < best[c]) best[c] = dt;
            }
        }
        int arg = 0;
        for (int c = 1; c < A; c++) if (best[c] > best[arg]) arg = c;
        guess[pos] = (unsigned char)ALPHABET[arg];
    }
    int ok = memcmp(guess, SECRET, bytes) == 0;
    printf("  %-10s recovered prefix \"%.*s\"  (real \"%.*s\")  -> %s\n", name, bytes, guess, bytes,
           SECRET, ok ? "LEAKED" : "no leak");
}

int main(void) {
    /* 1. both satisfy the functional contract */
    unsigned char wrong[N];
    memcpy(wrong, SECRET, N);
    wrong[N - 1] ^= 1;
    printf("== functional contract: same results ==\n");
    printf("  leaky_eq(secret)=%d leaky_eq(wrong)=%d | ct_eq(secret)=%d ct_eq(wrong)=%d\n",
           leaky_eq(SECRET, SECRET), leaky_eq(SECRET, wrong), ct_eq(SECRET, SECRET), ct_eq(SECRET, wrong));

    /* 2. timing attack, byte by byte */
    printf("== timing attack on the first 4 bytes ==\n");
    attack("leaky_eq", leaky_eq, 4);
    attack("ct_eq", ct_eq, 4);
    printf("  note: ct_eq still leaks the LENGTH if lengths can differ; and the compiler may\n"
           "        'optimize' constant-time code back into branches -> check the asm or use a vetted lib\n");
    return 0;
}
