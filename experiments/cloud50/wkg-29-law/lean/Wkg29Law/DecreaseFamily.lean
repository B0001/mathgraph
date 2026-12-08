module

public import Wkg29Law.ShortcutLaw

/-!
# Unbounded-Decrease Family Falsifying Statement (a) (`Δq = -m`)

Formalizes the infinite family from `experiments/cloud50/wkg-29-law/README.md`:
for any `m : ℕ`, `decreaseDAG m` on `Fin (m + 3)` consists of the directed 2-path
`0 → 1 → 2` together with `m` distinct sinks `w_j = j + 3` (`j : Fin m`), each
fed by edges `0 → w_j` and `2 → w_j`. For the transitive shortcut `0 → 2`:
- `(decreaseDAG m).qNat = m` and `(decreaseDAG m).q = m` before inserting `0 → 2`
  (no triangle or diamond is filled: `diamondGens = ∅`, `B = ⊥`, `dim Z₁ = m`);
- `((decreaseDAG m).insertEdge (v0 m) (v2 m)).qNat = 0` and `.q = 0` after inserting
  `0 → 2` (`m + 1` independent new triangles span the `(m + 1)`-dimensional cycle space);
- `Δq = -m`, refuting `Δq ∈ {0, 1}` for every `m ≥ 1` (minimal 4-vertex witness at `m = 1`)
  with arbitrarily large decrease as `m → ∞`.
-/

@[expose] public section

namespace Wkg29Law

open Classical BigOperators

namespace DecreaseFamily

/-- Source vertex `0` in `Fin (m + 3)`. -/
def v0 (m : ℕ) : Fin (m + 3) := ⟨0, by omega⟩

/-- Spine mediator vertex `1` in `Fin (m + 3)`. -/
def v1 (m : ℕ) : Fin (m + 3) := ⟨1, by omega⟩

/-- Shortcut target vertex `2` in `Fin (m + 3)`. -/
def v2 (m : ℕ) : Fin (m + 3) := ⟨2, by omega⟩

/-- Distinct sink vertices `w_j = j + 3` (`j : Fin m`) in `Fin (m + 3)`. -/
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

/-- The DAG `{0 → 1, 1 → 2} ∪ {0 → w_j, 2 → w_j : j ∈ Fin m}` on `Fin (m + 3)`. -/
def decreaseDAG (m : ℕ) : Digraph (Fin (m + 3)) where
  adj a b :=
    (a = v0 m ∧ b = v1 m) ∨
    (a = v1 m ∧ b = v2 m) ∨
    (∃ j : Fin m, (a = v0 m ∨ a = v2 m) ∧ b = sink m j)

theorem decreaseDAG_adj_lt {m : ℕ} {a b : Fin (m + 3)}
    (h : (decreaseDAG m).adj a b) : a.1 < b.1 := by
  rcases h with ⟨rfl, rfl⟩ | ⟨rfl, rfl⟩ | ⟨j, ha, rfl⟩
  · simp [v0, v1]
  · simp [v1, v2]
  · rcases ha with rfl | rfl <;> simp [v0, v2, sink]

theorem decreaseDAG_reachPlus_lt {m : ℕ} {a b : Fin (m + 3)}
    (h : (decreaseDAG m).ReachPlus a b) : a.1 < b.1 := by
  induction h with
  | single hab => exact decreaseDAG_adj_lt hab
  | tail _ hbc ih => exact Nat.lt_trans ih (decreaseDAG_adj_lt hbc)

/-- `decreaseDAG m` is a finite simple DAG for every `m : ℕ`. -/
theorem decreaseDAG_isDAG (m : ℕ) : (decreaseDAG m).IsDAG := by
  intro v hv
  exact Nat.lt_irrefl v.1 (decreaseDAG_reachPlus_lt hv)

/-- `(0, 2)` (`(v0 m, v2 m)`) is a transitive shortcut of `decreaseDAG m`. -/
theorem decreaseDAG_isShortcut (m : ℕ) :
    (decreaseDAG m).IsShortcut (v0 m) (v2 m) := by
  refine ⟨?_, ?_⟩
  · rintro (⟨_, h⟩ | ⟨h, _⟩ | ⟨j, _, h⟩)
    · exact v1_ne_v2 m h.symm
    · exact v0_ne_v1 m h
    · exact sink_ne_v2 m j h.symm
  · exact Relation.TransGen.tail
      (Relation.TransGen.single (Or.inl ⟨rfl, rfl⟩))
      (Or.inr (Or.inl ⟨rfl, rfl⟩))

