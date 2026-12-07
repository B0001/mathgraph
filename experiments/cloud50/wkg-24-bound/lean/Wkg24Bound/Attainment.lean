module

public import Wkg24Bound.Shortcut

/-!
# Universal Order Bound and Sharp `Δβ₁ = -m` Attainment Family

We prove:
1. Coarse degree lower bound:
   `1 - [W ≠ ∅] - |pred_G(u)| - |succ_G(v)| ≤ β₁(G + e) - β₁(G) ≤ 1`.
2. Universal order lower bound:
   `3 - |V| ≤ β₁(G + e) - β₁(G)` for every finite simple DAG `G` on `|V| ≥ 3`
   vertices and every transitive shortcut `e = (u, v)`.
3. Sharp infinite attainment family `attainmentDAG m` on `n = m + 3` vertices
   (`Fin (m + 3)`), realizing `{0 → 1, 1 → 2} ∪ {0 → y_j, 2 → y_j : 1 ≤ j ≤ m}`
   with shortcut `(0 → 2)`:
   - `(attainmentDAG m).beta1 = m`,
   - `((attainmentDAG m).insertEdge (v0 m) (v2 m)).beta1 = 0`,
   - `Δβ₁ = -m = 1 - m* = 3 - n`,
   alongside the `+1` attainment witness `path3DAG` (`0 → 1 → 2 → 3` + `(0 → 3)`).
-/

@[expose] public section

namespace Wkg24Bound

open Classical BigOperators

namespace Digraph

section OrderAndDegreeBounds

variable {V : Type*} [Fintype V]

