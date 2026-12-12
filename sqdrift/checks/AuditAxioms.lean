import SqDriftFormal

open Lean Elab Command in
elab "#audit_sqdrift" : command => do
  let allowed := #[``propext, ``Classical.choice, ``Quot.sound]
  let mut count : Nat := 0
  let mut violations := #[]
  for (decl, _) in (← getEnv).constants.toList do
    if (`SqDriftFormal).isPrefixOf decl && !decl.isInternal then
      count := count + 1
      let extra := (← liftCoreM (collectAxioms decl)).filter fun ax => !allowed.contains ax
      unless extra.isEmpty do
        violations := violations.push (decl, extra)
  if count == 0 then
    throwError "no SqDriftFormal declarations found"
  unless violations.isEmpty do
    throwError "nonstandard axioms: {violations.toList}"
  logInfo m!"{count} SqDriftFormal declarations, standard axioms only"

#audit_sqdrift
