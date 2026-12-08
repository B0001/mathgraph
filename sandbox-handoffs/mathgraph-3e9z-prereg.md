# Fill-packing gap ratio: smallest book with OPT/PACK ≥ 2 (mathgraph-3e9z)

Frozen before any search output was computed. Base revision: the commit that
adds this file. Definitions follow gx8 and mathgraph-lpo5 (T2, T3). The code is
in `experiments/cloud50/wkg-27-gap/`.

## Reduction used

For P ⊆ F₂^r ∖ {0} with r ≥ 3, the book G(P) has n = 3r + |P| vertices. By
lpo5 Theorem 2:

- OPT = 2r·μ(P), where μ(P) is the least size of an odd zero-sum subset.
  μ(P) is computed by BFS in the Cayley graph of F₂^{r+1} with generators
  (s, 1), as the distance from 0 to (0, 1).
- PACK = f(P, r) = max Σ_h x_h over integers x_h ≥ 0 (h ∈ F₂^r), subject to
  Σ_{h : ⟨h,s⟩=0} x_h ≤ 2r for every s ∈ P.
- The ratio is ρ = 2r·μ/f, and a hit means ρ ≥ 2 (f ≤ r·μ). Unfillable P
  (μ = ∞) is skipped.

**Monotonicity (proved in the result note).** Let A(r, μ₀) be the sets with
no odd zero-sum subset of size < μ₀. This family is closed under taking
subsets, and f only decreases as points are added. So if some P with
μ(P) = μ₀ is a hit, every inclusion-maximal Q ⊇ P in A(r, μ₀) is a hit with
μ(Q) = μ₀. Q is fillable because P is. Every P with μ = μ₀ contains an odd
μ₀-circuit, and GL(r, 2) maps it to the frame
F_μ₀ = {e₁, …, e_{μ₀−1}, e₁ + … + e_{μ₀−1}}. Hence the pair (r, μ₀) has a
hit if and only if some maximal member of A(r, μ₀) containing F_μ₀ is a hit.
Since μ ≤ r + 1, μ₀ ranges over the odd values 3..r+1.

## Stages

**A. Exhaustive.** f is computed by HiGHS (scipy 1.18.1 `milp`, 60 s limit).
Any status other than optimal is recorded as UNRESOLVED.

- **A1.** For r = 3, 4, score every fillable subset of PG(r−1, 2).
- **A2.** For every r = 3..7 and μ₀ = 3, score PG(r−1, 2). It dominates
  every μ = 3 set.
- **A3.** For r = 5, 6, 7 and every odd μ₀ ∈ [5, r+1], enumerate by DFS all
  maximal members of A(r, μ₀) that contain F_μ₀, then score each one. The
  (r, μ₀) cell is exhaustive only if its DFS finishes within 30 min wall.
  Otherwise the cell is marked TIMEOUT and covered by stage B only.

**B. Sampled (empirical).** For r = 6, 7, 8 and μ₀ ∈ {5, 7} with μ₀ ≤ r + 1,
run K = 300 seeded greedy maximal extensions of F_μ₀ per cell (seeds
0..299). Each run uses `random.Random(seed)` to shuffle the points, then
adds each point that keeps the set in A(r, μ₀). Score each distinct set.

**C. Minimize.** For each hit, with seeds 0..9, delete points in a seeded
random order. A deletion is kept when the remaining set is still a hit, with
μ and f recomputed. Repeat sweeps until no deletion is kept. Report the hit
with the least n, breaking ties by the least r and then the least |P|.

**D. Verify** the reported witness at the triangle level, independently of
HiGHS:

- Rebuild the book (wktq `book`/`geometry`) and check the cone lemma.
- Compute OPT by coset enumeration when dim Z ≤ 22, and otherwise from the
  cone-level μ.
- Replay explicit disjoint certificates for the lower bound on PACK.
- Prove the upper bound on PACK either with an exact rational LP-dual
  certificate y on P (y(Z_h) ≥ 1 for every h, 2r·Σy < r·μ + 1), or with the
  wktq exact branch and bound on the patterns Z_h (1 h limit).

## Decision rule

- **Q1 PASS:** stage D confirms some book with OPT/PACK ≥ 2. Report its n,
  its edge list and certificates. Minimality is claimed only over the cells
  that A completes exhaustively. A-cells with no hit are reported as
  exhaustive negative results on books.
- **Q1 INCONCLUSIVE:** no hit; any UNRESOLVED solver status on a would-be
  hit; or a stage D failure. Asymptotic existence is already known (lpo5
  T3/T4), so there is no FAIL outcome.
- **Q2 (O(log n) upper bound).** This is decided by proof, not search. The
  candidate kill is the random-code construction in the result note: random
  r × 2r parity-check books, where μ and min_h |Z_h| are both linear in r, so
  that OPT/PACK = Ω(n). The verdict is KILL if the proof holds, and OPEN
  otherwise. No search is run for Q2.

## Budget

One laptop process, 3 h total wall, 8 GiB RSS, a 60 s limit for each ILP, and
1 h for the stage D branch and bound. There are no retries, and seeds are as
above.

## Outputs

- `experiments/cloud50/wkg-27-gap/result.json`, with every cell's counts and
  maximum ratio, the hits and the minimized witness.
- `experiments/cloud50/wkg-27-gap/witness.json`, with the triangle-level
  verification.
- The result note `sandbox-handoffs/mathgraph-3e9z.md`.

Reproduction:
`uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/run.py`
