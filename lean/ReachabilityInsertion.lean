import Init

/-!
The reachability identity used to measure the effect of a certified blueprint
edge. Vertices and the original relation are arbitrary. Reach is reflexive,
so a zero-length path correctly supplies either endpoint of the inserted edge.
-/

namespace Mathgraph

universe w
variable {V : Type w}

inductive Reach (R : V → V → Prop) (a : V) : V → Prop where
  | refl : Reach R a a
  | tail {b c : V} : Reach R a b → R b c → Reach R a c

theorem Reach.mono {R S : V → V → Prop} (hRS : ∀ ⦃a b⦄, R a b → S a b)
    {a b : V} (path : Reach R a b) : Reach S a b := by
  induction path with
  | refl => exact .refl
  | tail _ edge ih => exact ih.tail (hRS edge)

theorem Reach.trans {R : V → V → Prop} {a b c : V}
    (first : Reach R a b) (second : Reach R b c) : Reach R a c := by
  induction second with
  | refl => exact first
  | tail _ edge ih => exact ih.tail edge

def insertEdge (R : V → V → Prop) (u v : V) (a b : V) : Prop :=
  R a b ∨ (a = u ∧ b = v)

/-- Every new reachable pair uses a prefix to `u` and a suffix from `v` in `R`. -/
theorem reach_insert_iff (R : V → V → Prop) (u v a b : V) :
    Reach (insertEdge R u v) a b ↔ Reach R a b ∨ (Reach R a u ∧ Reach R v b) := by
  constructor
  · intro path
    induction path with
    | refl => exact .inl .refl
    | tail _ edge ih =>
      rcases edge with oldEdge | ⟨rfl, rfl⟩
      · rcases ih with oldPath | ⟨toStart, suffix⟩
        · exact .inl (oldPath.tail oldEdge)
        · exact .inr ⟨toStart, suffix.tail oldEdge⟩
      · rcases ih with toStart | ⟨toStart, _⟩ <;> exact .inr ⟨toStart, .refl⟩
  · rintro (oldPath | ⟨toStart, suffix⟩)
    · exact oldPath.mono (fun _ _ edge => .inl edge)
    · have up : Reach (insertEdge R u v) a u := toStart.mono (fun _ _ edge => .inl edge)
      have down : Reach (insertEdge R u v) v b := suffix.mono (fun _ _ edge => .inl edge)
      exact (up.tail (.inr ⟨rfl, rfl⟩)).trans down

/-- A nonempty closed directed walk exists exactly when there is a cycle. -/
def HasCycle (R : V → V → Prop) : Prop :=
  ∃ a b, R a b ∧ Reach R b a

/-- A new edge creates a cycle exactly when its endpoint already reaches its start. -/
theorem cycle_insert_iff (R : V → V → Prop) (u v : V) :
    HasCycle (insertEdge R u v) ↔ HasCycle R ∨ Reach R v u := by
  constructor
  · rintro ⟨a, b, first, rest⟩
    rcases first with oldEdge | ⟨rfl, rfl⟩
    · rcases (reach_insert_iff R u v b a).mp rest with oldPath | ⟨toStart, suffix⟩
      · exact .inl ⟨a, b, oldEdge, oldPath⟩
      · exact .inr ((suffix.tail oldEdge).trans toStart)
    · rcases (reach_insert_iff R _ _ _ _).mp rest with oldPath | ⟨toStart, _⟩
      · exact .inr oldPath
      · exact .inr toStart
  · rintro (⟨a, b, first, rest⟩ | reversePath)
    · exact ⟨a, b, .inl first, rest.mono (fun _ _ edge => .inl edge)⟩
    · exact ⟨u, v, .inr ⟨rfl, rfl⟩, reversePath.mono (fun _ _ edge => .inl edge)⟩

end Mathgraph
