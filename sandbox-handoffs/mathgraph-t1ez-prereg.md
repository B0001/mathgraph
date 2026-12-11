# GLMY β₁ of locally semicomplete digraphs (mathgraph-t1ez): preregistration

Frozen before scoring. `experiments/cloud50/glmy-turan/lis.py` refuses to
score if the SHA-256 of this file differs from the value it records, or if
`results/mathgraph-t1ez.json` already exists.

- Base checkout: 3c1fecf (main). Work began at 2047527. A concurrent
  session committed 3c1fecf (mathgraph-753b, a Lean proof of the Mantel bound
  for DAGs). That commit touches none of the files used here.
- These unrelated changes are uncommitted and belong to other work:
  `lean/DumpUses.lean`, `mathgraph/discovery/temporal_elab.py`,
  `tests/test_temporal_elab.py`, `.lake/`, `Probe.lean`, `SqDriftFormal*`,
  `lakefile.toml`, `lake-manifest.json`, `lean-toolchain`,
  `gemini-code-1796938774639.sh`, `experiments/cloud50/hasse-sandwich/`,
  `results/mathgraph-1k1v.json`, `results/mathgraph-ehq.json` and
  `sandbox-handoffs/mathgraph-1k1v-prereg.md`.

## Definitions

- **Digraphs.** A *digraph* has no loops and at most one arc per ordered pair;
  digons are allowed. G° is the underlying simple graph.
- **Neighbourhoods.** N⁻(v) and N⁺(v) are the in- and out-neighbours of v, and
  N(v) is their union.
- **Homology.** Homology is GLMY regular path homology over GF(p), p ∈ {2, 3},
  computed by `run.py:betti(n, arcs, (2, 3), kmax=1)`. This is the
  implementation scored in mathgraph-xdt1.
- **Locally semicomplete.**
  - G is *LiS* (locally in-semicomplete) if any two distinct in-neighbours of a
    vertex are adjacent. Equivalently, G has no induced x→v←y with x and y
    non-adjacent, which is an *unshielded collider*.
  - *LoS* is the out-neighbour version; its forbidden configuration is an
    *unshielded fork*.
- **Semicomplete digraphs and tournaments.** G is *semicomplete* if every pair
  of vertices is adjacent. A *tournament* is semicomplete without digons.
- **Induced directed triangles.** An *induced C3* is a set of three vertices
  carrying exactly the three arcs of a directed 3-cycle
  (`run.py:induced_c3_triple`).
- **Strong components.** A strong component is *initial* if no arc enters it
  from outside.
- **Modules.** A *module* is a set M such that every z ∉ M has the same pair
  (z→a?, a→z?) for all a ∈ M.
  - R[G₁,…,G_m] is the lexicographic substitution of the Gᵢ into the vertices
    of R.
  - A tournament is *locally transitive* if no out-neighbourhood and no
    in-neighbourhood contains a cyclic triple.
- **The link relation.** c_u counts the classes of N(u) under the relation
  (R1)–(R3) of Definition 3.1 of `paper/main.tex`, as computed by
  `run.py:link_classes`. j_u is the number of components of (G−u)° that
  contain a neighbour of u.
- **κ(G), for semicomplete G.**
  - Γ is the graph on induced C3s in which two are adjacent when they share an
    arc (equivalently, two vertices).
  - X is *killed* if some w ∉ X makes X the only induced C3 among the four
    triples of X ∪ {w}.
  - κ(G) is the number of Γ-components with no killed member
    (`lis.py:kappa`).
- **round_quotient(G)** (`lis.py`). This is computed from modules,
  independently of the proof. It holds iff all of the following hold:
  - G is strong;
  - x ~ y iff the smallest module containing {x, y} is not all of V;
  - ~ is an equivalence relation;
  - its classes are modules, at least 3 of them, joined pairwise by single
    arcs;
  - the quotient tournament is strong and locally transitive.

  Tests check it against brute force over all set partitions.

## Statements

The proofs are in the appendix and were written before this protocol was
frozen.

- **Theorem L.** If G is connected and LiS (or LoS), then β₁(G; F) ≤ 1 for
  every field F.
