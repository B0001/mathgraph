import SqDriftFormal.Algebra.Krylov
import SqDriftFormal.Stochastic.QDrift
import SqDriftFormal.Hybrid.ErrorBudget
import SqDriftFormal.Norms.SchattenDiamond

/-!
# SqDriftFormal Root Module

Re-exports all formalization layers for `mathgraph` semantic extraction:
- `SqDriftFormal.Algebra.Krylov`: Duhamel identity and Lanczos exponential error bounds.
- `SqDriftFormal.Stochastic.QDrift`: `PMF`-sampled qDRIFT channel and bounds under the stated norm hypotheses.
- `SqDriftFormal.Stochastic.TraceDistance`: Concrete trace-norm error via evolution of observables.
- `SqDriftFormal.Hybrid.ErrorBudget`: One-time reference-state half-trace-distance bound and rational certificate.
- `SqDriftFormal.Norms.SchattenDiamond`: Concrete Schatten-1 trace norm and stabilized diamond norm.
-/

-- Report transitive axiom dependencies for the main results.
#print axioms SqDriftFormal.Algebra.duhamel_hasDerivAt
#print axioms SqDriftFormal.Algebra.duhamel_krylov_identity
#print axioms SqDriftFormal.Algebra.lanczos_krylov_exp_error_bound
#print axioms SqDriftFormal.Stochastic.qdrift_single_step_bound
#print axioms SqDriftFormal.Stochastic.qdrift_n_step_telescoping
#print axioms SqDriftFormal.Hybrid.sqdrift_reference_state_bound
#print axioms SqDriftFormal.Hybrid.sqdrift_certified_bound_rat
#print axioms SqDriftFormal.Norms.cptp_traceNorm_contractive
#print axioms SqDriftFormal.Norms.diamondNorm_comp_cptp_left