/-- `decreaseDAG m` has no transitive triangles and no non-chorded squares. -/
theorem decreaseDAG_diamondGens_eq_empty (m : ℕ) :
    (decreaseDAG m).diamondGens = ∅ := by
  rw [Finset.eq_empty_iff_forall_notMem]
  intro g hg
  rw [Digraph.mem_diamondGens] at hg
  rcases hg with htri | hsq
  · rcases Digraph.mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, _⟩
    rcases hbc with ⟨hb0, _⟩ | ⟨hb1, hc2⟩ | ⟨j, hb02, hcs⟩
    · have hlt := decreaseDAG_adj_lt hab
      rw [hb0] at hlt
      simp [v0] at hlt
    · subst hb1 hc2
      have ha0 : a = v0 m := by
        rcases hab with ⟨rfl, _⟩ | ⟨_, h⟩ | ⟨k, _, h⟩
        · rfl
        · exact absurd h (v1_ne_v2 m)
        · exact absurd h.symm (sink_ne_v1 m k)
      subst ha0
      exact (decreaseDAG_isShortcut m).1 hac
    · subst hcs
      rcases hb02 with hb0 | hb2
      · have hlt := decreaseDAG_adj_lt hab
        rw [hb0] at hlt
        simp [v0] at hlt
      · subst hb2
        have ha1 : a = v1 m := by
          rcases hab with ⟨_, h⟩ | ⟨rfl, _⟩ | ⟨k, _, h⟩
          · exact absurd h.symm (v1_ne_v2 m)
          · rfl
          · exact absurd h.symm (sink_ne_v2 m k)
        subst ha1
        rcases hac with ⟨h, _⟩ | ⟨_, h⟩ | ⟨k, h102, _⟩
        · exact v0_ne_v1 m h.symm
        · exact sink_ne_v2 m j h
        · rcases h102 with h | h
          · exact v0_ne_v1 m h.symm
          · exact v1_ne_v2 m h
  · rcases Digraph.mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, hbb', _, _⟩
    rcases hbc with ⟨hb0, _⟩ | ⟨hb1, hc2⟩ | ⟨j, hb02, hcs⟩
    · have hlt := decreaseDAG_adj_lt hab
      rw [hb0] at hlt
      simp [v0] at hlt
    · subst hb1 hc2
      rcases hb'c with ⟨_, h⟩ | ⟨hb'1, _⟩ | ⟨k, _, h⟩
      · exact v1_ne_v2 m h.symm
      · exact hbb' hb'1.symm
      · exact sink_ne_v2 m k h.symm
    · subst hcs
      rcases hb02 with hb0 | hb2
      · have hlt := decreaseDAG_adj_lt hab
        rw [hb0] at hlt
        simp [v0] at hlt
      · subst hb2
        have ha1 : a = v1 m := by
          rcases hab with ⟨_, h⟩ | ⟨rfl, _⟩ | ⟨k, _, h⟩
          · exact absurd h.symm (v1_ne_v2 m)
          · rfl
          · exact absurd h.symm (sink_ne_v2 m k)
        subst ha1
        rcases hab' with ⟨h, _⟩ | ⟨_, hb'2⟩ | ⟨k, h102, _⟩
        · exact v0_ne_v1 m h.symm
        · exact hbb' hb'2.symm
        · rcases h102 with h | h
          · exact v0_ne_v1 m h.symm
          · exact v1_ne_v2 m h

theorem decreaseDAG_B_eq_bot (m : ℕ) : (decreaseDAG m).B = ⊥ := by
  simp [Digraph.B, decreaseDAG_diamondGens_eq_empty]

/-- The `j`-th fundamental 4-cycle `0 → 1 → 2 → w_j ← 0` in `decreaseDAG m`. -/
noncomputable def baseCycle (m : ℕ) (j : Fin m) : Chain1 (Fin (m + 3)) :=
  e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j)

theorem baseCycle_mem_Z1 (m : ℕ) (j : Fin m) :
    baseCycle m j ∈ (decreaseDAG m).Z1 := by
  let G := decreaseDAG m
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