- **Theorem S.** If G is semicomplete, then:
  - β₁(G; F) = κ(G) ∈ {0, 1} for every field F, and H₁(G; ℤ) is 0 or ℤ;
  - β₁ = 1 iff G = R[G₁,…,G_m] with R a strong locally transitive tournament
    on m ≥ 3 vertices;
  - equivalently, β₁ = 1 iff round_quotient(G).
- **Lemmas of Theorem L, checked separately (H3).** For connected LiS G:
  - (a) G has exactly one initial strong component D₁;
  - (b) β₁(G) ≤ β₁(G[D₁]);
  - (c) if G is strong and n ≥ 2, G has a Hamiltonian cycle;
  - (d) if G is strong, n ≥ 2, and G is not a directed cycle of length ≥ 3,
    then min_u c_u = 1.
- **Corollaries (proved, not separately scored).**
  - Conjecture F (`conj:digraph`) holds for LiS and LoS digraphs.
  - A counterexample to F has a component containing both an unshielded
    collider and an unshielded fork.
  - DAGs without unshielded colliders have β₁ = 0.

## Stages, domains and decision rules

Enumeration uses nauty 2.9.3:
- tournaments come from `gentourng -q n [P/K]`, using one part for n ≤ 8
  and eight at n = 9;
- every other stage uses `geng -q [flags] n | directg -q -T [-o] -sP/K`.

Each isomorphism class is generated exactly once across the K parts. Eight
worker processes are used. Gates are OEIS b-file values, fetched 2026-12-11.

| Stage | Domain | Generator | Gate |
|---|---|---|---|
| T | every tournament, 3 ≤ n ≤ 9 | `gentourng` (upper triangle; `1` at (i, j) means i→j) | A000568: 2, 4, 12, 56, 456, 6880, 191536 |
| S | every semicomplete digraph, 3 ≤ n ≤ 7 | `geng -d{n-1}`, `directg` | A001174: 7, 42, 582, 21480, 2142288 |
| L | every connected LiS digraph, 2 ≤ n ≤ 6, digons allowed | `geng -c`, `directg`, then filter LiS | streamed total = A003085: 2, 13, 199, 9364, 1530843 |
| O | every connected oriented LiS digraph, n = 7 | `geng -c`, `directg -o`, then filter LiS | streamed total = A086345(7) = 2120098 |
| R | 20,000 random connected LiS digraphs with digons for each n ∈ {7, 8, 9} | `lis.py:random_lis` with `random.Random(10⁶·n + i)`, i < 20000 | 20,000 per n |

The S gate rests on a bijection: swapping digons and non-edges maps
semicomplete digraphs onto oriented graphs, commuting with relabelling, so
both classes have the same count.

`random_lis(n, rng)` works as follows:
- draw a density d ~ U(0.2, 0.8);
- add vertices one at a time;
- each earlier vertex is adjacent to the new one with probability d, and the
  adjacency is new→old, old→new or a digon with probabilities 0.4, 0.4, 0.2;
- the new vertex's arcs are redrawn until the digraph stays LiS and the new
  vertex has a neighbour.

For a fixed seed, `random_lis(n + 1, ·)` restricted to its first n vertices
is `random_lis(n, ·)`. The seed ranges 10⁶·n + i are therefore disjoint
across n, so that the three cells are independent samples.

### Hypotheses

- **H1 (Theorem S), stages T and S, every digraph:**
  - β₁ ∈ {0, 1} over GF(2) and over GF(3);
  - GF(2) = GF(3);
  - β₁ = κ;
  - β₁ = 1 ⇔ round_quotient.
- **H2 (Theorem L), stages L, O and R:** β₁ ≤ 1 over GF(2) and GF(3) for
  every LiS digraph in the domain.
- **H3 (lemmas (a)–(d)), stages L, O and R.** When G is not strong, (c) and
  (d) are also checked on the strong digraph G[D₁].

### Verdicts, per stage

- **FALSIFIED:** any violation of a hypothesis the stage checks. Up to 10
  witness edge lists are saved. A falsified theorem stays out of the paper
  until the proof error is found, and a linked bead is opened.
- **INCONCLUSIVE:** an OEIS gate fails, or the stage hits the deadline.
  Open a linked bead with a revised budget or generator.
- **PASS:** otherwise.
  - For T, S, L and O this means proof plus exhaustive confirmation on the
    finite domain.
  - For R, the evidence is empirical.

