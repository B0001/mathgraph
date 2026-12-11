module

public import GlmyTuran.Mantel

/-!
# Compile-time `#print axioms` gate

Every `lake build` checks that the main theorems use only Lean's standard axioms.
-/

/--
info: 'GlmyTuran.mantel_dag' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms GlmyTuran.mantel_dag

/--
info: 'GlmyTuran.mantel_dag_maxDeg' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms GlmyTuran.mantel_dag_maxDeg

/--
info: 'Wkg29Law.Digraph.qNat_le_deleteVertex' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.qNat_le_deleteVertex

/--
info: 'Wkg29Law.Digraph.Z1_le_B_of_cone' depends on axioms: [propext, Classical.choice, Quot.sound]
-/
#guard_msgs in
#print axioms Wkg29Law.Digraph.Z1_le_B_of_cone
