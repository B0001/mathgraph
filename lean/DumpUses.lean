/-
juw.24 / ehq: dump every project constant (auxiliary ones included) with its elaborated type, the
project constants its value uses, direct sorry flags, and SCC-memoized transitive axioms. The harness
replaces the IMPORTS and ROOTS placeholders; print options match juw.12's dumper. Pattern-matching
ConstantInfo directly and using an elab command with NameMap memoization keeps Lean v4.3 through
v4.36 compatible.

    {"name", "module", "kind", "type", "uses", "type_has_sorry", "value_has_sorry", "axioms"}
-/
IMPORTS
import Lean

open Lean Elab Command Meta

set_option maxHeartbeats 0

def projectRoots : List String := ROOTS

def projectModule? (env : Environment) (n : Name) : Option Name := do
  let idx ← env.getModuleIdxFor? n
  let m := env.header.moduleNames[idx.toNat]!
  if projectRoots.contains m.getRoot.toString then some m else none

def constantValue? : ConstantInfo → Option Expr
  | .thmInfo v => some v.value
  | .defnInfo v => some v.value
  | .opaqueInfo v => some v.value
  | _ => none

def directDeps : ConstantInfo → Array Name
  | .axiomInfo v => v.type.getUsedConstants
  | .defnInfo v => v.type.getUsedConstants ++ v.value.getUsedConstants
  | .thmInfo v => v.type.getUsedConstants ++ v.value.getUsedConstants
  | .opaqueInfo v => v.type.getUsedConstants ++ v.value.getUsedConstants
  | .quotInfo v => v.type.getUsedConstants
  | .ctorInfo v => v.type.getUsedConstants
  | .recInfo v => v.type.getUsedConstants
  | .inductInfo v => v.type.getUsedConstants ++ v.ctors.toArray

def depsOf (env : Environment) (c : Name) : Array Name :=
  match env.find? c with
  | some info => directDeps info
  | none => #[]

/-- Axioms of `c` itself plus the memoized axioms of its direct dependencies. -/
def axiomsStep (env : Environment) (memo : NameMap (List Name)) (c : Name) : NameSet := Id.run do
  let mut acc : NameSet := {}
  if let some info := env.find? c then
    if let .axiomInfo _ := info then
      acc := acc.insert c
    for u in directDeps info do
      if let some sub := memo.find? u then
        for a in sub do
          acc := acc.insert a
  return acc

/-- Transitive axioms of `root`, memoized per strongly connected component of `directDeps`.
The dependency relation is not a DAG: an inductive lists its constructors and each constructor's
type mentions the inductive (mutual inductives and unsafe/partial definitions give longer cycles).
An iterative Tarjan traversal therefore writes memo entries only for completed SCCs, and every
member of an SCC receives the union of the SCC's own axioms and its completed successors'. -/
def collectAxiomsMemo (env : Environment) (memo0 : NameMap (List Name)) (root : Name) :
    List Name × NameMap (List Name) := Id.run do
  if let some res := memo0.find? root then
    return (res, memo0)
  let mut memo := memo0
  let mut index : NameMap Nat := {}
  let mut low : NameMap Nat := {}
  let mut onStack : NameSet := {}
  let mut sccStack : List Name := [root]
  let mut next : Nat := 1
  let mut frames : Array (Name × Array Name × Nat) := #[(root, depsOf env root, 0)]
  index := index.insert root 0
  low := low.insert root 0
  onStack := onStack.insert root
  while frames.size > 0 do
    let (c, deps, i) := frames[frames.size - 1]!
    if i < deps.size then
      frames := frames.pop.push (c, deps, i + 1)
      let u := deps[i]!
      -- Memo entries exist exactly for completed SCCs (from this or an earlier root).
      if memo.contains u then continue
      match index.find? u with
      | some iu =>
        if onStack.contains u then
          low := low.insert c (min ((low.find? c).getD 0) iu)
      | none =>
        index := index.insert u next
        low := low.insert u next
        next := next + 1
        onStack := onStack.insert u
        sccStack := u :: sccStack
        frames := frames.push (u, depsOf env u, 0)
    else
      frames := frames.pop
      let lc := (low.find? c).getD 0
      if frames.size > 0 then
        let (p, _, _) := frames[frames.size - 1]!
        low := low.insert p (min ((low.find? p).getD 0) lc)
      if lc == (index.find? c).getD 0 then
        let mut members : List Name := []
        let mut popping := true
        while popping do
          match sccStack with
          | [] => popping := false
          | m :: rest =>
            sccStack := rest
            onStack := onStack.erase m
            members := m :: members
            if m == c then
              popping := false
        -- Members have no memo entry yet, so each step only adds successors outside the SCC.
        let mut acc : NameSet := {}
        for m in members do
          for a in (axiomsStep env memo m).toList do
            acc := acc.insert a
        let accList := acc.toList
        for m in members do
          memo := memo.insert m accList
  return ((memo.find? root).getD [], memo)

