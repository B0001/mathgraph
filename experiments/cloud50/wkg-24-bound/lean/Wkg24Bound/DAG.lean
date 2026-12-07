module

public import Mathlib.Data.Fintype.Card
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Data.Finset.Card
public import Mathlib.Logic.Relation

/-!
# Finite Simple DAGs, Transitive Shortcuts, and Local Neighborhood Invariants

This module defines finite directed graphs, strict/reflexive reachability,
directed acyclicity (`IsDAG`), transitive shortcut insertions (`IsShortcut`,
`insertEdge`), and the local neighborhood invariants `mediators`, `predSet`,
`succSet`, `PStar`, `SStar`, `PStarChord`, `PStarDiam`, `SStarChord`,
`SStarDiam`, and `mStar` from `mathgraph-oll` / `mathgraph-5c3`.
-/

@[expose] public section

namespace Wkg24Bound

open Classical

/-- A directed graph on vertex type `V` represented by its binary adjacency relation. -/
structure Digraph (V : Type*) where
  /-- Directed edge relation `u → v`. -/
  adj : V → V → Prop

namespace Digraph

variable {V : Type*}

/-- Nonempty directed walk (`u →⁺ v`), i.e., `Relation.TransGen G.adj`. -/
abbrev ReachPlus (G : Digraph V) (u v : V) : Prop :=
  Relation.TransGen G.adj u v

/-- Reflexive-transitive directed walk (`u →* v`), i.e., `Relation.ReflTransGen G.adj`. -/
abbrev Reach (G : Digraph V) (u v : V) : Prop :=
  Relation.ReflTransGen G.adj u v

/-- A directed graph is a simple DAG if no vertex can reach itself by a nonempty walk.
This forbids both self-loops (`v → v`) and directed cycles of length `≥ 2`. -/
def IsDAG (G : Digraph V) : Prop :=
  ∀ v : V, ¬ G.ReachPlus v v

/-- `(u, v)` is a transitive shortcut of `G` if `(u, v)` is not already an edge of `G`
and `v` is reachable from `u` via a nonempty directed path. -/
def IsShortcut (G : Digraph V) (u v : V) : Prop :=
  ¬ G.adj u v ∧ G.ReachPlus u v

/-- Digraph obtained by inserting the single directed edge `(u, v)`. -/
def insertEdge (G : Digraph V) (u v : V) : Digraph V where
  adj a b := G.adj a b ∨ (a = u ∧ b = v)

theorem Reach.mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b)
    {a b : V} (p : G.Reach a b) : H.Reach a b := by
  induction p with
  | refl => exact .refl
  | tail _ hab ih => exact ih.tail (h hab)

theorem ReachPlus.mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b)
    {a b : V} (p : G.ReachPlus a b) : H.ReachPlus a b := by
  induction p with
  | single hab => exact .single (h hab)
  | tail _ hab ih => exact ih.tail (h hab)

theorem ReachPlus.toReach {G : Digraph V} {a b : V} (p : G.ReachPlus a b) : G.Reach a b :=
  p.to_reflTransGen

theorem ReachPlus.trans_reach {G : Digraph V} {a b c : V}
    (p : G.ReachPlus a b) (q : G.Reach b c) : G.ReachPlus a c :=
  Relation.TransGen.trans_left p q

theorem Reach.trans_reachPlus {G : Digraph V} {a b c : V}
    (p : G.Reach a b) (q : G.ReachPlus b c) : G.ReachPlus a c :=
  Relation.TransGen.trans_right p q

theorem IsDAG.irrefl {G : Digraph V} (hDAG : G.IsDAG) (v : V) : ¬ G.adj v v :=
  fun h => hDAG v (.single h)

theorem IsDAG.asym {G : Digraph V} (hDAG : G.IsDAG) {u v : V} (huv : G.adj u v) : ¬ G.adj v u :=
  fun hvu => hDAG u (.tail (.single huv) hvu)

theorem IsDAG.ne_of_adj {G : Digraph V} (hDAG : G.IsDAG) {u v : V} (huv : G.adj u v) : u ≠ v := by
  rintro rfl
  exact hDAG.irrefl u huv

