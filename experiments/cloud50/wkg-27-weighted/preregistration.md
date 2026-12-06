# mathgraph-0ud preregistration

Base revision `7b164f8f2157adb1f5efac8b12336dfed92e4c39`. The
interrupted worker left a domain-size probe only. This protocol is frozen
before scoring any weighted objectives. Its SHA-256 and that of the scorer
and independent verifier are saved at run start.

## Statement and theorem

For every simple graph on at most seven vertices, every fillable undirected
simple cycle C of length at least three, and every nonnegative integer
triangle weight w, test whether PACK_w = OPT_w. Let A be the edge-by-triangle
boundary matrix of the flag 2-complex over GF(2). A fill x satisfies Ax = C,
and OPT_w is its minimum weight. A certificate is an edge cochain p with
p dot C = 1. Its support is the set of nonzero coordinates of A^T p.
PACK_w is the maximum cardinality of a multiset of such supports with
coordinate capacities w. Every support meets every fill oddly.

The packed clutter is the inclusion-minimal certificate supports. Its
blocker is the minimal fills. Indeed, if C does not lie in the span of the
columns indexed by a triangle set U, a separating cochain annihilates those
columns and pairs with C to 1, so U misses a certificate. If C lies in the
span, U contains a fill and hits every certificate. The row space of A is
a binary cycle space (take any matrix with this nullspace), and the odd
vectors are signed by any fixed fill x via x dot A^T p = C dot p.
An odd support with a proper nonzero cycle subset either contains a proper
odd subset directly, or loses a proper even subset by symmetric difference
to give one. The minimal odd supports are therefore exactly the odd circuits
of a signed binary matroid.

Seymour's 1977 paper gives the matroid-wide characterization by binarity and
exclusion of the dual Fano matroid. Its signed binary formulation, restated
and proved in Guenin's Theorem 1.1, says that the clutter of odd circuits
packs to the weight of a minimum cover for **all** nonnegative integer
weights iff it has no Q6 clutter minor. Q6 has the six edges of K4 as its
ground set and the four triangles as its members. Here that criterion applies
to the **certificate** clutter, with fills as covers. The two sources are
[P. D. Seymour (1977), JCTB 23, 189–222](https://doi.org/10.1016/0095-8956(77)90031-4)
and [B. Guenin (2002), JCTB 86, 273–279](https://doi.org/10.1006/jctb.2002.2127),
with [Theorem 1.1 in the author preprint](https://citeseerx.ist.psu.edu/document?doi=ba58fcf404e4cdce3b7330cd6d9dbe6bf8d157d5&repid=rep1&type=pdf#page=2).

## Domain and order

Use NetworkX 3.7 `graph_atlas_g()` and record its atlas file SHA-256.
There are 1,253 graph representatives on 0–7 vertices. Keep their atlas node
labels and lexicographically sort undirected edges and triangles. Rotate
each simple cycle so it starts at its smallest vertex, and take the lesser
direction lexicographically. Traverse the resulting cycles in lexicographic
order. Determine fillability by GF(2) elimination. Unfillable cycles have no
weighted score.

First run the unit baseline for all graphs through six vertices in ascending
atlas order. Relabel each cycle to (0, ..., L-1), then label its remaining
vertices in ascending order. The resulting fixed-cycle row in the msz
`cases.jsonl` provides the two exact unit optima or the unfillable status.
Then score weighted cases in descending graph atlas index, which puts dense
seven-vertex graphs first. Within each fillable cycle:

1. With m <= 10 triangles, enumerate every binary vector in integer mask
   order, bit j giving the capacity of triangle j. With m > 10, draw 64
   binary vectors.
2. Draw 64 ternary vectors. For either draw block, use seeds 0–63 in order
   with a fresh `random.Random(seed ^ case_hash)` per vector and call
   `randrange(2)` or `randrange(3)` once per triangle in triangle order.
   Retain repeated draws as distinct records.

`case_hash` is the big-endian integer of the full SHA-256 digest of ASCII
compact JSON `[n,edges,cycle]` with separators comma and colon and no
trailing newline. All prescribed vectors stay in the denominator even when
the first verified gap stops scoring. The unit baseline is a separate control.

## Exact solvers and verification

The weighted fill MILP minimizes w dot x with binary x and integer parity
slacks z subject to Ax - 2z = C over the integers. The packing ILP maximizes
the sum of nonnegative integral multiplicities of the explicit minimal odd
supports, subject to capacities w. Cochains supported off a spanning forest
represent every cochain modulo vertex cuts. Vertex cuts pair evenly with
every triangle and cycle. At most 2^15 cochains are needed for graphs through
seven vertices. Enumerate their distinct supports once per graph. When C
is fillable the support determines the pairing with C, so one cochain per
support suffices. Compute the minimal nonzero row-space supports once per
graph and filter for odd pairing, using the odd-subset argument above.

Use both SciPy 1.18.1 HiGHS models at zero relative gap and check decoded
fill boundaries, certificate pairings, integer capacities and objectives.
If an allowed packing column does not exist, its optimum is zero. This and
a verified zero-cost fill close both models algebraically when C is in the
span of zero-weight triangles. For fewer than 14 triangles, independently
enumerate every triangle subset once per graph, index by boundary, and
check OPT_w against the minimum over matching subsets. Reuse an exact result
for duplicate weights within a cycle.

Certify any strict solver gap independently using a standard-library
meet-in-the-middle enumeration of triangle subsets and a recursive integer
packing oracle over all admissible supports obtained by enumerating edge
cochains directly. Save the original and minimized instances with edge
lists, cycles, ordered triangles and weights, fill masks, packing cochains
and independent optima. For minimization, try deleting each noncycle edge
in lexicographic order, with the surviving triangles inheriting their
weights. Then try a unit decrease to each positive capacity in triangle
order. Restart with edge deletion after each accepted move. Accept a move
only when the new case remains fillable and has an exact strict gap. Record
if minimization cannot finish. This is local minimality under those moves.

On the minimized witness, search the certificate clutter for a Q6 minor.
Delete the zero-capacity coordinates first, then depth-first contract or
delete other coordinates, trying contractions before deletions and using
triangle order within each choice. Compare any six-element minor to the
K4 triangle incidence by permutation. Cap this secondary search at 60
seconds and 100,000 visited states. Record a successful minor sequence and
relabeling, or the reason the search ended.

## Decision, limits, and outputs

Use one process and one solver thread, 8 GiB and 3 h wall time, with a
60-second limit per ILP. Use an address-space limit where supported and
monitor peak RSS. A verified strict gap falsifies the statement, and
scoring stops at the first such gap. PASS requires equality for every
scheduled score and all baseline and oracle checks, with zero timeouts.
A timeout, disagreement or uncovered required case without a verified gap
makes the result INCONCLUSIVE. The small binary weight domain is exhaustive
when it is exhausted. The seeded arms cover only the sampled vectors.

Write `cases.jsonl`, `protocol.json`, and any `witness.json` under
`MATHGRAPH_ARTIFACT_DIR`. Record planned and reached denominators, optima,
versions, resource enforcement, timeouts, hashes and verdict in
`result.json`. The README records the reproduction command and checks.
