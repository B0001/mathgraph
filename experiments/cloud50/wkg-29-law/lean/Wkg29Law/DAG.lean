module

public import Mathlib.Data.Fintype.Card
public import Mathlib.Data.Fintype.EquivFin
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Data.Finset.Card
public import Mathlib.Logic.Relation
public import Mathlib.Order.Defs.PartialOrder

/-!
# Finite Simple DAGs, Transitive Shortcuts, Closures, and Reachability Posets

This module formalizes finite directed graphs (`Digraph V`), strict and reflexive
reachability (`ReachPlus`, `Reach`), directed acyclicity (`IsDAG`), transitive
shortcut insertions (`IsShortcut`, `insertEdge`), transitive closures
(`transitiveClosure`), and the reachability poset (`ReachPoset G hDAG`) equipped
with its Mathlib `PartialOrder` structure for `mathgraph-xhj` (`wkg-29-law`).
-/

@[expose] public section

namespace Wkg29Law

open Classical

/-- A directed graph on vertex type `V` represented by its binary adjacency relation. -/
@[ext]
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

/-- Transitive closure `TC(G)`, whose edges are pairs `(a, b)` with `a →⁺_G b`. -/
def transitiveClosure (G : Digraph V) : Digraph V where
  adj a b := G.ReachPlus a b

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

@[simp]
theorem transitiveClosure_adj (G : Digraph V) (a b : V) :
    G.transitiveClosure.adj a b ↔ G.ReachPlus a b := Iff.rfl

theorem transitiveClosure_reachPlus_iff (G : Digraph V) (a b : V) :
    G.transitiveClosure.ReachPlus a b ↔ G.ReachPlus a b := by
  constructor
  · intro h
    induction h with
    | single hab => exact hab
    | tail _ hbc ih => exact ih.trans hbc
  · exact Relation.TransGen.single

theorem IsDAG.transitiveClosure {G : Digraph V} (hDAG : G.IsDAG) :
    G.transitiveClosure.IsDAG := by
  intro v hv
  exact hDAG v ((G.transitiveClosure_reachPlus_iff v v).mp hv)

/-- Inserting a transitive shortcut leaves the transitive closure unchanged. -/
theorem transitiveClosure_insert_shortcut {G : Digraph V} {u v : V}
    (hreach : G.ReachPlus u v) :
    (G.insertEdge u v).transitiveClosure = G.transitiveClosure := by
  ext a b
  simp only [transitiveClosure_adj, reachPlus_insertEdge_iff]
  constructor
  · rintro (hab | ⟨hau, hvb⟩)
    · exact hab
    · exact (Reach.trans_reachPlus hau hreach).trans_reach hvb
  · exact Or.inl

end Digraph

/-! ## Reachability Poset `P_G` of a DAG -/

/-- The reachability poset `P_G` of a DAG `G` (`hDAG : G.IsDAG`), wrapped in a
dedicated type so its `PartialOrder` (`a ≤ b ↔ G.Reach a b`, `a < b ↔ G.ReachPlus a b`)
never collides with any intrinsic order on `V` (such as `Fin n`). -/
@[ext]
structure ReachPoset {V : Type*} (G : Digraph V) (hDAG : G.IsDAG) where
  /-- Underlying vertex of `G`. -/
  val : V

namespace ReachPoset

variable {V : Type*} {G : Digraph V} {hDAG : G.IsDAG}

/-- Equivalence between `ReachPoset G hDAG` and `V`. -/
def equivVertex : ReachPoset G hDAG ≃ V where
  toFun := ReachPoset.val
  invFun v := ⟨v⟩
  left_inv x := by cases x; rfl
  right_inv _ := rfl

instance [Fintype V] : Fintype (ReachPoset G hDAG) :=
  Fintype.ofEquiv V equivVertex.symm

instance : PartialOrder (ReachPoset G hDAG) where
  le a b := G.Reach a.val b.val
  lt a b := G.ReachPlus a.val b.val
  le_refl a := .refl
  le_trans _ _ _ hab hbc := hab.trans hbc
  le_antisymm a b hab hba := by
    ext
    rcases Relation.reflTransGen_iff_eq_or_transGen.mp hab with hEq | hPlus
    · exact hEq.symm
    · exact absurd hba (hDAG.not_reach_rev hPlus)
  lt_iff_le_not_ge a b := by
    constructor
    · intro hPlus
      exact ⟨hPlus.toReach, hDAG.not_reach_rev hPlus⟩
    · rintro ⟨hab, hnot⟩
      rcases Relation.reflTransGen_iff_eq_or_transGen.mp hab with hEq | hPlus
      · rw [hEq] at hnot
        exact absurd .refl hnot
      · exact hPlus

@[simp]
theorem le_iff (a b : ReachPoset G hDAG) : a ≤ b ↔ G.Reach a.val b.val := Iff.rfl

@[simp]
theorem lt_iff (a b : ReachPoset G hDAG) : a < b ↔ G.ReachPlus a.val b.val := Iff.rfl

end ReachPoset

end Wkg29Law
