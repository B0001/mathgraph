module

public import Wkg29Law.DiamondQuotient

/-!
# Shortcut Rank Law (b) and Invariance Criterion for the Diamond Cycle Quotient

For any finite simple DAG `G` and transitive shortcut `e = (u, v)`, let
`G' = G.insertEdge u v`, `B = G.B` (the diamond filled space of `G`), and
`N = G.newGens u v` (the diamond generators of `G'` containing `e`). Over `ZMod 2`:
1. `newGens_eq_localNewGens`: `N` coincides with the 5-family local enumeration
   of new transitive triangles and non-chorded squares touching `(u, v)`.
2. `B_insertEdge_eq_sup_span_newGens`: `B(G + e) = B ⊔ span N`.
3. `finrank_Z1_insertEdge`: `dim Z₁(G + e) = dim Z₁(G) + 1`.
4. `delta_q_eq_one_sub_finrank_quotient` (**Law (b), Part 1**):
   `q(G + e) - q(G) = 1 - dim((B + span N) / B)`.
5. `q_insertEdge_eq_iff` / `delta_q_eq_zero_iff` (**Law (b), Part 2**):
   `q(G + e) = q(G)` iff `N` is nonempty and every pairwise sum of elements of `N`
   lies in `B` (equivalently `∃ g₀ ∈ N, ∀ g ∈ N, g + g₀ ∈ B`); and
   `q(G + e) - q(G) = 1 ↔ N = ∅`.
-/

@[expose] public section

namespace Wkg29Law

open Classical BigOperators

namespace Digraph

section NewGenerators

variable {V : Type*} [Fintype V]

