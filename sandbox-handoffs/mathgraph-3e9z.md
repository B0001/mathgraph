# Fill-packing gap ratio (mathgraph-3e9z)

**Q2 (is OPT ≤ O(log n)·PACK?): KILL, by proof.** Some books have
OPT/PACK ≥ n/250 (Theorem 5).

**Q1 (smallest explicit graph with OPT/PACK ≥ 2): INCONCLUSIVE under the
preregistration** (`mathgraph-3e9z-prereg.md`, frozen at 8ac52e8). No book
reached ratio 2 in the searched domain. The exhaustive cells give exact
negative results on books.

Definitions and theorems T1–T4 are from `mathgraph-lpo5.md`. For a point set
P ⊆ F₂^r ∖ {0}, G(P) is its book on n = 3r + |P| vertices, with OPT = 2r·μ(P)
and PACK = f(P, r) (Theorem 2). Z_h = {s ∈ P : ⟨h, s⟩ = 0}.

## T5. The gap can be linear in n (Q2: KILL)

**Theorem 5.** For every r ≥ 17 there is a book G(P) on n = 5r vertices with
OPT/PACK ≥ r/50 = n/250. So OPT ≤ O(log n)·PACK fails, and so does any
sublinear bound.

*Counting bound.* For h ∈ F₂^r put Z_h = {s ∈ P : ⟨h, s⟩ = 0} and
z(P) = min_h |Z_h|. In Theorem 2, sum the constraint c(s) ≤ 2r over s ∈ P.
This gives N·z ≤ Σ_j |Z_{h_j}| = Σ_s c(s) ≤ 2r·|P|, so
PACK ≤ 2r·|P|/z. With OPT = 2r·μ:

  OPT/PACK ≥ μ(P)·z(P)/|P|.                                            (★)

*Random parity checks.* Let m = 2r and let s_1, …, s_m be independent and
uniform in F₂^r. Put δ = ζ = 1/10, so H(1/10) = 0.4690 < 1/2.

1. Distinctness. Some s_j is 0, or two of them coincide, with probability at
   most (m + C(m, 2))·2^{−r} < 0.01.
2. μ ≥ δm. For each fixed x ∈ F₂^m ∖ {0}, Σ x_j s_j is uniform, so it is 0
   with probability 2^{−r}. There are at most 2^{H(δ)m} vectors x of weight
   < δm. The failure probability is at most 2^{(2H(δ) − 1)r} = 2^{−0.062r}.
3. z ≥ ζm. For h ≠ 0, the bits ⟨h, s_j⟩ are i.i.d. uniform. So
   P(|Z_h| < ζm) ≤ 2^{(H(ζ) − 1)m}. A union over the 2^r choices of h gives
   at most 2^{(2H(ζ) − 1)r} = 2^{−0.062r}. For h = 0, |Z_0| = m.
4. Fillability. If no h has Z_h = ∅, then the all-ones word is not in the row
   space, and an odd zero-sum subset exists. Event 3 implies this.

For r ≥ 17 the failure probabilities sum to at most 0.01 + 2·2^{−1.054} < 1.
Some P therefore satisfies 1–4. By (★), OPT/PACK ≥ δζm = r/50. ∎

**Books are linearly tight.** Any 2r functionals are feasible in Theorem 2,
so PACK ≥ 2r. Some circuit has odd size, because a sum of even sets is even,
and every circuit has at most r + 1 elements. Hence μ ≤ r + 1 and, for every
book, OPT/PACK ≤ μ ≤ r + 1 < n/3 + 1.

**Why the earlier families were logarithmic.** T4 uses cycle codes of graphs.
There μ is the odd girth, which is O(log m). (★) instead needs a code whose
odd words are far from 0 and whose dual words are far from the all-ones word,
both linearly. Random codes provide this, while graphic codes do not. An
explicit (deterministic) linear family is still open.

## Q1. Searching books for OPT/PACK ≥ 2 (INCONCLUSIVE)

**Lemma 6 (reduction to maximal frame extensions).** Let A(r, μ₀) be the sets
with no odd zero-sum subset of size < μ₀. If some P with μ(P) = μ₀ has
OPT/PACK ≥ 2, then so does some inclusion-maximal Q ∈ A(r, μ₀) containing
F_μ₀ = {e₁, …, e_{μ₀−1}, e₁ + … + e_{μ₀−1}}.