/-- Unmemoized per-root reachability oracle over the same `directDeps` relation. -/
def collectAxiomsFresh (env : Environment) (root : Name) : NameSet := Id.run do
  let mut seen : NameSet := {}
  let mut acc : NameSet := {}
  let mut stack : List Name := [root]
  while !stack.isEmpty do
    let c := stack.head!
    stack := stack.tail!
    if seen.contains c then continue
    seen := seen.insert c
    if let some info := env.find? c then
      if let .axiomInfo _ := info then
        acc := acc.insert c
      for u in directDeps info do
        if !seen.contains u then
          stack := u :: stack
  return acc

def sortedNames (s : List Name) : Array String :=
  (s.map Name.toString).toArray.qsort (· < ·)

/-- Project constants additionally checked against `collectAxiomsFresh`: every inductive,
constructor and recursor, every constant with a direct `sorry`, and every 64th constant. -/
def oracleSample (info : ConstantInfo) (directSorry : Bool) (k : Nat) : Bool :=
  directSorry || k % 64 == 0 || match info with
    | .inductInfo _ => true
    | .ctorInfo _ => true
    | .recInfo _ => true
    | _ => false

def juw24Dump : CommandElabM Unit := liftTermElabM do
  let env ← getEnv
  let h ← IO.FS.Handle.mk "uses.jsonl" IO.FS.Mode.write
  let mut written : Nat := 0
  let mut axiomMemo : NameMap (List Name) := {}
  let mut fixpointChecked : Nat := 0
  let mut oracleChecked : Nat := 0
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
    let val? := constantValue? info
    let uses : List Json := match val? with
      | some v => (v.getUsedConstants.filter fun c => (projectModule? env c).isSome).toList.map
          fun c => Json.str c.toString
      | none => []
    let valHasSorry : Bool := match val? with
      | some v => v.hasSorry
      | none => false
    let (axs, memo1) := collectAxiomsMemo env axiomMemo name
    axiomMemo := memo1
    let sortedAxs := sortedNames axs
    -- Self-checks: the memo satisfies the closure equation at `name`, and sampled constants
    -- agree with an unmemoized traversal. Either failure aborts the dump.
    if sortedNames (axiomsStep env axiomMemo name).toList != sortedAxs then
      throwError "axiom memo violates closure equation at {name}"
    fixpointChecked := fixpointChecked + 1
    if oracleSample info (info.type.hasSorry || valHasSorry) written then
      let fresh := sortedNames (collectAxiomsFresh env name).toList
      if fresh != sortedAxs then
        throwError "axiom memo {sortedAxs} disagrees with per-root traversal {fresh} at {name}"
      oracleChecked := oracleChecked + 1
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
      ("uses", Json.arr uses.toArray),
      ("type_has_sorry", Json.bool info.type.hasSorry),
      ("value_has_sorry", Json.bool valHasSorry),
      ("axioms", Json.arr (sortedAxs.map Json.str))]
    h.putStrLn obj.compress
    written := written + 1
  h.flush
  logInfo m!"wrote {written} project constants to uses.jsonl"
  logInfo m!"axiom self-check: closure equation held at {fixpointChecked} constants, per-root traversal agreed at {oracleChecked} constants"

elab "run_juw24_dump" : command => juw24Dump

run_juw24_dump