### Descriptive only

- Per n:
  - the number of classes with β₁ = 1;
  - the round_quotient count;
  - the number of LiS digraphs and of strong ones;
  - the number of strict reductions, β₁(G) < β₁(G[D₁]).
- LiS digraphs whose GF(2) and GF(3) values differ. Field independence is not
  claimed for LiS: it is posed as a question.

## Budget

- Wall time: 4 h in total; a stage that hits the deadline is INCONCLUSIVE.
- Memory: peak RSS is recorded.
- Hardware: 8 processes on one laptop, stdlib Python only.
- Per-graph cost of the checks (betti + κ + round_quotient), timed on
  random samples:
  - about 3.3 ms per semicomplete digraph at n = 7;
  - about 3 ms per tournament at n = 9.
- Pilot (`lis.py --pilot`) on inspected domains (T n ≤ 8, S n ≤ 6, L n ≤ 5):
  16 s wall, every verdict PASS, and every count equal to its OEIS value.
  Earlier pilots were flagged INCONCLUSIVE by the count gates, with no
  hypothesis violated. Both causes were fixed before freezing:
  - the per-graph check also incremented the class counter, which doubled
    T and S;
  - after the switch to `gentourng`, 4 parts at n ≤ 5 quadrupled T3–T5,
    because `gentourng` writes every class to every part at small n.
- Expected cost, from these timings and the generator timings below:
  - S n = 7: about 2.14 million classes at 3.3 ms of checks each, plus
    about 1,600 s of `directg`;
  - T n = 9: 191,536 classes at about 3 ms each;
  - total about 2.7 CPU-hours, or 25–40 min wall on 8 processes.
    The beads Dolt server uses about 1.5 cores of the 8.
- Split sizing and gate pre-check. These are generator counts only
  (`directg -u`); no check was run on any of these classes.
  - S n = 7, 8 parts:
    - 275,376, 200,978, 255,580, 224,815, 294,688, 303,457, 299,356 and
      288,038 classes;
    - total 2,142,288 = A001174(7);
    - 144–219 s of CPU per part.
  - S n = 7, 64 parts:
    - parts 5 and 41 hold 18,977 and 57,845 classes, at 14.7 and 42.2 s of
      CPU;
    - CPU per part is proportional to output, about 0.73 ms per class, so
      `-s` adds no measurable overhead.
  - An earlier 64-part trial was stopped after 34 parts. It ran over 10 min
    and its parts held between 1,269 and 89,805 classes. That slowness came
    from the orphaned exploration process described below, which was loading
    the machine. It did not come from `directg`.
  - T n = 9 with `geng -d8 9 | directg -o`, 8 parts: far too slow.
    - Parts 3–7 hold 1, 0, 0, 0 and 0 tournaments.
    - Part 2 held 7,133 tournaments and took 1,183 s of CPU.
    - Parts 0 and 1 were still running after 25 min and were killed.
  - Stage T therefore uses `gentourng`.
    - It generates all 191,536 tournaments on 9 vertices in 0.03 s.
    - Its counts equal A000568 for n = 3..9.
    - Its 8-part split at n = 9 holds 19,586, 28,028, 22,467, 27,411,
      22,345, 18,168, 24,406 and 29,125 classes.
    - The union of the parts equals the unsplit output line for line.
  - `test_lis.py` checks the `gentourng` parser against `directg -o`. For
    n ≤ 6 it compares brute-force canonical forms, and it also checks the
    8-part split at n = 6.

## Disclosure: what was seen before freezing

The domains below were inspected with scratch code, not `lis.py`:

- **Theorem S:**
  - every semicomplete digraph with n ≤ 6 and every tournament with n ≤ 8:
    β₁ = κ, β₁ = 1 exactly under the characterisation, and GF(2) = GF(3);
  - an exploratory n = 7 semicomplete run was a scratch script piped in
    through standard input. It would have printed the joint distribution of
    GF(2), GF(3) and κ only after every class was checked.
    - It printed `count 2140514`.
    - Its pool workers then failed at start-up: multiprocessing's spawn
      cannot re-import a script read from standard input
      (`FileNotFoundError: '<stdin>'`), and the pool kept respawning them.
    - The orphaned process was not stopped when the scratch run was
      abandoned. I found it still running at 11:03 EST on 2026-12-11 and
      killed it.
    - Its output file is 769,228,916 bytes, sha256
      f4e85cd562ff23532e614ce85279c435728064a75fa377135a989b097da78a29.
      `grep -c` finds one `count` line, 542,092 tracebacks, and no `dist`,
      `mismatches` or `seconds` line.
    - So no β₁ or κ value at n = 7 was computed or seen.
    - Its count is 1,774 below A001174(7) = 2,142,288. The gate pre-check
      under Budget finds the full stream has exactly 2,142,288 classes, so
      that run read a truncated stream.
- **Theorem L:**
  - every connected LiS digraph with n ≤ 6, digons allowed (67,065 classes):
    - β₁ ∈ {0, 1} over GF(2), GF(3), GF(5) and GF(1000003);
    - 2,986 classes have β₁ = 1;
    - each has a unique initial strong component, and an in-neighbourhood
      nerve formula holds;
  - every strong one (34,680) is Hamiltonian, and has a vertex with c_u = 1
    exactly when it is not a directed cycle;
  - annealing up to n = 12 found no β₁ ≥ 2.
- **Generator tuning** used seeds 10⁷ + 1000·n + i, disjoint from the scored
  seeds 10⁶·n + i, and looked at structure only:
  - about 10% of samples are strong;
  - about 80% contain a digon.
- **Held out, with no outcome observed:**
  - semicomplete n = 7;
  - tournaments n = 9;
  - connected oriented LiS n = 7;
  - the scored random seeds.

  The L stage reruns the inspected n ≤ 6 domain with `lis.py`.
- **Independent review before freezing.** A separate agent refereed the
  proofs and `lis.py` and found no mathematical error. Its computations
  covered only:
  - every connected LiS and every semicomplete digraph with n ≤ 6, over
    GF(2), GF(3), GF(5), GF(7) and GF(1000003);
  - hand-built examples;
  - the R branch at n = 6 (seeds 6000–6999) and O at n = 6;
  - seeds 10⁸ + i.

  None of these is a scored domain. It found two seed problems, both fixed:
  - the R seeds were 1000·n + i, which overlap across n;
  - a structure-only test used seeds 9000–9029 at n = 9, which were scored
    seeds under that scheme. The test now uses 10⁸ + 1000·n + i.

  Following its suggestion, lemmas (c) and (d) are also checked on G[D₁].
- **Hypotheses falsified during exploration:**
  - "β₁ = 1 iff V splits into three parts in cyclic order" fails at the
    rotational tournament RT₅;
  - a round quotient that allows digons over-predicts β₁ = 1;
  - "β₁ of G° with only the non-C3 triangles filled is ≤ T₁(n)" fails: the
    cone over K_{p,p} with every triangle an induced C3 gives p², so squares
    are essential to Conjecture F.

## Appendix: proofs

Write B for the span of τ, σ, δ in F^E (Lemma 2.1 of the paper). H₁ = Z₁/B,
and β₁ is additive over components. B of an induced subdigraph lies in B of G.

**Lemma 0 (reversal).** e_xy ↦ e_yx maps τ_abc to τ_cba, σ_{a;b,b′;c} to
σ_{c;b,b′;a} and δ to δ in the reverse digraph. It preserves cycles, so
β₁(G) = β₁(Gʳᵉᵛ). Hence LoS reduces to LiS.

**Lemma 1 (chordless cycles).** Let G be LiS. Then every chordless cycle
v₀…v_{k−1} of G° with k ≥ 4 is a directed cycle with no digon.
- If vᵢ received arcs from both v_{i−1} and v_{i+1}, those two vertices would
  be adjacent, which is a chord.
- So each vertex heads at most one arc on its two cycle edges.
- The k edges carry at least k arcs, so there is exactly one arc per edge and
  each vertex heads exactly one. The orientation propagates around the cycle.

**Lemma 2 (generators).** Let G be LiS. Then H₁ is spanned by the classes
z_C = Σ e_{vᵢv_{i+1}} of directed cycles C whose vertex sets induce chordless
cycles of G°.
- Z₁ is spanned by the δ's (which lie in B) and by lifts of cycles of G°.
- Cycles of G° are spanned by chordless ones.
- A chordless triangle that is not an induced C3 carries a transitive triangle
  (Lemma 2.2), and its τ is a lift.
