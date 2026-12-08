module

public import Wkg29Law.ShortcutLaw
public import Wkg29Law.OrderComplex
public import Wkg29Law.DecreaseFamily

/-!
# Main Theorems for `mathgraph-xhj` (`wkg-29-law` Lean 4 Formalization)

Top-level summary theorems corresponding directly to all required statements of
`mathgraph-xhj`:
1. **Law (b), Rank Identity and Invariance Criterion (`law_b_shortcut_rank_and_invariance`):**
   - `q(G + e) - q(G) = 1 - dim((B + span N) / B)`
   - `q(G + e) = q(G) ↔ N.Nonempty ∧ ∀ g₁ ∈ N, ∀ g₂ ∈ N, g₁ + g₂ ∈ B`
2. **Law (c), Transitive Closure Order-Complex Identity (`law_c_transitive_closure_order_complex`):**
   - `q(TC(G)) = β₁(Δ(P_G); GF(2))` (and explicit `ZMod 2`-linear isomorphism
     `TC(G).DiamondQuotient ≃ₗ[ZMod 2] OrderH1 (ReachPoset G hDAG)`)
3. **Unbounded-Decrease Family from (a) (`family_a_unbounded_decrease`):**
   - For the path `0 → 1 → 2` with `m` sinks fed by `0` and `2` (`decreaseDAG m`),
     `q = m` before and `q = 0` after adding the shortcut `0 → 2` (`Δq = -m`).
-/

@[expose] public section

namespace Wkg29Law

open Classical

/-- **Law (b): Shortcut Rank Formula and Invariance Criterion.**
For every finite simple DAG `G` over `ZMod 2` and every transitive shortcut `e = (u, v)`,
`q(G + e) - q(G) = 1 - dim((B + span N) / B)`, where `B = G.B` is the filled space of `G`
and `N = G.newGens u v` is the set of new generators containing `e`; hence `q` is
unchanged iff `N` is nonempty and every pairwise sum of `N` lies in `B`. -/
theorem law_b_shortcut_rank_and_invariance
    {V : Type*} [Fintype V] (G : Digraph V) (hDAG : G.IsDAG) (u v : V) (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q =
      1 - (Module.finrank (ZMod 2) (G.NewFilledQuotient u v) : ℤ) ∧
    ((G.insertEdge u v).q = G.q ↔
      (G.newGens u v).Nonempty ∧
        ∀ g₁ ∈ G.newGens u v, ∀ g₂ ∈ G.newGens u v, g₁ + g₂ ∈ G.B) :=
  ⟨Digraph.delta_q_eq_one_sub_finrank_quotient hDAG hsc,
   Digraph.q_insertEdge_eq_iff hDAG hsc⟩

/-- **Law (c): Transitive Closure Identity (`q(TC(G)) = β₁(Δ(P_G))`).**
For every finite simple DAG `G`, the diamond cycle quotient `q(TC(G))` of its transitive
closure equals the `GF(2)` first Betti number `orderComplexBeta1 (ReachPoset G hDAG)` of
the simplicial order complex of the reachability poset of `G`. -/
theorem law_c_transitive_closure_order_complex
    {V : Type*} [Fintype V] (G : Digraph V) (hDAG : G.IsDAG) :
    G.transitiveClosure.qNat = orderComplexBeta1Nat (ReachPoset G hDAG) ∧
    G.transitiveClosure.q = orderComplexBeta1 (ReachPoset G hDAG) :=
  ⟨Digraph.qNat_transitiveClosure_eq_orderComplexBeta1Nat hDAG,
   Digraph.q_transitiveClosure_eq_orderComplexBeta1 hDAG⟩

/-- **Unbounded-Decrease Family from (a).**
For every `m : ℕ`, on the DAG `decreaseDAG m` consisting of the path `0 → 1 → 2` with
`m` distinct sinks fed by `0` and `2`, `(0 → 2)` is a transitive shortcut with `q = m`
before and `q = 0` after adding `0 → 2` (so `Δq = -m`). -/
theorem family_a_unbounded_decrease (m : ℕ) :
    (DecreaseFamily.decreaseDAG m).IsDAG ∧
    (DecreaseFamily.decreaseDAG m).IsShortcut (DecreaseFamily.v0 m) (DecreaseFamily.v2 m) ∧
    (DecreaseFamily.decreaseDAG m).qNat = m ∧
    ((DecreaseFamily.decreaseDAG m).insertEdge
      (DecreaseFamily.v0 m) (DecreaseFamily.v2 m)).qNat = 0 ∧
    (DecreaseFamily.decreaseDAG m).q = (m : ℤ) ∧
    ((DecreaseFamily.decreaseDAG m).insertEdge
      (DecreaseFamily.v0 m) (DecreaseFamily.v2 m)).q = 0 ∧
    ((DecreaseFamily.decreaseDAG m).insertEdge
      (DecreaseFamily.v0 m) (DecreaseFamily.v2 m)).q -
      (DecreaseFamily.decreaseDAG m).q = -(m : ℤ) :=
  ⟨DecreaseFamily.decreaseDAG_isDAG m,
   DecreaseFamily.decreaseDAG_isShortcut m,
   DecreaseFamily.decreaseDAG_qNat m,
   DecreaseFamily.decreaseDAG_insertEdge_qNat m,
   DecreaseFamily.decreaseDAG_q m,
   DecreaseFamily.decreaseDAG_insertEdge_q m,
   DecreaseFamily.decreaseDAG_delta_q m⟩

end Wkg29Law