/-- Coarse local degree bound implied by the tightened `m*` bound:
`1 - [W_G(u,v) ≠ ∅] - |pred_G(u)| - |succ_G(v)| ≤ β₁(G + e) - β₁(G) ≤ 1`. -/
theorem delta_beta1_coarse_degree_bound {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    1 - (if (G.mediators u v).Nonempty then (1 : ℤ) else 0) -
        ((G.predSet u).card : ℤ) - ((G.succSet v).card : ℤ) ≤
      (G.insertEdge u v).beta1 - G.beta1 ∧
      (G.insertEdge u v).beta1 - G.beta1 ≤ 1 := by
  have ⟨hlo, hhi⟩ := delta_beta1_tightened_local_bound hDAG hsc
  have hm := G.mStar_le_degree_sum u v
  refine ⟨?_, hhi⟩
  split_ifs at hm ⊢ <;> omega

/-- Universal order lower bound `3 - |V| ≤ β₁(G + e) - β₁(G)` for any finite simple DAG
and transitive shortcut `(u, v)`. -/
theorem delta_beta1_universal_order_bound {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) :
    3 - (Fintype.card V : ℤ) ≤ (G.insertEdge u v).beta1 - G.beta1 := by
  have ⟨hlo, _⟩ := delta_beta1_tightened_local_bound hDAG hsc
  have hm := G.mStar_le_degree_sum u v
  have hcard := two_add_degree_sum_le_card hDAG hsc.2
  omega

end OrderAndDegreeBounds

end Digraph

/-! ## Sharp `-m` Attainment Family on `n = m + 3` Vertices -/

namespace Attainment

/-- Source vertex `0` in `Fin (m + 3)`. -/
def v0 (m : ℕ) : Fin (m + 3) := ⟨0, by omega⟩

/-- Spine mediator vertex `1` in `Fin (m + 3)`. -/
def v1 (m : ℕ) : Fin (m + 3) := ⟨1, by omega⟩

/-- Shortcut target vertex `2` in `Fin (m + 3)`. -/
def v2 (m : ℕ) : Fin (m + 3) := ⟨2, by omega⟩

/-- Sink vertices `y_j = j + 3` (`j : Fin m`) in `Fin (m + 3)`. -/
def sink (m : ℕ) (j : Fin m) : Fin (m + 3) := ⟨j.1 + 3, by omega⟩

theorem v0_ne_v1 (m : ℕ) : v0 m ≠ v1 m := by
  intro h
  have := congrArg Fin.val h
  simp [v0, v1] at this

theorem v0_ne_v2 (m : ℕ) : v0 m ≠ v2 m := by
  intro h
  have := congrArg Fin.val h
  simp [v0, v2] at this

theorem v1_ne_v2 (m : ℕ) : v1 m ≠ v2 m := by
  intro h
  have := congrArg Fin.val h
  simp [v1, v2] at this

theorem sink_ne_v0 (m : ℕ) (j : Fin m) : sink m j ≠ v0 m := by
  intro h
  have := congrArg Fin.val h
  simp [sink, v0] at this

theorem sink_ne_v1 (m : ℕ) (j : Fin m) : sink m j ≠ v1 m := by
  intro h
  have := congrArg Fin.val h
  simp [sink, v1] at this

theorem sink_ne_v2 (m : ℕ) (j : Fin m) : sink m j ≠ v2 m := by
  intro h
  have := congrArg Fin.val h
  simp [sink, v2] at this

theorem sink_injective (m : ℕ) : Function.Injective (sink m) := by
  intro i j h
  have hval := congrArg Fin.val h
  simp only [sink] at hval
  exact Fin.ext (by omega)

@[simp]
theorem sink_inj_iff {m : ℕ} {i j : Fin m} : sink m i = sink m j ↔ i = j :=
  (sink_injective m).eq_iff

/-- The sharp attainment DAG `{0 → 1, 1 → 2} ∪ {0 → y_j, 2 → y_j : j ∈ Fin m}`
on `n = m + 3` vertices (`Fin (m + 3)`). -/
def attainmentDAG (m : ℕ) : Digraph (Fin (m + 3)) where
  adj a b :=
    (a = v0 m ∧ b = v1 m) ∨
    (a = v1 m ∧ b = v2 m) ∨
    (∃ j : Fin m, (a = v0 m ∨ a = v2 m) ∧ b = sink m j)

theorem attainmentDAG_adj_lt {m : ℕ} {a b : Fin (m + 3)}
    (h : (attainmentDAG m).adj a b) : a.1 < b.1 := by
  rcases h with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨j, ha, rfl⟩
  · simp [v0, v1]
  · simp [v1, v2]
  · rcases ha with rfl | rfl <;> simp [v0, v2, sink]

theorem attainmentDAG_reachPlus_lt {m : ℕ} {a b : Fin (m + 3)}
    (h : (attainmentDAG m).ReachPlus a b) : a.1 < b.1 := by
  induction h with
  | single hab => exact attainmentDAG_adj_lt hab
  | tail _ hbc ih => exact Nat.lt_trans ih (attainmentDAG_adj_lt hbc)

/-- `attainmentDAG m` is a simple DAG for every `m : ℕ`. -/
theorem attainmentDAG_isDAG (m : ℕ) : (attainmentDAG m).IsDAG := by
  intro v hv
  exact Nat.lt_irrefl v.1 (attainmentDAG_reachPlus_lt hv)

/-- `(0, 2)` (`(v0 m, v2 m)`) is a transitive shortcut of `attainmentDAG m`. -/
theorem attainmentDAG_isShortcut (m : ℕ) :
    (attainmentDAG m).IsShortcut (v0 m) (v2 m) := by
  refine ⟨?_, ?_⟩
  · rintro (⟨_, h⟩ | ⟨h, _⟩ | ⟨j, _, h⟩)
    · exact v1_ne_v2 m h.symm
    · exact v0_ne_v1 m h
    · exact sink_ne_v2 m j h.symm
  · exact Relation.TransGen.tail
      (Relation.TransGen.single (Or.inl ⟨rfl, rfl⟩))
      (Or.inr (Or.inl ⟨rfl, rfl⟩))

/-- `attainmentDAG m` has trivial `Ω₂` (no chorded triangles and no multi-wedge diamonds). -/
theorem attainmentDAG_Omega2_eq_bot (m : ℕ) : (attainmentDAG m).Omega2 = ⊥ := by
  rw [Submodule.eq_bot_iff]
  intro z hz
  ext ⟨a, b, c⟩
  simp only [Pi.zero_apply]
  by_contra hne
  have hadj : (attainmentDAG m).adj a b ∧ (attainmentDAG m).adj b c := by
    by_contra hnot
    exact hne (hz.1 a b c hnot)
  rcases hadj with ⟨hab, hbc⟩
  rcases hbc with ⟨hb0, hc1⟩ | ⟨hb1, hc2⟩ | ⟨j, hb02, hcs⟩
  · -- b = v0 m impossible since a.1 < b.1 = 0
    have hlt := attainmentDAG_adj_lt hab
    rw [hb0] at hlt
    simp [v0] at hlt
  · -- b = v1 m, c = v2 m => a = v0 m
    subst b c
    have ha0 : a = v0 m := by
      rcases hab with ⟨rfl, _⟩ | ⟨_, h⟩ | ⟨k, _, h⟩
      · rfl
      · exact absurd h (v1_ne_v2 m)
      · exact absurd h.symm (sink_ne_v1 m k)
    subst a
    have hnot02 : ¬ (attainmentDAG m).adj (v0 m) (v2 m) := (attainmentDAG_isShortcut m).1
    have hsum0 := (Digraph.mem_Omega2_iff.mp hz).2 (v0 m) (v2 m) hnot02
    have hother : ∀ w : Fin (m + 3), w ≠ v1 m → z (v0 m, w, v2 m) = 0 := by
      intro w hw1
      by_contra hzw
      have hwadj : (attainmentDAG m).adj (v0 m) w ∧ (attainmentDAG m).adj w (v2 m) := by
        by_contra hnot
        exact hzw (hz.1 (v0 m) w (v2 m) hnot)
      rcases hwadj.2 with ⟨_, h21⟩ | ⟨hw, _⟩ | ⟨k, _, h2s⟩
      · exact v1_ne_v2 m h21.symm
      · exact hw1 hw
      · exact sink_ne_v2 m k h2s.symm
    rw [Finset.sum_eq_single (v1 m) (fun w _ hw1 => hother w hw1)
      (fun h => absurd (Finset.mem_univ _) h)] at hsum0
    exact hne hsum0
  · -- c = sink m j, b = v0 m or v2 m
    subst c
    rcases hb02 with rfl | rfl
    · have hlt := attainmentDAG_adj_lt hab
      simp [v0] at hlt
    · -- b = v2 m => a = v1 m
      have ha1 : a = v1 m := by
        rcases hab with ⟨_, h⟩ | ⟨rfl, _⟩ | ⟨k, _, h⟩
        · exact absurd h.symm (v1_ne_v2 m)
        · rfl
        · exact absurd h.symm (sink_ne_v2 m k)
      subst a
      have hnot1s : ¬ (attainmentDAG m).adj (v1 m) (sink m j) := by
        rintro (⟨h, _⟩ | ⟨_, h⟩ | ⟨k, h102, _⟩)
        · exact v0_ne_v1 m h.symm
        · exact sink_ne_v2 m j h
        · rcases h102 with h | h
          · exact v0_ne_v1 m h.symm
          · exact v1_ne_v2 m h
      have hsum0 := (Digraph.mem_Omega2_iff.mp hz).2 (v1 m) (sink m j) hnot1s
      have hother : ∀ w : Fin (m + 3), w ≠ v2 m → z (v1 m, w, sink m j) = 0 := by
        intro w hw2
        by_contra hzw
        have hwadj : (attainmentDAG m).adj (v1 m) w ∧ (attainmentDAG m).adj w (sink m j) := by
          by_contra hnot
          exact hzw (hz.1 (v1 m) w (sink m j) hnot)
        rcases hwadj.1 with ⟨h10, _⟩ | ⟨_, hw⟩ | ⟨k, h102, _⟩
        · exact v0_ne_v1 m h10.symm
        · exact hw2 hw
        · rcases h102 with h | h
          · exact v0_ne_v1 m h.symm
          · exact v1_ne_v2 m h
      rw [Finset.sum_eq_single (v2 m) (fun w _ hw2 => hother w hw2)
        (fun h => absurd (Finset.mem_univ _) h)] at hsum0
      exact hne hsum0

theorem attainmentDAG_B_eq_bot (m : ℕ) : (attainmentDAG m).B = ⊥ := by
  simp [Digraph.B, attainmentDAG_Omega2_eq_bot]

/-- The `j`-th fundamental 4-cycle `0 → 1 → 2 → y_j ← 0` in `attainmentDAG m`. -/
noncomputable def baseCycle (m : ℕ) (j : Fin m) : Chain1 (Fin (m + 3)) :=
  e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j)

