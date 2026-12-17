# The smallest unit-weight fill-packing gap has ten vertices

**FALSIFIED** for the universal equality in the
[preregistration](mathgraph-iixy-prereg.md), frozen at `5785c4d`.
A K₄-free graph on ten vertices has an eight-cycle requiring ten triangles
to fill over GF(2), but admitting only eight disjoint odd certificates.
The [order-nine result](../experiments/cloud50/wkg-27-min/README.md)
excludes every smaller graph (isolates may be added). Thus **n_min = 10**,
also within the K₄-free family. The upper bound below can be checked by
hand. The final lemma gives an elementary proof of the unit-weight shortcut
used in the earlier exhaustive lower bound.

[Machine-readable witnesses](../results/mathgraph-iixy.json) ·
[Standalone verification](../experiments/cloud50/wkg-27-ten/witness.py)

## The first confirmed witness in shard order

Shard 6, graph6 `I?zTf^]~_`. Digits denote vertices, so 047 denotes a
triangle. The graph is tripartite with parts 0123, 456, 789. Its edges are

```text
04 05 06 07 08 09   14 15 17 18 19   24 26 27 29   35 36 38 39
47 48 49 57 58 59 67 68 69
```

Take C = (1,4,8,3,9,2,7,5,1). Write B for the edge-by-triangle
incidence matrix of all 23 triangles. A fill F satisfies BF=C. An odd
certificate p is an edge set with p·C=1, and its support is Bᵀp.
Such a support meets every fill oddly since (Bᵀp)·F=p·C.

### Minimum fill

The first row is a fill. The other four are independent zero-boundary
chains, each the octahedron on a different selection of two vertices per part.

```text
F   147 148 149 157 158 159 247 249 358 359
z1  047 048 057 058 147 148 157 158
z2  047 049 057 059 147 149 157 159
z3  047 049 067 069 247 249 267 269
z4  058 059 068 069 358 359 368 369
```

The triangles 158, 159, 269, 369 are private to the respective rows z1–z4.
Omit these four columns from B. Each of the following edges occurs in just
one remaining triangle when read in order, removing that triangle each time.

```text
69 18 48 19 14 15 57 29 49 04 09 05 07 06 24 26 58 35 36
```

This certifies 19 independent columns. The four chains therefore span
ker B. Adding the 16 subset sums to F gives eight fills of size 10, five
of size 12, two of size 14 and one of size 16. Hence OPT = 10.

### Maximum packing

These eight edge sets give pairwise disjoint supports.

| p | Bᵀp |
|---|---|
| 18 48 | 048 158 |
| 57 | 057 157 |
| 29 | 249 269 |
| 27 | 247 267 |
| 39 | 359 369 |
| 38 | 358 368 |
| 19 26 29 49 67 | 049 067 159 |
| 15 17 18 26 27 39 47 59 69 | 047 059 069 148 |

For the converse, label each triangle by the indices of z1–z4 containing it.
A support must have zero XOR of labels and meet F oddly. No triangle has
empty label, so no singleton works. A pair needs equal labels and exactly
one triangle in F. Only four labels appear on both sides.

| Label | In F | Outside F | Maximum disjoint pairs |
|---|---|---|---:|
| {1} | 148 158 | 048 | 1 |
| {1,2} | 147 157 | 057 | 1 |
| {3} | 247 249 | 067 267 269 | 2 |
| {4} | 358 359 | 068 368 369 | 2 |

Ten supports would need at least 6·2 + 4·3 = 24 triangles. There are
only 23. Nine supports are also impossible. The cochain of all edges has
support all triangles and even pairing with C. Adding the nine cochains
to it would give an odd certificate supported on exactly the unused
triangles, producing a tenth support. Thus PACK = 8.

### A second witness and a general bound

For any fillable simple cycle, if at most a disjoint singleton supports and
at most b disjoint pair supports can occur among T triangles, then
3 PACK ≤ T + 2a + b by counting used triangles. A maximum packing has the
parity of the cycle length, by the same unused-triangle argument. The
verifier counts singletons and pairs from triangle membership vectors
across all fills. A singleton requires all ones and a pair requires
complementary vectors.

Shard 7, graph6 `I?zVevm~_`, has Hamiltonian cycle (0,4,1,6,9,2,8,5,3,7,0).
Its 16 fills have sizes 12 (twelve) and 16 (four). Here T=23, a=3 and b=5
give PACK ≤ 11, hence ≤ 10 by parity. The ten cochains in the JSON attain
this. For both witnesses, deleting any one noncycle edge restores equality
or makes the cycle unfillable. The tests verify all 20 and 18 deletions,
respectively. This is single-edge minimality for the given cycles.

## Why the low-dimensional shortcut suffices

The runs used [lpo5 T1](mathgraph-lpo5.md), which invokes Seymour (1977).
Here is a separate argument for the unit weights needed here. It applies
to any fillable C with d = dim ker B ≤ 2. Fix a fill F and label each
triangle t by the vector u(t) of its entries across a kernel basis. All
fills have indicators F(t) + h·u(t) as h ranges over GF(2)ᵈ. A triangle
set is a support exactly when its labels sum to zero and it meets F oddly.
Indeed the first condition puts its indicator in (ker B)⊥ = im Bᵀ, and
the second gives the required pairing with C.

Every label-zero triangle in F gives a singleton support and occurs in
every fill. For each nonzero label, pair as many triangles in F as possible
with distinct triangles outside F of that label. Each pair gives a support
and costs exactly one in every fill. Set these disjoint singletons and
pairs aside. Within each remaining nonempty nonzero label class, F is
constant, and changing h toggles the whole class or none of it.

If the remaining labels are independent, choose h to clear every such
class. The supports already chosen then attain the size of this fill.
The only dependent case is d=2 with all three nonzero labels remaining.
Their sum is zero, so the possible toggle patterns are the four even
patterns. If F occupies an even number of classes, clear them all. If
it occupies an odd number, leave just a smallest class occupied, of
size m. Form m disjoint triples taking one triangle from each class.
Each triple has label sum zero and meets F oddly. This again gives a
packing matching the fill. Thus the skipped cases in both ab9z and iixy
have equality without any external characterization of binary clutters.

## Run and limitations

The [record](../results/mathgraph-iixy.json) is the unedited aggregate from
`.gc/artifacts/mathgraph-iixy/host-5785c4d/`. The two labeled-graph counts
agree at 8,529,223,076,239 across 2,894,632 isomorphism classes. Both rank
passes agree on the 3,817 graphs requiring cycle checks. The local run
used the staged inputs and the preregistered command with uv's offline flag.

- Shards 0, 3 and 5 completed with equality on all fillable cycles.
- Shards 6 and 7 stopped replay at their respective first confirmed gaps.
- Shards 1, 2 and 4 are inconclusive. Each reached the 60 s limit with
  `Joint J(9) returned status 1`. Their interrupted cases are recorded in
  mathgraph-ah62. No retry was made.

The aggregate cycle and solver counts omit the interrupted shards. They
describe replayed prefixes on the others, excluding the gap cycles themselves.
The run establishes existence. It cannot estimate gap frequency or exclude
other examples. No search of graphs containing K₄ is needed for the minimum.

Reproduce the census with the [frozen commands](mathgraph-iixy-prereg.md).
For the two exact gaps and deletion checks alone, run from the repository root

```sh
D=experiments/cloud50/wkg-27-ten
python3 "$D/witness.py"
uv run python -m pytest -q "$D/test_witness.py"
```
