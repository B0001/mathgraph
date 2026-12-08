/* mathgraph-kivn: the frozen 3tz hook (../wkg-28-n12/prune.c) plus mask bit 8.
 *   8  every intermediate and final graph has GF(3)-independent triangle
 *      boundaries (hereditary, see preregistration.md).
 * Bits 1, 2, 4 are the frozen code unchanged; bit 8 runs only on its survivors.
 * -DMG_COUNT prints per-level calls and rejections (by bits 1|2|4, then 8) to stderr.
 */
#define mgprune mg_frozen
#include "../wkg-28-n12/prune.c"
#undef mgprune

/* GF(3) vector as disjoint bit planes: p = coordinates equal to +1, m = -1. */
static int gf3_dependent(graph *g, int n)
{
    u128 pp[128], pm[128], used = 0;
    int a, b, c;
    setword nb, cn;

    for (a = 0; a < n; ++a) {
        nb = g[a] & (a + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (a + 1) : 0);
        while (nb) {
            b = FIRSTBITNZ(nb);
            nb ^= bit[b];
            cn = g[a] & g[b] & (b + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (b + 1) : 0);
            while (cn) {
                c = FIRSTBITNZ(cn);
                cn ^= bit[c];
                /* d[a,b,c] = [b,c] - [a,c] + [a,b] */
                u128 p = ((u128)1 << EIDX(a, b)) | ((u128)1 << EIDX(b, c)), m = (u128)1 << EIDX(a, c);
                for (;;) {
                    u128 qp, qm, np;
                    int h;
                    if (!(p | m)) return 1;
                    h = top(p | m);
                    if (!(used >> h & 1)) { /* store normalised to +1 at h */
                        if (m >> h & 1) { pp[h] = m; pm[h] = p; } else { pp[h] = p; pm[h] = m; }
                        used |= (u128)1 << h;
                        break;
                    }
                    /* x has +1 at h: x - piv; -1 at h: x + piv */
                    if (p >> h & 1) { qp = pm[h]; qm = pp[h]; } else { qp = pp[h]; qm = pm[h]; }
                    np = (p & ~(qp | qm)) | (qp & ~(p | m)) | (m & qm);
                    m = (m & ~(qp | qm)) | (qm & ~(p | m)) | (p & qp);
                    p = np;
                }
            }
        }
    }
    return 0;
}

#ifdef MG_COUNT
static unsigned long long calls[33], rej_frozen[33], rej_z3[33];
static int top_n;
static void report(void)
{
    for (int k = 1; k <= top_n; ++k)
        fprintf(stderr, "MGCOUNT %d %llu %llu %llu\n", k, calls[k], rej_frozen[k], rej_z3[k]);
}
#endif

int mgprune(graph *g, int n, int maxn)
{
#ifdef MG_COUNT
    if (!top_n) { top_n = maxn; atexit(report); }
    ++calls[n];
    if (mg_frozen(g, n, maxn)) { ++rej_frozen[n]; return 1; }
#if MG_MODE & 8
    if (gf3_dependent(g, n)) { ++rej_z3[n]; return 1; }
#endif
    return 0;
#else
    if (mg_frozen(g, n, maxn)) return 1;
#if MG_MODE & 8
    if (gf3_dependent(g, n)) return 1;
#endif
    return 0;
#endif
}
