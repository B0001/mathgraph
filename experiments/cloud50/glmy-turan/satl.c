// Reduced GLMY Betti vectors for streamed nauty DAGs, 1 <= n <= 9.
// cc -std=c11 -O3 -Wall -Wextra satl.c -o satl
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { N = 9, WIDTH = 126 };  // max binomial(9,k)
typedef unsigned __int128 Bits;
typedef struct { Bits pos, neg; } Row;
static Bits bit[1 << N];
static Row boundary[1 << N];

static void check(int ok, const char *message) {
    if (!ok) {
        fprintf(stderr, "%s\n", message);
        exit(1);
    }
}

// A DAG path has distinct vertices, in the unique order on that set
// compatible with reachability. Reorient every simplex (including forbidden
// faces) into label order: row and column signs do not affect either rank.
static void init(void) {
    int width[N+1] = {0};
    for (unsigned s = 0; s < (1u << N); ++s) {
        unsigned i = width[__builtin_popcount(s)]++;
        check(i < WIDTH, "layer overflow");
        bit[s] = (Bits)1 << i;
        int odd = 0;
        for (unsigned t = s; t; t &= t-1) {
            Bits face = bit[s ^ (t & -t)];
            if (odd) boundary[s].neg |= face;
            else boundary[s].pos |= face;
            odd ^= 1;
        }
    }
}

static inline int pivot(Bits v) {  // nonzero
    uint64_t low = v;
    return low ? __builtin_ctzll(low) : 64 + __builtin_ctzll((uint64_t)(v >> 64));
}

// Force forbidden columns first. The pivots there count rank F, all
// pivots count rank D. In particular the remaining pivots count rank ∂Ω.
static void ranks(const unsigned *paths, int count, Bits allowed,
                  int total[2], int image[2]) {
    Bits binary[WIDTH], used2 = 0, used3 = 0;
    Row ternary[WIDTH];
    for (int i = 0; i < count; i++) {
        Row r = boundary[paths[i]];
        Bits x = r.pos | r.neg;
        while (x) {
            Bits f = x & ~allowed;
            int j = pivot(f ? f : x);
            Bits b = (Bits)1 << j;
            if (!(used2 & b)) {
                used2 |= b;
                binary[j] = x;
                break;
            }
            x ^= binary[j];
        }
        while (r.pos | r.neg) {
            Bits v = r.pos | r.neg, f = v & ~allowed;
            int j = pivot(f ? f : v);
            Bits b = (Bits)1 << j;
            if (r.neg & b) r = (Row){r.neg, r.pos};
            if (!(used3 & b)) {
                used3 |= b;
                ternary[j] = r;
                break;
            }
            // r -= t with signed disjoint masks. 1 - (-1) = -1 in GF(3).
            Row t = ternary[j];
            Bits zero = ~(t.pos | t.neg);
            r = (Row){(r.pos & zero) | (~v & t.neg) | (r.neg & t.pos),
                      (r.neg & zero) | (~v & t.pos) | (r.pos & t.neg)};
        }
    }
    Bits masks[2] = {used2, used3};
    for (int p = 0; p < 2; p++) {
        Bits a = masks[p], b = a & allowed;
        total[p] = __builtin_popcountll(a) + __builtin_popcountll(a >> 64);
        image[p] = __builtin_popcountll(b) + __builtin_popcountll(b >> 64);
    }
}

// D_1 has rank n - components over either field, and F_1 = 0.
static int incidence(int n, const unsigned *out) {
    unsigned neighbors[N] = {0};
    for (int i = 0; i < n; i++) {
        neighbors[i] |= out[i];
        for (unsigned t = out[i]; t; t &= t-1)
            neighbors[__builtin_ctz(t)] |= 1u << i;
    }
    unsigned unseen = (1u << n)-1;
    int rank = n;
    while (unseen) {
        rank--;
        unsigned todo = unseen & -unseen;
        while (todo) {
            unseen &= ~(todo & -todo);
            todo = (todo | neighbors[__builtin_ctz(todo)]) & unseen;
        }
    }
    return rank;
}