theorem baseCycle_mem_Z1 (m : ℕ) (j : Fin m) :
    baseCycle m j ∈ (attainmentDAG m).Z1 := by
  let G := attainmentDAG m
  have h01 : G.adj (v0 m) (v1 m) := Or.inl ⟨rfl, rfl⟩
  have h12 : G.adj (v1 m) (v2 m) := Or.inr (Or.inl ⟨rfl, rfl⟩)
  have h2s : G.adj (v2 m) (sink m j) := Or.inr (Or.inr ⟨j, Or.inr rfl, rfl⟩)
  have h0s : G.adj (v0 m) (sink m j) := Or.inr (Or.inr ⟨j, Or.inl rfl, rfl⟩)
  refine ⟨G.A1.add_mem (G.A1.add_mem (G.A1.add_mem
      (Digraph.e1_mem_A1 h01) (Digraph.e1_mem_A1 h12)) (Digraph.e1_mem_A1 h2s))
      (Digraph.e1_mem_A1 h0s), ?_⟩
  change d1 (baseCycle m j) = 0
  unfold baseCycle
  simp only [map_add, d1_e1]
  have h0 : (e0 (v0 m) : Chain0 (Fin (m + 3))) + e0 (v0 m) = 0 := ZModModule.add_self _
  have h1 : (e0 (v1 m) : Chain0 (Fin (m + 3))) + e0 (v1 m) = 0 := ZModModule.add_self _
  have h2 : (e0 (v2 m) : Chain0 (Fin (m + 3))) + e0 (v2 m) = 0 := ZModModule.add_self _
  have hs : (e0 (sink m j) : Chain0 (Fin (m + 3))) + e0 (sink m j) = 0 := ZModModule.add_self _
  calc
    (e0 (v1 m) + e0 (v0 m) : Chain0 (Fin (m + 3))) + (e0 (v2 m) + e0 (v1 m)) +
        (e0 (sink m j) + e0 (v2 m)) + (e0 (sink m j) + e0 (v0 m))
        = (e0 (v0 m) + e0 (v0 m)) + (e0 (v1 m) + e0 (v1 m)) +
            (e0 (v2 m) + e0 (v2 m)) + (e0 (sink m j) + e0 (sink m j)) := by abel
    _ = 0 := by rw [h0, h1, h2, hs, add_zero, add_zero, add_zero]

