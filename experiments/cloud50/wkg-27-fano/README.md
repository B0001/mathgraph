# Unit-weight fill packing fails on sixteen vertices

**FALSIFIED** (mathgraph-wktq). Unit-weight fill packing is not always exact. One
16-vertex graph has a fillable 6-cycle with OPT = 18 and PACK = 14. The verdict
is a proof by an exact finite certificate. The standard-library verifier rebuilds
the graph, recomputes both optima from the edge list, and replays 14 explicit
certificates.

The definitions follow the gx8 preregistration. Triangles are all 3-cliques and
boundaries are taken mod 2. OPT is the fewest triangles with boundary C. PACK
is the most edge sets p with |p ∩ C| odd whose supports δp are nonempty and
pairwise disjoint. The b6a result still stands: OPT = PACK on every fillable
cycle with at most 8 vertices.

## The witness: the Fano book

- **Base.** Hubs 0, 1, 2. Middles 3 and 4 join hubs 0 and 1, middles 5 and 6 join
  hubs 1 and 2, and middles 7 and 8 join hubs 2 and 0. This gives 9 vertices
  and 12 edges, and the base is bipartite.
- **Hexagons.** For s = s₀ + 2s₁ + 4s₂ in 0..7, the hexagon H_s is
  `0 – (3+s₀) – 1 – (5+s₁) – 2 – (7+s₂) – 0`. Each H_s is an induced 6-cycle.
- **Apices.** Apex 8 + s is joined to the six vertices of H_s, for s = 1..7.
- **Cycle.** C = H₀ = `0-3-1-5-2-7`.

The graph has 16 vertices, 54 edges and 42 triangles. It contains no K4, and
dim Z₂ = 3. Its graph6 string is `OEpbDA_zVe\W|GzG]SFT?`, and `result.json`
also stores the edge list.

## Why OPT = 18 and PACK = 14

1. **Fills are unions of whole cones.** The base is bipartite and the apices are
   pairwise nonadjacent, so every triangle contains exactly one apex. Each spoke
   `x v` lies in exactly two triangles, both in the cone of x. A 2-chain whose
   boundary contains no spoke therefore contains all or none of each cone.
2. **Only Fano lines fill C.** Let D₀₁, D₁₂, D₂₀ be the 4-cycles of the base.
   Then ∂(cone s) = H_s = H₀ + Σ sᵢDᵢ, and H₀, D₀₁, D₁₂, D₂₀ are independent.
   So a set S of cones fills C exactly when |S| is odd and Σ_{s∈S} s = 0. In
   PG(2,2) that means S is a line (3 cones, 18 triangles) or the whole plane
   (42 triangles).
3. **Every support meets at least three cones.** A support δp meets every fill
   oddly, so its cone-parity vector is odd on all 7 lines. No set of one or two
   points does that, because two points miss the two lines that avoid both.
   Hence |δp| ≥ 3 and PACK ≤ 42/3 = 14.
4. **Fourteen fit.** Take any set y made of one triangle from each cone of a
   line L. Its cone parities are odd on every line, since lines meet in one or
   three points. They are even on every 2-cycle, since the 2-cycles are the line
   complements. So y is orthogonal to ker ∂ and pairs oddly with a fill, which
   makes y = δp for some p that is odd on C. Give each line two such
   certificates. Every cone lies on three lines and has six triangles, so the
   14 supports can be chosen disjoint.

The verifier does not use this argument for the Fano book. It computes the
kernel of the boundary map and a fill by GF(2) elimination, and then:

- finds OPT = 18 by enumerating all 8 fills;
- checks that no set of one or two triangles can be a certificate support, which
  gives PACK ≤ 14 (there are 1,512 possible supports of size 3);
- replays the 14 stored certificates for odd parity on C and disjoint nonempty
  supports.

## A family, checked through the cone lemma

The same construction works for any set P of nonzero points in F₂^r:

- start from the doubled r-cycle;
- add one cone per point of P;
- take the uncone big cycle as C.

The verifier checks the cone lemma on each instance (one apex per triangle, two
triangles per spoke, all fill generators made of whole cones). It then:

- computes OPT over every fill;
- finds the exact maximum packing of cone-parity patterns by branch and bound;
- replays explicit certificates that reach that maximum.

| Book | Vertices | \|C\| | Cones × triangles | dim Z₂ | OPT | PACK |
|---|---:|---:|---:|---:|---:|---:|
| Fano, P = PG(2,2) | 16 | 6 | 7 × 6 | 3 | 18 | 14 |
| P = PG(3,2) | 27 | 8 | 15 × 8 | 10 | 24 | 16 |
| K5 signature book, P = {e_u + e_v} | 22 | 8 | 10 × 8 | 5 | 24 | 20 |

These instances and the general statements behind them are in
[`sandbox-handoffs/mathgraph-lpo5.md`](../../../sandbox-handoffs/mathgraph-lpo5.md):

- dim Z₂ ≤ 2 forces exactness for every weighting, so the Fano book's d = 3 is
  as small as possible;
- PACK on projective books is a binary coding problem, and OPT/PACK → at least 2;
- signature books over expanders have OPT/PACK = Ω(log n).

## Reproduce

```bash
uv run python experiments/cloud50/wkg-27-fano/verify.py      # about 2 s and 30 MB; writes result.json
uv run python -m pytest experiments/cloud50/wkg-27-fano/test_fano.py
```

`result.json` records the source revision, the verifier's SHA-256, the Fano
edge list, cycle, fill sizes, support counts and certificates, and the table
above. The test re-derives OPT and the bound PACK ≤ 14, then replays the stored
certificates. It also checks that toggling any single edge of a certificate
breaks the replay.

**Independent cross-check with the existing HiGHS oracles from wkg-27-joint.**
This command prints `18 [0, 1]` after about one minute. The 18 is OPT from
`opt_of`, which checks coset enumeration against the fill MILP. The `0` means
the joint ILP J(14) found a packing that `valid_collection` accepts. The `1`
means J(15) hit its 60 s time limit, which is inconclusive. The bound PACK ≤ 14
therefore rests on the exact support-size certificate above.

```bash
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 python -c "
import importlib.util, json, sys; sys.path.insert(0, 'experiments/cloud50/wkg-27-joint')
s = importlib.util.spec_from_file_location('j', 'experiments/cloud50/wkg-27-joint/run.py')
J = importlib.util.module_from_spec(s); s.loader.exec_module(J)
d = json.load(open('experiments/cloud50/wkg-27-fano/result.json'))['fano_book']; E = [tuple(e) for e in d['edges']]
e, idx, _, T = J.prior.flag_complex(E); c = J.prior.cycle_mask(idx, d['cycle'])
print(J.opt_of(E, d['cycle']), [J.joint(e, T, c, 6, k)[0] for k in (14, 15)])"
```

## Provenance and scope

The construction was found on 2026-12-08 in an exploratory session, by reasoning
about Seymour's Q6 and Fano-clutter obstructions. It was not found by a
preregistered search. The claim is about one fixed finite object, so the search
history does not affect the verdict. A networkx check confirmed that this
labeling is isomorphic, with C fixed, to the session's original.

The historical bounds here were 9 ≤ n_min ≤ 16. The later
[order-nine census](../wkg-27-min/README.md) and
[ten-vertex witness](../../../sandbox-handoffs/mathgraph-iixy.md)
settle n_min = 10. The gap ratio is tracked in mathgraph-3e9z.
