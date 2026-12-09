# Mantel and Turán bounds for GLMY path homology (mathgraph-xdt1): preregistration

Frozen before scoring. `experiments/cloud50/glmy-turan/run.py` refuses to
score if the SHA-256 of this file differs from the value it records.
Base checkout: b40c006 (main). These unrelated changes are uncommitted and
belong to other work: `lean/DumpUses.lean`,
`mathgraph/discovery/temporal_elab.py`, `tests/test_temporal_elab.py`,
`experiments/cloud50/hasse-sandwich/`, `results/mathgraph-1k1v.json`,
`results/mathgraph-ehq.json` and `sandbox-handoffs/mathgraph-1k1v-prereg.md`.

## Definitions

- A *digraph* is simple: no loops, at most one arc per ordered pair, and
  digons (both arcs) are allowed. A DAG has no directed cycle.
- Homology is GLMY regular path homology over GF(p), p ∈ {2, 3}.
  - A_k is the set of allowed paths with k arcs.
  - Faces with two equal consecutive vertices are dropped.
  - Ω_k = {w ∈ A_k : ∂w ∈ A_{k−1}}.
  - β̃_k is reduced: the augmentation sends each vertex to the empty path.
- `run.py:betti` computes β̃_k = |A_k| − rk D_k − rk D_{k+1} + rk F_{k+1}.
  D_k is the boundary on A_k over all regular faces, D₀ is the augmentation,
  and F_k is the block of D_k on non-allowed faces.
- deg(u) is the number of distinct neighbours of u in the underlying simple
  graph.
- An *induced directed triangle* (induced C3) is three vertices carrying
  exactly three arcs that form a directed cycle.
- A *diamond* is two distinct directed 2-paths x→y→z and x→y'→z with x ≠ z.
- T_k(n) = max over a₀+…+a_k = n, aᵢ ≥ 1, of ∏(aᵢ−1). This gives
  T₀(n) = n−1, T₁(n) = ⌊(n−2)²/4⌋, and T_k(n) = 0 for n < 2k+2.
- *Family(n)* is the set of digraphs on n ≥ 4 vertices whose underlying graph
  is K_{⌊n/2⌋,⌈n/2⌉} and that have no diamond.
- c_u is the number of classes of N(u) under x ∼ y when some triangle or
  square of Ω₂ through u has its two u-arcs at x and y. Concretely
  (`run.py:link_classes`), x ∼ y when any of these holds:
  - x and y are adjacent and {u,x,y} is not an induced C3;
  - x, y are in-neighbours of u with a common in-neighbour w ∉ {u,x,y};
  - x, y are out-neighbours of u with a common out-neighbour w ∉ {u,x,y};
  - x is an in-neighbour and y ≠ x an out-neighbour of u, and x→w→y for some
    w ∉ {u,x,y}.

## Statements

- **Theorem A** (proved; proof in `sandbox-handoffs/mathgraph-xdt1.md`).
  Suppose some vertex of maximum degree lies on no induced C3. Then
  β₁ ≤ T₁(n) over every field.
  - If G has no induced C3 and n ≥ 4: β₁ = T₁(n) iff G ∈ Family(n).
  - For DAGs, Family(n) consists of the one-way orientation of
    K_{⌊n/2⌋,⌈n/2⌉} and that orientation with one arc reversed.
  - **Lemmas, also proved.**
    - *Vertex lemma:* β₁(G) − β₁(G−u) ≤ c_u − j_u, where j_u is the number of
      components of G−u that u touches.
    - *Cone lemma:* if v is adjacent to all other vertices and lies on no
      induced C3, then β₁ = 0.
- **Conjecture E.** β̃_k ≤ T_k(n) for every DAG and every k.
- **Conjecture F.** β₁ ≤ T₁(n) for every digraph with n ≥ 4.
- **Key Lemma** (would prove F). Every digraph with n ≥ 5 has a vertex u with
  c_u ≤ ⌊n/2⌋.

## Stages, domains and decision rules

Enumeration uses nauty 2.9.3: `geng -q n res/mod | directg -q -T [-a]`, with
eight worker processes. Every isomorphism class is generated exactly once.

### S3: structured families

Exact formulas, all proved or cited. Both fields are checked against the
expected values below; S3 runs first.

