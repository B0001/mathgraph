module

public import Wkg24Bound.GLMY

/-!
# Shortcut Localization, Tetrahedral Equivalence, and Cross-Chord Collapse

For any finite simple DAG `G` and transitive shortcut `(u, v)` (`¬ G.adj u v`
and `G.ReachPlus u v`), let `G' = G.insertEdge u v`. Over `ZMod 2` we prove:
1. `finrank_Z1_insertEdge`: `dim Z₁(G') = dim Z₁(G) + 1`.
2. `B_insertEdge_eq_sup_span_genSet`: `B(G') = B(G) ⊔ span(genSet G u v)`,
   where `genSet G u v : Finset (Chain1 V)` has cardinality `≤ G.mStar u v`,
   every `g ∈ genSet G u v` lies in `B(G')` with `g (u, v) = 1`, and
   `G.mStar u v = 0 ↔ genSet G u v = ∅`.
3. Tightened local lower and upper bounds on `Δβ₁ = β₁(G') - β₁(G)`, plus the
   exact `+1` characterization `β₁(G') - β₁(G) = 1 ↔ G.mStar u v = 0`.
-/

@[expose] public section

namespace Wkg24Bound

open Classical BigOperators

namespace Digraph

section Helpers

variable {V : Type*}

/-- Over `ZMod 2`, if `x + y ∈ M` and `y ∈ M` for a submodule `M`, then `x ∈ M`. -/
theorem mem_of_add_mem {M : Submodule (ZMod 2) (Chain1 V)} {x y : Chain1 V}
    (hxy : x + y ∈ M) (hy : y ∈ M) : x ∈ M := by
  have hx : (x + y) + y = x := by
    rw [add_assoc, ZModModule.add_self, add_zero]
  rw [← hx]
  exact M.add_mem hxy hy

/-- Endpoint `(a, c)` slice of a 2-chain `z`. -/
noncomputable def slice2 (a c : V) (z : Chain2 V) : Chain2 V :=
  fun t => if t.1 = a ∧ t.2.2 = c then z t else 0

@[simp]
theorem slice2_apply (a c : V) (z : Chain2 V) (p b q : V) :
    slice2 a c z (p, b, q) = if p = a ∧ q = c then z (p, b, q) else 0 := rfl

end Helpers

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

/-- Inserting a transitive shortcut `(u, v)` increases `dim_{F₂} Z₁` by `1`. -/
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

section SliceDecomposition

variable {V : Type*} [Fintype V]

theorem chain2_eq_sum_slice2 (z : Chain2 V) :
    z = ∑ p : V × V, slice2 p.1 p.2 z := by
  ext ⟨a, b, c⟩
  have h : (∑ p : V × V, slice2 p.1 p.2 z) (a, b, c) =
      ∑ p : V × V, if (a, c) = p then z (a, b, c) else 0 := by
    simp only [Finset.sum_apply, slice2_apply]
    refine Finset.sum_congr rfl fun ⟨x, y⟩ _ => ?_
    by_cases hxy : a = x ∧ c = y <;> simp [Prod.ext_iff, hxy]
  rw [h, Finset.sum_ite_eq]
  simp