theorem baseCycle_eval_v0_sink (m : ℕ) (j i : Fin m) :
    baseCycle m j (v0 m, sink m i) = if i = j then 1 else 0 := by
  unfold baseCycle
  simp [e1_apply, (sink_ne_v1 m i), (v0_ne_v1 m), (v0_ne_v2 m), sink_inj_iff]

/-- Any 1-cycle `f ∈ Z₁(attainmentDAG m)` vanishing on all `(0, y_j)` edges is `0`. -/
theorem eq_zero_of_mem_attainmentDAG_Z1 {m : ℕ} {f : Chain1 (Fin (m + 3))}
    (hf : f ∈ (attainmentDAG m).Z1) (h0s : ∀ j : Fin m, f (v0 m, sink m j) = 0) :
    f = 0 := by
  let G := attainmentDAG m
  rcases Digraph.mem_Z1.mp hf with ⟨hfA1, hfd1⟩
  have h2s : ∀ j : Fin m, f (v2 m, sink m j) = 0 := by
    intro j
    have hdj : d1 f (sink m j) = 0 := congrFun hfd1 _
    rw [d1_apply] at hdj
    have hout : (∑ b : Fin (m + 3), f (sink m j, b)) = 0 := by
      refine Finset.sum_eq_zero fun b _ => hfA1 (sink m j) b ?_
      rintro (⟨h, _⟩ | ⟨h, _⟩ | ⟨k, h, _⟩)
      · exact sink_ne_v0 m j h
      · exact sink_ne_v1 m j h
      · rcases h with h | h
        · exact sink_ne_v0 m j h
        · exact sink_ne_v2 m j h
    have hin : (∑ a : Fin (m + 3), f (a, sink m j)) = f (v2 m, sink m j) := by
      refine Finset.sum_eq_single (v2 m) (fun a _ ha2 => ?_)
        (fun h => absurd (Finset.mem_univ _) h)
      by_cases ha0 : a = v0 m
      · subst a
        exact h0s j
      · refine hfA1 a (sink m j) ?_
        rintro (⟨_, h⟩ | ⟨_, h⟩ | ⟨k, ha02, h⟩)
        · exact sink_ne_v1 m j h
        · exact sink_ne_v2 m j h
        · rcases ha02 with h0 | h2
          · exact ha0 h0
          · exact ha2 h2
    rw [hin, hout, add_zero] at hdj
    exact hdj
  have h01 : f (v0 m, v1 m) = 0 := by
    have hd0 : d1 f (v0 m) = 0 := congrFun hfd1 _
    rw [d1_apply] at hd0
    have hin : (∑ a : Fin (m + 3), f (a, v0 m)) = 0 := by
      refine Finset.sum_eq_zero fun a _ => hfA1 a (v0 m) ?_
      intro hadj
      have hlt := attainmentDAG_adj_lt hadj
      simp [v0] at hlt
    have hout : (∑ b : Fin (m + 3), f (v0 m, b)) = f (v0 m, v1 m) := by
      refine Finset.sum_eq_single (v1 m) (fun b _ hb1 => ?_)
        (fun h => absurd (Finset.mem_univ _) h)
      by_cases hadj : G.adj (v0 m) b
      · rcases hadj with ⟨_, rfl⟩ | ⟨h, _⟩ | ⟨j, _, rfl⟩
        · exact absurd rfl hb1
        · exact absurd h (v0_ne_v1 m)
        · exact h0s j
      · exact hfA1 (v0 m) b hadj
    rw [hin, hout, zero_add] at hd0
    exact hd0
  have h12 : f (v1 m, v2 m) = 0 := by
    have hd1_val : d1 f (v1 m) = 0 := congrFun hfd1 _
    rw [d1_apply] at hd1_val
    have hin : (∑ a : Fin (m + 3), f (a, v1 m)) = 0 := by
      refine Finset.sum_eq_zero fun a _ => ?_
      by_cases ha0 : a = v0 m
      · subst a; exact h01
      · refine hfA1 a (v1 m) ?_
        rintro (⟨rfl, _⟩ | ⟨_, h⟩ | ⟨j, _, h⟩)
        · exact ha0 rfl
        · exact v1_ne_v2 m h
        · exact sink_ne_v1 m j h.symm
    have hout : (∑ b : Fin (m + 3), f (v1 m, b)) = f (v1 m, v2 m) := by
      refine Finset.sum_eq_single (v2 m) (fun b _ hb2 => ?_)
        (fun h => absurd (Finset.mem_univ _) h)
      refine hfA1 (v1 m) b ?_
      rintro (⟨h, _⟩ | ⟨_, rfl⟩ | ⟨j, h, _⟩)
      · exact v0_ne_v1 m h.symm
      · exact hb2 rfl
      · rcases h with h | h
        · exact v0_ne_v1 m h.symm
        · exact v1_ne_v2 m h
    rw [hin, hout, zero_add] at hd1_val
    exact hd1_val
  ext ⟨a, b⟩
  by_cases hadj : G.adj a b
  · rcases hadj with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨j, ha02, rfl⟩
    · exact h01
    · exact h12
    · rcases ha02 with rfl | rfl
      · exact h0s j
      · exact h2s j
  · exact hfA1 a b hadj