theorem IsDAG.ne_of_reachPlus {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (huv : G.ReachPlus u v) : u ≠ v := by
  rintro rfl
  exact hDAG u huv

theorem IsDAG.not_reachPlus_rev {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (huv : G.ReachPlus u v) : ¬ G.ReachPlus v u :=
  fun hvu => hDAG u (huv.trans hvu)

theorem IsDAG.not_reach_rev {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (huv : G.ReachPlus u v) : ¬ G.Reach v u :=
  fun hvu => hDAG u (huv.trans_reach hvu)

theorem IsDAG.not_adj_rev_of_reachPlus {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (huv : G.ReachPlus u v) : ¬ G.adj v u :=
  fun hvu => hDAG.not_reachPlus_rev huv (.single hvu)

/-- Single-edge reflexive reachability update (matching `mathgraph-juw.31`). -/
theorem reach_insertEdge_iff (G : Digraph V) (u v a b : V) :
    (G.insertEdge u v).Reach a b ↔ G.Reach a b ∨ (G.Reach a u ∧ G.Reach v b) := by
  constructor
  · intro path
    induction path with
    | refl => exact .inl .refl
    | tail _ edge ih =>
      rcases edge with oldEdge | ⟨rfl, rfl⟩
      · rcases ih with oldPath | ⟨toStart, suffix⟩
        · exact .inl (oldPath.tail oldEdge)
        · exact .inr ⟨toStart, suffix.tail oldEdge⟩
      · rcases ih with toStart | ⟨toStart, _⟩
        · exact .inr ⟨toStart, .refl⟩
        · exact .inr ⟨toStart, .refl⟩
  · rintro (oldPath | ⟨toStart, suffix⟩)
    · exact Reach.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) oldPath
    · have h1 : (G.insertEdge u v).Reach a u :=
        Reach.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) toStart
      have h2 : (G.insertEdge u v).Reach v b :=
        Reach.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) suffix
      exact (h1.tail (.inr ⟨rfl, rfl⟩)).trans h2

/-- Single-edge strict reachability update. -/
theorem reachPlus_insertEdge_iff (G : Digraph V) (u v a b : V) :
    (G.insertEdge u v).ReachPlus a b ↔ G.ReachPlus a b ∨ (G.Reach a u ∧ G.Reach v b) := by
  constructor
  · intro path
    induction path with
    | single edge =>
      rcases edge with oldEdge | ⟨rfl, rfl⟩
      · exact .inl (.single oldEdge)
      · exact .inr ⟨.refl, .refl⟩
    | tail _ edge ih =>
      rcases edge with oldEdge | ⟨rfl, rfl⟩
      · rcases ih with oldPath | ⟨toStart, suffix⟩
        · exact .inl (oldPath.tail oldEdge)
        · exact .inr ⟨toStart, suffix.tail oldEdge⟩
      · rcases ih with oldPath | ⟨toStart, _⟩
        · exact .inr ⟨oldPath.toReach, .refl⟩
        · exact .inr ⟨toStart, .refl⟩
  · rintro (oldPath | ⟨toStart, suffix⟩)
    · exact ReachPlus.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) oldPath
    · have h1 : (G.insertEdge u v).Reach a u :=
        Reach.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) toStart
      have h2 : (G.insertEdge u v).Reach v b :=
        Reach.mono (H := G.insertEdge u v) (fun _ _ h => Or.inl h) suffix
      exact (Reach.trans_reachPlus h1 (.single (.inr ⟨rfl, rfl⟩))).trans_reach h2

/-- Inserting a transitive shortcut into a DAG preserves acyclicity. -/
theorem IsDAG.insert_shortcut {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hreach : G.ReachPlus u v) : (G.insertEdge u v).IsDAG := by
  intro w hw
  rw [reachPlus_insertEdge_iff] at hw
  rcases hw with hwOld | ⟨hwu, hvw⟩
  · exact hDAG w hwOld
  · exact hDAG.not_reach_rev hreach (hvw.trans hwu)

/-- Any transitive shortcut in a DAG has an intermediate first step `u → a` with `a →⁺ v`. -/
theorem exists_step_of_isShortcut {G : Digraph V} {u v : V} (hsc : G.IsShortcut u v) :
    ∃ a : V, G.adj u a ∧ G.ReachPlus a v := by
  rcases hsc with ⟨hnot, hreach⟩
  induction hreach with
  | single huv => exact absurd huv hnot
  | tail hub hbv ih =>
    rename_i b c
    by_cases hub_adj : G.adj u b
    · exact ⟨b, hub_adj, .single hbv⟩
    · rcases ih hub_adj with ⟨a, hua, hab⟩
      exact ⟨a, hua, hab.tail hbv⟩

section Finite

variable [Fintype V]

/-- Finite set of directed edges `(a, b)` of `G`. -/
noncomputable def edges (G : Digraph V) : Finset (V × V) :=
  Finset.univ.filter fun p => G.adj p.1 p.2

