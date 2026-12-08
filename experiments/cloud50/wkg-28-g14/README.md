# mathgraph-gdi4 option 3: the least n is 14

**Verdict: settled. The smallest Z-acyclic noncollapsible flag 2-complex
has 14 vertices.** The lower bound is this repo's exhaustive negatives:
bw4 (n ≤ 10), t98 (n = 11), 3tz (n = 12) and 0zo (n = 13). The upper bound
is three explicit 14-vertex graphs from Espinoza, Frías-Armenta,
Hernández-Amador and Hernández-Hernández, *Graph reductions and the
topology of flag complexes*, arXiv:2611.37649v1 (27 Nov 2026), Table 1.
`verify.py` re-certifies them with this repo's own bw4/3tz code, so the
upper bound does not rest on the paper's software.

| graph | graph6 | E | T | t(e) histogram | H̃(K(G); Z) |
|---|---|---|---|---|---|
| G14a | `M?b@bFHNEk@~|k}U?` | 44 | 31 | 2: 39, 3: 5 | 0 |
| G14b | `M?B@thku?~Lylk}[?` | 45 | 32 | 2: 40, 3: 4, 4: 1 | 0 |
| G14c | `M?r@d`ifbiFfo}~o?` | 45 | 32 | 2: 39, 3: 6 | 0 |

For each graph, `verify.py` checks the following:

- **K₄-free.** So K(G) is the whole flag complex.
- **In the 3tz reduced class.** n12's `predicates` returns 7: GF(2)-independent
  triangles, every edge in at least 2 triangles, and χ = 1.
- **Z-acyclic.** bw4 `homology()` runs SNF and |det M| = 1, and requires the two
  to agree.
- **Certified.** bw4 `certify()` passes, and the peel removes no triangle, so
  there is no free edge and the complex is noncollapsible.

The verdict therefore needs only the transcribed edge lists, which are in
`result.json` with explicit edges. Three checks tie the transcription to the
paper:

- G14a's link Betti numbers equal Table A.2.
- N(0,1) is the induced path 8–12–5–10–13, as the paper states.
- The paper's G13 is isomorphic to 0zo's sole n = 13 reduced-class graph
  `L?qa``{wttym~o` (nauty `labelg`), with H₁ = Z/3.

The paper proves more: these complexes are contractible (Prop. 3.5). It also
reports an independent geng search, with its own C classifier, through
order 13 in all dimensions. That search agrees with our negatives, and the
G13 match is a replication point.

**Consequences for the n = 14 search.**

- The least-n question no longer needs an n = 14 run. kivn's estimate was
  about 5,800 host core-hours.
- An n = 14 `geng-m7` run would now only replicate the paper's Theorem 5.2.
  Our reduced class lies inside its 51 K₄-free, F₂-acyclic graphs with no
  admissible deletion, because t(e) ≥ 2 forbids t = 1 edges and tree links.
  The paper reports that exactly 3 of those 51 are Z-acyclic (the other 48
  have H₁ = Z/3).
- The prediction is that `geng-m7 -c 14` emits at most 51 graphs, and that
  its witnesses are G14a, G14b and G14c up to isomorphism.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-g14/test_g14.py
uv run python experiments/cloud50/wkg-28-g14/verify.py experiments/cloud50/wkg-28-g14/result.json
```