/-- Any 1-cycle `f ∈ Z₁(decreaseDAG m)` vanishing on all `(0, w_j)` edges is `0`. -/
theorem eq_zero_of_mem_decreaseDAG_Z1 {m : ℕ} {f : Chain1 (Fin (m + 3))}
    (hf : f ∈ (decreaseDAG m).Z1) (h0s : ∀ j : Fin m, f (v0 m, sink m j) = 0) :
    f = 0 := by
  let G := decreaseDAG m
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
      · subst ha0
        exact h0s j
      · refine hfA1 a (sink m j) ?_
        rintro (⟨_, h⟩ | ⟨_, h⟩ | ⟨k, ha02, _⟩)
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
      have hlt := decreaseDAG_adj_lt hadj
      simp [v0] at hlt
    have hout : (∑ b : Fin (m + 3), f (v0 m, b)) = f (v0 m, v1 m) := by
      refine Finset.sum_eq_single (v1 m) (fun b _ hb1 => ?_)
        (fun h => absurd (Finset.mem_univ _) h)
      by_cases hadj : G.adj (v0 m) b
      · rcases hadj with ⟨_, hb⟩ | ⟨h, _⟩ | ⟨j, _, hb⟩
        · exact absurd hb hb1
        · exact absurd h (v0_ne_v1 m)
        · rw [hb]
          exact h0s j
      · exact hfA1 (v0 m) b hadj
    rw [hin, hout, zero_add] at hd0
    exact hd0
  have h12 : f (v1 m, v2 m) = 0 := by
    have hd1_val : d1 f (v1 m) = 0 := congrFun hfd1 _
    rw [d1_apply] at hd1_val
    have hin : (∑ a : Fin (m + 3), f (a, v1 m)) = 0 := by
      refine Finset.sum_eq_zero fun a _ => ?_
      by_cases ha0 : a = v0 m
      · subst ha0
        exact h01
      · refine hfA1 a (v1 m) ?_
        rintro (⟨ha, _⟩ | ⟨_, h⟩ | ⟨j, _, h⟩)
        · exact ha0 ha
        · exact v1_ne_v2 m h
        · exact sink_ne_v1 m j h.symm
    have hout : (∑ b : Fin (m + 3), f (v1 m, b)) = f (v1 m, v2 m) := by
      refine Finset.sum_eq_single (v2 m) (fun b _ hb2 => ?_)
        (fun h => absurd (Finset.mem_univ _) h)
      refine hfA1 (v1 m) b ?_
      rintro (⟨h, _⟩ | ⟨_, hb⟩ | ⟨j, h, _⟩)
      · exact v0_ne_v1 m h.symm
      · exact hb2 hb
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

/-- Explicit linear equivalence `Z₁(decreaseDAG m) ≃ₗ[ZMod 2] (Fin m → ZMod 2)`. -/
noncomputable def decreaseDAG_Z1_equiv (m : ℕ) :
    (decreaseDAG m).Z1 ≃ₗ[ZMod 2] (Fin m → ZMod 2) where
  toFun z j := z.1 (v0 m, sink m j)
  invFun c :=
    ⟨∑ j : Fin m, c j • baseCycle m j,
     Submodule.sum_mem _ fun j _ => Submodule.smul_mem _ _ (baseCycle_mem_Z1 m j)⟩
  map_add' _ _ := by ext j; rfl
  map_smul' _ _ := by ext j; rfl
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
    have hwZ1 : w ∈ (decreaseDAG m).Z1 :=
      Submodule.sum_mem _ fun j _ => Submodule.smul_mem _ _ (baseCycle_mem_Z1 m j)
    have hdiff_Z1 : w + z.1 ∈ (decreaseDAG m).Z1 := (decreaseDAG m).Z1.add_mem hwZ1 z.2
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
    have hzero : w + z.1 = 0 := eq_zero_of_mem_decreaseDAG_Z1 hdiff_Z1 hdiff_0s
    calc
      w = (w + z.1) + z.1 := by simp [add_assoc, ZModModule.add_self]
      _ = z.1 := by rw [hzero, zero_add]

/-- Before adding `0 → 2`, `qNat(decreaseDAG m) = m`. -/
theorem decreaseDAG_qNat (m : ℕ) : (decreaseDAG m).qNat = m := by
  have h := (decreaseDAG m).qNat_add_finrank_B
  rw [(decreaseDAG_Z1_equiv m).finrank_eq,
      Module.finrank_fintype_fun_eq_card,
      Fintype.card_fin,
      decreaseDAG_B_eq_bot,
      finrank_bot] at h
  omega

/-- Before adding `0 → 2`, `q(decreaseDAG m) = m`. -/
theorem decreaseDAG_q (m : ℕ) : (decreaseDAG m).q = (m : ℤ) := by
  unfold Digraph.q
  rw [decreaseDAG_qNat]