/-- Explicit linear equivalence `Z₁(attainmentDAG m) ≃ₗ[ZMod 2] (Fin m → ZMod 2)`. -/
noncomputable def attainmentDAG_Z1_equiv (m : ℕ) :
    (attainmentDAG m).Z1 ≃ₗ[ZMod 2] (Fin m → ZMod 2) where
  toFun z j := z.1 (v0 m, sink m j)
  invFun c :=
    ⟨∑ j : Fin m, c j • baseCycle m j,
     Submodule.sum_mem _ fun j _ => Submodule.smul_mem _ _ (baseCycle_mem_Z1 m j)⟩
  map_add' z₁ z₂ := by ext j; rfl
  map_smul' r z := by ext j; rfl
  right_inv c := by
    ext i
    simp only [Finset.sum_apply, Pi.smul_apply, smul_eq_mul, baseCycle_eval_v0_sink]
    have h : (∑ x : Fin m, c x * if i = x then (1 : ZMod 2) else 0) =
        ∑ x : Fin m, if i = x then c x else 0 := by
      refine Finset.sum_congr rfl fun x _ => ?_
      by_cases hix : i = x <;> simp [hix]
    rw [h, Finset.sum_ite_eq]
    simp
  left_inv z := by
    apply Subtype.ext
    let w : Chain1 (Fin (m + 3)) := ∑ j : Fin m, z.1 (v0 m, sink m j) • baseCycle m j
    have hwZ1 : w ∈ (attainmentDAG m).Z1 :=
      Submodule.sum_mem _ fun j _ => Submodule.smul_mem _ _ (baseCycle_mem_Z1 m j)
    have hdiff_Z1 : w + z.1 ∈ (attainmentDAG m).Z1 := (attainmentDAG m).Z1.add_mem hwZ1 z.2
    have hdiff_0s : ∀ i : Fin m, (w + z.1) (v0 m, sink m i) = 0 := by
      intro i
      have hwi : w (v0 m, sink m i) = z.1 (v0 m, sink m i) := by
        simp only [w, Finset.sum_apply, Pi.smul_apply, smul_eq_mul, baseCycle_eval_v0_sink]
        have h : (∑ x : Fin m, z.1 (v0 m, sink m x) * if i = x then (1 : ZMod 2) else 0) =
            ∑ x : Fin m, if i = x then z.1 (v0 m, sink m x) else 0 := by
          refine Finset.sum_congr rfl fun x _ => ?_
          by_cases hix : i = x <;> simp [hix]
        rw [h, Finset.sum_ite_eq]
        simp
      simp [Pi.add_apply, hwi, ZModModule.add_self]
    have hzero : w + z.1 = 0 := eq_zero_of_mem_attainmentDAG_Z1 hdiff_Z1 hdiff_0s
    calc
      w = (w + z.1) + z.1 := by simp [add_assoc, ZModModule.add_self]
      _ = z.1 := by rw [hzero, zero_add]