- The remaining chordless cycles are directed: induced C3s, and those covered
  by Lemma 1.

**Lemma 3 (initial component).** Let G be connected and LiS.

(a) Let D be a strong component and x ∉ D with an arc x→d, d ∈ D. Then
x→d′ for every d′ ∈ D.
- Let S = {d′ ∈ D : x→d′}.
- If d″→d′ with d′ ∈ S and d″ ∈ D, then x and d″ are adjacent, since both are
  in N⁻(d′).
- If d″→x, then x would be in D. So x→d″, and S is closed under in-neighbours
  within D.
- D is strong, so S = D.

(b) There is exactly one initial strong component.
- Suppose C₁ ≠ C₂ are initial, and take a shortest G°-path p₀…p_m from C₁ to
  C₂.
- No internal vertex is a collider on it, or the path would shorten.
- Any directed path into an initial component lies inside it.
- Let j be the largest index with p_j→…→p₀. Then j < m, or p_m ∈ C₁. The
  no-collider property gives p_j→p_{j+1}→…→p_m, so p_j ∈ C₁ ∩ C₂.

**Lemma 4 (reduction).** β₁(G) ≤ β₁(G[D₁]).
- By Lemma 2, H₁(G) is spanned by z_C for directed cycles C, and each C lies in
  one strong component D.
- If D ≠ D₁, then D is not initial, so some x ∉ D has an arc into D, and x
  dominates D by Lemma 3(a).
- In H = G[D ∪ {x}], x is adjacent to all other vertices. It lies on no
  induced C3, since it has out-degree 2 in every triangle through it.
- So β₁(H) = 0 by the cone lemma (Lemma 3.3), and z_C ∈ Z₁(H) = B(H) ⊆ B(G).
- Hence H₁(G[D₁]) → H₁(G) is onto.

**Lemma 5 (Hamiltonicity; Bang-Jensen, Huang and Prisner 1993 for
in-tournaments).** A strong LiS digraph with n ≥ 2 has a Hamiltonian cycle.
- Let C be a longest directed cycle, and suppose x ∉ C has an arc x→cᵢ.
- x and c_{i−1} are both in N⁻(cᵢ), so they are adjacent.
- If c_{i−1}→x, then C could be lengthened. So x→c_{i−1}, and inductively x
  dominates C.
- Take a shortest path c_j→y₁→…→y_r→x from C to x. Then
  x→c_{j+1}→…→c_j→y₁→…→y_r→x is longer than C.

**Lemma 6 (link classes).** Let G be LiS and N⁻(u) ≠ ∅.
- N⁻(u) lies in one class: two in-neighbours are adjacent, and u has
  in-degree 2 in their triangle, so (R1) applies.
- Any other class W satisfies W ⊆ N⁺(u) ∖ N⁻(u) and N⁻(W) ⊆ W ∪ {u}. Indeed,
  an in-neighbour v ≠ u of w ∈ W is adjacent to u. Then w has in-degree 2 in
  {u, v, w}, so v ≈ w by (R1).

**Lemma 7 (good vertex).** Let G be strong and LiS with n ≥ 3, and not a
directed cycle. Then some u has c_u = 1.
- Take a Hamiltonian cycle v₀→…→v_{n−1}→v₀ (Lemma 5). Suppose every c_v ≥ 2,
  and choose for each k a class W_k other than the class of N⁻(v_k).
- Walking back along predecessors (Lemma 6) gives
  W_k = {v_{k+1}, …, v_{k+r}} with v_k→W_k.
- Suppose r ≥ 2 for some k, so that v_k→v_{k+2}. Then W_{k+1} ∋ v_{k+2}, which
  needs N⁻(v_{k+2}) ⊆ W_{k+1} ∪ {v_{k+1}}. But v_k ∈ N⁻(v_{k+1}) lies outside
  W_{k+1}. Contradiction.
- So W_k = {v_{k+1}} and N⁻(v_{k+1}) = {v_k} for all k, which makes G the
  Hamiltonian cycle itself.

