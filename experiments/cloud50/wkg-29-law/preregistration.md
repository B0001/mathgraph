# Shortcut laws for the diamond cycle quotient (mathgraph-lgb)

Protocol for mathgraph-lgb at checkout 7b164f8f2157adb1f5efac8b12336dfed92e4c39.
This file is frozen before scoring. `run.py` refuses to score if its SHA-256 differs
from the value it records.

## Definitions

These are the wkg.29 definitions (`experiments/cloud50/wkg-29/preregistration.md` at
7b164f8). All graphs are finite simple DAGs, and all homology uses GF(2) coefficients.

- Z₁(G) is the cycle space of the underlying undirected graph, and
  r(G) = |E| − |V| + c(G).
- B(G), the **filled space**, is the span of the boundaries of all transitive triangles
  a→b→c with a→c, together with all sums of two distinct 2-paths a→b→c and a→b'→c
  whose endpoints are not joined by an edge a→c. q(G) = r(G) − dim B(G). The
  wkg.29 function `quotient` computes q. The wkg.29 function `oracle` computes q
  independently as GLMY path-homology β₁ = r − (rank D − rank F).
- A **shortcut** of G is a pair e = (u,v) with u ≠ v, where u→v is not an edge and
  v is reachable from u. G + e adds the edge. Δq = q(G + e) − q(G).
- TC(G) is the transitive closure. P_G is the reachability poset, and Δ(P_G) is its
  order complex, whose k-simplices are chains x₀ < … < x_k.
- **New generators** N(G,e) are the elements of the generating set of B(G + e) that
  use e. There are three kinds of transitive triangle that contain u→v: u→x→v,
  u→v→w with u→w, and w→u→v with w→v. There are also two kinds of square, each
  pairing a 2-path through e with a different 2-path that has the same endpoints, when
  those endpoints are not adjacent in G + e. One kind pairs u→v→w with u→x→w
  (u↛w). The other pairs w→u→v with w→y→v (w↛v).

## Statements

**(a)** For every DAG G and every shortcut e, Δq ∈ {0, +1}.

**(b)** The frozen local criterion L(G,e) holds exactly when N(G,e) is nonempty and,
for one fixed g₀ ∈ N, every g + g₀ with g ∈ N lies in B(G). Equivalently, every
pairwise sum of new generators is already filled. The claim to be tested is that
Δq = 0 ⟺ L(G,e).

The criterion is local in the sense the bead uses. N is enumerated from the 2-paths
at u and v, and the test needs only membership in the old filled space B(G). It is
the bead's "new cycle lies in span(new diamonds) + old filled space" condition,
rewritten so that it does not depend on which u⇝v path closes the new cycle.

The following is a derivation, recorded before scoring and not counted as the
verdict. B(G) ⊆ B(G + e), because an old square on (u,v) becomes a sum of two
triangles. Also B(G + e) = B(G) + span N, and every g ∈ N has coefficient 1 on e.
Therefore Δq = 1 − dim((B(G) + span N)/B(G)). This gives Δq = +1 iff N = ∅, and
Δq = 0 iff L. The run checks this identity exactly on every case as a secondary
measurement. It is not part of the (b) rule.

**Secondary, descriptive only: the literal reading of (b).** Let S(G,e) mean that
some directed u⇝v path P in G has e + P ∈ B(G) + span N. Report how often
S ⟺ (Δq = 0) fails, and give the minimal disagreement in each direction. This
reading does not affect any verdict.

**(c)** For every DAG G, q(TC(G)) equals β₁(Δ(P_G)). The right side is computed
by a separate implementation: explicit chains, β₁ = (#1-simplices − rank ∂₁) −
rank ∂₂, with a reachability computation that does not use wkg.29's `reach`. The
GLMY oracle is also evaluated on TC(G). Because the statement depends only on
TC(G), each distinct closure is evaluated once.

## Domain and procedure

The domain is every labeled DAG on vertices 0..n−1 with edge set ⊆ {(i,j): i < j},
one per bitmask over the lexicographically ordered pairs. Every DAG is isomorphic
to one of these. For each graph and each shortcut, the run computes the following:

- q(G) and q(G + e) with `quotient`, and the same values with `oracle`;
- N(G,e), L(G,e), the identity check, and S for n ≤ 6;
- for each distinct closure, q(TC) and oracle(TC), and the order-complex β₁.

**Relabeling check.** Each (graph, shortcut) case is sampled with probability 0.01
using `random.Random(20261205)`, drawn in enumeration order. For each sampled case,
apply a random permutation from the same rng. Recompute q(G), q(G + e), L, and the
order-complex β₁ of G, and require all of them to match.

**Sizes.** n = 0..6 is required, with 2¹⁵ masks at n = 6. n = 7, with 2²¹ masks, is
attempted in the same process with the time left in the budget. It stops at
6,600 s of total wall time. If n = 7 does not finish, its partial counts are
reported as descriptive only. A partial n = 7 count never changes a verdict, except
that a verified counterexample found there still falsifies.

## Decision rule (each statement independently)

- **FALSIFIED:** one verified counterexample. For (a), Δq ∉ {0,1}. For (b), Δq = 0
  differs from L. For (c), the two sides differ. A counterexample is verified when
  `quotient` and `oracle` agree on every q value it uses, and for (c) when all three
  computations are consistent. Report the minimal one by n, then by the number of
  base edges, then by the lexicographic order of the (edge list, shortcut) pair. The
  edge list goes in result.json and in `$MATHGRAPH_ARTIFACT_DIR/witnesses.json`.
- **PASS (exhaustive through n):** zero counterexamples and zero oracle or relabeling
  mismatches on every case for all completed sizes, and n ≤ 6 completed. For (c), the
  derivation in the README is a proof, but the verdict field records only the
  exhaustive result.
- **INCONCLUSIVE:** any oracle or relabeling disagreement on a case used by that
  statement, or n ≤ 6 unfinished.

**Budget.** One process, 4 GiB, and 2 h of wall time. RLIMIT_AS is attempted and its
outcome recorded, and peak RSS is tracked. Only the standard library is used.

**Disclosure.** While deriving the identity above by hand, before any code ran, the
author found candidate graphs. For (a), the candidate is G = {0→1, 1→2, 2→3, 2→4,
0→3, 0→4} plus 0→2, which predicts Δq = −2. For the literal reading, the bead's
witness {0→1, 1→2, 2→3, 0→4, 4→5, 3→5} plus 0→3 predicts Δq = 0 with S false. The
decision rule does not depend on these candidates. The exhaustive search picks the
reported minimal witnesses.

## Outputs

- `experiments/cloud50/wkg-29-law/result.json` holds the verdicts, counts, Δq
  histograms, witnesses, and provenance.
- `$MATHGRAPH_ARTIFACT_DIR` holds `result.json` and `witnesses.json`. It also holds
  `cases.jsonl.gz`, with one row per graph for n ≤ 6, and `failures.jsonl.gz`, with
  every failing case at any n, capped at 2,000 per statement and size.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29-law/run.py
```
