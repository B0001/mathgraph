/* mathgraph-gdi4: the frozen 3tz hook (../wkg-28-n12/prune.c, PRUNE=mgprune) unchanged,
 * plus a geng PREPRUNE (=mgpre) that repeats its maxn-level bits before the canonicity test.
 * Build with -DPRUNE=mgprune -DPREPRUNE=mgpre -DMG_MODE=M -DMG_PRE=Q, Q a bitmask applied at maxn only:
 *   2  every edge lies in >= 2 triangles   (= frozen bit 2 at maxn)
 *   4  chi = V - E + T = 1                  (= frozen bit 4 at maxn)
 * Both tests are isomorphism invariant, so testing them earlier leaves geng's output set unchanged
 * (geng-mMpQ outputs the oracle filter for mask M|Q).
 */
#include "../wkg-28-n12/prune.c"

#ifndef MG_PRE
#define MG_PRE 6
#endif

int mgpre(graph *g, int n, int maxn)
{
    int a, b, c, edges = 0, t3 = 0;
    setword nb;

    if (n != maxn) return 0;
    for (a = 0; a < n; ++a) {
        nb = g[a] & (a + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (a + 1) : 0); /* neighbours > a */
        edges += POPCOUNT(nb);
        while (nb) {
            b = FIRSTBITNZ(nb);
            nb ^= bit[b];
            c = POPCOUNT(g[a] & g[b]);
            if ((MG_PRE & 2) && c < 2) return 1;
            t3 += c; /* every triangle counted once per side */
        }
    }
    return (MG_PRE & 4) && n - edges + t3 / 3 != 1;
}
