# A 56-vertex graph with unit-weight fill gap 77/36

**mathgraph-wens.** The deterministic construction passes. Its minimum fill
has 154 triangles and its maximum packing has 72 certificates. This gives
an upper bound of 56 on the least possible vertex count for a ratio of at
least two. Minimality remains open.

Both sampled arms are **inconclusive** under the
[preregistration](mathgraph-wens-prereg.md) at c566baa. The 128 sampled
caps and 144 sampled parity books all have explicit packings that rule
them out. The construction below was a separate registered arm.

## Construction and proof

Work over GF(2). Let g = x¹¹ + x⁹ + x⁷ + x⁶ + x⁵ + x + 1. Let P consist
of the 23 remainders of xʲ modulo g for 0 ≤ j < 23, encoded with bit i
equal to the coefficient of xⁱ. This choice is inspired by the binary
Golay code. The finite checks below require no coding tables.

Use the [book construction and certificate definitions](mathgraph-lpo5.md#t2-books-reduce-fill-packing-to-a-covering-problem-on-f₂r)
with r = 11. Join hub i to hub i+1 modulo 11 via two distinct paths of
length two. For s ∈ P add a new apex adjacent to the 22 vertices of Hₛ,
the cycle taking path sᵢ on segment i. The cycle to fill is H₀. The graph
has 33 base vertices, 23 apices, 550 edges and 506 triangles.
[The evidence](../results/mathgraph-wens.json) contains the sorted points,
edge list, cycle and all 72 edge certificates in the first case.

**Minimum fill.** Every triangle belongs to exactly one cone. Every spoke
is incident to two consecutive triangles of that cone. Its boundary
coefficient must be zero, so a fill takes whole cones. The boundary of a
cone is H₀ plus the segment squares selected by the bits of s. These
squares and H₀ are independent, so a fill selects an odd number of
points with XOR zero. In power order the subsets with XOR zero are
precisely the multiples of g of degree below 23, including zero. Enumerate
the 2¹² multipliers of degree below 12 and retain the odd-weight products.

| Number of points | 7 | 11 | 15 | 23 |
|---|---:|---:|---:|---:|
| Odd products | 253 | 1,288 | 506 | 1 |

Thus OPT = 22 · 7 = 154. The original run also solved the triangle
boundary equations and enumerated all 2¹¹ fills independently.

**Maximum packing.** A certificate is an edge set meeting H₀ oddly. Its
support consists of triangles meeting it oddly. In each cone the parity
of its support size is its parity on Hₛ, since all spokes cancel. Thus
for some h (the certificate's parities on the 11 segment squares), the
cones with odd support size form Zₕ = {s ∈ P with h·s = 0}. Enumerating
all 2¹¹ choices of h gives exactly the same set of bit vectors as the
odd products above. Each support therefore needs at least seven triangles.
Disjointness gives PACK ≤ ⌊506/7⌋ = 72. Equivalently the packing LP dual
places weight 1/7 on each point. The 72 saved certificates all meet H₀
oddly and use 504 distinct triangles. This proves equality and gives
OPT/PACK = 154/72 = 77/36 > 2.

**Why the deletion sweep kept every point.** The verifier checks that
each point lies in 77 of the 253 seven-point patterns and each pair in
21. After deleting one point a seven-point fill avoiding it remains.
Give each pattern that contained the removed point multiplicity 22/21
on its remaining six points. This fractional packing loads each surviving
point exactly 22 times and has value 77 · 22/21 > 78. Hence no LP dual
can certify the required integer upper bound of 77 after a single
deletion. This argument leaves the integer question open.

## Sampled exclusions

| Arm | Domain | μ = 3 | μ = 5 | Unresolved |
|---|---|---:|---:|---:|
| Maximal caps | r = 9, 10, seeds 0–63 | 0 | 128 | 0 |
| Random parity | r = 9–14, m = 2r, 3r, 4r, eight draws per cell | 110 | 34 | 0 |

For every draw the saved list contains more than rμ functionals and uses
each point at most 2r times. By T2 this is a strict exclusion, even for
the one HiGHS timeout (r = 10 cap, seed 6, 52 functionals against 50).
The independent checker reconstructs all draws, checks maximality for the
caps and computes μ by testing triples and then pair versus triple XORs.
No draw was unfillable. The sample does not settle existence for all
caps at either rank or the separate exhaustive r = 7 question.

## Reproduction

The run at 5c92856 used Python 3.12.13, NumPy 2.5.1 and SciPy 1.18.1.
The JSON includes source digests, all inputs and the run's wall and RSS
measurements. From the repository root, replay the saved evidence with
the standard library, run the controls, or regenerate to a fresh path.

```sh
uv run python experiments/cloud50/wkg-27-gap/replay_wens.py
uv run --offline --with scipy==1.18.1 python -m pytest -q experiments/cloud50/wkg-27-gap
uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/wens.py --output "$(mktemp -d)/wens.json"
```

A time-limited solver may return a different incumbent. The saved lists
and edge certificates suffice for replay without SciPy or time limits.
