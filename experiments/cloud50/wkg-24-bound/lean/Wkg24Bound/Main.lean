module

public import Wkg24Bound.Attainment

/-!
# Main Theorems for `mathgraph-5c3` (`wkg-24-bound` Formalization)

Top-level summary theorems corresponding directly to items (1), (2), and (3) of
`mathgraph-5c3`:
- `theorem_1_tightened_and_coarse_local_bounds`
- `theorem_2_exact_plus_one_characterization`
- `theorem_3_universal_order_bound`
- `theorem_3_sharp_attainment_family`
-/

@[expose] public section

namespace Wkg24Bound

open Classical

/-- **(1) Tightened local bound and coarse degree bound on `Δβ₁`:**
For every finite simple DAG `G` on `V` (`|V| ≥ 3` holds automatically whenever a
transitive shortcut exists) and every transitive shortcut `e = (u, v)`,
`1 - [W ≠ ∅] - |pred_G(u)| - |succ_G(v)| ≤ 1 - m*(G; u, v) ≤ β₁(G + e) - β₁(G) ≤ 1`. -/
theorem theorem_1_tightened_and_coarse_local_bounds
    {V : Type*} [Fintype V] (G : Digraph V) (hDAG : G.IsDAG) (u v : V) (hsc : G.IsShortcut u v) :
    1 - (if (G.mediators u v).Nonempty then (1 : ℤ) else 0) -
        ((G.predSet u).card : ℤ) - ((G.succSet v).card : ℤ) ≤
      1 - (G.mStar u v : ℤ) ∧
    1 - (G.mStar u v : ℤ) ≤ (G.insertEdge u v).beta1 - G.beta1 ∧
    (G.insertEdge u v).beta1 - G.beta1 ≤ 1 := by
  have ⟨hlo, hhi⟩ := Digraph.delta_beta1_tightened_local_bound hDAG hsc
  have hm := G.mStar_le_degree_sum u v
  refine ⟨?_, hlo, hhi⟩
  split_ifs at hm ⊢ <;> omega

/-- **(2) Exact `+1` characterization:**
For every finite simple DAG `G` and transitive shortcut `e = (u, v)`,
`β₁(G + e) - β₁(G) = 1 ↔ m*(G; u, v) = 0`. -/
theorem theorem_2_exact_plus_one_characterization
    {V : Type*} [Fintype V] (G : Digraph V) (hDAG : G.IsDAG) (u v : V) (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).beta1 - G.beta1 = 1 ↔ G.mStar u v = 0 :=
  Digraph.delta_beta1_eq_one_iff_mStar_eq_zero hDAG hsc

/-- **(3a) Universal order lower bound:**
For every finite simple DAG `G` on `n = |V| ≥ 3` vertices and every transitive
shortcut `e = (u, v)`, `3 - n ≤ β₁(G + e) - β₁(G)`. -/
theorem theorem_3_universal_order_bound
    {V : Type*} [Fintype V] (G : Digraph V) (hDAG : G.IsDAG) (_hn : 3 ≤ Fintype.card V)
    (u v : V) (hsc : G.IsShortcut u v) :
    3 - (Fintype.card V : ℤ) ≤ (G.insertEdge u v).beta1 - G.beta1 :=
  Digraph.delta_beta1_universal_order_bound hDAG hsc

/-- **(3b) Sharp attainment family for all `m : ℕ` (`n = m + 3 ≥ 3`):**
On `attainmentDAG m` (`{0 → 1, 1 → 2} ∪ {0 → y_j, 2 → y_j : 1 ≤ j ≤ m}` on `Fin (m + 3)`),
`(0 → 2)` is a transitive shortcut in a simple DAG with `β₁ = m` before insertion,
`β₁ = 0` after insertion, `m* = m + 1`, and `Δβ₁ = -m = 3 - n`. -/
theorem theorem_3_sharp_attainment_family (m : ℕ) :
    (Attainment.attainmentDAG m).IsDAG ∧
    (Attainment.attainmentDAG m).IsShortcut (Attainment.v0 m) (Attainment.v2 m) ∧
    (Attainment.attainmentDAG m).beta1 = (m : ℤ) ∧
    ((Attainment.attainmentDAG m).insertEdge (Attainment.v0 m) (Attainment.v2 m)).beta1 = 0 ∧
    ((Attainment.attainmentDAG m).insertEdge (Attainment.v0 m) (Attainment.v2 m)).beta1 -
      (Attainment.attainmentDAG m).beta1 = -(m : ℤ) ∧
    ((Attainment.attainmentDAG m).insertEdge (Attainment.v0 m) (Attainment.v2 m)).beta1 -
      (Attainment.attainmentDAG m).beta1 = 3 - (Fintype.card (Fin (m + 3)) : ℤ) :=
  ⟨Attainment.attainmentDAG_isDAG m,
   Attainment.attainmentDAG_isShortcut m,
   Attainment.attainmentDAG_beta1 m,
   Attainment.attainmentDAG_insertEdge_beta1 m,
   Attainment.attainmentDAG_delta_beta1 m,
   Attainment.attainmentDAG_attains_order_bound m⟩

end Wkg24Bound