/-- Finite set of allowed 2-paths (wedges) `(a, b, c)` with `a → b` and `b → c`. -/
noncomputable def wedges (G : Digraph V) : Finset (V × V × V) :=
  Finset.univ.filter fun t => G.adj t.1 t.2.1 ∧ G.adj t.2.1 t.2.2

/-- Predecessors `pred_G(u) = {x ∈ V : (x, u) ∈ E}`. -/
noncomputable def predSet (G : Digraph V) (u : V) : Finset V :=
  Finset.univ.filter fun x => G.adj x u

/-- Successors `succ_G(v) = {y ∈ V : (v, y) ∈ E}`. -/
noncomputable def succSet (G : Digraph V) (v : V) : Finset V :=
  Finset.univ.filter fun y => G.adj v y

/-- 2-path mediators `W_G(a, c) = {w ∈ V : (a, w) ∈ E ∧ (w, c) ∈ E}`. -/
noncomputable def mediators (G : Digraph V) (a c : V) : Finset V :=
  Finset.univ.filter fun w => G.adj a w ∧ G.adj w c

/-- Active, non-tetrahedral upstream predecessors `P*(G; u, v)`. -/
noncomputable def PStar (G : Digraph V) (u v : V) : Finset V :=
  (G.predSet u).filter fun x =>
    (G.adj x v ∨ (G.mediators x v).Nonempty) ∧ ∀ w ∈ G.mediators u v, ¬ G.adj x w

/-- Active, non-tetrahedral downstream successors `S*(G; u, v)`. -/
noncomputable def SStar (G : Digraph V) (u v : V) : Finset V :=
  (G.succSet v).filter fun y =>
    (G.adj u y ∨ (G.mediators u y).Nonempty) ∧ ∀ w ∈ G.mediators u v, ¬ G.adj w y

/-- Chord subset `P*_chord(G; u, v) = {x ∈ P* : (x, v) ∈ E}`. -/
noncomputable def PStarChord (G : Digraph V) (u v : V) : Finset V :=
  (G.PStar u v).filter fun x => G.adj x v

/-- Diamond subset `P*_diam(G; u, v) = P* \ P*_chord`. -/
noncomputable def PStarDiam (G : Digraph V) (u v : V) : Finset V :=
  G.PStar u v \ G.PStarChord u v

/-- Chord subset `S*_chord(G; u, v) = {y ∈ S* : (u, y) ∈ E}`. -/
noncomputable def SStarChord (G : Digraph V) (u v : V) : Finset V :=
  (G.SStar u v).filter fun y => G.adj u y

/-- Diamond subset `S*_diam(G; u, v) = S* \ S*_chord`. -/
noncomputable def SStarDiam (G : Digraph V) (u v : V) : Finset V :=
  G.SStar u v \ G.SStarChord u v

