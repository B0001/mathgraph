/* kivn: print mgprune(g, n, n) for each graph6 line on stdin (validates prune_z3.c off geng). */
#include "gtools.h"
extern int mgprune(graph *g, int n, int maxn);

int main(void)
{
    char *s;
    graph g[MAXN];
    while ((s = gtools_getline(stdin)) != NULL) {
        int n = graphsize(s);
        stringtograph(s, g, 1);
        printf("%d\n", mgprune(g, n, n));
    }
    return 0;
}