/-- Before inserting `(0 → 2)`, `β₁(attainmentDAG m) = m`. -/
theorem attainmentDAG_beta1 (m : ℕ) : (attainmentDAG m).beta1 = (m : ℤ) := by
  rw [(attainmentDAG m).beta1_eq_finrank_Z1_sub_finrank_B,
      (attainmentDAG_Z1_equiv m).finrank_eq,
      Module.finrank_fintype_fun_eq_card,
      Fintype.card_fin,
      attainmentDAG_B_eq_bot,
      finrank_bot]
  omega

/-- After inserting `(0 → 2)`, every 1-cycle is filled by triangles, so `β₁ = 0`. -/
theorem attainmentDAG_insertEdge_beta1 (m : ℕ) :
    ((attainmentDAG m).insertEdge (v0 m) (v2 m)).beta1 = 0 := by
  let G := attainmentDAG m
  let G' := G.insertEdge (v0 m) (v2 m)
  let ce : Chain1 (Fin (m + 3)) := e1 (v1 m) (v2 m) + e1 (v0 m) (v2 m) + e1 (v0 m) (v1 m)
  have hce_B : ce ∈ G'.B :=
    G'.triangle_mem_B
      (Or.inl (Or.inl ⟨rfl, rfl⟩))
      (Or.inl (Or.inr (Or.inl ⟨rfl, rfl⟩)))
      (Or.inr ⟨rfl, rfl⟩)
  have hce_02 : ce (v0 m, v2 m) = 1 := by
    simp [ce, (v0_ne_v1 m), (v1_ne_v2 m).symm]
  have hbase_B : ∀ j : Fin m, baseCycle m j ∈ G'.B := by
    intro j
    have hTj : e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) + e1 (v0 m) (v2 m) ∈ G'.B :=
      G'.triangle_mem_B
        (Or.inr ⟨rfl, rfl⟩)
        (Or.inl (Or.inr (Or.inr ⟨j, Or.inr rfl, rfl⟩)))
        (Or.inl (Or.inr (Or.inr ⟨j, Or.inl rfl, rfl⟩)))
    have heq : ce + (e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) + e1 (v0 m) (v2 m)) =
        baseCycle m j := by
      unfold ce baseCycle
      have h02 : (e1 (v0 m) (v2 m) : Chain1 (Fin (m + 3))) + e1 (v0 m) (v2 m) = 0 :=
        ZModModule.add_self _
      calc
        (e1 (v1 m) (v2 m) + e1 (v0 m) (v2 m) + e1 (v0 m) (v1 m) : Chain1 (Fin (m + 3))) +
            (e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) + e1 (v0 m) (v2 m))
            = e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) +
                (e1 (v0 m) (v2 m) + e1 (v0 m) (v2 m)) := by abel
        _ = e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) := by
            rw [h02, add_zero]
    rw [← heq]
    exact G'.B.add_mem hce_B hTj
  have hGZ1_le_B' : G.Z1 ≤ G'.B := by
    intro z hz
    have hrep := (attainmentDAG_Z1_equiv m).left_inv ⟨z, hz⟩
    have hz_eq : z = ∑ j : Fin m, z (v0 m, sink m j) • baseCycle m j :=
      (congrArg Subtype.val hrep).symm
    rw [hz_eq]
    exact Submodule.sum_mem _ fun j _ => G'.B.smul_mem _ (hbase_B j)
  have hZ1'_le_B' : G'.Z1 ≤ G'.B := by
    intro z hz
    let α := z (v0 m, v2 m)
    let w := z + α • ce
    have hwZ1' : w ∈ G'.Z1 := G'.Z1.add_mem hz (G'.Z1.smul_mem α (G'.B_le_Z1 hce_B))
    have hwZ1 : w ∈ G.Z1 := by
      refine ⟨?_, hwZ1'.2⟩
      intro a b hab
      by_cases h02 : a = v0 m ∧ b = v2 m
      · rcases h02 with ⟨rfl, rfl⟩
        simp [w, α, hce_02, ZModModule.add_self]
      · exact hwZ1'.1 a b (fun h' => h'.elim hab h02)
    have hdecomp : w + α • ce = z := by
      simp [w, add_assoc, ZModModule.add_self]
    rw [← hdecomp]
    exact G'.B.add_mem (hGZ1_le_B' hwZ1) (G'.B.smul_mem α hce_B)
  have hBeqZ1 : G'.B = G'.Z1 := le_antisymm G'.B_le_Z1 hZ1'_le_B'
  rw [G'.beta1_eq_finrank_Z1_sub_finrank_B, hBeqZ1]
  omega

/-- Exact shortcut change `Δβ₁ = -m` on `attainmentDAG m + (0 → 2)`. -/
theorem attainmentDAG_delta_beta1 (m : ℕ) :
    ((attainmentDAG m).insertEdge (v0 m) (v2 m)).beta1 - (attainmentDAG m).beta1 = -(m : ℤ) := by
  rw [attainmentDAG_insertEdge_beta1, attainmentDAG_beta1]
  omega

/-- Sharpness of both `1 - m*` and `3 - n` on `attainmentDAG m` (`m* = m + 1`, `n = m + 3`). -/
theorem attainmentDAG_mStar (m : ℕ) :
    (attainmentDAG m).mStar (v0 m) (v2 m) = m + 1 := by
  have ⟨hlo, _⟩ := Digraph.delta_beta1_tightened_local_bound
    (attainmentDAG_isDAG m) (attainmentDAG_isShortcut m)
  rw [attainmentDAG_delta_beta1] at hlo
  have hm_le := (attainmentDAG m).mStar_le_degree_sum (v0 m) (v2 m)
  have hcard := Digraph.two_add_degree_sum_le_card
    (attainmentDAG_isDAG m) (attainmentDAG_isShortcut m).2
  rw [Fintype.card_fin] at hcard
  omega

/-- Sharp attainment of the universal order bound `3 - |V| = Δβ₁ = -m` for every `m : ℕ` (`n = m + 3 ≥ 3`). -/
theorem attainmentDAG_attains_order_bound (m : ℕ) :
    ((attainmentDAG m).insertEdge (v0 m) (v2 m)).beta1 - (attainmentDAG m).beta1 =
      3 - (Fintype.card (Fin (m + 3)) : ℤ) := by
  rw [attainmentDAG_delta_beta1, Fintype.card_fin]
  omega

/-! ## `+1` Attainment Witness: `0 → 1 → 2 → 3` + `(0 → 3)` -/

/-- The 4-vertex directed 3-path `0 → 1 → 2 → 3`. -/
def path3DAG : Digraph (Fin 4) where
  adj a b := b.1 = a.1 + 1

theorem path3DAG_isDAG : path3DAG.IsDAG := by
  have hlt : ∀ {a b : Fin 4}, path3DAG.ReachPlus a b → a.1 < b.1 := by
    intro a b h
    induction h with
    | single hab => change _ = a.1 + 1 at hab; omega
    | tail _ hbc ih => change _ = _ + 1 at hbc; omega
  intro v hv
  exact Nat.lt_irrefl v.1 (hlt hv)

theorem path3DAG_isShortcut : path3DAG.IsShortcut (0 : Fin 4) (3 : Fin 4) := by
  refine ⟨fun h => by change (3 : Nat) = 0 + 1 at h; omega, ?_⟩
  have h01 : path3DAG.adj 0 1 := rfl
  have h12 : path3DAG.adj 1 2 := rfl
  have h23 : path3DAG.adj 2 3 := rfl
  exact ((Relation.TransGen.single h01).tail h12).tail h23

theorem path3DAG_mStar_eq_zero : path3DAG.mStar (0 : Fin 4) (3 : Fin 4) = 0 := by
  have hW : path3DAG.mediators (0 : Fin 4) (3 : Fin 4) = ∅ := by
    rw [Finset.eq_empty_iff_forall_notMem]
    intro w hw
    rw [Digraph.mem_mediators] at hw
    rcases hw with ⟨h0w, hw3⟩
    change w.1 = 0 + 1 at h0w
    change (3 : Nat) = w.1 + 1 at hw3
    omega
  have hpred : path3DAG.predSet (0 : Fin 4) = ∅ := by
    rw [Finset.eq_empty_iff_forall_notMem]
    intro x hx
    rw [Digraph.mem_predSet] at hx
    change (0 : Nat) = x.1 + 1 at hx
    omega
  have hsucc : path3DAG.succSet (3 : Fin 4) = ∅ := by
    rw [Finset.eq_empty_iff_forall_notMem]
    intro y hy
    rw [Digraph.mem_succSet] at hy
    change y.1 = 3 + 1 at hy
    omega
  have hle := path3DAG.mStar_le_degree_sum (0 : Fin 4) (3 : Fin 4)
  simp [hW, hpred, hsucc] at hle
  exact hle

/-- Exact `+1` attainment on `path3DAG + (0 → 3)`. -/
theorem path3DAG_delta_beta1 :
    (path3DAG.insertEdge (0 : Fin 4) (3 : Fin 4)).beta1 - path3DAG.beta1 = 1 :=
  (Digraph.delta_beta1_eq_one_iff_mStar_eq_zero path3DAG_isDAG path3DAG_isShortcut).mpr
    path3DAG_mStar_eq_zero

end Attainment

end Wkg24Bound