theorem slice2_eq_sum_univ (a c : V) (z : Chain2 V) :
    slice2 a c z = ∑ b : V, z (a, b, c) • e2 a b c := by
  ext ⟨p, q, r⟩
  simp only [slice2_apply, Finset.sum_apply, Pi.smul_apply, smul_eq_mul, e2_apply]
  by_cases hpr : p = a ∧ r = c
  · rcases hpr with ⟨rfl, rfl⟩
    simp only [true_and, and_true]
    have h' : (∑ b : V, z (p, b, r) * if q = b then (1 : ZMod 2) else 0) =
        ∑ b : V, if q = b then z (p, b, r) else 0 := by
      refine Finset.sum_congr rfl fun b _ => ?_
      by_cases hqb : q = b <;> simp [hqb]
    rw [h', Finset.sum_ite_eq]
    simp
  · simp only [hpr, ↓reduceIte]
    symm
    refine Finset.sum_eq_zero fun b _ => ?_
    have : ¬ (p = a ∧ q = b ∧ r = c) := fun ⟨hp, _, hr⟩ => hpr ⟨hp, hr⟩
    simp [this]

theorem slice2_mem_Omega2 {H : Digraph V} {z : Chain2 V} (hz : z ∈ H.Omega2) (a c : V) :
    slice2 a c z ∈ H.Omega2 := by
  rw [mem_Omega2_iff] at hz ⊢
  rcases hz with ⟨hz2, hcancel⟩
  refine ⟨?_, ?_⟩
  · intro p b q hnot
    by_cases h : p = a ∧ q = c
    · rcases h with ⟨rfl, rfl⟩
      simp [slice2_apply, hz2 p b q hnot]
    · simp [slice2_apply, h]
  · intro p q hpq
    by_cases h : p = a ∧ q = c
    · rcases h with ⟨rfl, rfl⟩
      simpa [slice2_apply] using hcancel p q hpq
    · refine Finset.sum_eq_zero fun b _ => ?_
      simp [slice2_apply, h]

/-- Pairwise wedge decomposition of `∂₂(slice2 a c z)` when `(a, c)` is a non-edge of `H`. -/
theorem d2_slice2_eq_sum_diamonds_of_not_adj {H : Digraph V} {z : Chain2 V}
    (hz : z ∈ H.Omega2) {a c : V} (hac : ¬ H.adj a c) (b₀ : V) :
    d2 (slice2 a c z) =
      ∑ b : V, z (a, b, c) • (e1 a b + e1 b c + e1 a b₀ + e1 b₀ c) := by
  have hsum0 : (∑ b : V, z (a, b, c)) = 0 := (mem_Omega2_iff.mp hz).2 a c hac
  have hslice : slice2 a c z = ∑ b : V, z (a, b, c) • (e2 a b c + e2 a b₀ c) := by
    calc
      slice2 a c z
          = (∑ b : V, z (a, b, c) • e2 a b c) + (∑ b : V, z (a, b, c)) • e2 a b₀ c := by
            rw [slice2_eq_sum_univ, hsum0, zero_smul, add_zero]
      _ = (∑ b : V, z (a, b, c) • e2 a b c) + (∑ b : V, z (a, b, c) • e2 a b₀ c) := by
            rw [Finset.sum_smul]
      _ = ∑ b : V, z (a, b, c) • (e2 a b c + e2 a b₀ c) := by
            rw [← Finset.sum_add_distrib]
            refine Finset.sum_congr rfl fun b _ => (smul_add _ _ _).symm
  rw [hslice, map_sum]
  refine Finset.sum_congr rfl fun b _ => ?_
  rw [map_smul]
  congr 1
  rw [map_add, d2_e2, d2_e2]
  have hcancel : (e1 a c : Chain1 V) + e1 a c = 0 := ZModModule.add_self _
  calc
    (e1 b c + e1 a c + e1 a b : Chain1 V) + (e1 b₀ c + e1 a c + e1 a b₀)
        = e1 a b + e1 b c + e1 a b₀ + e1 b₀ c + (e1 a c + e1 a c) := by abel
    _ = e1 a b + e1 b c + e1 a b₀ + e1 b₀ c := by rw [hcancel, add_zero]

end SliceDecomposition

section LocalGenerators

variable {V : Type*} [Fintype V]

/-- Generator `g_{uv} = e_{w₀v} + e_{uv} + e_{uw₀}` when `W_G(u, v)` is nonempty. -/
noncomputable def genUV (G : Digraph V) (u v : V) (hW : (G.mediators u v).Nonempty) : Chain1 V :=
  e1 hW.choose v + e1 u v + e1 u hW.choose

/-- Upstream chord triangle boundary `g_x = e_{uv} + e_{xv} + e_{xu}`. -/
noncomputable def genPChord (u v x : V) : Chain1 V :=
  e1 u v + e1 x v + e1 x u

/-- Upstream diamond boundary `g_x = e_{xu} + e_{uv} + e_{xw_x} + e_{w_xv}`. -/
noncomputable def genPDiam (G : Digraph V) (u v x : V) : Chain1 V :=
  if h : (G.mediators x v).Nonempty then
    e1 x u + e1 u v + e1 x h.choose + e1 h.choose v
  else 0

/-- Downstream chord triangle boundary `h_y = e_{vy} + e_{uy} + e_{uv}`. -/
noncomputable def genSChord (u v y : V) : Chain1 V :=
  e1 v y + e1 u y + e1 u v

/-- Downstream diamond boundary `h_y = e_{uv} + e_{vy} + e_{uw_y} + e_{w_yy}`. -/
noncomputable def genSDiam (G : Digraph V) (u v y : V) : Chain1 V :=
  if h : (G.mediators u y).Nonempty then
    e1 u v + e1 v y + e1 u h.choose + e1 h.choose y
  else 0

/-- Mediator component of `genSet` (`0` or `1` element). -/
noncomputable def genSetW (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  if hW : (G.mediators u v).Nonempty then {genUV G u v hW} else ∅

/-- Chord component of `genSet`, collapsing `P*_chord × S*_chord` to `1` generator when both are nonempty. -/
noncomputable def genSetChord (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  if h : (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty then
    {genPChord u v h.1.choose}
  else
    (G.PStarChord u v).image (genPChord u v) ∪ (G.SStarChord u v).image (genSChord u v)

/-- Tightened local generator set `genSet(G; u, v) ⊆ B(G + e)` of size `≤ m*(G; u, v)`. -/
noncomputable def genSet (G : Digraph V) (u v : V) : Finset (Chain1 V) :=
  genSetW G u v ∪
    (G.PStarDiam u v).image (genPDiam G u v) ∪
    (G.SStarDiam u v).image (genSDiam G u v) ∪
    genSetChord G u v

theorem card_genSet_le_mStar (G : Digraph V) (u v : V) :
    (genSet G u v).card ≤ G.mStar u v := by
  have hW : (genSetW G u v).card ≤ if (G.mediators u v).Nonempty then 1 else 0 := by
    unfold genSetW
    split_ifs <;> simp
  have hPD : ((G.PStarDiam u v).image (genPDiam G u v)).card ≤ (G.PStarDiam u v).card :=
    Finset.card_image_le
  have hSD : ((G.SStarDiam u v).image (genSDiam G u v)).card ≤ (G.SStarDiam u v).card :=
    Finset.card_image_le
  have hC : (genSetChord G u v).card ≤
      if (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty then 1
      else (G.PStarChord u v).card + (G.SStarChord u v).card := by
    unfold genSetChord
    split_ifs with h
    · simp
    · exact (Finset.card_union_le _ _).trans
        (Nat.add_le_add Finset.card_image_le Finset.card_image_le)
  have hunion :
      (genSet G u v).card ≤
        (genSetW G u v).card +
          ((G.PStarDiam u v).image (genPDiam G u v)).card +
          ((G.SStarDiam u v).image (genSDiam G u v)).card +
          (genSetChord G u v).card := by
    unfold genSet
    have u1 := Finset.card_union_le
      (genSetW G u v ∪ (G.PStarDiam u v).image (genPDiam G u v) ∪
        (G.SStarDiam u v).image (genSDiam G u v))
      (genSetChord G u v)
    have u2 := Finset.card_union_le
      (genSetW G u v ∪ (G.PStarDiam u v).image (genPDiam G u v))
      ((G.SStarDiam u v).image (genSDiam G u v))
    have u3 := Finset.card_union_le
      (genSetW G u v)
      ((G.PStarDiam u v).image (genPDiam G u v))
    omega
  unfold mStar
  omega

theorem mStar_eq_zero_iff_genSet_empty (G : Digraph V) (u v : V) :
    G.mStar u v = 0 ↔ genSet G u v = ∅ := by
  constructor
  · intro hm0
    have hle := card_genSet_le_mStar G u v
    rw [hm0, Nat.le_zero] at hle
    exact Finset.card_eq_zero.mp hle
  · intro hemp
    have hW_emp : genSetW G u v = ∅ := by
      rw [Finset.eq_empty_iff_forall_notMem]
      intro x hx
      have : x ∈ genSet G u v := by simp [genSet, hx]
      simp [hemp] at this
    have hPD_emp : (G.PStarDiam u v).image (genPDiam G u v) = ∅ := by
      rw [Finset.eq_empty_iff_forall_notMem]
      intro x hx
      have : x ∈ genSet G u v := by simp [genSet, hx]
      simp [hemp] at this
    have hSD_emp : (G.SStarDiam u v).image (genSDiam G u v) = ∅ := by
      rw [Finset.eq_empty_iff_forall_notMem]
      intro x hx
      have : x ∈ genSet G u v := by simp [genSet, hx]
      simp [hemp] at this
    have hC_emp : genSetChord G u v = ∅ := by
      rw [Finset.eq_empty_iff_forall_notMem]
      intro x hx
      have : x ∈ genSet G u v := by simp [genSet, hx]
      simp [hemp] at this
    have hW_no : ¬ (G.mediators u v).Nonempty := by
      intro hW
      simp [genSetW, hW] at hW_emp
    have hPD : G.PStarDiam u v = ∅ := Finset.image_eq_empty.mp hPD_emp
    have hSD : G.SStarDiam u v = ∅ := Finset.image_eq_empty.mp hSD_emp
    have hC_both : ¬ ((G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty) := by
      intro hboth
      simp [genSetChord, hboth] at hC_emp
    simp only [genSetChord, hC_both, ↓reduceDIte, Finset.union_eq_empty,
      Finset.image_eq_empty] at hC_emp
    simp [mStar, hW_no, hPD, hSD, hC_emp.1, hC_emp.2]

theorem genSet_subset_B_insertEdge {G : Digraph V} {u v : V} :
    (genSet G u v : Set (Chain1 V)) ⊆ (G.insertEdge u v).B := by
  let G' := G.insertEdge u v
  intro g hg
  simp only [Finset.mem_coe, genSet, Finset.mem_union] at hg
  rcases hg with ((hgW | hgPD) | hgSD) | hgC
  · unfold genSetW at hgW
    split_ifs at hgW with hW
    · simp only [Finset.mem_singleton] at hgW
      subst hgW
      have hw := mem_mediators.mp hW.choose_spec
      exact G'.triangle_mem_B (Or.inl hw.1) (Or.inl hw.2) (Or.inr ⟨rfl, rfl⟩)
    · simp at hgW
  · rw [Finset.mem_image] at hgPD
    rcases hgPD with ⟨x, hx, rfl⟩
    rw [mem_PStarDiam, mem_PStar] at hx
    rcases hx with ⟨⟨hxu, hact, _⟩, hnotxv⟩
    have hM : (G.mediators x v).Nonempty := hact.resolve_left hnotxv
    simp only [genPDiam, hM, ↓reduceDIte]
    have hw := mem_mediators.mp hM.choose_spec
    exact G'.diamond_mem_B (Or.inl hxu) (Or.inr ⟨rfl, rfl⟩) (Or.inl hw.1) (Or.inl hw.2)
  · rw [Finset.mem_image] at hgSD
    rcases hgSD with ⟨y, hy, rfl⟩
    rw [mem_SStarDiam, mem_SStar] at hy
    rcases hy with ⟨⟨hvy, hact, _⟩, hnotuy⟩
    have hM : (G.mediators u y).Nonempty := hact.resolve_left hnotuy
    simp only [genSDiam, hM, ↓reduceDIte]
    have hw := mem_mediators.mp hM.choose_spec
    exact G'.diamond_mem_B (Or.inr ⟨rfl, rfl⟩) (Or.inl hvy) (Or.inl hw.1) (Or.inl hw.2)
  · unfold genSetChord at hgC
    split_ifs at hgC with hboth
    · simp only [Finset.mem_singleton] at hgC
      subst hgC
      have hx := mem_PStarChord.mp hboth.1.choose_spec
      have hxu := (mem_PStar.mp hx.1).1
      exact G'.triangle_mem_B (Or.inl hxu) (Or.inr ⟨rfl, rfl⟩) (Or.inl hx.2)
    · rw [Finset.mem_union] at hgC
      rcases hgC with hgPC | hgSC
      · rw [Finset.mem_image] at hgPC
        rcases hgPC with ⟨x, hx, rfl⟩
        have hx' := mem_PStarChord.mp hx
        have hxu := (mem_PStar.mp hx'.1).1
        exact G'.triangle_mem_B (Or.inl hxu) (Or.inr ⟨rfl, rfl⟩) (Or.inl hx'.2)
      · rw [Finset.mem_image] at hgSC
        rcases hgSC with ⟨y, hy, rfl⟩
        have hy' := mem_SStarChord.mp hy
        have hvy := (mem_SStar.mp hy'.1).1
        exact G'.triangle_mem_B (Or.inr ⟨rfl, rfl⟩) (Or.inl hvy) (Or.inl hy'.2)

/-- Every generator in `genSet(G; u, v)` has coefficient `1` on the inserted shortcut `(u, v)`. -/
theorem eval_uv_eq_one_of_mem_genSet {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) {g : Chain1 V} (hg : g ∈ genSet G u v) :
    g (u, v) = 1 := by
  simp only [genSet, Finset.mem_union] at hg
  rcases hg with ((hgW | hgPD) | hgSD) | hgC
  · unfold genSetW at hgW
    split_ifs at hgW with hW
    · simp only [Finset.mem_singleton] at hgW
      subst hgW
      have hw := mem_mediators.mp hW.choose_spec
      have huw : u ≠ hW.choose := hDAG.ne_of_adj hw.1
      have hwv : v ≠ hW.choose := (hDAG.ne_of_adj hw.2).symm
      simp [genUV, huw, hwv]
    · simp at hgW
  · rw [Finset.mem_image] at hgPD
    rcases hgPD with ⟨x, hx, rfl⟩
    rw [mem_PStarDiam, mem_PStar] at hx
    rcases hx with ⟨⟨hxu, hact, _⟩, hnotxv⟩
    have hM : (G.mediators x v).Nonempty := hact.resolve_left hnotxv
    have hw := mem_mediators.mp hM.choose_spec
    have hux_ne : u ≠ x := (hDAG.ne_of_adj hxu).symm
    have huw_ne : u ≠ hM.choose := by
      rintro rfl
      exact hsc.1 hw.2
    simp [genPDiam, hM, hux_ne, huw_ne]
  · rw [Finset.mem_image] at hgSD
    rcases hgSD with ⟨y, hy, rfl⟩
    rw [mem_SStarDiam, mem_SStar] at hy
    rcases hy with ⟨⟨hvy, hact, _⟩, hnotuy⟩
    have hM : (G.mediators u y).Nonempty := hact.resolve_left hnotuy
    have hw := mem_mediators.mp hM.choose_spec
    have huv_ne : u ≠ v := hDAG.ne_of_reachPlus hsc.2
    have hvy_ne : v ≠ y := hDAG.ne_of_adj hvy
    have hvw_ne : v ≠ hM.choose := by
      rintro rfl
      exact hsc.1 hw.1
    simp [genSDiam, hM, huv_ne, hvy_ne, hvw_ne]
  · unfold genSetChord at hgC
    split_ifs at hgC with hboth
    · simp only [Finset.mem_singleton] at hgC
      subst hgC
      have hx := mem_PStarChord.mp hboth.1.choose_spec
      have hux_ne : u ≠ hboth.1.choose := (hDAG.ne_of_adj (mem_PStar.mp hx.1).1).symm
      simp [genPChord, hux_ne]
    · rw [Finset.mem_union] at hgC
      rcases hgC with hgPC | hgSC
      · rw [Finset.mem_image] at hgPC
        rcases hgPC with ⟨x, hx, rfl⟩
        have hx' := mem_PStarChord.mp hx
        have hux_ne : u ≠ x := (hDAG.ne_of_adj (mem_PStar.mp hx'.1).1).symm
        simp [genPChord, hux_ne]
      · rw [Finset.mem_image] at hgSC
        rcases hgSC with ⟨y, hy, rfl⟩
        have hy' := mem_SStarChord.mp hy
        have hvy_ne : v ≠ y := hDAG.ne_of_adj (mem_SStar.mp hy'.1).1
        simp [genSChord, hvy_ne]

/-- Cross-chord identity: for any `x` with `x → u, x → v` and `y` with `u → y, v → y` in `G`,
`g_x + h_y = ∂₂(e_{xuy} + e_{xvy}) ∈ B(G)`. -/
theorem genPChord_add_genSChord_mem_B {G : Digraph V} {u v x y : V}
    (hxu : G.adj x u) (hxv : G.adj x v) (huy : G.adj u y) (hvy : G.adj v y) :
    genPChord u v x + genSChord u v y ∈ G.B := by
  have hd := G.diamond_mem_B hxu huy hxv hvy
  have heq : genPChord u v x + genSChord u v y = e1 x u + e1 u y + e1 x v + e1 v y := by
    unfold genPChord genSChord
    have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
    calc
      (e1 u v + e1 x v + e1 x u : Chain1 V) + (e1 v y + e1 u y + e1 u v)
          = e1 x u + e1 u y + e1 x v + e1 v y + (e1 u v + e1 u v) := by abel
      _ = e1 x u + e1 u y + e1 x v + e1 v y := by rw [huv, add_zero]
  rwa [heq]

/-- Any `w ∈ W_G(u, v)` gives `e_{wv} + e_{uv} + e_{uw} ∈ B(G) ⊔ span(genSet G u v)`. -/
theorem uv_triangle_mem_B_sup_genSet {G : Digraph V} {u v w : V}
    (hw : w ∈ G.mediators u v) :
    e1 w v + e1 u v + e1 u w ∈
      G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  have hW : (G.mediators u v).Nonempty := ⟨w, hw⟩
  have hguv_mem : genUV G u v hW ∈ M := by
    apply Submodule.mem_sup_right
    apply Submodule.subset_span
    simp [genSet, genSetW, hW]
  have hw' := mem_mediators.mp hw
  have hw0' := mem_mediators.mp hW.choose_spec
  have hdiff : (e1 w v + e1 u v + e1 u w) + genUV G u v hW ∈ G.B := by
    have hd := G.diamond_mem_B hw'.1 hw'.2 hw0'.1 hw0'.2
    have heq : (e1 w v + e1 u v + e1 u w) + genUV G u v hW =
        e1 u w + e1 w v + e1 u hW.choose + e1 hW.choose v := by
      unfold genUV
      have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
      calc
        (e1 w v + e1 u v + e1 u w : Chain1 V) + (e1 hW.choose v + e1 u v + e1 u hW.choose)
            = e1 u w + e1 w v + e1 u hW.choose + e1 hW.choose v + (e1 u v + e1 u v) := by abel
        _ = e1 u w + e1 w v + e1 u hW.choose + e1 hW.choose v := by rw [huv, add_zero]
    rwa [heq]
  exact mem_of_add_mem (Submodule.mem_sup_left hdiff) hguv_mem

/-- Upstream chord triangle `genPChord u v x` lies in `B(G) ⊔ span(genSet G u v)`
for every `x ∈ pred_G(u)` with `G.adj x v` (via tetrahedral equivalence if linked to `W`,
or via `genSetChord` if `x ∈ P*_chord`). -/
theorem genPChord_mem_B_sup_genSet {G : Digraph V} {u v x : V}
    (hxu : G.adj x u) (hxv : G.adj x v) :
    genPChord u v x ∈ G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  by_cases htet : ∃ w ∈ G.mediators u v, G.adj x w
  · rcases htet with ⟨w, hw, hxw⟩
    have hw' := mem_mediators.mp hw
    have hw_mem : e1 w v + e1 u v + e1 u w ∈ M := uv_triangle_mem_B_sup_genSet hw
    have hT1 : e1 u w + e1 x w + e1 x u ∈ G.B := G.triangle_mem_B hxu hw'.1 hxw
    have hT2 : e1 w v + e1 x v + e1 x w ∈ G.B := G.triangle_mem_B hxw hw'.2 hxv
    have hsum : genPChord u v x + (e1 w v + e1 u v + e1 u w) ∈ G.B := by
      have heq : genPChord u v x + (e1 w v + e1 u v + e1 u w) =
          (e1 u w + e1 x w + e1 x u) + (e1 w v + e1 x v + e1 x w) := by
        unfold genPChord
        have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
        have hxw0 : (e1 x w : Chain1 V) + e1 x w = 0 := ZModModule.add_self _
        calc
          (e1 u v + e1 x v + e1 x u : Chain1 V) + (e1 w v + e1 u v + e1 u w)
              = e1 u w + e1 x u + e1 w v + e1 x v + (e1 u v + e1 u v) := by abel
          _ = e1 u w + e1 x u + e1 w v + e1 x v := by rw [huv, add_zero]
          _ = e1 u w + e1 x u + e1 w v + e1 x v + (e1 x w + e1 x w) := by rw [hxw0, add_zero]
          _ = (e1 u w + e1 x w + e1 x u) + (e1 w v + e1 x v + e1 x w) := by abel
      rw [heq]
      exact G.B.add_mem hT1 hT2
    exact mem_of_add_mem (Submodule.mem_sup_left hsum) hw_mem
  · push Not at htet
    have hxPC : x ∈ G.PStarChord u v := by
      rw [mem_PStarChord, mem_PStar]
      exact ⟨⟨hxu, Or.inl hxv, htet⟩, hxv⟩
    by_cases hSC : (G.SStarChord u v).Nonempty
    · have hboth : (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty := ⟨⟨x, hxPC⟩, hSC⟩
      let x₀ := hboth.1.choose
      let y₀ := hSC.choose
      have hx₀ : x₀ ∈ G.PStarChord u v := hboth.1.choose_spec
      have hy₀ : y₀ ∈ G.SStarChord u v := hSC.choose_spec
      have hx₀_mem : genPChord u v x₀ ∈ M := by
        apply Submodule.mem_sup_right
        apply Submodule.subset_span
        simp [genSet, genSetChord, hboth, x₀]
      have hx₀' := mem_PStarChord.mp hx₀
      have hy₀' := mem_SStarChord.mp hy₀
      have h1 : genPChord u v x + genSChord u v y₀ ∈ G.B :=
        genPChord_add_genSChord_mem_B hxu hxv hy₀'.2 (mem_SStar.mp hy₀'.1).1
      have h2 : genPChord u v x₀ + genSChord u v y₀ ∈ G.B :=
        genPChord_add_genSChord_mem_B (mem_PStar.mp hx₀'.1).1 hx₀'.2 hy₀'.2 (mem_SStar.mp hy₀'.1).1
      have hdiff : genPChord u v x + genPChord u v x₀ ∈ G.B := by
        have heq : (genPChord u v x + genSChord u v y₀) + (genPChord u v x₀ + genSChord u v y₀) =
            genPChord u v x + genPChord u v x₀ := by
          have hy : genSChord u v y₀ + genSChord u v y₀ = 0 := ZModModule.add_self _
          calc
            (genPChord u v x + genSChord u v y₀) + (genPChord u v x₀ + genSChord u v y₀)
                = genPChord u v x + genPChord u v x₀ + (genSChord u v y₀ + genSChord u v y₀) := by abel
            _ = genPChord u v x + genPChord u v x₀ := by rw [hy, add_zero]
        rw [← heq]
        exact G.B.add_mem h1 h2
      exact mem_of_add_mem (Submodule.mem_sup_left hdiff) hx₀_mem
    · have hboth : ¬ ((G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty) :=
        fun h => hSC h.2
      apply Submodule.mem_sup_right
      apply Submodule.subset_span
      have hmemC : genPChord u v x ∈ genSetChord G u v := by
        simp only [genSetChord, hboth, ↓reduceDIte, Finset.mem_union]
        exact Or.inl (Finset.mem_image_of_mem _ hxPC)
      simp only [Finset.mem_coe, genSet, Finset.mem_union]
      exact Or.inr hmemC

/-- Downstream chord triangle `genSChord u v y` lies in `B(G) ⊔ span(genSet G u v)`
for every `y ∈ succ_G(v)` with `G.adj u y`. -/
theorem genSChord_mem_B_sup_genSet {G : Digraph V} {u v y : V}
    (hvy : G.adj v y) (huy : G.adj u y) :
    genSChord u v y ∈ G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  by_cases htet : ∃ w ∈ G.mediators u v, G.adj w y
  · rcases htet with ⟨w, hw, hwy⟩
    have hw' := mem_mediators.mp hw
    have hw_mem : e1 w v + e1 u v + e1 u w ∈ M := uv_triangle_mem_B_sup_genSet hw
    have hT1 : e1 v y + e1 w y + e1 w v ∈ G.B := G.triangle_mem_B hw'.2 hvy hwy
    have hT2 : e1 w y + e1 u y + e1 u w ∈ G.B := G.triangle_mem_B hw'.1 hwy huy
    have hsum : genSChord u v y + (e1 w v + e1 u v + e1 u w) ∈ G.B := by
      have heq : genSChord u v y + (e1 w v + e1 u v + e1 u w) =
          (e1 v y + e1 w y + e1 w v) + (e1 w y + e1 u y + e1 u w) := by
        unfold genSChord
        have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
        have hwy0 : (e1 w y : Chain1 V) + e1 w y = 0 := ZModModule.add_self _
        calc
          (e1 v y + e1 u y + e1 u v : Chain1 V) + (e1 w v + e1 u v + e1 u w)
              = e1 v y + e1 u y + e1 w v + e1 u w + (e1 u v + e1 u v) := by abel
          _ = e1 v y + e1 u y + e1 w v + e1 u w := by rw [huv, add_zero]
          _ = e1 v y + e1 u y + e1 w v + e1 u w + (e1 w y + e1 w y) := by rw [hwy0, add_zero]
          _ = (e1 v y + e1 w y + e1 w v) + (e1 w y + e1 u y + e1 u w) := by abel
      rw [heq]
      exact G.B.add_mem hT1 hT2
    exact mem_of_add_mem (Submodule.mem_sup_left hsum) hw_mem
  · push Not at htet
    have hySC : y ∈ G.SStarChord u v := by
      rw [mem_SStarChord, mem_SStar]
      exact ⟨⟨hvy, Or.inl huy, htet⟩, huy⟩
    by_cases hPC : (G.PStarChord u v).Nonempty
    · have hboth : (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty := ⟨hPC, ⟨y, hySC⟩⟩
      let x₀ := hboth.1.choose
      have hx₀ : x₀ ∈ G.PStarChord u v := hboth.1.choose_spec
      have hx₀_mem : genPChord u v x₀ ∈ M := by
        apply Submodule.mem_sup_right
        apply Submodule.subset_span
        simp [genSet, genSetChord, hboth, x₀]
      have hx₀' := mem_PStarChord.mp hx₀
      have hcross : genSChord u v y + genPChord u v x₀ ∈ G.B := by
        rw [add_comm]
        exact genPChord_add_genSChord_mem_B (mem_PStar.mp hx₀'.1).1 hx₀'.2 huy hvy
      exact mem_of_add_mem (Submodule.mem_sup_left hcross) hx₀_mem
    · have hboth : ¬ ((G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty) :=
        fun h => hPC h.1
      apply Submodule.mem_sup_right
      apply Submodule.subset_span
      have hmemC : genSChord u v y ∈ genSetChord G u v := by
        simp only [genSetChord, hboth, ↓reduceDIte, Finset.mem_union]
        exact Or.inr (Finset.mem_image_of_mem _ hySC)
      simp only [Finset.mem_coe, genSet, Finset.mem_union]
      exact Or.inr hmemC

/-- Upstream diamond generator `genPDiam G u v x` lies in `B(G) ⊔ span(genSet G u v)`
whenever `x ∈ pred_G(u)`, `¬ G.adj x v`, and `W_G(x, v) ≠ ∅`. -/
theorem genPDiam_mem_B_sup_genSet {G : Digraph V} {u v x : V}
    (hxu : G.adj x u) (hnotxv : ¬ G.adj x v) (hM : (G.mediators x v).Nonempty) :
    e1 x u + e1 u v + e1 x hM.choose + e1 hM.choose v ∈
      G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  by_cases htet : ∃ w ∈ G.mediators u v, G.adj x w
  · rcases htet with ⟨w, hw, hxw⟩
    have hw' := mem_mediators.mp hw
    have hw0' := mem_mediators.mp hM.choose_spec
    have hw_mem : e1 w v + e1 u v + e1 u w ∈ M := uv_triangle_mem_B_sup_genSet hw
    have hT1 : e1 u w + e1 x w + e1 x u ∈ G.B := G.triangle_mem_B hxu hw'.1 hxw
    have hD : e1 x hM.choose + e1 hM.choose v + e1 x w + e1 w v ∈ G.B :=
      G.diamond_mem_B hw0'.1 hw0'.2 hxw hw'.2
    have hsum : (e1 x u + e1 u v + e1 x hM.choose + e1 hM.choose v) +
        (e1 w v + e1 u v + e1 u w) ∈ G.B := by
      have heq : (e1 x u + e1 u v + e1 x hM.choose + e1 hM.choose v) +
          (e1 w v + e1 u v + e1 u w) =
          (e1 u w + e1 x w + e1 x u) + (e1 x hM.choose + e1 hM.choose v + e1 x w + e1 w v) := by
        have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
        have hxw0 : (e1 x w : Chain1 V) + e1 x w = 0 := ZModModule.add_self _
        calc
          (e1 x u + e1 u v + e1 x hM.choose + e1 hM.choose v : Chain1 V) +
              (e1 w v + e1 u v + e1 u w)
              = e1 x u + e1 x hM.choose + e1 hM.choose v + e1 w v + e1 u w + (e1 u v + e1 u v) := by abel
          _ = e1 x u + e1 x hM.choose + e1 hM.choose v + e1 w v + e1 u w := by rw [huv, add_zero]
          _ = e1 x u + e1 x hM.choose + e1 hM.choose v + e1 w v + e1 u w + (e1 x w + e1 x w) := by
              rw [hxw0, add_zero]
          _ = (e1 u w + e1 x w + e1 x u) +
              (e1 x hM.choose + e1 hM.choose v + e1 x w + e1 w v) := by abel
      rw [heq]
      exact G.B.add_mem hT1 hD
    exact mem_of_add_mem (Submodule.mem_sup_left hsum) hw_mem
  · push Not at htet
    have hxPD : x ∈ G.PStarDiam u v := by
      rw [mem_PStarDiam, mem_PStar]
      exact ⟨⟨hxu, Or.inr hM, htet⟩, hnotxv⟩
    have hgen : genPDiam G u v x = e1 x u + e1 u v + e1 x hM.choose + e1 hM.choose v := by
      simp [genPDiam, hM]
    rw [← hgen]
    apply Submodule.mem_sup_right
    apply Submodule.subset_span
    have hmem : genPDiam G u v x ∈ (G.PStarDiam u v).image (genPDiam G u v) :=
      Finset.mem_image_of_mem _ hxPD
    simp only [Finset.mem_coe, genSet, Finset.mem_union]
    exact Or.inl (Or.inl (Or.inr hmem))

/-- Downstream diamond generator `genSDiam G u v y` lies in `B(G) ⊔ span(genSet G u v)`
whenever `y ∈ succ_G(v)`, `¬ G.adj u y`, and `W_G(u, y) ≠ ∅`. -/
theorem genSDiam_mem_B_sup_genSet {G : Digraph V} {u v y : V}
    (hvy : G.adj v y) (hnotuy : ¬ G.adj u y) (hM : (G.mediators u y).Nonempty) :
    e1 u v + e1 v y + e1 u hM.choose + e1 hM.choose y ∈
      G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  by_cases htet : ∃ w ∈ G.mediators u v, G.adj w y
  · rcases htet with ⟨w, hw, hwy⟩
    have hw' := mem_mediators.mp hw
    have hw0' := mem_mediators.mp hM.choose_spec
    have hw_mem : e1 w v + e1 u v + e1 u w ∈ M := uv_triangle_mem_B_sup_genSet hw
    have hT1 : e1 v y + e1 w y + e1 w v ∈ G.B := G.triangle_mem_B hw'.2 hvy hwy
    have hD : e1 u hM.choose + e1 hM.choose y + e1 u w + e1 w y ∈ G.B :=
      G.diamond_mem_B hw0'.1 hw0'.2 hw'.1 hwy
    have hsum : (e1 u v + e1 v y + e1 u hM.choose + e1 hM.choose y) +
        (e1 w v + e1 u v + e1 u w) ∈ G.B := by
      have heq : (e1 u v + e1 v y + e1 u hM.choose + e1 hM.choose y) +
          (e1 w v + e1 u v + e1 u w) =
          (e1 v y + e1 w y + e1 w v) + (e1 u hM.choose + e1 hM.choose y + e1 u w + e1 w y) := by
        have huv : (e1 u v : Chain1 V) + e1 u v = 0 := ZModModule.add_self _
        have hwy0 : (e1 w y : Chain1 V) + e1 w y = 0 := ZModModule.add_self _
        calc
          (e1 u v + e1 v y + e1 u hM.choose + e1 hM.choose y : Chain1 V) +
              (e1 w v + e1 u v + e1 u w)
              = e1 v y + e1 u hM.choose + e1 hM.choose y + e1 w v + e1 u w + (e1 u v + e1 u v) := by abel
          _ = e1 v y + e1 u hM.choose + e1 hM.choose y + e1 w v + e1 u w := by rw [huv, add_zero]
          _ = e1 v y + e1 u hM.choose + e1 hM.choose y + e1 w v + e1 u w + (e1 w y + e1 w y) := by
              rw [hwy0, add_zero]
          _ = (e1 v y + e1 w y + e1 w v) +
              (e1 u hM.choose + e1 hM.choose y + e1 u w + e1 w y) := by abel
      rw [heq]
      exact G.B.add_mem hT1 hD
    exact mem_of_add_mem (Submodule.mem_sup_left hsum) hw_mem
  · push Not at htet
    have hySD : y ∈ G.SStarDiam u v := by
      rw [mem_SStarDiam, mem_SStar]
      exact ⟨⟨hvy, Or.inr hM, htet⟩, hnotuy⟩
    have hgen : genSDiam G u v y = e1 u v + e1 v y + e1 u hM.choose + e1 hM.choose y := by
      simp [genSDiam, hM]
    rw [← hgen]
    apply Submodule.mem_sup_right
    apply Submodule.subset_span
    have hmem : genSDiam G u v y ∈ (G.SStarDiam u v).image (genSDiam G u v) :=
      Finset.mem_image_of_mem _ hySD
    simp only [Finset.mem_coe, genSet, Finset.mem_union]
    exact Or.inl (Or.inr hmem)

/-- Exact filled-space decomposition under shortcut insertion:
`B(G + e) = B(G) ⊔ span(genSet G u v)`. -/
theorem B_insertEdge_eq_sup_span_genSet {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).B =
      G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) := by
  let G' := G.insertEdge u v
  let M := G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))
  have huv_ne : u ≠ v := hDAG.ne_of_reachPlus hsc.2
  apply le_antisymm
  · rintro _ ⟨z, hz, rfl⟩
    rw [chain2_eq_sum_slice2 z, map_sum]
    refine Submodule.sum_mem M fun ⟨a, c⟩ _ => ?_
    dsimp only
    by_cases huv_pair : a = u ∧ c = v
    · -- Case 1: (a, c) = (u, v)
      rcases huv_pair with ⟨ha, hc⟩
      subst a c
      rw [slice2_eq_sum_univ, map_sum]
      refine Submodule.sum_mem M fun b _ => ?_
      by_cases hzb : z (u, b, v) = 0
      · simp [hzb]
      · have hw_adj : G'.adj u b ∧ G'.adj b v := by
          by_contra hnot
          exact hzb (hz.1 u b v hnot)
        have hub : G.adj u b := hw_adj.1.resolve_right fun ⟨_, hbv⟩ => by
          subst b
          exact hw_adj.2.elim (hDAG.irrefl v) (fun ⟨hvu, _⟩ => huv_ne hvu.symm)
        have hbv : G.adj b v := hw_adj.2.resolve_right fun ⟨hbu, _⟩ => by
          subst b
          exact hDAG.irrefl u hub
        have hmem : b ∈ G.mediators u v := mem_mediators.mpr ⟨hub, hbv⟩
        rw [map_smul, d2_e2]
        exact M.smul_mem _ (uv_triangle_mem_B_sup_genSet hmem)
    · by_cases hpred : G.adj a u ∧ c = v
      · -- Case 2: (a, c) = (a, v) with a ∈ pred_G(u)
        rcases hpred with ⟨hau, hc⟩
        subst c
        have hau_ne : a ≠ u := hDAG.ne_of_adj hau
        by_cases hav : G.adj a v
        · -- Subcase 2a: chord (a, v) ∈ E(G)
          rw [slice2_eq_sum_univ, map_sum]
          refine Submodule.sum_mem M fun b _ => ?_
          by_cases hzb : z (a, b, v) = 0
          · simp [hzb]
          · have hw_adj : G'.adj a b ∧ G'.adj b v := by
              by_contra hnot
              exact hzb (hz.1 a b v hnot)
            rw [map_smul, d2_e2]
            by_cases hbu : b = u
            · subst b
              exact M.smul_mem _ (genPChord_mem_B_sup_genSet hau hav)
            · have hab : G.adj a b := hw_adj.1.resolve_right fun ⟨h1, _⟩ => hau_ne h1
              have hbv : G.adj b v := hw_adj.2.resolve_right fun ⟨h1, _⟩ => hbu h1
              exact M.smul_mem _ (Submodule.mem_sup_left (G.triangle_mem_B hab hbv hav))
        · -- Subcases 2b & 2c: non-chord ¬ G.adj a v
          have hav' : ¬ G'.adj a v := fun h => h.elim hav (fun ⟨h1, _⟩ => hau_ne h1)
          by_cases hM : (G.mediators a v).Nonempty
          · -- Subcase 2b: active diamond neighbor
            rw [d2_slice2_eq_sum_diamonds_of_not_adj hz hav' hM.choose]
            refine Submodule.sum_mem M fun b _ => ?_
            by_cases hzb : z (a, b, v) = 0
            · simp [hzb]
            · have hw_adj : G'.adj a b ∧ G'.adj b v := by
                by_contra hnot
                exact hzb (hz.1 a b v hnot)
              by_cases hbu : b = u
              · subst b
                exact M.smul_mem _ (genPDiam_mem_B_sup_genSet hau hav hM)
              · have hab : G.adj a b := hw_adj.1.resolve_right fun ⟨h1, _⟩ => hau_ne h1
                have hbv : G.adj b v := hw_adj.2.resolve_right fun ⟨h1, _⟩ => hbu h1
                have hw0 := mem_mediators.mp hM.choose_spec
                exact M.smul_mem _ (Submodule.mem_sup_left
                  (G.diamond_mem_B hab hbv hw0.1 hw0.2))
          · -- Subcase 2c: inactive neighbor (W_G(a, v) = ∅ => slice2 = 0)
            have hslice0 : slice2 a v z = 0 := by
              ext ⟨p, b, q⟩
              by_cases hpq : p = a ∧ q = v
              · rcases hpq with ⟨rfl, rfl⟩
                simp only [slice2_apply, true_and, ↓reduceIte, Pi.zero_apply]
                have hother : ∀ w : V, w ≠ u → z (p, w, q) = 0 := by
                  intro w hwu
                  by_contra hzw
                  have hw_adj : G'.adj p w ∧ G'.adj w q := by
                    by_contra hnot
                    exact hzw (hz.1 p w q hnot)
                  have hpw : G.adj p w := hw_adj.1.resolve_right fun ⟨h1, _⟩ => hau_ne h1
                  have hwq : G.adj w q := hw_adj.2.resolve_right fun ⟨h1, _⟩ => hwu h1
                  exact hM ⟨w, mem_mediators.mpr ⟨hpw, hwq⟩⟩
                by_cases hbu : b = u
                · subst b
                  have hsum0 := (mem_Omega2_iff.mp hz).2 p q hav'
                  rw [Finset.sum_eq_single u (fun w _ hwu => hother w hwu)
                    (fun hnotmem => absurd (Finset.mem_univ u) hnotmem)] at hsum0
                  exact hsum0
                · exact hother b hbu
              · simp [slice2_apply, hpq]
            rw [hslice0, map_zero]
            exact M.zero_mem
      · by_cases hsucc : a = u ∧ G.adj v c
        · -- Case 3: (a, c) = (u, c) with c ∈ succ_G(v)
          rcases hsucc with ⟨ha, hvc⟩
          subst a
          have hvc_ne : c ≠ v := (hDAG.ne_of_adj hvc).symm
          by_cases huc : G.adj u c
          · -- Subcase 3a: chord (u, c) ∈ E(G)
            rw [slice2_eq_sum_univ, map_sum]
            refine Submodule.sum_mem M fun b _ => ?_
            by_cases hzb : z (u, b, c) = 0
            · simp [hzb]
            · have hw_adj : G'.adj u b ∧ G'.adj b c := by
                by_contra hnot
                exact hzb (hz.1 u b c hnot)
              rw [map_smul, d2_e2]
              by_cases hbv : b = v
              · subst b
                exact M.smul_mem _ (genSChord_mem_B_sup_genSet hvc huc)
              · have hub : G.adj u b := hw_adj.1.resolve_right fun ⟨_, h2⟩ => hbv h2
                have hbc : G.adj b c := hw_adj.2.resolve_right fun ⟨_, h2⟩ => hvc_ne h2
                exact M.smul_mem _ (Submodule.mem_sup_left (G.triangle_mem_B hub hbc huc))
          · -- Subcases 3b & 3c: non-chord ¬ G.adj u c
            have huc' : ¬ G'.adj u c := fun h => h.elim huc (fun ⟨_, h2⟩ => hvc_ne h2)
            by_cases hM : (G.mediators u c).Nonempty
            · -- Subcase 3b: active diamond neighbor
              rw [d2_slice2_eq_sum_diamonds_of_not_adj hz huc' hM.choose]
              refine Submodule.sum_mem M fun b _ => ?_
              by_cases hzb : z (u, b, c) = 0
              · simp [hzb]
              · have hw_adj : G'.adj u b ∧ G'.adj b c := by
                  by_contra hnot
                  exact hzb (hz.1 u b c hnot)
                by_cases hbv : b = v
                · subst b
                  exact M.smul_mem _ (genSDiam_mem_B_sup_genSet hvc huc hM)
                · have hub : G.adj u b := hw_adj.1.resolve_right fun ⟨_, h2⟩ => hbv h2
                  have hbc : G.adj b c := hw_adj.2.resolve_right fun ⟨_, h2⟩ => hvc_ne h2
                  have hw0 := mem_mediators.mp hM.choose_spec
                  exact M.smul_mem _ (Submodule.mem_sup_left
                    (G.diamond_mem_B hub hbc hw0.1 hw0.2))
            · -- Subcase 3c: inactive neighbor (W_G(u, c) = ∅ => slice2 = 0)
              have hslice0 : slice2 u c z = 0 := by
                ext ⟨p, b, q⟩
                by_cases hpq : p = u ∧ q = c
                · rcases hpq with ⟨rfl, rfl⟩
                  simp only [slice2_apply, true_and, ↓reduceIte, Pi.zero_apply]
                  have hother : ∀ w : V, w ≠ v → z (p, w, q) = 0 := by
                    intro w hwv
                    by_contra hzw
                    have hw_adj : G'.adj p w ∧ G'.adj w q := by
                      by_contra hnot
                      exact hzw (hz.1 p w q hnot)
                    have hpw : G.adj p w := hw_adj.1.resolve_right fun ⟨_, h2⟩ => hwv h2
                    have hwq : G.adj w q := hw_adj.2.resolve_right fun ⟨_, h2⟩ => hvc_ne h2
                    exact hM ⟨w, mem_mediators.mpr ⟨hpw, hwq⟩⟩
                  by_cases hbv : b = v
                  · subst b
                    have hsum0 := (mem_Omega2_iff.mp hz).2 p q huc'
                    rw [Finset.sum_eq_single v (fun w _ hwv => hother w hwv)
                      (fun hnotmem => absurd (Finset.mem_univ v) hnotmem)] at hsum0
                    exact hsum0
                  · exact hother b hbv
                · simp [slice2_apply, hpq]
              rw [hslice0, map_zero]
              exact M.zero_mem
        · -- Case 0: unchanged endpoint pair (a, c) -> slice2 a c z ∈ G.Omega2
          have hslice_old : slice2 a c z ∈ G.Omega2 := by
            rw [mem_Omega2_iff]
            refine ⟨?_, ?_⟩
            · intro p b q hnotG
              by_cases hpq : p = a ∧ q = c
              · rcases hpq with ⟨hp, hq⟩
                subst p q
                simp only [slice2_apply, true_and, ↓reduceIte]
                by_contra hzb
                have hw_adj : G'.adj a b ∧ G'.adj b c := by
                  by_contra hnot
                  exact hzb (hz.1 a b c hnot)
                have hab : G.adj a b := hw_adj.1.resolve_right fun ⟨hau, hbv⟩ => by
                  subst a b
                  have hvc : G.adj v c := hw_adj.2.resolve_right fun ⟨hvu, _⟩ => huv_ne hvu.symm
                  exact hsucc ⟨rfl, hvc⟩
                have hbc : G.adj b c := hw_adj.2.resolve_right fun ⟨hbu, hcv⟩ => by
                  subst b c
                  exact hpred ⟨hab, rfl⟩
                exact hnotG ⟨hab, hbc⟩
              · simp [slice2_apply, hpq]
            · intro p q hnotG
              by_cases hpq : p = a ∧ q = c
              · rcases hpq with ⟨hp, hq⟩
                subst p q
                have hnotG' : ¬ G'.adj a c := fun h => h.elim hnotG huv_pair
                simpa [slice2_apply] using (mem_Omega2_iff.mp hz).2 a c hnotG'
              · refine Finset.sum_eq_zero fun b _ => ?_
                simp [slice2_apply, hpq]
          exact Submodule.mem_sup_left ⟨slice2 a c z, hslice_old, rfl⟩
  · exact sup_le (B_mono (H := G') fun _ _ h => Or.inl h)
      (Submodule.span_le.mpr genSet_subset_B_insertEdge)

/-- Quotient boundary-rank bound:
`dim B(G) ≤ dim B(G + e) ≤ dim B(G) + m*(G; u, v)`. -/
theorem finrank_B_insertEdge_bounds {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    Module.finrank (ZMod 2) G.B ≤ Module.finrank (ZMod 2) (G.insertEdge u v).B ∧
      Module.finrank (ZMod 2) (G.insertEdge u v).B ≤
        Module.finrank (ZMod 2) G.B + G.mStar u v := by
  refine ⟨Submodule.finrank_mono (B_mono (H := G.insertEdge u v) fun _ _ h => Or.inl h), ?_⟩
  rw [B_insertEdge_eq_sup_span_genSet hDAG hsc]
  calc
    Module.finrank (ZMod 2)
        (G.B ⊔ Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V)) :
          Submodule (ZMod 2) (Chain1 V))
        ≤ Module.finrank (ZMod 2) G.B +
            Module.finrank (ZMod 2) (Submodule.span (ZMod 2) (genSet G u v : Set (Chain1 V))) :=
      Submodule.finrank_add_le_finrank_add_finrank _ _
    _ ≤ Module.finrank (ZMod 2) G.B + (genSet G u v).card :=
      Nat.add_le_add_left (finrank_span_finset_le_card (genSet G u v)) _
    _ ≤ Module.finrank (ZMod 2) G.B + G.mStar u v :=
      Nat.add_le_add_left (card_genSet_le_mStar G u v) _

/-- Theorem (1): Tightened local bound `1 - m*(G; u, v) ≤ β₁(G + e) - β₁(G) ≤ 1`. -/
theorem delta_beta1_tightened_local_bound {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    1 - (G.mStar u v : ℤ) ≤ (G.insertEdge u v).beta1 - G.beta1 ∧
      (G.insertEdge u v).beta1 - G.beta1 ≤ 1 := by
  rw [(G.insertEdge u v).beta1_eq_finrank_Z1_sub_finrank_B,
      G.beta1_eq_finrank_Z1_sub_finrank_B,
      finrank_Z1_insertEdge hsc]
  have ⟨hB_lo, hB_hi⟩ := finrank_B_insertEdge_bounds hDAG hsc
  omega

/-- Theorem (2): Exact `+1` characterization `β₁(G + e) - β₁(G) = 1 ↔ m*(G; u, v) = 0`. -/
theorem delta_beta1_eq_one_iff_mStar_eq_zero {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    (G.insertEdge u v).beta1 - G.beta1 = 1 ↔ G.mStar u v = 0 := by
  constructor
  · intro hdelta
    by_contra hm_ne
    have hnonempty : (genSet G u v).Nonempty := by
      rw [Finset.nonempty_iff_ne_empty]
      intro hemp
      exact hm_ne ((mStar_eq_zero_iff_genSet_empty G u v).mpr hemp)
    rcases hnonempty with ⟨g, hg⟩
    have hgB' : g ∈ (G.insertEdge u v).B := genSet_subset_B_insertEdge hg
    have hg_uv : g (u, v) = 1 := eval_uv_eq_one_of_mem_genSet hDAG hsc hg
    have hg_notB : g ∉ G.B := by
      intro hgB
      have h0 : g (u, v) = 0 := (G.B_le_A1 hgB) u v hsc.1
      rw [hg_uv] at h0
      exact one_ne_zero h0
    let subB : Submodule (ZMod 2) (G.insertEdge u v).B :=
      G.B.comap (G.insertEdge u v).B.subtype
    have hsub_ne_top : subB ≠ ⊤ := by
      intro htop
      have hmem : (⟨g, hgB'⟩ : (G.insertEdge u v).B) ∈ subB := by simp [htop]
      exact hg_notB hmem
    have hlt_sub : Module.finrank (ZMod 2) subB < Module.finrank (ZMod 2) (G.insertEdge u v).B :=
      Submodule.finrank_lt hsub_ne_top
    have hfin_eq : Module.finrank (ZMod 2) subB = Module.finrank (ZMod 2) G.B := by
      have hrange : G.B ≤ LinearMap.range (G.insertEdge u v).B.subtype := by
        rw [Submodule.range_subtype]
        exact B_mono (H := G.insertEdge u v) fun _ _ h => Or.inl h
      have hmap : subB.map (G.insertEdge u v).B.subtype = G.B :=
        Submodule.map_comap_eq_self hrange
      rw [← hmap, Submodule.finrank_map_subtype_eq]
    rw [hfin_eq] at hlt_sub
    rw [(G.insertEdge u v).beta1_eq_finrank_Z1_sub_finrank_B,
        G.beta1_eq_finrank_Z1_sub_finrank_B,
        finrank_Z1_insertEdge hsc] at hdelta
    omega
  · intro hm0
    have ⟨hlo, hhi⟩ := delta_beta1_tightened_local_bound hDAG hsc
    rw [hm0] at hlo
    omega

end LocalGenerators

end Digraph

end Wkg24Bound
