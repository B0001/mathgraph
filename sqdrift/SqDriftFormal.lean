module

public import SqDriftFormal.Algebra.Krylov
public import SqDriftFormal.Stochastic.QDrift
public import SqDriftFormal.Stochastic.CoherentFloor
public import SqDriftFormal.Stochastic.Tripotent
public import SqDriftFormal.Stochastic.Cascade
public import SqDriftFormal.Hybrid.ErrorBudget
public import SqDriftFormal.Hybrid.SqDriftKrylov
public import SqDriftFormal.Hybrid.DriftSplit
public import SqDriftFormal.Norms.SchattenDiamond

/-!
# SqDriftFormal Root Module

Re-exports all formalization layers for `mathgraph` semantic extraction:
- `SqDriftFormal.Algebra.Krylov`: Duhamel identity and Lanczos exponential error bounds.
- `SqDriftFormal.Stochastic.QDrift`: `PMF`-sampled qDRIFT channel and bounds under the stated norm hypotheses.
- `SqDriftFormal.Stochastic.TraceDistance`: Concrete trace-norm error via evolution of observables.
- `SqDriftFormal.Stochastic.CoherentFloor`: Coherent floor `𝒬^N ρ ⪰ Ū^N ρ Ū^N†` of averaged qDRIFT,
  Pauli first moment of the averaged step, and leakage out of a symmetry sector.
- `SqDriftFormal.Stochastic.Tripotent`: Tripotent rotations, one-step transition probabilities
  and amplitudes, and the faithful signed partial permutation case.
- `SqDriftFormal.Stochastic.Cascade`: Single-mask path expansion and cascade equality
  for masks linearly independent over GF(2).
- `SqDriftFormal.Hybrid.ErrorBudget`: One-time reference-state half-trace-distance bound and rational certificate.
- `SqDriftFormal.Hybrid.DriftSplit` proves Strang and drift-split trajectory bounds and sector invariance.
- `SqDriftFormal.Norms.SchattenDiamond`: Concrete Schatten-1 trace norm and stabilized diamond norm.
-/

-- Report transitive axiom dependencies for the main results.
#print axioms SqDriftFormal.Algebra.duhamel_hasDerivAt
#print axioms SqDriftFormal.Algebra.duhamel_krylov_identity
#print axioms SqDriftFormal.Algebra.lanczos_krylov_exp_error_bound
#print axioms SqDriftFormal.Stochastic.qdrift_single_step_bound
#print axioms SqDriftFormal.Stochastic.qdrift_n_step_telescoping
#print axioms SqDriftFormal.Stochastic.qdriftChannel_sub_conj_mean
#print axioms SqDriftFormal.Stochastic.coherent_floor
#print axioms SqDriftFormal.Stochastic.coverage_floor
#print axioms SqDriftFormal.Stochastic.unitaryPropagator_of_involution
#print axioms SqDriftFormal.Stochastic.qdriftMean_pauli
#print axioms SqDriftFormal.Stochastic.qdriftMean_pow_apply_of_fixed
#print axioms SqDriftFormal.Stochastic.trace_leakage_le
#print axioms SqDriftFormal.Stochastic.miss_prob_le
#print axioms SqDriftFormal.Hybrid.sqdrift_reference_state_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_certified_bound_rat
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_variance_master_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_asymmetric_cubic_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_trajectory_preregistered_bound
#print axioms SqDriftFormal.Hybrid.commutatorVariance_skewed_le
#print axioms SqDriftFormal.Hybrid.sqdrift_effective_variance_sample_complexity
#print axioms SqDriftFormal.Hybrid.sqdrift_sampling_tv_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_krylov_hybrid_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_krylov_aposteriori_variance_bound
#print axioms SqDriftFormal.Hybrid.strang_unitary_peano_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_trajectory_variance_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_asymmetric_cubic_bound
#print axioms SqDriftFormal.Hybrid.driftSplit_trace_leakage_eq_zero
#print axioms SqDriftFormal.Algebra.rayleigh_nested_optimal_prefix_bound
#print axioms SqDriftFormal.Norms.cptp_traceNorm_contractive
#print axioms SqDriftFormal.Norms.diamondNorm_comp_cptp_left
#print axioms SqDriftFormal.Norms.traceNorm_intervalIntegral_le
#print axioms SqDriftFormal.Norms.sum_norm_diag_le_traceNorm
