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

-- Check the PRX trajectory commutator-variance and hybrid Krylov theorems.
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_variance_master_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_asymmetric_cubic_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_preregistered_bound
#print axioms SqDriftFormal.Hybrid.commutatorVariance_skewed_le
#print axioms SqDriftFormal.Hybrid.sqdrift_effective_variance_sample_complexity
#print axioms SqDriftFormal.Hybrid.sqdrift_sampling_tv_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_krylov_hybrid_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_krylov_aposteriori_variance_bound
#print axioms SqDriftFormal.Algebra.rayleigh_nested_optimal_prefix_bound

-- Symmetric deterministic drift and residual sampling.
#print axioms SqDriftFormal.Hybrid.strang_unitary_peano_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_trajectory_variance_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_asymmetric_cubic_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_trace_leakage_eq_zero
