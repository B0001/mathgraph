/-
juw.24: dump every project constant (auxiliary ones included) with its elaborated type and the
project constants its value uses. The harness replaces the IMPORTS and ROOTS placeholders; the
print options match juw.12's dumper. A named def keeps Lean <= v4.3 able to compile the loop.

    {"name", "module", "kind", "type", "uses": [project constants in the value]}
-/
IMPORTS
import Lean

open Lean Elab Command Meta

def projectRoots : List String := ROOTS

def projectModule? (env : Environment) (n : Name) : Option Name := do
  let idx ← env.getModuleIdxFor? n
  let m := env.header.moduleNames[idx.toNat]!
  if projectRoots.contains m.getRoot.toString then some m else none

def juw24Dump : CommandElabM Unit := liftTermElabM do
  let env ← getEnv
  let h ← IO.FS.Handle.mk "uses.jsonl" IO.FS.Mode.write
  let mut written : Nat := 0
  for (name, info) in env.constants.toList do
    let some modName := projectModule? env name | continue
    let typeStr ← try
        let fmt ← withOptions (fun o =>
            let o := o.set `format.width (10000 : Nat)
            let o := o.set `pp.unicode.fun true
            let o := o.set `pp.notation false
            o.set `pp.fullNames true) do
          ppExpr info.type
        pure ((toString fmt).replace "\n" " ")
      catch _ => pure ""
    -- Proof-bearing theorems and opaque declarations have values even though
    -- their bodies are unavailable to kernel reduction.
    let uses : List Json := match info.value? (allowOpaque := true) with
      | some v => (v.getUsedConstants.filter fun c => (projectModule? env c).isSome).toList.map
          fun c => Json.str c.toString
      | none => []
    let obj := Json.mkObj [
      ("name", Json.str name.toString),
      ("module", Json.str modName.toString),
      ("kind", Json.str (match info with
        | .thmInfo _ => "theorem"
        | .defnInfo _ => "def"
        | .axiomInfo _ => "axiom"
        | .inductInfo _ => "inductive"
        | .ctorInfo _ => "ctor"
        | .opaqueInfo _ => "opaque"
        | .recInfo _ => "rec"
        | .quotInfo _ => "quot")),
      ("type", Json.str typeStr),
      ("uses", Json.arr uses.toArray)]
    h.putStrLn obj.compress
    written := written + 1
  h.flush
  logInfo m!"wrote {written} project constants to uses.jsonl"

run_cmd juw24Dump
