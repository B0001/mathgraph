/* mathgraph-wrh1: the frozen 3tz hook (../wkg-28-n12/prune.c) plus level
 * maxn - 1 link-structure prunes:
 *   16  P1: at n == maxn - 1, chi(H) = n - E(H) + T(H) <= 0 (sound under mask 6);
 *   32  P2: at n == maxn - 1, H[V(F1)] is triangle-free, where F1 is the set of
 *       edges of H in exactly one triangle of H (sound under mask 3).
 * Bits 1, 2, 4 are the frozen code unchanged; bits 16, 32 run only at n == maxn - 1
 * on graphs accepted by the active frozen bits.
 * -DMG_COUNT prints per-level calls and rejections (frozen, P1, P2) to stderr.
 * -DMG_CHECK_MAIN builds a standalone graph6 filter evaluating mgprune(g, n, n + 1).
 */
#define mgprune mg_frozen
#include "../wkg-28-n12/prune.c"
#undef mgprune

/* Test P1 (bit 16) and P2 (bit 32) on a level-(maxn - 1) graph H = g of order n.
 * Returns 1 if rejected by P1, 2 if accepted by active P1 and rejected by P2, 0 if accepted.
 */
static int link_reject(graph *g, int n)
{
    int a, b, edges = 0, tris3 = 0;
    setword nb, u = 0;

    for (a = 0; a < n; ++a) {
        nb = g[a] & (a + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (a + 1) : 0);
        edges += POPCOUNT(nb);
        while (nb) {
            b = FIRSTBITNZ(nb);
            nb ^= bit[b];
            int t = POPCOUNT(g[a] & g[b]);
            tris3 += t;
            if (t == 1) u |= bit[a] | bit[b];
        }
    }
#if MG_MODE & 16
    if (n - edges + tris3 / 3 > 0) return 1;
#endif
#if MG_MODE & 32
    while (u) {
        a = FIRSTBITNZ(u);
        u ^= bit[a];
        nb = g[a] & u;
        while (nb) {
            b = FIRSTBITNZ(nb);
            nb ^= bit[b];
            if (g[b] & nb) return 2;
        }
    }
#endif
    return 0;
}

#ifdef MG_COUNT
static unsigned long long calls[33], rej_frozen[33], rej_p1[33], rej_p2[33];
static int top_n;
static void report(void)
{
    for (int k = 1; k <= top_n; ++k)
        fprintf(stderr, "MGCOUNT %d %llu %llu %llu %llu\n",
                k, calls[k], rej_frozen[k], rej_p1[k], rej_p2[k]);
}
#endif

int mgprune(graph *g, int n, int maxn)
{
#ifdef MG_COUNT
    if (!top_n) { top_n = maxn; atexit(report); }
    ++calls[n];
    if (mg_frozen(g, n, maxn)) { ++rej_frozen[n]; return 1; }
#if MG_MODE & (16 | 32)
    if (n == maxn - 1) {
        int r = link_reject(g, n);
        if (r == 1) { ++rej_p1[n]; return 1; }
        if (r == 2) { ++rej_p2[n]; return 1; }
    }
#endif
    return 0;
#else
    if (mg_frozen(g, n, maxn)) return 1;
#if MG_MODE & (16 | 32)
    if (n == maxn - 1 && link_reject(g, n)) return 1;
#endif
    return 0;
#endif
}

#ifdef MG_CHECK_MAIN
int main(void)
{
    char *s;
    graph g[MAXN];
    while ((s = gtools_getline(stdin)) != NULL) {
        int n = graphsize(s);
        stringtograph(s, g, 1);
        printf("%d\n", mgprune(g, n, n + 1));
    }
    return 0;
}
#endif
