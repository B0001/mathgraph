/- Imports and requested names are filled by `witness_axioms`. -/
IMPORTS
import Lean

open Lean Elab Command

set_option maxHeartbeats 0

def mathgraphWitnessNames : Std.HashSet String :=
  (#[NAMES] : Array String).foldl (init := {}) fun names name => names.insert name

def mathgraphDumpWitnessAxioms : CommandElabM Unit := do
  let env ← getEnv
  let output ← IO.FS.Handle.mk "witness_axioms.jsonl" IO.FS.Mode.write
  let mut written : Nat := 0
  for (name, info) in env.constants.toList do
    let fullName := name.toString
    unless mathgraphWitnessNames.contains fullName do continue
    let some modIdx := env.getModuleIdxFor? name | continue
    let moduleName := env.header.moduleNames[modIdx.toNat]!
    let axioms ← Lean.collectAxioms name
    let row := Json.mkObj [
      ("name", Json.str fullName),
      ("module", Json.str moduleName.toString),
      ("type_has_sorry", Json.bool info.type.hasSorry),
      ("value_has_sorry", Json.bool ((info.value? (allowOpaque := true)).any Expr.hasSorry)),
      ("axioms", Json.arr (axioms.map (Json.str ∘ Name.toString)))]
    output.putStrLn row.compress
    written := written + 1
  output.flush
  logInfo m!"wrote {written} witness axiom records"

run_cmd mathgraphDumpWitnessAxioms
