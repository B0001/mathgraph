# Conjecture E at nine vertices (mathgraph-satl)

Frozen before scoring, base b0d5061b063a5d68ad64749b8eaea9b6155bb242.
The existing xdt1 S1 table and S4 search are known. A generator-only
pilot on this host (nauty 2.9.3, no Betti calculation) took about 1.5 s
for the first million lines of
`geng -q 9 0/128 | directg -a -T -q | head -1000000 | wc -l`.
Default geng splits include empty residues. For better balance use
`geng -q -X2 -x50000 n r/128 | directg -q -T -a` at orders 8 and 9,
all 128 residues, each about 27 million DAGs on average at order 9.
Use unsplit generation at orders 1 through 7. Stream locally, up to
eight pipelines, 8 GiB aggregate working memory, no external data.
Budget 2 hours for the oracle and 6 hours for the census, including
its gate comparison. Separate budgets start when each stage launches.
Record timing and peak process RSS. Preserve completed shards.

## Exhaustive stage

For every simple DAG on nine vertices, both p = 2,3 and every k ≥ 0,
is reduced regular GLMY β_k over GF(p) at most T_k(n)? For k < n,
T is the maximum product of (a_i − 1) over k+1 positive integer parts
summing to n, attained by balanced parts. The target vector is
(8,12,8,2,0,0,0,0,0). Higher degrees and targets vanish.
A_k has the directed k-paths as basis. D_k is alternating deletion into
all faces, D_0 augmentation, F_k its projection onto forbidden faces.
Compute |A_k| − rank D_k − rank D_{k+1} + rank F_{k+1} by bitset elimination.

1. Evaluate unchanged run.py betti on **each** class at orders 1–8.
   Compare every component in both fields with C for the same input.
   Require the counts, maxima and numbers attaining strictly positive
   targets per order and field to match S1 in results/mathgraph-xdt1.json.
2. Require exactly 3,424,938,010 classes at order nine (A003087 as in
   the bead), all generator and scorer exits successful, all shards
   accounted for. Report maxima, positive-target attainment and number
   of field differences. The oracle and census may run concurrently.
3. A confirmed strict excess falsifies E. Save an exact edge list and
   replay with run.py. Otherwise PASS only with both gates satisfied.
   Timeout, incomplete coverage, disagreement or gate failure gives
   INCONCLUSIVE. A PASS covers this finite domain only.

## Separate empirical stage

For each n = 12,…,16 and k = 2,3 maximize β_k over GF(2) as in xdt1
S4. Use 32 restarts of 5,000 proposals per cell, 2 hours total on the
same host. Python random.Random seed 100000*n + 1000*k + restart,
zero-based. Even restarts use run.layered_start (random positive
composition, consecutive layers, 10% toggles), odd use independent
forward edges with probability 0.4. Follow S4's pair order, toggles
and acceptance rule with the longer schedule. Include the start.
Record best edge list per cell, start scores and restart bests.
Cross-check each winning graph with run.betti, including GF(3) for
description. A verified excess in either field falsifies E. Otherwise
PASS per cell means a completed search reached T in GF(2). A miss,
timeout or failed check is INCONCLUSIVE. No inference of a universal
upper bound from these cells.

## Reproduction

From the root with nauty 2.9.3 and a C compiler, use a fresh scratch
directory and output. The driver records hashes and the checkout.

```sh
d=$(mktemp -d)
uv run python experiments/cloud50/glmy-turan/satl_oracle.py "$d"
uv run python experiments/cloud50/glmy-turan/satl.py "$d" --output /tmp/satl.json
uv run python -m pytest experiments/cloud50/glmy-turan
```

Archive results/mathgraph-satl.json and sandbox-handoffs/mathgraph-satl.md.