/-- The new diamond generators `N(G, u, v)` of `B(G + e)` that contain the shortcut `e = (u, v)`. -/
noncomputable def newGens (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (G.insertEdge u v).diamondGens.filter fun g => g (u, v) ≠ 0

theorem mem_newGens {G : Digraph V} {u v : V} {g : Chain1 V} :
    g ∈ G.newGens u v ↔ g ∈ (G.insertEdge u v).diamondGens ∧ g (u, v) ≠ 0 :=
  Finset.mem_filter

/-- Every new generator `g ∈ N(G, u, v)` has coefficient `1` on `(u, v)`. -/
theorem eval_uv_eq_one_of_mem_newGens {G : Digraph V} {u v : V} {g : Chain1 V}
    (hg : g ∈ G.newGens u v) : g (u, v) = 1 :=
  zmod2_ne_zero_iff_eq_one.mp (mem_newGens.mp hg).2

theorem mem_newGens_iff_eval_one {G : Digraph V} {u v : V} {g : Chain1 V} :
    g ∈ G.newGens u v ↔ g ∈ (G.insertEdge u v).diamondGens ∧ g (u, v) = 1 := by
  rw [mem_newGens, zmod2_ne_zero_iff_eq_one]

/-- No new generator `g ∈ N(G, u, v)` lies in the old filled space `B(G)` when `¬ G.adj u v`. -/
theorem notMem_B_of_mem_newGens {G : Digraph V} {u v : V} (hnot : ¬ G.adj u v)
    {g : Chain1 V} (hg : g ∈ G.newGens u v) : g ∉ G.B := by
  intro hB
  have h0 : g (u, v) = 0 := eval_eq_zero_of_mem_B hB hnot
  have h1 : g (u, v) = 1 := eval_uv_eq_one_of_mem_newGens hg
  rw [h0] at h1
  exact zero_ne_one h1

/-! ### Explicit 5-Family Local Enumeration of `N(G, u, v)` (`preregistration.md` / `run.py`) -/

/-- Family 1: mediator triangles `u → x → v` closed by `u → v`. -/
noncomputable def newTriMed (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (Finset.univ.filter fun x => G.adj u x ∧ G.adj x v).image fun x => triBoundary u x v

/-- Family 2: downstream triangles `u → v → w` with chord `u → w`. -/
noncomputable def newTriDown (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (Finset.univ.filter fun w => G.adj v w ∧ G.adj u w).image fun w => triBoundary u v w

/-- Family 3: upstream triangles `w → u → v` with chord `w → v`. -/
noncomputable def newTriUp (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (Finset.univ.filter fun w => G.adj w u ∧ G.adj w v).image fun w => triBoundary w u v

/-- Family 4: downstream squares pairing `u → v → w` with `u → x → w` (`u ↛ w`). -/
noncomputable def newSqDown (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (Finset.univ.filter fun p : V × V =>
    G.adj v p.2 ∧ ¬ G.adj u p.2 ∧ G.adj u p.1 ∧ G.adj p.1 p.2).image
    fun p => sqBoundary u v p.1 p.2

/-- Family 5: upstream squares pairing `w → u → v` with `w → y → v` (`w ↛ v`). -/
noncomputable def newSqUp (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  (Finset.univ.filter fun p : V × V =>
    G.adj p.1 u ∧ ¬ G.adj p.1 v ∧ G.adj p.1 p.2 ∧ G.adj p.2 v).image
    fun p => sqBoundary p.1 u p.2 v

/-- Union of the 5 local 2-path families touching `u` and `v`. -/
noncomputable def localNewGens (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  G.newTriMed u v ∪ G.newTriDown u v ∪ G.newTriUp u v ∪ G.newSqDown u v ∪ G.newSqUp u v

/-- Exact agreement between the intrinsic filter `newGens G u v` and the 5-family local
2-path enumeration `localNewGens G u v` from `wkg-29-law`. -/
theorem newGens_eq_localNewGens {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    G.newGens u v = G.localNewGens u v := by
  let G' := G.insertEdge u v
  have hDAG' : G'.IsDAG := hDAG.insert_shortcut hsc.2
  have huv_ne : u ≠ v := hDAG.ne_of_reachPlus hsc.2
  ext g
  constructor
  · intro hg
    rcases mem_newGens_iff_eval_one.mp hg with ⟨hgd, hg1⟩
    rw [mem_diamondGens] at hgd
    rcases hgd with htri | hsq
    · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
      rw [triBoundary_apply_of_isDAG hDAG' hab hbc u v, ite_eq_left_iff] at hg1
      have hor : (u = a ∧ v = b) ∨ (u = b ∧ v = c) ∨ (u = a ∧ v = c) := by
        by_contra hnot
        exact zero_ne_one (hg1 hnot)
      rcases hor with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩
      · -- (a, b) = (u, v) => downstream triangle u → v → c with u → c
        have hvc : G.adj v c := hbc.resolve_right fun h => hDAG'.ne_of_adj hab h.1.symm
        have huc : G.adj u c := hac.resolve_right fun h => hDAG'.ne_of_adj hbc h.2.symm
        unfold localNewGens
        simp only [Finset.mem_union]
        left; left; left; right
        simp only [newTriDown, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and]
        exact ⟨c, ⟨hvc, huc⟩, rfl⟩
      · -- (b, c) = (u, v) => upstream triangle a → u → v with a → v
        have hau : G.adj a u := hab.resolve_right fun h => hDAG'.ne_of_adj hab h.1
        have hav : G.adj a v := hac.resolve_right fun h => hDAG'.ne_of_adj hab h.1
        unfold localNewGens
        simp only [Finset.mem_union]
        left; left; right
        simp only [newTriUp, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and]
        exact ⟨a, ⟨hau, hav⟩, rfl⟩
      · -- (a, c) = (u, v) => mediator triangle u → b → v
        have hub : G.adj u b := hab.resolve_right fun h => hDAG'.ne_of_adj hbc h.2
        have hbv : G.adj b v := hbc.resolve_right fun h => hDAG'.ne_of_adj hab h.1.symm
        unfold localNewGens
        simp only [Finset.mem_union]
        left; left; left; left
        simp only [newTriMed, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and]
        exact ⟨b, ⟨hub, hbv⟩, rfl⟩
    · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, hbb', hnot_ac, rfl⟩
      rw [sqBoundary_apply_of_isDAG hDAG' hab hbc hab' hb'c hbb' u v, ite_eq_left_iff] at hg1
      have hor : (u = a ∧ v = b) ∨ (u = b ∧ v = c) ∨ (u = a ∧ v = b') ∨ (u = b' ∧ v = c) := by
        by_contra hnot
        exact zero_ne_one (hg1 hnot)
      rcases hor with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩
      · -- (a, b) = (u, v): downstream square u → v → c / u → b' → c
        have hvc : G.adj v c := hbc.resolve_right fun h => huv_ne h.1.symm
        have hnot_uc : ¬ G.adj u c := fun h => hnot_ac (Or.inl h)
        have hub' : G.adj u b' := hab'.resolve_right fun h => hbb' h.2.symm
        have hb'c_G : G.adj b' c := hb'c.resolve_right fun h => hDAG'.ne_of_adj hbc h.2.symm
        unfold localNewGens
        simp only [Finset.mem_union]
        left; right
        simp only [newSqDown, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
          Prod.exists]
        exact ⟨b', c, ⟨hvc, hnot_uc, hub', hb'c_G⟩, rfl⟩
      · -- (b, c) = (u, v): upstream square a → u → v / a → b' → v
        have hau : G.adj a u := hab.resolve_right fun h => hDAG'.ne_of_adj hab h.1
        have hnot_av : ¬ G.adj a v := fun h => hnot_ac (Or.inl h)
        have hab'_G : G.adj a b' := hab'.resolve_right fun h => hDAG'.ne_of_adj hab h.1
        have hb'v : G.adj b' v := hb'c.resolve_right fun h => hbb' h.1.symm
        unfold localNewGens
        simp only [Finset.mem_union]
        right
        simp only [newSqUp, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
          Prod.exists]
        exact ⟨a, b', ⟨hau, hnot_av, hab'_G, hb'v⟩, rfl⟩
      · -- (a, b') = (u, v): downstream square with mediators swapped
        have hvc : G.adj v c := hb'c.resolve_right fun h => huv_ne h.1.symm
        have hnot_uc : ¬ G.adj u c := fun h => hnot_ac (Or.inl h)
        have hub : G.adj u b := hab.resolve_right fun h => hbb' h.2
        have hbc_G : G.adj b c := hbc.resolve_right fun h => hDAG'.ne_of_adj hb'c h.2.symm
        unfold localNewGens
        simp only [Finset.mem_union]
        left; right
        simp only [newSqDown, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
          Prod.exists]
        exact ⟨b, c, ⟨hvc, hnot_uc, hub, hbc_G⟩, sqBoundary_comm u v b c⟩
      · -- (b', c) = (u, v): upstream square with mediators swapped
        have hau : G.adj a u := hab'.resolve_right fun h => hDAG'.ne_of_adj hab' h.1
        have hnot_av : ¬ G.adj a v := fun h => hnot_ac (Or.inl h)
        have hab_G : G.adj a b := hab.resolve_right fun h => hDAG'.ne_of_adj hab' h.1
        have hbv : G.adj b v := hbc.resolve_right fun h => hbb' h.1
        unfold localNewGens
        simp only [Finset.mem_union]
        right
        simp only [newSqUp, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
          Prod.exists]
        exact ⟨a, b, ⟨hau, hnot_av, hab_G, hbv⟩, sqBoundary_comm a u b v⟩
  · intro hg
    unfold localNewGens at hg
    simp only [Finset.mem_union] at hg
    rw [mem_newGens_iff_eval_one]
    rcases hg with (((h1 | h2) | h3) | h4) | h5
    · simp only [newTriMed, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and] at h1
      rcases h1 with ⟨x, ⟨hux, hxv⟩, rfl⟩
      have hab' : G'.adj u x := Or.inl hux
      have hbc' : G'.adj x v := Or.inl hxv
      have hac' : G'.adj u v := Or.inr ⟨rfl, rfl⟩
      refine ⟨mem_diamondGens.mpr (Or.inl (mem_triGens.mpr ⟨u, x, v, hab', hbc', hac', rfl⟩)), ?_⟩
      rw [triBoundary_apply_of_isDAG hDAG' hab' hbc' u v]
      simp
    · simp only [newTriDown, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and] at h2
      rcases h2 with ⟨w, ⟨hvw, huw⟩, rfl⟩
      have hab' : G'.adj u v := Or.inr ⟨rfl, rfl⟩
      have hbc' : G'.adj v w := Or.inl hvw
      have hac' : G'.adj u w := Or.inl huw
      refine ⟨mem_diamondGens.mpr (Or.inl (mem_triGens.mpr ⟨u, v, w, hab', hbc', hac', rfl⟩)), ?_⟩
      rw [triBoundary_apply_of_isDAG hDAG' hab' hbc' u v]
      simp
    · simp only [newTriUp, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and] at h3
      rcases h3 with ⟨w, ⟨hwu, hwv⟩, rfl⟩
      have hab' : G'.adj w u := Or.inl hwu
      have hbc' : G'.adj u v := Or.inr ⟨rfl, rfl⟩
      have hac' : G'.adj w v := Or.inl hwv
      refine ⟨mem_diamondGens.mpr (Or.inl (mem_triGens.mpr ⟨w, u, v, hab', hbc', hac', rfl⟩)), ?_⟩
      rw [triBoundary_apply_of_isDAG hDAG' hab' hbc' u v]
      simp
    · simp only [newSqDown, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
        Prod.exists] at h4
      rcases h4 with ⟨x, w, ⟨hvw, hnot_uw, hux, hxw⟩, rfl⟩
      have hab' : G'.adj u v := Or.inr ⟨rfl, rfl⟩
      have hbc' : G'.adj v w := Or.inl hvw
      have hab2' : G'.adj u x := Or.inl hux
      have hb2c' : G'.adj x w := Or.inl hxw
      have hvx : v ≠ x := by
        rintro rfl
        exact hsc.1 hux
      have hnot_uw' : ¬ G'.adj u w := by
        rintro (huw | ⟨_, h⟩)
        · exact hnot_uw huw
        · subst h
          exact hDAG.irrefl w hvw
      refine ⟨mem_diamondGens.mpr
        (Or.inr (mem_sqGens.mpr ⟨u, v, x, w, hab', hbc', hab2', hb2c', hvx, hnot_uw', rfl⟩)), ?_⟩
      rw [sqBoundary_apply_of_isDAG hDAG' hab' hbc' hab2' hb2c' hvx u v]
      simp
    · simp only [newSqUp, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and,
        Prod.exists] at h5
      rcases h5 with ⟨w, y, ⟨hwu, hnot_wv, hwy, hyv⟩, rfl⟩
      have hab' : G'.adj w u := Or.inl hwu
      have hbc' : G'.adj u v := Or.inr ⟨rfl, rfl⟩
      have hab2' : G'.adj w y := Or.inl hwy
      have hb2c' : G'.adj y v := Or.inl hyv
      have huy : u ≠ y := by
        rintro rfl
        exact hsc.1 hyv
      have hnot_wv' : ¬ G'.adj w v := by
        rintro (hwv | ⟨h, _⟩)
        · exact hnot_wv hwv
        · subst h
          exact hDAG.irrefl w hwu
      refine ⟨mem_diamondGens.mpr
        (Or.inr (mem_sqGens.mpr ⟨w, u, y, v, hab', hbc', hab2', hb2c', huy, hnot_wv', rfl⟩)), ?_⟩
      rw [sqBoundary_apply_of_isDAG hDAG' hab' hbc' hab2' hb2c' huy u v]
      simp

end NewGenerators

section FilledDecomposition

variable {V : Type*} [Fintype V]

/-- Span of the new generators `N(G, u, v)`. -/
noncomputable def newSpan (G : Digraph V) (u v : V) : Submodule (ZMod 2) (Chain1 V) :=
  Submodule.span (ZMod 2) (G.newGens u v : Set (Chain1 V))

/-- Adding any edge `(u, v)` preserves the filled space: `B(G) ≤ B(G + e)`
(an old square across `(u, v)` becomes the sum of two triangles in `G + e`). -/
theorem B_le_B_insertEdge (G : Digraph V) (u v : V) :
    G.B ≤ (G.insertEdge u v).B := by
  let G' := G.insertEdge u v
  rw [B, Submodule.span_le]
  intro g hg
  rw [Finset.mem_coe, mem_diamondGens] at hg
  rcases hg with htri | hsq
  · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
    exact G'.triBoundary_mem_B (Or.inl hab) (Or.inl hbc) (Or.inl hac)
  · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, _, _, rfl⟩
    exact G'.sqBoundary_mem_B (Or.inl hab) (Or.inl hbc) (Or.inl hab') (Or.inl hb'c)

/-- Exact filled-space decomposition `B(G + e) = B(G) ⊔ span N(G, e)` for any DAG `G`
and transitive shortcut `e = (u, v)`. -/
theorem B_insertEdge_eq_sup_span_newGens {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).B = G.B ⊔ G.newSpan u v := by
  let G' := G.insertEdge u v
  have hDAG' : G'.IsDAG := hDAG.insert_shortcut hsc.2
  apply le_antisymm
  · rw [B, Submodule.span_le]
    intro g hg
    rw [Finset.mem_coe] at hg
    by_cases hne : g (u, v) ≠ 0
    · have hnew : g ∈ G.newGens u v := mem_newGens.mpr ⟨hg, hne⟩
      exact Submodule.mem_sup_right (Submodule.subset_span (Finset.mem_coe.mpr hnew))
    · have hg0 : g (u, v) = 0 := not_ne_iff.mp hne
      apply Submodule.mem_sup_left
      rw [mem_diamondGens] at hg
      rcases hg with htri | hsq
      · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
        rw [triBoundary_apply_of_isDAG hDAG' hab hbc u v, ite_eq_right_iff] at hg0
        have hnot_or : ¬ ((u = a ∧ v = b) ∨ (u = b ∧ v = c) ∨ (u = a ∧ v = c)) :=
          fun h => one_ne_zero (hg0 h)
        have hab_G : G.adj a b := hab.resolve_right fun h => hnot_or (Or.inl ⟨h.1.symm, h.2.symm⟩)
        have hbc_G : G.adj b c := hbc.resolve_right fun h =>
          hnot_or (Or.inr (Or.inl ⟨h.1.symm, h.2.symm⟩))
        have hac_G : G.adj a c := hac.resolve_right fun h =>
          hnot_or (Or.inr (Or.inr ⟨h.1.symm, h.2.symm⟩))
        exact G.triBoundary_mem_B hab_G hbc_G hac_G
      · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, hbb', hnot_ac, rfl⟩
        rw [sqBoundary_apply_of_isDAG hDAG' hab hbc hab' hb'c hbb' u v, ite_eq_right_iff] at hg0
        have hnot_or :
            ¬ ((u = a ∧ v = b) ∨ (u = b ∧ v = c) ∨ (u = a ∧ v = b') ∨ (u = b' ∧ v = c)) :=
          fun h => one_ne_zero (hg0 h)
        have hab_G : G.adj a b := hab.resolve_right fun h => hnot_or (Or.inl ⟨h.1.symm, h.2.symm⟩)
        have hbc_G : G.adj b c := hbc.resolve_right fun h =>
          hnot_or (Or.inr (Or.inl ⟨h.1.symm, h.2.symm⟩))
        have hab'_G : G.adj a b' := hab'.resolve_right fun h =>
          hnot_or (Or.inr (Or.inr (Or.inl ⟨h.1.symm, h.2.symm⟩)))
        have hb'c_G : G.adj b' c := hb'c.resolve_right fun h =>
          hnot_or (Or.inr (Or.inr (Or.inr ⟨h.1.symm, h.2.symm⟩)))
        have hnot_ac_G : ¬ G.adj a c := fun h => hnot_ac (Or.inl h)
        exact G.sqBoundary_mem_B_of_not_adj hab_G hbc_G hab'_G hb'c_G hbb' hnot_ac_G
  · refine sup_le (G.B_le_B_insertEdge u v) ?_
    rw [newSpan, Submodule.span_le]
    intro g hg
    rw [Finset.mem_coe, mem_newGens] at hg
    exact Submodule.subset_span (Finset.mem_coe.mpr hg.1)

end FilledDecomposition

section CycleJump

variable {V : Type*} [Fintype V]

/-- Every nonempty directed path `a →⁺ b` in `G` supports an allowed 1-chain
`γ ∈ 𝒜₁(G)` with `∂₁ γ = e_b + e_a`. -/
theorem exists_path_chain {G : Digraph V} {a b : V} (h : G.ReachPlus a b) :
    ∃ γ ∈ G.A1, d1 γ = e0 b + e0 a := by
  induction h with
  | single hab =>
    exact ⟨e1 a _, e1_mem_A1 hab, d1_e1 a _⟩
  | tail _ hbc ih =>
    rename_i x y _
    rcases ih with ⟨γ, hγ, hd1⟩
    refine ⟨γ + e1 x y, G.A1.add_mem hγ (e1_mem_A1 hbc), ?_⟩
    rw [map_add, hd1, d1_e1]
    have hx : (e0 x : Chain0 V) + e0 x = 0 := ZModModule.add_self _
    calc
      (e0 x + e0 a : Chain0 V) + (e0 y + e0 x)
          = e0 y + e0 a + (e0 x + e0 x) := by abel
      _ = e0 y + e0 a := by rw [hx, add_zero]

/-- Inserting a transitive shortcut `(u, v)` increases `dim_{GF(2)} Z₁` by `1`. -/
theorem finrank_Z1_insertEdge {G : Digraph V} {u v : V} (hsc : G.IsShortcut u v) :
    Module.finrank (ZMod 2) (G.insertEdge u v).Z1 =
      Module.finrank (ZMod 2) G.Z1 + 1 := by
  rcases hsc with ⟨hnot, hreach⟩
  rcases exists_path_chain hreach with ⟨γ, hγA1, hγd1⟩
  let G' := G.insertEdge u v
  let ce : Chain1 V := γ + e1 u v
  have hce_uv : ce (u, v) = 1 := by
    simp [ce, hγA1 u v hnot]
  have hce_ne : ce ≠ 0 := by
    intro h0
    have : ce (u, v) = 0 := by simp [h0]
    rw [hce_uv] at this
    exact one_ne_zero this
  have hce_Z1 : ce ∈ G'.Z1 := by
    refine ⟨G'.A1.add_mem (A1_mono (H := G') (fun _ _ h => Or.inl h) hγA1)
      (e1_mem_A1 (G := G') (Or.inr ⟨rfl, rfl⟩)), ?_⟩
    change d1 ce = 0
    simp only [ce, map_add, hγd1, d1_e1]
    exact ZModModule.add_self _
  have hZ1_mono : G.Z1 ≤ G'.Z1 :=
    fun _ ⟨hfA1, hfd1⟩ => ⟨A1_mono (H := G') (fun _ _ h => Or.inl h) hfA1, hfd1⟩
  have hsup : G.Z1 ⊔ Submodule.span (ZMod 2) {ce} = G'.Z1 := by
    apply le_antisymm
    · exact sup_le hZ1_mono (Submodule.span_le.mpr (Set.singleton_subset_iff.mpr hce_Z1))
    · intro z hz
      let α : ZMod 2 := z (u, v)
      let w : Chain1 V := z + α • ce
      have hw_Z1' : w ∈ G'.Z1 := G'.Z1.add_mem hz (G'.Z1.smul_mem α hce_Z1)
      have hw_Z1 : w ∈ G.Z1 := by
        refine ⟨?_, hw_Z1'.2⟩
        intro a b hab
        by_cases huv : a = u ∧ b = v
        · rcases huv with ⟨rfl, rfl⟩
          simp [w, α, hce_uv, ZModModule.add_self]
        · exact hw_Z1'.1 a b (fun h' => h'.elim hab huv)
      have hdecomp : w + α • ce = z := by
        simp [w, add_assoc, ZModModule.add_self]
      rw [← hdecomp]
      exact Submodule.add_mem_sup hw_Z1 (Submodule.smul_mem _ α (Submodule.subset_span rfl))
  have hinf : G.Z1 ⊓ Submodule.span (ZMod 2) {ce} = ⊥ := by
    rw [Submodule.eq_bot_iff]
    intro x ⟨hxZ1, hxSpan⟩
    change x ∈ Submodule.span (ZMod 2) {ce} at hxSpan
    rw [Submodule.mem_span_singleton] at hxSpan
    rcases hxSpan with ⟨α, rfl⟩
    have h0 : (α • ce) (u, v) = 0 := hxZ1.1 u v hnot
    simp only [Pi.smul_apply, hce_uv, smul_eq_mul, mul_one] at h0
    simp [h0]
  have hdim := Submodule.finrank_sup_add_finrank_inf_eq G.Z1 (Submodule.span (ZMod 2) {ce})
  rw [hsup, hinf, finrank_bot, add_zero, finrank_span_singleton hce_ne] at hdim
  exact hdim

end CycleJump

section ShortcutRankLaw

variable {V : Type*} [Fintype V]

/-- `B(G)` embedded as a submodule of `B(G) + span N(G, u, v)`. -/
noncomputable def BInSupNewSpan (G : Digraph V) (u v : V) :
    Submodule (ZMod 2) ↥(G.B ⊔ G.newSpan u v) :=
  G.B.comap (G.B ⊔ G.newSpan u v).subtype

/-- The quotient space `(B(G) + span N(G, u, v)) / B(G)` over `ZMod 2`. -/
noncomputable abbrev NewFilledQuotient (G : Digraph V) (u v : V) :=
  ↥(G.B ⊔ G.newSpan u v) ⧸ G.BInSupNewSpan u v

theorem finrank_BInSupNewSpan (G : Digraph V) (u v : V) :
    Module.finrank (ZMod 2) (G.BInSupNewSpan u v) = Module.finrank (ZMod 2) G.B := by
  have hrange : G.B ≤ LinearMap.range (G.B ⊔ G.newSpan u v).subtype := by
    rw [Submodule.range_subtype]
    exact le_sup_left
  have heq : (G.BInSupNewSpan u v).map (G.B ⊔ G.newSpan u v).subtype = G.B :=
    Submodule.map_comap_eq_self hrange
  calc
    Module.finrank (ZMod 2) (G.BInSupNewSpan u v)
        = Module.finrank (ZMod 2) ((G.BInSupNewSpan u v).map (G.B ⊔ G.newSpan u v).subtype) :=
          (Submodule.finrank_map_subtype_eq (G.B ⊔ G.newSpan u v) (G.BInSupNewSpan u v)).symm
    _ = Module.finrank (ZMod 2) G.B := by rw [heq]

theorem finrank_newFilledQuotient_add_finrank_B (G : Digraph V) (u v : V) :
    Module.finrank (ZMod 2) (G.NewFilledQuotient u v) + Module.finrank (ZMod 2) G.B =
      Module.finrank (ZMod 2) ↥(G.B ⊔ G.newSpan u v) := by
  unfold NewFilledQuotient
  rw [← G.finrank_BInSupNewSpan u v]
  exact Submodule.finrank_quotient_add_finrank (G.BInSupNewSpan u v)

/-- **Shortcut Law (b), Rank Identity:**
For any finite simple DAG `G` and transitive shortcut `e = (u, v)`,
`q(G + e) - q(G) = 1 - dim((B + span N) / B)`. -/
theorem delta_q_eq_one_sub_finrank_quotient {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q =
      1 - (Module.finrank (ZMod 2) (G.NewFilledQuotient u v) : ℤ) := by
  rw [(G.insertEdge u v).q_eq_finrank_Z1_sub_finrank_B,
      G.q_eq_finrank_Z1_sub_finrank_B,
      finrank_Z1_insertEdge hsc,
      B_insertEdge_eq_sup_span_newGens hDAG hsc]
  have hquot := G.finrank_newFilledQuotient_add_finrank_B u v
  omega

/-- Universal upper bound `q(G + e) - q(G) ≤ 1` for any DAG and transitive shortcut. -/
theorem delta_q_le_one {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q ≤ 1 := by
  rw [delta_q_eq_one_sub_finrank_quotient hDAG hsc]
  omega

/-- Exact `+1` characterization: `q(G + e) - q(G) = 1 ↔ N(G, u, v) = ∅`. -/
theorem delta_q_eq_one_iff_newGens_empty {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q = 1 ↔ G.newGens u v = ∅ := by
  rw [delta_q_eq_one_sub_finrank_quotient hDAG hsc]
  have hquot := G.finrank_newFilledQuotient_add_finrank_B u v
  constructor
  · intro h1
    have hfr0 : Module.finrank (ZMod 2) (G.NewFilledQuotient u v) = 0 := by omega
    have heq_fr :
        Module.finrank (ZMod 2) G.B = Module.finrank (ZMod 2) ↥(G.B ⊔ G.newSpan u v) := by
      omega
    have hsup_eq : G.B = G.B ⊔ G.newSpan u v :=
      Submodule.eq_of_le_of_finrank_eq le_sup_left heq_fr
    rw [Finset.eq_empty_iff_forall_notMem]
    intro g hg
    have hg_sup : g ∈ G.B ⊔ G.newSpan u v :=
      Submodule.mem_sup_right (Submodule.subset_span (Finset.mem_coe.mpr hg))
    rw [← hsup_eq] at hg_sup
    exact notMem_B_of_mem_newGens hsc.1 hg hg_sup
  · intro hemp
    have hspan : G.newSpan u v = ⊥ := by simp [newSpan, hemp]
    have hsup : G.B ⊔ G.newSpan u v = G.B := by simp [hspan]
    have hfr : Module.finrank (ZMod 2) ↥(G.B ⊔ G.newSpan u v) = Module.finrank (ZMod 2) G.B := by
      rw [hsup]
    omega

/-- Equivalence between the all-pairs criterion and the single-anchor criterion `L(G, e)`. -/
theorem pairwise_sum_mem_B_iff_anchor (G : Digraph V) (u v : V) :
    ((G.newGens u v).Nonempty ∧
      ∀ g₁ ∈ G.newGens u v, ∀ g₂ ∈ G.newGens u v, g₁ + g₂ ∈ G.B) ↔
      ∃ g₀ ∈ G.newGens u v, ∀ g ∈ G.newGens u v, g + g₀ ∈ G.B := by
  constructor
  · rintro ⟨⟨g₀, hg₀⟩, hpair⟩
    exact ⟨g₀, hg₀, fun g hg => hpair g hg g₀ hg₀⟩
  · rintro ⟨g₀, hg₀, hanchor⟩
    refine ⟨⟨g₀, hg₀⟩, fun g₁ hg₁ g₂ hg₂ => ?_⟩
    have hsum : (g₁ + g₀) + (g₂ + g₀) = g₁ + g₂ := by
      have hg₀_cancel : (g₀ : Chain1 V) + g₀ = 0 := ZModModule.add_self _
      calc
        (g₁ + g₀) + (g₂ + g₀) = g₁ + g₂ + (g₀ + g₀) := by abel
        _ = g₁ + g₂ := by rw [hg₀_cancel, add_zero]
    rw [← hsum]
    exact G.B.add_mem (hanchor g₁ hg₁) (hanchor g₂ hg₂)

/-- **Shortcut Law (b), Invariance Criterion:**
For any finite simple DAG `G` and transitive shortcut `e = (u, v)`, `q(G + e) = q(G)`
iff `N(G, u, v)` is nonempty and every pairwise sum of `N(G, u, v)` lies in `B(G)`. -/
theorem q_insertEdge_eq_iff {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q = G.q ↔
      (G.newGens u v).Nonempty ∧
        ∀ g₁ ∈ G.newGens u v, ∀ g₂ ∈ G.newGens u v, g₁ + g₂ ∈ G.B := by
  have hlaw := delta_q_eq_one_sub_finrank_quotient hDAG hsc
  have hquot := G.finrank_newFilledQuotient_add_finrank_B u v
  constructor
  · intro hq_eq
    have hfr1 : Module.finrank (ZMod 2) (G.NewFilledQuotient u v) = 1 := by omega
    have hnonempty : (G.newGens u v).Nonempty := by
      rw [Finset.nonempty_iff_ne_empty]
      intro hemp
      have h1 := (delta_q_eq_one_iff_newGens_empty hDAG hsc).mpr hemp
      omega
    refine ⟨hnonempty, fun g₁ hg₁ g₂ hg₂ => ?_⟩
    let M := G.B ⊔ G.newSpan u v
    let Bsub := G.BInSupNewSpan u v
    let x₁ : ↥M := ⟨g₁, Submodule.mem_sup_right (Submodule.subset_span (Finset.mem_coe.mpr hg₁))⟩
    let x₂ : ↥M := ⟨g₂, Submodule.mem_sup_right (Submodule.subset_span (Finset.mem_coe.mpr hg₂))⟩
    let q₁ : G.NewFilledQuotient u v := Submodule.Quotient.mk x₁
    let q₂ : G.NewFilledQuotient u v := Submodule.Quotient.mk x₂
    have hq₁_ne : q₁ ≠ 0 := by
      intro h0
      have hx₁ : x₁ ∈ Bsub := (Submodule.Quotient.mk_eq_zero Bsub).mp h0
      exact notMem_B_of_mem_newGens hsc.1 hg₁ hx₁
    have hq₂_ne : q₂ ≠ 0 := by
      intro h0
      have hx₂ : x₂ ∈ Bsub := (Submodule.Quotient.mk_eq_zero Bsub).mp h0
      exact notMem_B_of_mem_newGens hsc.1 hg₂ hx₂
    have hspan_top : Submodule.span (ZMod 2) ({q₁} : Set (G.NewFilledQuotient u v)) = ⊤ := by
      apply Submodule.eq_top_of_finrank_eq
      rw [finrank_span_singleton hq₁_ne, hfr1]
    have hq₂_mem : q₂ ∈ Submodule.span (ZMod 2) ({q₁} : Set (G.NewFilledQuotient u v)) := by
      rw [hspan_top]
      trivial
    rw [Submodule.mem_span_singleton] at hq₂_mem
    rcases hq₂_mem with ⟨c, hc⟩
    rcases zmod2_eq_zero_or_one c with rfl | rfl
    · simp only [zero_smul] at hc
      exact absurd hc.symm hq₂_ne
    · simp only [one_smul] at hc
      have hmk0 : (Submodule.Quotient.mk (x₁ + x₂) : G.NewFilledQuotient u v) = 0 := by
        change q₁ + q₂ = 0
        rw [← hc]
        exact ZModModule.add_self q₁
      exact (Submodule.Quotient.mk_eq_zero Bsub).mp hmk0
  · rintro ⟨⟨g₀, hg₀⟩, hpair⟩
    have hg₀_ne : g₀ ≠ 0 := by
      intro h0
      have h1 := eval_uv_eq_one_of_mem_newGens hg₀
      rw [h0] at h1
      exact zero_ne_one h1
    have hsup_eq : G.B ⊔ G.newSpan u v = G.B ⊔ Submodule.span (ZMod 2) {g₀} := by
      apply le_antisymm
      · refine sup_le le_sup_left ?_
        rw [newSpan, Submodule.span_le]
        intro g hg
        rw [Finset.mem_coe] at hg
        have hdiff : g + g₀ ∈ G.B := hpair g hg g₀ hg₀
        have hg_eq : (g + g₀) + g₀ = g := by
          rw [add_assoc, ZModModule.add_self, add_zero]
        rw [← hg_eq]
        exact Submodule.add_mem_sup hdiff (Submodule.subset_span (R := ZMod 2) rfl)
      · refine sup_le le_sup_left ?_
        rw [Submodule.span_singleton_le_iff_mem]
        exact Submodule.mem_sup_right (Submodule.subset_span (Finset.mem_coe.mpr hg₀))
    have hinf_bot : G.B ⊓ Submodule.span (ZMod 2) {g₀} = ⊥ := by
      rw [Submodule.eq_bot_iff]
      intro x ⟨hxB, hxSpan⟩
      change x ∈ Submodule.span (ZMod 2) {g₀} at hxSpan
      rw [Submodule.mem_span_singleton] at hxSpan
      rcases hxSpan with ⟨c, rfl⟩
      have h0 : (c • g₀) (u, v) = 0 := eval_eq_zero_of_mem_B hxB hsc.1
      simp only [Pi.smul_apply, eval_uv_eq_one_of_mem_newGens hg₀, smul_eq_mul, mul_one] at h0
      simp [h0]
    have hdim := Submodule.finrank_sup_add_finrank_inf_eq G.B (Submodule.span (ZMod 2) {g₀})
    rw [hinf_bot, finrank_bot, add_zero, finrank_span_singleton hg₀_ne, ← hsup_eq] at hdim
    omega

/-- Equivalent `Δq = 0` formulation of Shortcut Law (b). -/
theorem delta_q_eq_zero_iff {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q = 0 ↔
      (G.newGens u v).Nonempty ∧
        ∀ g₁ ∈ G.newGens u v, ∀ g₂ ∈ G.newGens u v, g₁ + g₂ ∈ G.B := by
  rw [sub_eq_zero]
  exact q_insertEdge_eq_iff hDAG hsc

/-- Single-anchor formulation `Δq = 0 ↔ ∃ g₀ ∈ N, ∀ g ∈ N, g + g₀ ∈ B` (`L(G, e)`). -/
theorem delta_q_eq_zero_iff_anchor {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).q - G.q = 0 ↔
      ∃ g₀ ∈ G.newGens u v, ∀ g ∈ G.newGens u v, g + g₀ ∈ G.B := by
  rw [delta_q_eq_zero_iff hDAG hsc, pairwise_sum_mem_B_iff_anchor]

end ShortcutRankLaw

end Digraph

end Wkg29Law
