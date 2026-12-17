# Integral first homology of locally in-semicomplete digraphs

mathgraph-j2c5, base ad7ba310e94ca4b3c9bc637d4573d3d1a66031ff.
The L/O counts and two-field results are known from
`results/mathgraph-t1ez.json`. No new scores have been computed. This is
an exact replication and extension, with no random or unseen sample.

## Claim and decision procedure

For a weakly connected finite loopless simple digraph G (digons allowed)
where each in-neighbourhood is a clique in the underlying graph, regular
GLMY H₁ over Z is free of rank zero or one. The following indicator is
its rank over Z and every field. Add indicators over components. Reversing
arcs gives the out-neighbour version.

Take the unique initial strong component D. Try each induced directed cycle
C of length at least three in D. Label its consecutive edges zero except
the closing edge, labelled one, and always use the negative on reversal.
Keep a directed cyclic order of the vertices so far.

1. While D is unfinished, take any unused x in D with an arc into the
   order. Insert x between consecutive a,b with a→x→b. If there is no
   such place, reject C. Rotate the old order to start at b and end at a,
   adjusting labels by a potential so that consecutive path edges again
   have label zero and a→b has label one.
2. For each old neighbour v of x in this order set the label from x to v.
   If v→x, use −1 minus the label from v to a (zero on the diagonal).
   Otherwise copy the preceding label, starting at zero. The predecessor
   in this case is adjacent to x by local in-semicompleteness, unless v=b.
   Reject unless x→b has label zero and every transitive triangle containing
   x has signed sum zero. Continue in order x,b,…,a.
3. Reject if a triangle in D with nonzero signed sum has a common
   out-neighbour outside D. Return one if some C succeeds, zero otherwise.

Proof obligations include generation by every nonzero induced cycle
(insertions or a dominating cone), and exclusion of torsion. In particular
an incompatible triangle at an insertion must force a *unit* relation.
Use the old incoming clique to rule out labels −1 then 0 on two incoming
neighbours, since this would give a triangle of absolute weight two in the
old graph. Attach subsequent strong components along their external
predecessor cliques. The proof will be in `experiments/cloud50/glmy-turan/paper/main.tex`.

## Finite check

Use `lis.py` streams (nauty 2.9.3, geng -c, directg -T, one part, add -o
for O), filter with is_lis. Compare the indicator on each accepted graph
to `run.betti(n, arcs, (2,3,5,7,1000000007), kmax=1)` from the regular
allowed-path boundary matrices. Also compare the indicator on D and
record strict drops from D to G. Check these totals against t1ez per order.
Run L fully before O. No held-out scoring before L passes.

| stage | orders | raw connected class counts | LiS counts |
|---|---|---|---|
| L, digons allowed | 2 through 6 | 2, 13, 199, 9364, 1530843 | 2, 10, 91, 1652, 65310 |
| O, oriented | 7 | 2120098 | 40734 |

Singletons are trivial. Unit checks include all labelled LiS digraphs
through four vertices and examples of both survival and strict reduction.
One local Python scorer, streaming, no seeds. Stop at first disagreement
(save order, arc list and values, FALSIFIED), or at a failed count gate,
generator failure, 30 minutes wall or 1 GiB peak scorer RSS (INCONCLUSIVE).
PASS requires complete matching counts, including strong, ones and strict
drops from t1ez, with no discrepancy. This verdict is exhaustive only on
the stated finite domains. The general assertion requires proof.

From the repo root run
`uv run python -m pytest experiments/cloud50/glmy-turan/test_lis_integral.py`
and `uv run python experiments/cloud50/glmy-turan/lis_integral.py`.
Write `results/mathgraph-j2c5.json` with parameters, counts, verdict,
source and protocol hashes, generator and runtime provenance. Refuse to
overwrite a scored file. Use a fresh output path for reproduction.