/-- The tightened local quotient-rank upper bound `m*(G; u, v)` from `mathgraph-oll`. -/
noncomputable def mStar (G : Digraph V) (u v : V) : ℕ :=
  (if (G.mediators u v).Nonempty then 1 else 0) +
    (G.PStarDiam u v).card +
    (G.SStarDiam u v).card +
    (if (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty then 1
     else (G.PStarChord u v).card + (G.SStarChord u v).card)

@[simp]
theorem mem_edges {G : Digraph V} {p : V × V} :
    p ∈ G.edges ↔ G.adj p.1 p.2 := by
  simp [edges]

@[simp]
theorem mem_wedges {G : Digraph V} {t : V × V × V} :
    t ∈ G.wedges ↔ G.adj t.1 t.2.1 ∧ G.adj t.2.1 t.2.2 := by
  simp [wedges]

@[simp]
theorem mem_predSet {G : Digraph V} {u x : V} :
    x ∈ G.predSet u ↔ G.adj x u := by
  simp [predSet]

@[simp]
theorem mem_succSet {G : Digraph V} {v y : V} :
    y ∈ G.succSet v ↔ G.adj v y := by
  simp [succSet]

@[simp]
theorem mem_mediators {G : Digraph V} {a c w : V} :
    w ∈ G.mediators a c ↔ G.adj a w ∧ G.adj w c := by
  simp [mediators]

theorem mem_PStar {G : Digraph V} {u v x : V} :
    x ∈ G.PStar u v ↔
      G.adj x u ∧ (G.adj x v ∨ (G.mediators x v).Nonempty) ∧
        ∀ w ∈ G.mediators u v, ¬ G.adj x w := by
  simp [PStar]

theorem mem_SStar {G : Digraph V} {u v y : V} :
    y ∈ G.SStar u v ↔
      G.adj v y ∧ (G.adj u y ∨ (G.mediators u y).Nonempty) ∧
        ∀ w ∈ G.mediators u v, ¬ G.adj w y := by
  simp [SStar]

theorem mem_PStarChord {G : Digraph V} {u v x : V} :
    x ∈ G.PStarChord u v ↔ x ∈ G.PStar u v ∧ G.adj x v := by
  simp [PStarChord]

theorem mem_PStarDiam {G : Digraph V} {u v x : V} :
    x ∈ G.PStarDiam u v ↔ x ∈ G.PStar u v ∧ ¬ G.adj x v := by
  simp only [PStarDiam, PStarChord, Finset.mem_sdiff, Finset.mem_filter]
  exact ⟨fun ⟨h1, h2⟩ => ⟨h1, fun h3 => h2 ⟨h1, h3⟩⟩, fun ⟨h1, h2⟩ => ⟨h1, fun ⟨_, h3⟩ => h2 h3⟩⟩

theorem mem_SStarChord {G : Digraph V} {u v y : V} :
    y ∈ G.SStarChord u v ↔ y ∈ G.SStar u v ∧ G.adj u y := by
  simp [SStarChord]

theorem mem_SStarDiam {G : Digraph V} {u v y : V} :
    y ∈ G.SStarDiam u v ↔ y ∈ G.SStar u v ∧ ¬ G.adj u y := by
  simp only [SStarDiam, SStarChord, Finset.mem_sdiff, Finset.mem_filter]
  exact ⟨fun ⟨h1, h2⟩ => ⟨h1, fun h3 => h2 ⟨h1, h3⟩⟩, fun ⟨h1, h2⟩ => ⟨h1, fun ⟨_, h3⟩ => h2 h3⟩⟩

theorem card_PStarDiam_add_PStarChord (G : Digraph V) (u v : V) :
    (G.PStarDiam u v).card + (G.PStarChord u v).card = (G.PStar u v).card := by
  have hsub : G.PStarChord u v ⊆ G.PStar u v := Finset.filter_subset _ _
  simpa [PStarDiam] using Finset.card_sdiff_add_card_eq_card hsub

theorem card_SStarDiam_add_SStarChord (G : Digraph V) (u v : V) :
    (G.SStarDiam u v).card + (G.SStarChord u v).card = (G.SStar u v).card := by
  have hsub : G.SStarChord u v ⊆ G.SStar u v := Finset.filter_subset _ _
  simpa [SStarDiam] using Finset.card_sdiff_add_card_eq_card hsub

theorem card_PStar_le_predSet (G : Digraph V) (u v : V) :
    (G.PStar u v).card ≤ (G.predSet u).card :=
  Finset.card_filter_le _ _

theorem card_SStar_le_succSet (G : Digraph V) (u v : V) :
    (G.SStar u v).card ≤ (G.succSet v).card :=
  Finset.card_filter_le _ _

/-- `m*(G; u, v)` is bounded above by the coarse unrefined degree expression
`[W ≠ ∅] + |pred_G(u)| + |succ_G(v)|`. -/
theorem mStar_le_degree_sum (G : Digraph V) (u v : V) :
    G.mStar u v ≤
      (if (G.mediators u v).Nonempty then 1 else 0) +
        (G.predSet u).card + (G.succSet v).card := by
  have hchord :
      (if (G.PStarChord u v).Nonempty ∧ (G.SStarChord u v).Nonempty then 1
       else (G.PStarChord u v).card + (G.SStarChord u v).card) ≤
        (G.PStarChord u v).card + (G.SStarChord u v).card := by
    split_ifs with h
    · have h1 : 1 ≤ (G.PStarChord u v).card := Finset.card_pos.mpr h.1
      have h2 : 1 ≤ (G.SStarChord u v).card := Finset.card_pos.mpr h.2
      omega
    · exact le_rfl
  have hp := G.card_PStarDiam_add_PStarChord u v
  have hs := G.card_SStarDiam_add_SStarChord u v
  have hp_le := G.card_PStar_le_predSet u v
  have hs_le := G.card_SStar_le_succSet u v
  unfold mStar
  omega

/-- Any DAG admitting a transitive shortcut has at least `3` vertices. -/
theorem three_le_card_of_isShortcut {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hsc : G.IsShortcut u v) : 3 ≤ Fintype.card V := by
  rcases exists_step_of_isShortcut hsc with ⟨a, hua, hav⟩
  have huv : u ≠ v := hDAG.ne_of_reachPlus hsc.2
  have hua_ne : u ≠ a := hDAG.ne_of_adj hua
  have hav_ne : a ≠ v := hDAG.ne_of_reachPlus hav
  have hcard : ({u, a, v} : Finset V).card = 3 := by
    rw [Finset.card_insert_of_notMem, Finset.card_insert_of_notMem, Finset.card_singleton]
    · simp [hav_ne]
    · simp [hua_ne, huv]
  calc
    3 = ({u, a, v} : Finset V).card := hcard.symm
    _ ≤ (Finset.univ : Finset V).card := Finset.card_le_univ _
    _ = Fintype.card V := Finset.card_univ

/-- In a DAG with `u →⁺ v`, `{u, v}`, `pred_G(u)`, `W_G(u, v)`, and `succ_G(v)` are
pairwise disjoint subsets of `V`, giving `2 + [W ≠ ∅] + |pred(u)| + |succ(v)| ≤ |V|`. -/
theorem two_add_degree_sum_le_card {G : Digraph V} (hDAG : G.IsDAG) {u v : V}
    (hreach : G.ReachPlus u v) :
    2 + ((if (G.mediators u v).Nonempty then 1 else 0) +
          (G.predSet u).card + (G.succSet v).card) ≤
      Fintype.card V := by
  have huv : u ≠ v := hDAG.ne_of_reachPlus hreach
  let uvSet : Finset V := {u, v}
  have huv_card : uvSet.card = 2 := Finset.card_pair huv
  have hdisj_uv_W : Disjoint uvSet (G.mediators u v) := by
    rw [Finset.disjoint_left]
    intro x hx hW
    rw [mem_mediators] at hW
    simp only [uvSet, Finset.mem_insert, Finset.mem_singleton] at hx
    rcases hx with rfl | rfl
    · exact hDAG.irrefl x hW.1
    · exact hDAG.irrefl x hW.2
  have hdisj_uvW_P : Disjoint (uvSet ∪ G.mediators u v) (G.predSet u) := by
    rw [Finset.disjoint_left]
    intro x hx hP
    rw [mem_predSet] at hP
    rw [Finset.mem_union] at hx
    rcases hx with huv_mem | hW
    · simp only [uvSet, Finset.mem_insert, Finset.mem_singleton] at huv_mem
      rcases huv_mem with rfl | rfl
      · exact hDAG.irrefl x hP
      · exact hDAG.not_adj_rev_of_reachPlus hreach hP
    · rw [mem_mediators] at hW
      exact hDAG.asym hP hW.1
  have hdisj_all_S : Disjoint ((uvSet ∪ G.mediators u v) ∪ G.predSet u) (G.succSet v) := by
    rw [Finset.disjoint_left]
    intro y hy hS
    rw [mem_succSet] at hS
    rw [Finset.mem_union] at hy
    rcases hy with huvW | hP
    · rw [Finset.mem_union] at huvW
      rcases huvW with huv_mem | hW
      · simp only [uvSet, Finset.mem_insert, Finset.mem_singleton] at huv_mem
        rcases huv_mem with rfl | rfl
        · exact hDAG.not_adj_rev_of_reachPlus hreach hS
        · exact hDAG.irrefl y hS
      · rw [mem_mediators] at hW
        exact hDAG.asym hW.2 hS
    · rw [mem_predSet] at hP
      exact hDAG u ((hreach.tail hS).tail hP)
  have hcard_union :
      (((uvSet ∪ G.mediators u v) ∪ G.predSet u) ∪ G.succSet v).card =
        2 + (G.mediators u v).card + (G.predSet u).card + (G.succSet v).card := by
    rw [Finset.card_union_of_disjoint hdisj_all_S,
        Finset.card_union_of_disjoint hdisj_uvW_P,
        Finset.card_union_of_disjoint hdisj_uv_W,
        huv_card]
  have hcard_le :
      (((uvSet ∪ G.mediators u v) ∪ G.predSet u) ∪ G.succSet v).card ≤ Fintype.card V := by
    simpa using Finset.card_le_univ (((uvSet ∪ G.mediators u v) ∪ G.predSet u) ∪ G.succSet v)
  have hW_ind : (if (G.mediators u v).Nonempty then 1 else 0) ≤ (G.mediators u v).card := by
    split_ifs with h
    · exact Finset.card_pos.mpr h
    · exact Nat.zero_le _
  omega

end Finite

end Digraph

end Wkg24Bound
