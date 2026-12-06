# Unit-weight fill packing through seven vertices

Frozen for mathgraph-gx8 on base 13c6acd before scoring. For every finite
simple undirected graph on at most seven vertices take all its 3-cliques as
triangles. For each simple unoriented cycle C of length at least three, a
fill is a set of triangles whose symmetric difference of boundaries equals
the edge set of C. OPT is its minimum cardinality when a fill exists.
A certificate is an edge set p meeting C oddly. Its support consists of
triangles meeting p oddly. PACK is the maximum cardinality of a collection
of certificates having nonempty, pairwise disjoint supports. Every fill
meets each support oddly by mod-two double counting, hence PACK ≤ OPT.
Test whether equality always holds on this finite domain with unit weights.

## Order, oracles and controls

Visit every graph in NetworkX 3.7 graph_atlas_g in atlas index order
(1,253 entries, 1,044 of order seven). Visit all simple cycles in
lexicographic tuple order, starting at the least vertex and taking the
orientation with smaller second vertex. Include unfillable cycles. Within
one graph it is sufficient to solve the first cycle of each automorphism
orbit, then transport the edge and triangle witnesses by an explicit
vertex permutation. Verify certificates on each individual cycle. Do not
identify cycles by length alone. No random sampling.

On orbit representatives enumerate the entire affine GF(2) fill coset
using unchanged msz exact_fill. Cross-check the value and a minimum fill
with the original fill MILP, including its zero-degree infeasibility check.
For an unfillable cycle check an odd edge cochain with empty triangle
support. For a fillable cycle descend from OPT using w8j's joint k-cochain
feasibility model, stopping at the first feasible k. Only a proven
infeasibility permits a descent. Verify every odd pairing and disjoint
support. A size-k packing and size-k fill certify equality directly.

For every cycle through six vertices compare (OPT, PACK) or unfillability
to the relabeled msz fixed-cycle case. Use its original log if staged, or
recompute with unchanged msz.score. Check the historical atlas totals
(2,151 cases, 1,865 fillable). Within the scan report all cycles in the
atlas copies of the minimized 0ud graph and K7 as targeted unit controls.
If a verified gap ends the scan before either control is complete, finish
those controls separately in atlas/cycle order and distinguish them from
the search prefix. For a complete scan require the historical 0ud catalog
denominators of 41,839 cycles and 34,286 fillable.

## Decision and limits

EXHAUSTIVE PASS only on full coverage, complete controls, agreement and
zero timeouts. FALSIFIED at the first independently verified PACK < OPT.
Save the original labeled witness. Try deleting noncycle edges in sorted
order, keeping the first still-fillable strict gap and restarting, until a
full sweep keeps none. Recompute both optima with the separate msz
standard-library brute-force verifier on the original and reduced cases.
On the reduced certificate clutter use the 0ud Q6 deletion/contraction
search with all weights one and replay any minor found. Report unfinished
minor or minimization work explicitly. A timeout, invalid certificate,
oracle disagreement or budget exhaustion without a verified gap yields
INCONCLUSIVE. Stop on such a failure and report the prefix.

One scoring process, one solver thread, 60 s per ILP, 10,800 s total,
8 GiB (address-space limit if supported and peak RSS checks). Log every case
in MATHGRAPH_ARTIFACT_DIR/cases.jsonl with atlas index, cycle, and fill and
cochain masks indexing sorted triangles or edges from bit zero. Save gap
evidence there and summarize in result.json with revision, source hashes,
versions, limits and counts. Replay the log independently, checking domain
coverage and all witnesses. The finite verdict makes no extrapolation.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 --with networkx==3.7 python experiments/cloud50/wkg-27-unit7/run.py
```
