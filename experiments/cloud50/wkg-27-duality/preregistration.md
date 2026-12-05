# Disjoint certificates versus minimum triangle fills

Frozen before generation or scoring for mathgraph-msz. Base e0e7deb.
For every finite simple labeled graph G, use all its 3-cliques as triangles.
For a simple cycle C of length at least three, minimize the number of
triangles whose mod-two boundary is C (OPT). For each edge set p meeting C
oddly, form D(p) from triangles meeting p oddly. PACK maximizes the number
of nonempty, pairwise disjoint such supports. Every fill meets each D oddly,
so PACK ≤ OPT. Test equality for every fillable C.

## Exhaustive domain A

Use n from 3 through 6, L from 3 through n, then increasing integer mask of
extra edges in lexicographic pair order (low bit first). Fix C=(0,...,L-1).
This enumerates every graph containing that cycle. For any other labeled
undirected cycle of length L, permuting the vertices gives a bijection of
its entire graph family to this one, preserving the two optima and
infeasibility. Multiply each stratum by n! / ((n-L)! 2L) for labeled-pair
counts. At n<3 the domain is empty. Also compare the four original fixed-cycle
strata with wkg.27 (1,632 total, 1,083 fillable, all tight). Compare original
per-case OPT when the historical log is available.

## Targeted domain B

Exactly one graph/cycle per seed s=0..255 in order, n=7+s mod 4.
Use Python random.Random(s). Start with vertices in range(n), shuffled once.
Choose the first template by s mod 3 (K4, octahedron, wheel respectively).
A wheel uses one hub (first vertex) and a cyclic rim on the next four vertices.
The octahedron excludes pairs at consecutive positions (0,1), (2,3), (4,5)
from the clique. Use the first template-size shuffled vertices in order.
While unused vertices remain, draw a template uniformly in that same order.
Of its k vertices take q=min(k-2, number unused) fresh vertices in shuffled
order; prepend a random.sample of k-q distinct already used vertices, in
sample order. If fewer than k-q are available use K4 with q recomputed.
Glue its edges by union. Finally visit missing pairs in lexicographic order,
adding independently with probability 0.15 until the graph reaches 26 edges
(or the list ends; retain all original template edges even if already dense).
Take the lexicographically first longest undirected cycle (smallest vertex
first, smaller adjacent vertex second). Include unfillable cycles in the
denominator. No replacements.

## Solvers and records

Solve the boundary equations over GF(2), enumerate the full affine solution
coset and minimize Hamming weight. Independently solve the integer triangle
fill model from wkg.27 (an edge on C with zero triangle degree is immediately
infeasible). Check the returned fill's boundary and cardinality. For each
unfillable case verify an explicit dual vector meeting C oddly with zero
triangle support. Use a 60 s limit and zero relative gap per ILP.

For PACK, enumerate edge cochains modulo a lexicographic spanning forest
whose edges are fixed to zero. Every cochain is gauge equivalent to such a
representative by adding a vertex cut, which meets each triangle and C
evenly. Visit all binary assignments to off-forest edges in reflected Gray
order, keeping distinct nonempty triangle masks with odd cycle pairing. With
more than 22 graph edges in B visit at most the first 2,048 assignments, and
always classify this restricted-family packing as a lower bound only.
Remove strict supersets of other eligible masks (a disjoint packing can
replace a superset by a subset). Solve the binary maximum-cardinality
set-packing ILP with one capacity-one row per triangle. Verify every selected
mask from its cochain, its odd cycle pairing, disjointness, and the integer
objective. Require proven solver optimality for an exact value. An exact
gap requires a separate standard-library verifier of both optima.

Run all of A. Upon the first exact gap retain it; if in A finish A before
minimization and omit B. Otherwise scan B until the first exact gap or all
256 seeds. Minimize by trying all noncycle edges in lexicographic order,
accepting the first deletion with a still-fillable strict exact gap,
restarting after each accepted deletion until a full sweep removes none.
Keep the same labeled cycle (isolated vertices are immaterial). Save initial
and edge-deletion-minimal witnesses with explicit edge lists. No gap is
inferred from a restricted packing or unfinished solver.

## Decision and budget

FALSIFIED for a certified and independently verified gap. EXHAUSTIVE PASS
only for the complete finite A with agreement and no gap; B describes the
targeted sample separately. INCONCLUSIVE on budget exhaustion, an A timeout,
unproven A optimum, oracle disagreement, invalid certificate, or failure to
reproduce the historical subset. Report partial denominators, missing cases,
timeouts and any restricted B runs. No retries or changes of seed/budget.
One scorer process, one solver thread, 3,600 s wall time and 4 GiB memory.
Attempt RLIMIT_AS where supported, check peak RSS during search and record
the enforcement method. Log one row per processed fixed-cycle or seeded case
in MATHGRAPH_ARTIFACT_DIR/cases.jsonl. Keep the verdict, denominators,
versions, code and protocol hashes and source revision in result.json.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-duality/run.py
```
