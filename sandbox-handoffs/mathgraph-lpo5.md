# Book reductions for unit-weight fill packing (mathgraph-lpo5)

**Status: proofs.**
- T1 assumes Seymour's (1977) characterization of binary clutters with the
  max-flow min-cut property.
- T4's asymptotic corollary assumes standard facts about Ramanujan graphs.
- Every instance value cited below is recomputed at the triangle level by
  `experiments/cloud50/wkg-27-fano/verify.py` (mathgraph-wktq).
- T3's r = 5 values and all asymptotic constants come from proofs, not runs.

## Setting

Let G be a simple graph and T its set of triangles (3-cliques). The boundary map
∂: GF(2)^T → GF(2)^E has transpose δ, and Z = ker ∂ has dimension d. Let C be a
simple cycle with C = ∂F₀ for some fill F₀. The fills are exactly F₀ + Z.

A *certificate* is an edge set p with |p ∩ C| odd. Its *support* is δp. For
weights w: T → ℤ≥0:
- OPT_w is the least w(F) over fills F.
- PACK_w is the largest number of certificates, repetition allowed, such that
  every triangle t lies in at most w(t) of their supports.

Unit weights give the gx8 quantities, where supports must be pairwise disjoint.

**Lemma 0.** A set y ⊆ T is a support exactly when y ⊥ Z and ⟨y, F₀⟩ = 1.

*Proof.* Over GF(2), im δ = (ker ∂)^⊥. Also ⟨δp, F₀⟩ = ⟨p, ∂F₀⟩ = |p ∩ C| mod 2.
So every support meets every fill oddly, hence nonemptily, which gives
PACK_w ≤ OPT_w. ∎

## T1. Two independent 2-cycles cannot break duality

**Theorem 1.** If d ≤ 2, then PACK_w = OPT_w for every fillable C and every w ≥ 0.

*Proof.* Let 𝒞 be the minimal members of S = {y : y ⊥ Z, ⟨y, F₀⟩ = 1}, the
certificate clutter. Let 𝓕 be the minimal members of F₀ + Z, the fill clutter.

**Step 1: 𝓕 is the blocker of 𝒞.**
- Every y ∈ S meets every fill.
- Conversely, suppose X ⊆ T contains no fill. Then F₀ ∉ Z + GF(2)^X. Take a
  separating functional y ⊥ Z + GF(2)^X with ⟨y, F₀⟩ = 1. This y lies in S and
  misses X.
- So the minimal transversals of 𝒞 are exactly 𝓕.

**Step 2: the problem is max-flow min-cut for 𝒞.**
- Every member of S contains a member of 𝒞, and by Lemma 0 every member of 𝒞 is
  a support. So PACK_w is the w-packing number of 𝒞.
- OPT_w is the minimum w-weight transversal of 𝒞.
- So "PACK_w = OPT_w for all w" says exactly that 𝒞 has the max-flow min-cut
  property.
- 𝒞 is binary, being the minimal members of a coset. By Seymour (1977), it has
  the property unless it has a Q6 minor, where Q6 is the four triangles of K4
  on its six edges.

**Step 3: d ≤ 2 rules out a Q6 minor.** Blocking swaps deletion and contraction,
so 𝒞 has a Q6 minor exactly when 𝓕 has a b(Q6) minor. Here b(Q6) is the four
triangles together with the three perfect matchings of K4.
- For a clutter 𝒦, let dim 𝒦 be the dimension of span{K + K′ : K, K′ ∈ 𝒦}.
- dim 𝓕 ≤ d.
- Deletion keeps a subset of the members, so dim does not increase.
- Contraction maps K to K − t, so differences are projected, and dim does not
  increase.
- dim b(Q6) = 3: the differences of its members span the 3-dimensional cut
  space of K4.
- So d ≤ 2 rules out a b(Q6) minor. ∎

The bound is sharp. The Fano book below has d = 3 and a unit-weight gap.

*Corollary.* Every weighted gap, including the mathgraph-0ud witness, has d ≥ 3.

## T2. Books reduce fill packing to a covering problem on F₂^r

**Construction.** Fix r ≥ 3.
- The doubled r-cycle B_r has hubs h_0, …, h_{r−1}. For each i it has two middles
  m_i^0 and m_i^1, both adjacent to h_i and to h_{i+1} (indices mod r).
- For s ∈ F₂^r, H_s is the 2r-cycle h_0 m_0^{s_0} h_1 m_1^{s_1} … h_{r−1} m_{r−1}^{s_{r−1}} h_0.
- For a set P of distinct nonzero points, the book G(P) adds an apex x_s
  adjacent to every vertex of H_s, for each s ∈ P. Then C = H_0.
- G(P) has 3r + |P| vertices.

`verify.py` uses this labeling: hubs 0..r−1, middles r + 2i + b, and apex 3r + j
for the j-th point.

