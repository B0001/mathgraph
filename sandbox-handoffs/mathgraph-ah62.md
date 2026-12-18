# Three exact gaps after the J(9) timeouts

**PASS.** Each of the three [preregistered](mathgraph-ah62-prereg.md)
cycles needs ten triangles to fill and admits exactly eight disjoint odd
certificates. The third cycle visits all ten vertices. This resolves the
interrupted cases only. The [original census](mathgraph-iixy.md) still has
unexamined shard suffixes and its minimum order remains ten.

[Exact witnesses and timings](../results/mathgraph-ah62.json) ·
[Scorer](../experiments/cloud50/wkg-27-ten/timeouts.py) ·
[Independent check](../experiments/cloud50/wkg-27-ten/test_timeouts.py)

| Shard | Graph6 | Cycle length | Triangles | Fill size × multiplicity | Maximum disjoint pairs |
|---|---|---:|---:|---|---:|
| 1 | `ICxvEzm~_` | 8 | 23 | 10×8, 12×4, 14×4 | 7 |
| 2 | `IQyvexmfg` | 8 | 22 | 10×6, 12×1, 16×1 | 6 |
| 4 | `ICrbenm~_` | 10 | 21 | 10×7, 14×1 | 7 |

## Checking the upper bounds

Number edges and triangles lexicographically from bit zero. The JSON gives
a minimum triangle mask (`fill`), eight edge masks (`phis`) and their
triangle masks (`supports`). The independent test splits the triangles in
half, lists all subset boundaries in each half and joins pairs whose XOR
is the cycle. This gives every fill once. It also checks each cochain
directly on the cycle and every triangle.

Label each triangle by its membership bits across fills sorted by increasing
mask. The XOR of the labels in an odd support must be all ones, since it
meets each fill oddly. No triangle has that label here. A pair requires
complementary labels, so the smaller multiplicity in each complementary
pair of classes limits its contribution. With T triangles and at most b
disjoint pairs, k supports require at least 3k − b triangles. Also a maximum
packing is even here. For odd k the sum of the cochains plus the all-edge
cochain gives another odd certificate supported on the unused triangles.

Thus in shards 2 and 4, 3k ≤ 28 gives k ≤ 8 by parity. In shard 1, ten
supports would require exactly seven pairs and three triples, using every
triangle. Taking seven pairs exhausts the smaller side of every complementary
class. The nine remaining labels in hexadecimal, including multiplicity, are

```text
ff00  a5a5  a55a  9999  9966  3333  33cc  f0f0  f0f0
```

Only three triples XOR to ffff. They all require the single ff00, together
with one of (a5a5, a55a), (9999, 9966), (3333, 33cc). Hence ten is impossible
and parity again gives eight. This argument independently confirms the
exhaustive support search and the region calculation.

## Reproduction

The protocol was frozen at 1095ad9. The one scored pass used 8dd37ae,
without an MILP retry. From the repository root run

```sh
uv run python experiments/cloud50/wkg-27-ten/timeouts.py
uv run python -m pytest -q experiments/cloud50/wkg-27-ten/test_timeouts.py
```

The first command prints a fresh record with current revision and resource
measurements. The second includes the independent proof check on the saved
record. The first unanswered fallback in each local iixy log corresponds
to cycle 4297, 2274 and 654 respectively (one-based within its graph).
To check those offsets against the original host artifacts, run

```sh
D=.gc/artifacts/mathgraph-iixy/host-5785c4d
for s in 1 2 4; do
  awk -v n="$(wc -l < "$D/$s.extra")" '
    /^I/ {g=$1; row=0; next}
    {row++}
    / \?$/ && ++i>n {print g,row; exit}
  ' "$D/$s.log"
done
```
