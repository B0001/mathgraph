/* mathgraph-3tz: geng PRUNE for the reduced n = 12 domain (preregistration.md).
 *
 * Build against nauty 2.9.3 with -DPRUNE=mgprune and -DMG_MODE=M, a bitmask:
 *   1  every intermediate and final graph has GF(2)-independent triangle
 *      boundaries (hereditary under induced subgraphs);
 *   2  at maxn - 1 every edge lies in >= 1 triangle; at maxn every edge lies
 *      in >= 2 triangles;
 *   4  chi = V - E + T = 1 at maxn.
 * Production is 7; run.py validate compares every mask 1..7 with a Python oracle.
 * Graphs are m = 1 setwords, vertex j is bit[j] (nauty MSB-first order).
 */
#include "gtools.h"

#ifndef MG_MODE
#define MG_MODE 7
#endif

typedef unsigned __int128 u128;

static int top(u128 x)
{
    unsigned long long hi = (unsigned long long)(x >> 64);
    return hi ? 127 - __builtin_clzll(hi) : 63 - __builtin_clzll((unsigned long long)x);
}

#define EIDX(a, b) ((b) * ((b) - 1) / 2 + (a)) /* a < b */

int mgprune(graph *g, int n, int maxn)
{
    u128 piv[128], used = 0;
    int a, b, c, tris = 0, edges = 0;
    setword nb, cn;

    for (a = 0; a < n; ++a) {
        nb = g[a] & (a + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (a + 1) : 0); /* neighbours > a */
        edges += POPCOUNT(nb);
        while (nb) {
            b = FIRSTBITNZ(nb);
            nb ^= bit[b];
            cn = g[a] & g[b] & (b + 1 < WORDSIZE ? ALLMASK(WORDSIZE) >> (b + 1) : 0);
            while (cn) {
                c = FIRSTBITNZ(cn);
                cn ^= bit[c];
                u128 x = ((u128)1 << EIDX(a, b)) | ((u128)1 << EIDX(a, c)) | ((u128)1 << EIDX(b, c));
                ++tris;
                for (;;) {
                    int h;
                    if (!x) {
                        if (MG_MODE & 1) return 1; /* dependent: K(g) has a mod-2 2-cycle */
                        break;
                    }
                    h = top(x);
                    if (!(used >> h & 1)) { piv[h] = x; used |= (u128)1 << h; break; }
                    x ^= piv[h];
                }
            }
        }
    }
#if MG_MODE & 2
    if (n >= maxn - 1) {
        int need = n == maxn ? 2 : 1;
        for (a = 0; a < n; ++a) {
            nb = g[a];
            while (nb) {
                b = FIRSTBITNZ(nb);
                nb ^= bit[b];
                if (b > a && POPCOUNT(g[a] & g[b]) < need) return 1;
            }
        }
    }
#endif
#if MG_MODE & 4
    if (n == maxn && n - edges + tris != 1) return 1;
#endif
    return 0;
}