**Cone lemma.**
- B_r is bipartite, each H_s is induced, and the apices are pairwise
  nonadjacent. So every triangle is x_s v v′ with vv′ ∈ E(H_s), and the cone
  K_s has 2r triangles with boundary H_s.
- Each spoke x_s v lies in exactly the two triangles of K_s through v's
  neighbours on H_s. Consecutive triangles of K_s share a spoke.
- So every 2-chain whose boundary contains no spoke is a union of whole cones.
  This covers all fills and all 2-cycles.

**Fills.** Let D_i = h_i m_i^0 h_{i+1} m_i^1 h_i. Then H_s = H_0 + Σ s_i D_i, and
H_0, D_0, …, D_{r−1} are independent. So the union K_S of the cones in S satisfies:
- ∂K_S = C exactly when |S| is odd and ΣS = 0 (a fill);
- ∂K_S = 0 exactly when |S| is even and ΣS = 0 (a 2-cycle).

Hence OPT = 2r·μ(P), where μ(P) is the size of the smallest odd zero-sum subset
of P.

**Patterns.** Let f_s = |y ∩ K_s| mod 2. By Lemma 0, y is a support exactly when
Σ_{s∈S}(1 + f_s) = 0 for every zero-sum S ⊆ P. The functions on P that vanish
on every linear dependency are the restrictions of linear functionals. So the
valid patterns are exactly f_s = 1 + ⟨h, s⟩ for h ∈ F₂^r.

**Theorem 2.** PACK(G(P), C) is the largest N for which some h_1, …, h_N ∈ F₂^r
(repetition allowed) satisfy c(s) := #{j : ⟨h_j, s⟩ = 0} ≤ 2r for every s ∈ P.

*Proof.*
- (≤) A support with pattern 1 + ⟨h_j, ·⟩ holds at least one triangle of each K_s
  with ⟨h_j, s⟩ = 0. Disjoint supports therefore give c(s) ≤ |K_s| = 2r.
- (≥) Given such h's, choose for each j one fresh triangle in every such K_s.
  The chosen sets have the right patterns, so they are disjoint supports by
  Lemma 0. ∎

| Instance (verify.py) | r | Vertices | dim Z₂ | OPT | PACK |
|---|---:|---:|---:|---:|---:|
| Fano book, P = PG(2,2) | 3 | 16 | 3 | 18 | 14 |
| P = PG(3,2) | 4 | 27 | 10 | 24 | 16 |
| K5 signature book (T4) | 4 | 22 | 5 | 24 | 20 |

## T3. Projective books are a binary coding problem

Take P = PG(r−1, 2). Then μ = 3, since lines are the smallest odd zero-sum sets,
and OPT = 6r. When N > 2r, the condition of Theorem 2 says that every codeword
(⟨h_j, s⟩)_j with s ≠ 0 has weight at least N − 2r ≥ 1.

**Theorem 3.** PACK is the largest N for which a binary linear [N, r, ≥ N − 2r]
code exists. Zero columns are allowed; a zero column is the all-ones pattern.
Puncturing a code shows that feasibility is monotone in N, so excluding N + 1
settles PACK.

| r | Vertices | Code attaining PACK | Griesmer excludes N + 1 | OPT | PACK | OPT/PACK |
|---:|---:|---|---|---:|---:|---:|
| 3 | 16 | doubled simplex [14,3,8] | 9+5+3 = 17 > 15 | 18 | 14 | 9/7 |
| 4 | 27 | simplex [15,4,8] plus a zero column | 9+5+3+2 = 19 > 17 | 24 | 16 | 3/2 |
| 5 | 46 | RM(1,4) [16,5,8] plus two zero columns | 9+5+3+2+1 = 20 > 19 | 30 | 18 | 5/3 |

For r = 3 and r = 4, PACK is also confirmed by exhaustive search in `verify.py`.
For r = 5 the values follow from the theorem alone.

**Corollary (ratio tends to at least 2).** For r ≥ 4, PACK ≤ 3r + log₂ r + 6, so
OPT/PACK ≥ 6r/(3r + log₂ r + 6) → 2.

*Proof.*
1. Counting incidences gives N ≤ 2r(2^r − 1)/(2^{r−1} − 1) < 5r.
2. Put D = N − 2r ≥ 1 and t = ⌊log₂ D⌋. For r ≥ 4 we have D < 3r < 2^r, so
   t ≤ r − 1.
3. Griesmer gives N ≥ Σ_{i<r} ⌈D/2^i⌉ ≥ (2D − 2) + (r − 1 − t). The first term
   bounds the summands i ≤ t and the second counts the remaining ones, each at
   least 1.
4. Rearranging, N ≤ 3r + 3 + t ≤ 3r + 3 + log₂(5r). ∎