**Theorem L.** Use induction on n; the cases n ≤ 2 are trivial.
- If G is not strong, apply Lemma 4: G[D₁] is a smaller connected LiS digraph.
- If G = C⃗_n, then B = 0 and β₁ = 1.
- Otherwise take u from Lemma 7. Every component K of G − u meets N(u), so
  j_u equals the number of components. By the vertex lemma (Lemma 3.2),
  β₁(G) ≤ Σ_K β₁(K) + c_u − j_u ≤ j_u + 1 − j_u = 1.

**Theorem S.** Let 𝒞 be the set of induced C3s and Δ the simplex on V.

1. *Reduction to the simplex.* Map e_xy ↦ [x, y].
   - This map is onto C₁(Δ), its kernel is spanned by the δ's, and it carries
     Z₁ onto Z₁(Δ).
   - τ maps to ±∂[T] for each non-C3 triple T.
   - A semicomplete diamond a→b→c, a→b′→c with c→a satisfies
     σ ↦ ∂[a,b,b′] − ∂[b,b′,c]. Both triples are non-C3, because a has
     out-degree 2 in the first and c has in-degree 2 in the second.
   - Since Z₁(Δ) = ∂C₂(Δ) and ker ∂₂ = ∂C₃(Δ), it follows that
     H₁ ≅ F^𝒞 / π(∂C₃(Δ)), where π projects onto the C3 coordinates. The same
     holds over ℤ.
2. *4-sets.*
   - A 4-set has at most two C3 faces. A digon removes two faces. A tournament
     with score sequence s has 4 − Σ C(sᵢ, 2) ≤ 2 cyclic triples.
   - Two C3 faces share an arc a→b. Write X = (a→b→c) and X′ = (a→b→d), with
     cyclic orientations. Then z_X − z_X′ equals the sum of the boundaries of
     the triangles {b, c, d} and {c, a, d}, which are not C3s.
   - All four coefficients are ±1, so this is the 4-set's unique relation. It
     gives [z_X] = [z_X′], with no sign.
   - A 4-set with exactly one C3 face X gives [z_X] = 0.
3. *Formula.* Hence H₁ ≅ F^κ, and the same holds over ℤ.
4. *Transmission.* If X is unkilled and w ∉ X, then w forms an induced C3 with
   exactly one arc of X.
5. *κ ≤ 1.* Suppose X and Y lie in distinct unkilled components. By
   transmission we may take X = (p→q→r→p) and Y = (p→s→t→p).
   - q transmits Y. The arc p→s is impossible, since p→q. The arc t→p would
     share p→q with X. So the arc is s→t, giving Y₂ = (s→t→q) and t→q.
   - r transmits Y₂. The arc q→s would need r→q, and t→q would share q→r. So
     the arc is s→t, giving Y₃ = (s→t→r) and t→r.
   - With t→p as well, t dominates X, so X is killed. Contradiction.
6. *(⇒).* Let 𝒦 be the unkilled component, and set x ≈ y iff no member of 𝒦
   contains both.
   - *Equivalence relation.* Every arc of a member through x and z contains
     one of them, so transmission yields transitivity.
   - *Modules.* Given x ≈ x′ and v ≉ x, take Y = {v, x, t} ∈ 𝒦. Then x′
     transmits through the arc vt, so x′ relates to v exactly as x does, by a
     single arc.
   - *Quotient.* The quotient R is a tournament with m ≥ 3 vertices.
   - *Transversal C3s.* Every transversal C3 shares an arc with a member of 𝒦,
     so it lies in 𝒦 and is unkilled.
   - *R is locally transitive and strong.* Otherwise some vertex of R would
     dominate, or be dominated by, a transversal C3, killing it.
7. *(⇐).* Every lifted C3 is unkilled.
   - A vertex in a module that misses X has score 1 or 2 on X, because R is
     locally transitive. The scores on X ∪ {w} are then (1, 1, 2, 2), which
     gives two C3 faces.
   - A vertex in the module of x ∈ X yields (X − x) + w.
   - C3s with two vertices in one module do not exist, and C3s inside a module
     share no arc with transversal ones.
8. *round_quotient.* The modular-decomposition root of such a G is prime. A
   series root would force digons between the parts, and a linear root is not
   strong. The children are then the classes of ~, and the quotient is an
   induced subtournament of R, which inherits local transitivity.
