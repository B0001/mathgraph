# Unit-weight fill packing on K₄-free graphs of order ten (mathgraph-iixy)

Frozen before the full run at the commit containing this note and
`experiments/cloud50/wkg-27-ten/`. Parent experiment
[ab9z](mathgraph-ab9z-prereg.md) covers all orders through nine.

## Statement

For every simple undirected K₄-free graph G on exactly ten vertices (isolates
allowed), take all triangles as columns of the GF(2) edge boundary matrix B.
For every simple cycle C in im B, is the minimum cardinality OPT of a triangle
set F satisfying BF=C equal to the maximum number PACK of edge sets p with
p·C=1 and nonempty pairwise disjoint supports Bᵀp? Each support meets each
fill oddly, so PACK ≤ OPT. This first domain alone cannot raise the general
lower bound on the order of a counterexample.

## Procedure

Eight nauty 2.9.3 graph6 shards, residues s/8. The manifest SHA-256 is
`8bbd843ebe8c3b74a2ab1dc333481101e21d35c4c7851cfb60167f99d6dd58d5`.
Require 2,894,632 distinct canonical forms by labelg. Sum 10!/|Aut| by
countg. Independently count labeled K₄-free graphs by deleting vertex 10.
Recheck the ab9z order-nine representatives for distinctness and total weight
2^36. For each with clique number at most three, multiply 9!/|Aut| by the
number of the 512 neighborhoods containing no triangle. This counts each
labeled extension once. Require identical totals and check K₄ absence in
both rank implementations.

1. Compute d = dim ker B by column elimination (filter.cpp) and independently
   by row elimination (audit.cpp). Require matching histograms and identical
   ordered lists for d > 2. For d ≤ 2 use [lpo5 T1](mathgraph-lpo5.md),
   conditional on Seymour (1977). No cycle counts are needed on these graphs.
2. For every remaining graph, score.cpp traverses simple cycles from the
   least vertex with second < last, in prefix order. Reduce C by the triangle
   columns. On success minimize over the kernel coset, stopping early only
   at the fan bound L−2. The b6a fan orders the cycle vertices first along
   C, then all others. Edges from each internal cycle vertex to later
   vertices meet C once. Their supports consist of triangles with that
   middle vertex, hence are disjoint.
3. **Reduction for constructing a matching packing.** At equality each of the
   |F| supports must meet the minimum fill in exactly one distinct triangle.
   Label t by its coordinates across a kernel basis. For each t in F seek
   disjoint subsets of triangles outside F whose label XOR equals the label
   of t. Adjoining t gives a vector orthogonal to ker B, hence in im Bᵀ,
   with odd pairing against F. Conversely every matching packing gives such
   subsets. Try subsets up to size four, smaller first, greedily taking free
   matching labels, with a 100,000 candidate budget per cycle. **Only a hit
   certifies equality.** This avoids a solver call without relying on a
   conjectured completeness of the heuristic or the cycle-level T1 shortcut.
4. For misses run ab9z run.py Geometry.score and check, including the exact
   joint fallback. Require agreement on OPT. For a strict gap require the
   independent verify.py exact values, minimize by repeated first successful
   sorted noncycle edge deletion as in ab9z and verify again.
5. replay.py independently decodes graphs, computes the kernel and annihilator
   of im B using ab9z verify.solve and enumerates all cycles with test_min.cycles.
   Require exact stream alignment, an obstruction for each unfillable cycle,
   and a correct fill plus either fan equality or |F| disjoint odd supports
   perpendicular to the kernel. Logs use one graph6 and d header, then one
   decimal fill mask per cycle with support masks when needed, 0 for
   unfillable, ? for fallback. Bit zero is first in lexicographic order.
   Extra files contain fallback supports or the witness and deletion trace.

## Prior information and budget

Pilot commands are collected in `bash experiments/cloud50/wkg-27-ten/pilot.sh`.
At ed23c72, the unchanged ab9z scorer on 128 sorted indices sampled by
Python Random(10) from the unsplit K₄-free file took 0.211 s (1.65 ms/graph).
All 52,070 cycles were in T1 graphs. Structural filtering found 3,817 graphs
at d > 2, maximum d=12. On five sorted indices from this subsequence sampled
by Random(11), ab9z took 16.443 s (3.29 s/graph), including 4,653 region
solves. The new scorer and replay agreed on all 25,191 cycles. The unique
33-edge case at d=12 passed optimized replay on 34,893 cycles. These pilots
remain in the census. Coverage checks were tested before freezing. No other
ten-vertex cycles were scored for this bead.

One pass, no scoring seeds or retries. Local host, six concurrent workers,
one hour wall per shard including replay, 600 s coverage, 1.5 GiB peak RSS
per process, 60 s per ILP. EXHAUSTIVE PASS requires complete verified
coverage and all eight shards passing with no timeouts. FALSIFIED requires
a confirmed gap, taking the first in shard, file and cycle order, stopping
that shard and finishing others. Otherwise any incomplete work, budget
overrun, invalid certificate or disagreement is INCONCLUSIVE. Preserve
logs and file a linked bead for a changed budget or domain.

## Reproduction

Run from the root, generating only missing inputs in a fresh data directory.
The staged inputs are read-only. Local artifacts include source.json, s.log,
s.extra and s.json. Publish the aggregate under results/mathgraph-iixy.json
and interpretation under sandbox-handoffs/mathgraph-iixy.md.

```bash
export MATHGRAPH_DATA="$(mktemp -d)" MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
mkdir "$MATHGRAPH_DATA/wkg-27-min" "$MATHGRAPH_DATA/wkg-27-ten"
geng -q 9 > "$MATHGRAPH_DATA/wkg-27-min/order9.g6"
(
  cd "$MATHGRAPH_DATA/wkg-27-ten"
  for s in {0..7}; do geng -q -k 10 "$s/8" > "$s.g6"; done
  shasum -a 256 *.g6 > SHA256SUMS
)
D=experiments/cloud50/wkg-27-ten
uv run --with scipy==1.18.1 --with networkx==3.7 --with pytest python -m pytest -q "$D" experiments/cloud50/wkg-27-min
nice uv run --with scipy==1.18.1 --with networkx==3.7 python "$D/ten.py"
cat "$MATHGRAPH_ARTIFACT_DIR/mathgraph-iixy.json"
```
