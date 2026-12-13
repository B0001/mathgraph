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

-- Check that the root module exports the one-step identities and report each axiom set.
#print axioms SqDriftFormal.Stochastic.unitaryPropagator_of_tripotent
#print axioms SqDriftFormal.Stochastic.inner_unitaryPropagator_of_tripotent
#print axioms SqDriftFormal.Stochastic.qdriftMean_offDiag_of_tripotent
#print axioms SqDriftFormal.Stochastic.qdriftChannel_offDiag_of_tripotent
#print axioms SqDriftFormal.Stochastic.qdriftChannel_offDiag_of_faithful

-- Check the single-mask circuit results exported by the root module.
#print axioms SqDriftFormal.Stochastic.Cascade.step_apply_basis
#print axioms SqDriftFormal.Stochastic.Cascade.amplitude_eq_sum_paths
#print axioms SqDriftFormal.Stochastic.Cascade.endpoint_eq_linearCombination
#print axioms SqDriftFormal.Stochastic.Cascade.endpoint_injective
#print axioms SqDriftFormal.Stochastic.Cascade.amplitude_norm_sq_eq_cascadeWeight
