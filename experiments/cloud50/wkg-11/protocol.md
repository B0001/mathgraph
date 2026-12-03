# Preregistered protocol for mathgraph-wkg.11

For finite connected simple undirected graphs, use the combinatorial Laplacian
(L=D-A). Test whether the multiset of vertex diagonals of (e^{-tL})
distinguishes at least 20% of eligible unordered pairs on the specified domain
(the threshold and minimum of 15 pairs come from the bead). Eligible pairs are
nonisomorphic with identical integer Laplacian characteristic coefficients and
sorted degree lists. The degree histogram is the baseline and has zero
recoveries by construction. Compare against the separate multiset of vertex
tuples (((L^k)_{vv})_{k=1}^4), which keeps moments aligned at each vertex.

Use two families. Enumerate all connected graphs of order 1 through 7 in
NetworkX's Graph Atlas, skipping the empty and disconnected entries. Generate
one Godsil–McKay switch candidate for each Python Random seed 0 through 127.
Take four independent vertices and eight outside vertices. In consecutive
outside pairs assign a uniformly sampled two-subset of the switching set to
the first vertex and its complement to the second. Sample outside edges in
lexicographic order with probability 1/2. Switch all two-subsets to their
complements. Every switching vertex has four outside neighbours before and
after the switch, and each outside vertex keeps its degree. Check connectivity
and certify each connected candidate by exact characteristic coefficients and
degree lists. Within each family, deduplicate graphs up to isomorphism inside
eligible buckets and enumerate all unordered pairs in those buckets. Pool
family counts by pair, with family results also shown separately. The families
have disjoint orders. There are no retries.

At each of (t=1/4,1/2,1), compare sorted heat diagonals via exact rational
intervals for (e^{t(dI-L)}), where (d) is the common maximum degree.
The positive common factor (e^{-td}) preserves equality and ordering.
Use Taylor terms through 96. The shifted matrix is nonnegative with row
sum (d), so the omitted remainder lies between zero and
((td)^{97}/97! cdot (1-td/98)^{-1}). A disjoint interval at any sorted
rank and scale certifies recovery. Identical multisets of per-vertex shifted
power diagonals through order (n-1) certify equality at all scales by
Cayley–Hamilton using the shared characteristic polynomial. Classify all
other cases as unresolved. Record per-scale recovered counts and the
short-moment baseline separately. Save the smallest tested pair by
(order, edge count, graph6 identifiers) per family and heat classification,
and all pairs outside the patch. Exact enumeration on the fixed domains
supports an empirical verdict about the broader hypothesis.

Report INCONCLUSIVE for fewer than 15 eligible pairs, any unresolved pair,
failed certification, or a prerequisite or budget shortfall. Otherwise
report PASS if at least one fifth of eligible pairs are recovered at any
registered scale, or KILLED if fewer are recovered. Stop within 25 wall-clock
minutes and 4 GiB, as specified by the bead. Use integer arithmetic throughout
the experiment. Before outcome inspection, verify a small exact oracle,
relabeling invariance, a positive interval comparison and rejection when
intervals only touch. Use no corpus inputs for the experiment.

Run from the checkout root with the locked environment installed
(`uv sync --locked`). Set `MATHGRAPH_ARTIFACT_DIR` to an existing directory
for full evidence and the search log.

```sh
uv run --locked python -m unittest discover -s experiments/cloud50/wkg-11 -v
(
  ulimit -v 4194304
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout --signal=KILL 1500s \
    uv run --locked --no-sync python experiments/cloud50/wkg-11/search.py \
    --summary experiments/cloud50/wkg-11/verdict.json \
    --evidence "$MATHGRAPH_ARTIFACT_DIR/wkg-11-pairs.json"
) > "$MATHGRAPH_ARTIFACT_DIR/wkg-11-search.log" 2>&1
```
