module

public import Wkg24Bound.Main

/-!
# Compile-Time `#print axioms` Verification

Verifies via `#guard_msgs` that every top-level theorem of `Wkg24Bound` depends
only on Lean's three standard axioms (`propext`, `Classical.choice`, `Quot.sound`)
and never on `sorryAx` or any custom axiom.
-/

@[expose] public section

/--
info: 'Wkg24Bound.theorem_1_tightened_and_coarse_local_bounds' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.theorem_1_tightened_and_coarse_local_bounds

/--
info: 'Wkg24Bound.theorem_2_exact_plus_one_characterization' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.theorem_2_exact_plus_one_characterization

/--
info: 'Wkg24Bound.theorem_3_universal_order_bound' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.theorem_3_universal_order_bound

/--
info: 'Wkg24Bound.theorem_3_sharp_attainment_family' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.theorem_3_sharp_attainment_family

/--
info: 'Wkg24Bound.Digraph.beta1_eq_glmy' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.Digraph.beta1_eq_glmy

/--
info: 'Wkg24Bound.Digraph.B_insertEdge_eq_sup_span_genSet' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.Digraph.B_insertEdge_eq_sup_span_genSet

/--
info: 'Wkg24Bound.Attainment.path3DAG_delta_beta1' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg24Bound.Attainment.path3DAG_delta_beta1

/--
info: 'Wkg24Bound.Digraph.reach_insertEdge_iff' does not depend on any axioms
-/
#guard_msgs in
#print axioms Wkg24Bound.Digraph.reach_insertEdge_iff