**Sharper asymptotics.** Put ρ = r/N. The code needs relative distance
1 − 2ρ at rate ρ.
- The first MRRW bound requires ρ ≤ H(½ − √(2ρ(1 − 2ρ))). This forces
  ρ ≥ 0.3809, so liminf OPT/PACK ≥ 6ρ ≥ 2.28.
- Gilbert–Varshamov codes exist once ρ > 0.4333, so limsup OPT/PACK ≤ 2.60.
- These are the roots of the displayed equations, found by bisection.

## T4. Signature books: the gap is unbounded

Let H be a graph on V ≥ 4 vertices with edge set E. Identify the even-weight
vectors of F₂^V with F₂^{V−1} by dropping the last coordinate. Put
P = {e_u + e_v : uv ∈ E} and r = V − 1.
- **Fills.** A zero-sum S ⊆ E is an edge set in which every vertex has even
  degree. So μ(P) = og(H), the odd girth, and OPT = 2r·og(H).
- **Certificates.** A functional is s ↦ ⟨h, s⟩ with h = 1_X for some X ⊆ V. The
  pattern 1 + [e ∈ δ(X)] is the *signature* E ∖ δ(X), whose removal leaves H
  bipartite.

**Theorem 4.** OPT/PACK ≥ og(H)·minsig(H)/|E|, where minsig(H) = |E| − maxcut(H)
is the smallest signature.

*Proof.* Divide a packing by 2r to get a fractional packing of signatures under
unit capacities. Its value is at most the fractional cover number. The uniform
cover with weight 1/minsig on every edge costs |E|/minsig. So
PACK ≤ 2r|E|/minsig, while OPT = 2r·og. ∎

**K5 example.**
- Theorem 4 gives OPT/PACK ≥ 3·4/10, and in fact PACK = 20 while OPT = 24.
- Take each of the ten 2-plus-3 signatures twice. Every edge lies in 4 of them,
  so its load is 8 = 2r.
- verify.py confirms both values at the triangle level, on 22 vertices.

**Corollary (Ω(log n)).** There is a constant c > 0 and graphs G with n vertices
and fillable cycles C such that OPT/PACK ≥ c·log n.

*Proof.*
- Take non-bipartite Lubotzky–Phillips–Sarnak Ramanujan graphs X^{p,q} with
  p = 13 (14-regular). They have m ≍ q³ vertices and girth ≥ 2 log_p q, so
  og ≥ (2/3 − o(1)) log₁₃ m.
- For a d-regular graph, maxcut ≤ (|E|/2)(1 + |λ_min|/d). With |λ_min| ≤ 2√13
  this gives minsig ≥ 0.24|E|.
- Theorem 4 then gives a ratio of at least 0.16 log₁₃ m.
- The book has 3(m − 1) + 7m = O(m) vertices. ∎

Random d-regular graphs with their short cycles deleted would also work.

**Context.** The Z₂ minimum bounded chain problem is NP-hard to approximate
(Borradaile, Maxwell and Nayyeri, arXiv:2003.02801). T4 is a different, purely
structural statement: the natural cocycle-packing dual can be off by a
logarithmic factor, much as the odd-cycle-versus-signature gap is on expanders.
The 2026-12-08 web search found no prior statement of this packing question or
of book constructions for it. Background: Seymour (1977); Abdi and Cornuéjols,
arXiv:1908.10629.

## Explored and rejected (exploratory session, 2026-12-08; not preregistered)

- **Smaller books.** Bases with ≤ 8 vertices and cycle rank 4–5 contain 17,890
  affine 3-flats of induced cycles; their books have no gap. The 4,495 bases
  with 9 vertices and 12 edges gave 10 gap configurations, all with 16
  vertices in total; the first one found is the doubled triangle. Random graphs with n ≤ 10, and K4-free graphs with
  n = 9 and d ≥ 3, showed no gap. None of this is citable as a bound; see
  mathgraph-ab9z.
- **Q6-books on subdivided K4.** All 3^6 subdivision patterns × 7 target cycles
  have no gap. This is consistent with Q6 being ideal, whereas the Fano
  clutter is not.
- **GLMY side-questions.**
  - An exact interval formula for β₁ of Hasse diagrams is false: 319 of
    20,000 random posets mismatch. The inequality version is mathgraph-1k1v.
  - β₁ on the shortcut lattice is neither submodular nor supermodular: 1,416
    and 947 violations in 16,840 tests.
  - The maximum DAG β₁ for n ≤ 7 is ⌊(n−2)²/4⌋, attained by complete bipartite
    two-layer DAGs. This is likely already known.

## Open

- **mathgraph-ab9z:** the least counterexample, between 9 and 16 vertices.
- **mathgraph-3e9z:** an explicit book with ratio ≥ 2, and whether
  OPT ≤ O(log n)·PACK holds in general.
