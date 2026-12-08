module

public import Wkg29Law.Main

/-!
# Compile-Time `#print axioms` Verification

Enforces via `#guard_msgs` on every `lake build` that all main theorems of
`Wkg29Law` depend only on Lean's three standard axioms (`propext`,
`Classical.choice`, `Quot.sound`) and never on `sorryAx` or any custom axiom.
-/

@[expose] public section

/--
info: 'Wkg29Law.law_b_shortcut_rank_and_invariance' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.law_b_shortcut_rank_and_invariance

/--
info: 'Wkg29Law.law_c_transitive_closure_order_complex' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.law_c_transitive_closure_order_complex

/--
info: 'Wkg29Law.family_a_unbounded_decrease' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.family_a_unbounded_decrease

/--
info: 'Wkg29Law.Digraph.newGens_eq_localNewGens' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.newGens_eq_localNewGens

/--
info: 'Wkg29Law.Digraph.B_insertEdge_eq_sup_span_newGens' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.B_insertEdge_eq_sup_span_newGens

/--
info: 'Wkg29Law.Digraph.transitiveClosureQuotientEquivOrderH1' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.transitiveClosureQuotientEquivOrderH1

/--
info: 'Wkg29Law.Digraph.q_eq_glmyBeta1' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.q_eq_glmyBeta1

/--
info: 'Wkg29Law.Digraph.reach_insertEdge_iff' does not depend on any axioms
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.reach_insertEdge_iff