static void betti(int n, unsigned *out, int beta[2][N]) {
    unsigned layer[2][WIDTH], last[2][WIDTH];
    Bits allowed = 0;
    for (int i = 0; i < n; i++) {
        layer[0][i] = 1u << i;
        last[0][i] = i;
        allowed |= bit[1u << i];
    }
    int count = n, rank[2] = {1, 1};
    memset(beta, 0, sizeof(int) * 2 * N);
    for (int k = 0; count; k++) {
        int src = k % 2, dst = 1-src, next = 0;
        Bits following = 0;
        for (int i = 0; i < count; i++) {
            unsigned s = layer[src][i], targets = out[last[src][i]];
            check(!(s & targets), "cycle");
            for (; targets; targets &= targets-1) {
                unsigned path = s | (targets & -targets);
                check(next < WIDTH, "path overflow");
                layer[dst][next] = path;
                last[dst][next++] = __builtin_ctz(targets);
                following |= bit[path];
            }
        }
        int image[2], total[2];
        if (k == 0)
            total[0] = total[1] = image[0] = image[1] = incidence(n, out);
        else
            ranks(layer[dst], next, allowed, total, image);
        for (int p = 0; p < 2; p++) {
            beta[p][k] = count - rank[p] - image[p];
            check(beta[p][k] >= 0, "negative Betti number");
            rank[p] = total[p];
        }
        count = next;
        allowed = following;
    }
}

static int target(int n, int k) {
    int d = k+1, value = 1;
    for (int i = 0; i < d; i++) value *= n/d - 1 + (i < n%d);
    return value;
}

int main(int argc, char **argv) {
    check(argc == 3, "usage: satl N census|oracle|vectors");
    int n = atoi(argv[1]), oracle = !strcmp(argv[2], "oracle");
    int vectors = !strcmp(argv[2], "vectors");
    check(n >= 1 && n <= N && (oracle || vectors || !strcmp(argv[2], "census")), "bad args");
    init();
    int best[2][N] = {{0}}, bound[N];
    unsigned long long count = 0, different = 0, attain[2][N] = {{0}};
    for (int k = 0; k < n; k++) bound[k] = target(n, k);
    char line[256], witness[256] = "";
    while (fgets(line, sizeof line, stdin)) {
        unsigned out[N] = {0};
        // directg -T emits single spaces and one-digit vertices for n <= 9.
        check(line[0] == '0'+n && line[1] == ' ', "order mismatch");
        char *s = line + 2;
        check(*s >= '0' && *s <= '9', "missing arc count");
        int m = *s++ - '0';
        if (*s >= '0' && *s <= '9') m = 10*m + (*s++ - '0');
        check(m >= 0 && m <= n*(n-1)/2 && strlen(s) == 4u*m+1, "bad edge count");
        for (int i = 0; i < m; i++, s += 4) {
            unsigned a = s[1]-'0', b = s[3]-'0';
            check(s[0] == ' ' && s[2] == ' ' && a < (unsigned)n && b < (unsigned)n
                  && !(out[a] & (1u << b)), "bad arc");
            out[a] |= 1u << b;
        }
        check(*s == '\n', "missing newline");
        int beta[2][N];
        betti(n, out, beta);
        count++;
        different += memcmp(beta[0], beta[1], n*sizeof(int)) != 0;
        for (int p = 0; p < 2; p++) {
            for (int k = 0; k < n; k++) {
                int v = beta[p][k];
                if (oracle && getchar() != v) {
                    fprintf(stderr, "Python mismatch p=%d k=%d beta=%d on %s", p+2, k, v, line);
                    return 1;
                }
                if (vectors) printf("%d%c", v, p && k == n-1 ? '\n' : ' ');
                if (v > best[p][k]) best[p][k] = v;
                attain[p][k] += bound[k] && v == bound[k];
                if (v > bound[k] && !*witness) strcpy(witness, line);
            }
        }
    }
    check(!ferror(stdin), "read error");
    if (!vectors) {
        printf("%llu %llu\n", count, different);
        for (int p = 0; p < 2; p++) {
            for (int k = 0; k < n; k++) printf("%d %llu\n", best[p][k], attain[p][k]);
        }
        fputs(witness, stdout);
    }
    return 0;
}