/-- After adding `0 → 2`, all cycles are filled by triangles, so `qNat = 0`. -/
theorem decreaseDAG_insertEdge_qNat (m : ℕ) :
    ((decreaseDAG m).insertEdge (v0 m) (v2 m)).qNat = 0 := by
  let G := decreaseDAG m
  let G' := G.insertEdge (v0 m) (v2 m)
  let ce : Chain1 (Fin (m + 3)) := triBoundary (v0 m) (v1 m) (v2 m)
  have hce_B : ce ∈ G'.B :=
    G'.triBoundary_mem_B
      (Or.inl (Or.inl ⟨rfl, rfl⟩))
      (Or.inl (Or.inr (Or.inl ⟨rfl, rfl⟩)))
      (Or.inr ⟨rfl, rfl⟩)
  have hce_02 : ce (v0 m, v2 m) = 1 := by
    simp [ce, triBoundary, (v0_ne_v1 m), (v1_ne_v2 m).symm]
  have hbase_B : ∀ j : Fin m, baseCycle m j ∈ G'.B := by
    intro j
    have hTj : triBoundary (v0 m) (v2 m) (sink m j) ∈ G'.B :=
      G'.triBoundary_mem_B
        (Or.inr ⟨rfl, rfl⟩)
        (Or.inl (Or.inr (Or.inr ⟨j, Or.inr rfl, rfl⟩)))
        (Or.inl (Or.inr (Or.inr ⟨j, Or.inl rfl, rfl⟩)))
    have heq : ce + triBoundary (v0 m) (v2 m) (sink m j) = baseCycle m j := by
      unfold ce triBoundary baseCycle
      have h02 : (e1 (v0 m) (v2 m) : Chain1 (Fin (m + 3))) + e1 (v0 m) (v2 m) = 0 :=
        ZModModule.add_self _
      calc
        (e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v0 m) (v2 m) : Chain1 (Fin (m + 3))) +
            (e1 (v0 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j))
            = e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) +
                (e1 (v0 m) (v2 m) + e1 (v0 m) (v2 m)) := by abel
        _ = e1 (v0 m) (v1 m) + e1 (v1 m) (v2 m) + e1 (v2 m) (sink m j) + e1 (v0 m) (sink m j) := by
            rw [h02, add_zero]
    rw [← heq]
    exact G'.B.add_mem hce_B hTj
  have hGZ1_le_B' : G.Z1 ≤ G'.B := by
    intro z hz
    have hrep := (decreaseDAG_Z1_equiv m).left_inv ⟨z, hz⟩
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
  have h := G'.qNat_add_finrank_B
  rw [hBeqZ1] at h
  change G'.qNat = 0
  omega

/-- After adding `0 → 2`, `q(decreaseDAG m + (0 → 2)) = 0`. -/
theorem decreaseDAG_insertEdge_q (m : ℕ) :
    ((decreaseDAG m).insertEdge (v0 m) (v2 m)).q = 0 := by
  unfold Digraph.q
  rw [decreaseDAG_insertEdge_qNat]
  rfl

/-- Exact shortcut decrease `Δq = -m` on `decreaseDAG m + (0 → 2)`. -/
theorem decreaseDAG_delta_q (m : ℕ) :
    ((decreaseDAG m).insertEdge (v0 m) (v2 m)).q - (decreaseDAG m).q = -(m : ℤ) := by
  rw [decreaseDAG_insertEdge_q, decreaseDAG_q]
  omega

/-- By Shortcut Law (b), the `m + 1` new triangles on `decreaseDAG m + (0 → 2)` have
quotient dimension `dim((B + span N) / B) = m + 1`. -/
theorem decreaseDAG_finrank_newFilledQuotient (m : ℕ) :
    Module.finrank (ZMod 2) ((decreaseDAG m).NewFilledQuotient (v0 m) (v2 m)) = m + 1 := by
  have hlaw := Digraph.delta_q_eq_one_sub_finrank_quotient
    (decreaseDAG_isDAG m) (decreaseDAG_isShortcut m)
  rw [decreaseDAG_delta_q] at hlaw
  omega

/-- Statement (a) (`Δq ∈ {0, 1}` for all DAGs and shortcuts) is falsified with unbounded
negative `Δq`: for every bound `K : ℕ`, `decreaseDAG (K + 1)` achieves `Δq = -(K + 1) < -K`. -/
theorem statement_a_unbounded_decrease (K : ℕ) :
    ∃ (m : ℕ),
      (decreaseDAG m).IsDAG ∧
      (decreaseDAG m).IsShortcut (v0 m) (v2 m) ∧
      ((decreaseDAG m).insertEdge (v0 m) (v2 m)).q - (decreaseDAG m).q < -(K : ℤ) := by
  refine ⟨K + 1, decreaseDAG_isDAG (K + 1), decreaseDAG_isShortcut (K + 1), ?_⟩
  rw [decreaseDAG_delta_q]
  omega

end DecreaseFamily

end Wkg29Law
