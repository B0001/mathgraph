module

import SqDriftFormal

/-! Compile-time checks against the pinned Lean and mathlib APIs. -/

open SqDriftFormal.Norms
open scoped Matrix InnerProductSpace ComplexOrder

variable {d : ℕ}

example (H : Op d) (t : ℝ) :
    SqDriftFormal.Algebra.unitaryPropagator H t = NormedSpace.exp ((-Complex.I * t) • H) := rfl

example (H : Op d) (t : ℝ) :
    SqDriftFormal.Stochastic.unitaryPropagator H t = NormedSpace.exp ((-Complex.I * t) • H) := rfl

example (u v x : Hilb d) :
    ContinuousLinearMap.smulRight (innerSL ℂ v) u x = ⟪v, x⟫_ℂ • u := rfl

example (M : Matrix (Fin d) (Fin d) ℂ) :
    traceNorm (ofMat M) =
      ∑ i, Real.sqrt ((Matrix.posSemidef_conjTranspose_mul_self M).isHermitian.eigenvalues i) := by
  simp [traceNorm]