*Proof.*
1. A(r, μ₀) is closed under taking subsets.
2. Adding points only adds constraints in Theorem 2, so f does not increase.
3. Extend P to a maximal Q ∈ A(r, μ₀). Then μ(Q) ≤ μ(P) = μ₀ because P ⊆ Q,
   and μ(Q) ≥ μ₀ because Q ∈ A(r, μ₀). So μ(Q) = μ₀ and
   ratio(Q) ≥ ratio(P).
4. A least odd zero-sum set S is a circuit. If S properly contained a nonempty
   zero-sum set S′, then one of S′ and S ∖ S′ would be a smaller odd
   zero-sum set.
5. μ and f are GL(r, 2)-invariant, with h ↦ A^{−T}h. A circuit of size μ₀ has
   μ₀ − 1 independent points, and some A maps them to e₁, …, e_{μ₀−1}. The last
   point is then their sum. ∎

**Run.**
- Command: `uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/run.py`
- Source: revision 8ac52e8. The run.py SHA-256 is in `result.json`.
- Cost: 5,416 s wall and 155 MB peak RSS, within the 3 h and 8 GiB budget.
- Stages C and D had no input, since there were no hits.

| Cell | Coverage | Sets scored | Max OPT/PACK | Best set |
|---|---|---:|---:|---|
| r=3, every subset | exhaustive | 127 | 9/7 | PG(2,2) |
| r=4, every subset | exhaustive | 32,767 | 3/2 | PG(3,2) |
| r=5, μ=3 (PG) | exhaustive (dominates) | 1 | 5/3 | PG(4,2), n=46 |
| r=5, μ=5 | exhaustive | 56 maximal caps | 25/21 | 9-cap |
| r=6, μ=3 (PG) | ILP timeout; post hoc ≤ 36/20 | 1 | ≤ 1.80 | |
| r=6, μ=5 | exhaustive (30.8M DFS nodes) | 84,096 | 15/11 | 17-cap |
| r=6, μ=7 | exhaustive | 1 (the 7-frame) | 1 | C₇ signature |
| r=7, μ=3 (PG) | ILP timeout; post hoc ≤ 42/24 | 1 | ≤ 1.75 | |
| r=7, μ=5 | DFS TIMEOUT (30 min); 300 samples | 300 | 35/23 | 27-cap |
| r=7, μ=7 | exhaustive | 624 | 49/44 | |
| r=8, μ=5 | 300 samples, 3 UNRESOLVED; post hoc ≤ 1.54 | 300 | 5/3 | 38-cap, n=62 |
| r=8, μ=7 | 300 samples | 300 | 56/45 | |

**Post hoc (not preregistered).**
- Three cells were UNRESOLVED: the two PG ILPs and three r=8 ILPs. For each
  set, the HiGHS incumbent at the time limit is a feasible packing larger
  than r·μ. So none of them is a hit.
- `posthoc.py` checks the stored packings and μ with the standard library,
  from `posthoc.json`.

**What this establishes about books (exact, conditional on the HiGHS optima).**
Every A-cell value is a HiGHS-proven optimum. The post-hoc bounds are exact.
- No book G(P) with r ≤ 6 has OPT/PACK ≥ 2.
- For r = 7, only μ = 5 remains open. Since μ ≤ r + 1, the cells listed are
  all the cells for r ≤ 7.
- So any book with ratio ≥ 2 has r ≥ 7. If r = 7, it is a cap (μ = 5).
- Graphs that are not books are not covered.

**Observations, outside the decision rule.** Across exhaustive or sampled
caps, the best μ = 5 ratio rises with r: 1.19, 1.36, 1.52, 1.67 for
r = 5..8. Caps at r ≈ 9–10 are the cheapest-looking route to ratio 2, at
about 60–90 vertices. PG books need far larger r. By T3/MRRW they cross 2
only once no binary [3r+1, r, r+1] code exists, and that requires r ≫ 8.

## Follow-ups
- Q1 continues in a linked bead, with a revised budget: caps for r = 9, 10,
  plus random parity books from T5 at small r.
- Two questions remain open: an explicit linear family, and whether
  OPT/PACK ≤ O(n) holds for all graphs. The trivial general bound is
  OPT ≤ |T| = O(n³).
