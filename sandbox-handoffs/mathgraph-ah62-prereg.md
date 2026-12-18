# Exact resolution of three J(9) timeouts (mathgraph-ah62)

This is a separate finite test following [iixy](mathgraph-iixy.md), based on
b5217eb. Freeze this file in Git before scoring. Use exactly these graph6
strings and simple cycles (close each back to its first vertex), in order.

| Original shard | Graph | Cycle |
|---|---|---|
| 1 | `ICxvEzm~_` | 0 6 1 8 4 2 5 7 |
| 2 | `IQyvexmfg` | 0 2 8 5 7 4 1 6 |
| 4 | `ICrbenm~_` | 0 3 7 1 6 2 5 8 4 9 |

In each simple K₄-free graph of order ten take the GF(2) edge incidence
matrix B of **all** triangles. Hypothesis for each row C, viewed as an
edge vector, is that C bounds and PACK < OPT. OPT is the minimum number
of triangles in F with BF=C. PACK is the largest number of edge cochains
p with p·C=1 and pairwise disjoint nonempty supports Bᵀp. All costs are one.

1. Decode graph6, check the domain and use wkg-27-min/verify.py for exact
   region search. No MILP. Independently eliminate columns, enumerate
   the whole fill coset and record its size histogram and a minimum fill.
   For a nonboundary require a cochain killing all columns and odd on C.
2. Count possible disjoint singletons a and pairs b using the all-ones
   and complementary membership vectors across fills, as in iixy. Bound
   PACK by both OPT and floor((T+2a+b)/3) for T triangles, rounded down
   to the parity of the cycle. The unused triangles of a packing of the
   opposite parity form another odd support.
3. Seek disjoint actual triangle sets meeting every fill oddly. This
   criterion is sufficient since differences of fills span ker B. Search
   down from the bound by twos, exhausting all larger eligible sizes
   if the bound is loose. It suffices to consider inclusion-minimal
   supports, of size at most dim ker B + 1 by linear independence of
   their membership vectors. Recover explicit edge cochains and check
   parity, nonemptiness and disjointness directly. Require agreement
   between the two exact computations.

PASS requires three verified strict gaps. A verified equality or unfillable
case FALSIFIES the hypothesis. Otherwise unresolved cases (including invalid
inputs, disagreement or resource exhaustion) make the test INCONCLUSIVE.
One sequential local pass, no seeds, no retries, 300 wall seconds and 1 GiB
peak RSS per case. Preserve the original run and its verdict. No inference
about the remaining shard suffixes or gap frequencies.

From the repository root, run
`uv run python experiments/cloud50/wkg-27-ten/timeouts.py`.
Save the JSON output as results/mathgraph-ah62.json with revision, inputs,
checks and witnesses. Test with
`uv run python -m pytest -q experiments/cloud50/wkg-27-ten/test_timeouts.py`.