| Family | Expected |
|---|---|
| C3 | (0,1) |
| D_m | β̃₀ = m−1 |
| C3∗D_m, m ≤ 5 | (0,0,m−1,0), Künneth for joins (Grigor'yan–Muranov–Yau 2017, Thm 3.3) |
| C3∗C3 | (0,0,0,1) |
| K_{a,b} one-way and with one arc reversed, 2 ≤ a ≤ b ≤ 5 | β₁ = (a−1)(b−1) |
| Consecutive-layer DAGs and ordinal sums, layer sizes 1..3, at most 4 layers, n ≤ 10 | homology only in top degree, of rank ∏(aᵢ−1) |
| 2^{k+1} layered DAGs | maximum degree 4 for k ≥ 2 |
| A5→B2→C2 | (0,0,4), and (0,0,0) after deleting a sink |
| Digon example 0↔2, 0→3, 1→2, 1→3 | (0,1), in Family(4) |
| Transitive face-poset DAG of the 6-vertex RP² | (0,1,1) over GF(2), (0,0,0) over GF(3) |
| Vertex lemma | holds for every digraph with n ≤ 5 and every u |

- **PASS:** no mismatch.
- **BUG:** any mismatch. This is a code defect. It voids the whole run, which
  is repaired and rerun; it is not a falsification.

### S1: every DAG, 1 ≤ n ≤ 8, all degrees, GF(2) and GF(3)

Expected counts (OEIS A003087): 1, 2, 6, 31, 302, 5984, 243668, 20286025.
The wkg-24 `oracle` must match β₁ over GF(2) on every DAG with n ≤ 7.

**Theorem A:**
- **FALSIFIED** on any of the following; the witness edge list is saved:
  - β₁ > T₁(n) in either field;
  - for n ≥ 4, a DAG with β₁ = T₁(n) outside Family(n), or a member of
    Family(n) with β₁ < T₁(n);
  - a Family member that is not one-way and not one-way with one arc reversed;
  - a Family class count differing from 2, 4, 2, 4, 2 (n = 4..8) once the
    gates hold.
- **PASS** (proof, plus an exhaustive check for n ≤ 8) when none of these
  occurs and the gates hold.
- **INCONCLUSIVE** if a count differs, the oracle disagrees, or the budget
  runs out.

**Conjecture E:**
- **FALSIFIED** on any DAG with β̃_k > T_k(n) in either field; the witness is
  saved.
- **PASS** (exhaustive for n ≤ 8, GF(2) and GF(3)) otherwise, given the gates.
- **INCONCLUSIVE** if a gate fails.

**Descriptive only:**
- the maxima table for each field, n and k;
- the number of DAGs reaching T_k(n) > 0;
- the number of DAGs whose GF(2) and GF(3) Betti vectors differ, with up to
  10 examples.

### S2: every digraph, 1 ≤ n ≤ 6, degrees ≤ 3, GF(2) and GF(3)

Expected counts (OEIS A000273): 1, 3, 16, 218, 9608, 1540944.

**Theorem A** (C3-free case, and the case of a max-degree vertex off every
induced C3):
- **FALSIFIED** on any of the following:
  - a covered digraph with β₁ > T₁(n);
  - a C3-free digraph with n ≥ 4 where "β₁ = T₁(n)" and "∈ Family(n)" disagree
    in either field;
  - a digraph with a cone apex off every induced C3 and β₁ ≠ 0;
  - C3-free Family class counts differing from **6, 12, 10** (n = 4, 5, 6)
    once the gates hold. These were computed independently by brute force over
    the 3^{pq} orientations of K_{p,q}, each edge →, ← or ↔.
- **PASS** otherwise, given the gates.
- **INCONCLUSIVE** if a count differs or the budget runs out.

**Conjecture F:**
- **FALSIFIED** on any digraph with n ≥ 4 and β₁ > T₁(n) in either field.
- **PASS** (exhaustive for 4 ≤ n ≤ 6) otherwise, given the gates.

**Key Lemma:**
- **FAILS** if some digraph with 5 ≤ n ≤ 6 has every c_u > ⌊n/2⌋.
- **HOLDS** (exhaustive) otherwise, given the gates.

**Descriptive only:**
- the maxima of β̃₂ and β̃₃, compared with the C3-join values n−4 (k = 2,
  n = 5, 6) and 1 (k = 3, n = 6);
- extremal digraphs that contain an induced C3, with a count and up to 10
  examples;
- the largest β₁ among digraphs of minimum degree > n/2;
- digraphs whose two fields differ.

### S4: seeded annealing (empirical evidence only)

**Cells.**
- DAGs: (n, k) with n = 9, 10, 11, 12 and k = 2, 3.
- Digraphs: n = 7, 8, 9, 10 with k = 1.

**Method.**
- Each cell gets 8 restarts of 1500 steps. The seed is
  `random.Random(1000·cell_index + restart)`, with cells in `S4_CELLS` order.
- Every fourth restart (restart ≡ 0 mod 4) starts from a random layered
  digraph: random layer sizes, consecutive arcs, then 10% of pairs toggled.
  Other restarts start from a random digraph with arc density 0.4. For DAGs,
  arcs are only i→j with i < j.
- Each step toggles 1–3 random pairs. The move is accepted if β̃_k does not
  drop. Otherwise it is accepted with probability 0.1·exp(Δ/t), where t falls
  linearly from 1 to 0.05.
- Only GF(2) is used.

**Verdicts per cell.**
- **FALSIFIED:** best > T_k(n); the witness is saved.
- **PASS:** best = T_k(n), meaning the search showed the power to reach the
  bound.
- **INCONCLUSIVE:** otherwise.

## Budget

- Wall time: 6 h in total; a stage that hits the deadline is INCONCLUSIVE.
- Memory: peak RSS is recorded. macOS does not enforce RLIMIT_AS.
- Hardware: 8 worker processes on one laptop, stdlib Python only.
- Pilot timings on domains already seen: S1 for n ≤ 7 in 25 s, S2 for n ≤ 5
  in 11 s, S3 in 5 s.

## Disclosure

Before this protocol was written the author held a hand proof of Theorem A,
its equality case, the DAG classification, the vertex and cone lemmas, and
the reduction of F to the Key Lemma. An independent design review checked
the proofs and corrected two statements: the digon wording of the equality
case and the isolated-vertex form of the vertex lemma.

Exploratory scratch code (not this `run.py`) had already shown the following:
- **DAGs n ≤ 8, GF(2):** max β̃₁..β̃₃ equal T_k(n), with 9, 4, 1 at n = 8.
- **DAG Family class counts:** 2, 4, 2, 4 at n = 4..7, with no outliers.
- **Digraphs n ≤ 6, GF(2), degrees ≤ 3:**
  - max β₁ = T₁(n) for n ≥ 4;
  - max β̃₂ is 1 (n = 5) and 2 (n = 6);
  - max β̃₃ is 1 (n = 6).
- **Key Lemma:** no failure for n ≤ 6.
- **Smaller checks:**
  - digraphs of minimum degree > n/2 with n ≤ 6 have β₁ ≤ 2;
  - tournaments with n ≤ 7 have β₁ ≤ 1;
  - small hill-climbs found nothing above T_k(n). These used seeds 0–5 on DAGs
    with n = 9, 10 at k = 2, and on digraphs with n = 7, 8 at k = 1.
- **Structured families:** the S3 values for 2^{k+1} layers, A5B2C2, C3∗D_m,
  C3∗C3 and K_{3,4} were computed.

The pilot of this `run.py` displayed only counts and timings. A check of the
verdict logic displayed S1's GF(2) maxima, Family counts and oracle agreement
for n ≤ 6.

**Genuinely new predictions:**
- exactly 2 extremal DAG classes at n = 8, both in Family(8);
- C3-free extremal counts 6, 12, 10;
- every GF(3) value at n = 7, 8 for DAGs and at n = 6 for digraphs;
- the cone-lemma and vertex-lemma checks;
- S4.

The S1 and S2 maxima are confirmatory reruns with new code. Literature
search: no extremal bound on GLMY Betti numbers in terms of n. Musin
(arXiv 2610.36372, §5.7 Q3) lists sharp fixed-n bounds as open.

## Outputs

- `results/mathgraph-xdt1.json`: per-stage verdicts, maxima, counts,
  witnesses and provenance (checkout, hashes, nauty binaries, Python,
  elapsed time, peak RSS).

```sh
uv run python -m pytest experiments/cloud50/glmy-turan/test_glmy_turan.py
uv run python experiments/cloud50/glmy-turan/run.py
```
