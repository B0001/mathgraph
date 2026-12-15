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

set_option synthInstance.maxSize 256
set_option synthInstance.maxHeartbeats 100000
set_option maxHeartbeats 400000
set_option backward.isDefEq.respectTransparency false

noncomputable section Witness

open SqDriftFormal.Stochastic (qdriftChannel exactChannel unitaryChannel commutatorVariance liouvillian)

local instance : NormedRing (SqDriftFormal.Stochastic.Op d) := inferInstance
local instance : NormedAlgebra ℂ (SqDriftFormal.Stochastic.Op d) := inferInstance
local instance : NormedRing (SqDriftFormal.Stochastic.SuperOp d) := inferInstance
local instance : NormedAlgebra ℂ (SqDriftFormal.Stochastic.SuperOp d) := inferInstance

/-- Satisfiability / non-vacuity witness for `sqdrift_trajectory_variance_master_bound`
for arbitrary Hilbert-space dimension `d` and circuit depth `N > 0`
(`L = 1`, `Hs 0 = 0`, `h 0 = 1`, `t = 1`, `ρ₀ = 0`). -/
example (N : ℕ) (hN : 0 < N) :
    let p : PMF (Fin 1) := ⟨fun _ => 1, by simp⟩
    let Hs : Fin 1 → SqDriftFormal.Stochastic.Op d := fun _ => 0
    let h : Fin 1 → ℝ := fun _ => 1
    let H : SqDriftFormal.Stochastic.Op d := ∑ j : Fin 1, (h j : ℂ) • Hs j
    let Q : SqDriftFormal.Stochastic.SuperOp d := qdriftChannel p 1 Hs (1 / (N : ℝ))
    traceNorm ((Q ^ N) (0 : SqDriftFormal.Stochastic.Op d) -
      exactChannel H 1 (0 : SqDriftFormal.Stochastic.Op d)) / 2 ≤ 0 := by
  intro p Hs h H Q
  have h_bound :
      traceNorm ((Q ^ N) (0 : SqDriftFormal.Stochastic.Op d) -
          exactChannel H 1 (0 : SqDriftFormal.Stochastic.Op d)) / 2 ≤
        ((1 / (N : ℝ)) ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p 1 Hs H
            (exactChannel H ((r : ℝ) * (1 / (N : ℝ))) (0 : SqDriftFormal.Stochastic.Op d))) +
        ((1 / (N : ℝ)) ^ 3 / 12) * ∑ r ∈ Finset.range N,
          (traceNorm (liouvillian H (liouvillian H (liouvillian H
              (exactChannel H ((r : ℝ) * (1 / (N : ℝ))) (0 : SqDriftFormal.Stochastic.Op d))))) +
            ∑ j : Fin 1, (p j).toReal *
              traceNorm (liouvillian ((1 : ℂ) • Hs j)
                (liouvillian ((1 : ℂ) • Hs j)
                  (liouvillian ((1 : ℂ) • Hs j)
                    (exactChannel H ((r : ℝ) * (1 / (N : ℝ))) (0 : SqDriftFormal.Stochastic.Op d)))))) :=
    SqDriftFormal.Hybrid.sqdrift_trajectory_variance_master_bound
      h Hs p (fun _ => ContinuousLinearMap.adjoint.map_zero) 1 1 N (0 : SqDriftFormal.Stochastic.Op d)
      zero_lt_one zero_le_one hN (fun _ => by change (1 : ENNReal).toReal = 1 / 1; simp)
  refine h_bound.trans_eq ?_
  have h0 : ∀ s : ℝ, exactChannel H s (0 : SqDriftFormal.Stochastic.Op d) = 0 := fun s => by
    simp [exactChannel, unitaryChannel]
  simp [h0, commutatorVariance, liouvillian]

end Witness

noncomputable section DriftSplitWitness

open SqDriftFormal.Hybrid
open SqDriftFormal.Stochastic (unitaryPropagator exactChannel)

private def ket : Hilb 2 := EuclideanSpace.single 0 1
private theorem ket_norm : ‖ket‖ = 1 := by simp [ket]
private def pointMass : PMF (Fin 1) := ⟨fun _ => 1, by simp⟩
private theorem weight (j : Fin 1) : (pointMass j).toReal = 1 / 1 := by
  change (1 : ENNReal).toReal = 1 / 1
  simp

-- Identical generators make both Peano terms vanish.
example : ‖strangUnitary (1 : Op 2) 1 1 - unitaryPropagator (1 + 1) 1‖ ≤ 0 := by
  simpa [Ring.lie_def] using strang_unitary_peano_bound (1 : Op 2) 1
    (IsSelfAdjoint.one (Op 2)) (IsSelfAdjoint.one (Op 2)) 1 zero_le_one

-- Positive time, arbitrary positive depth and a normalized two-level input.
example (N : ℕ) (hN : 0 < N) :
    let Q := driftSplitChannel (1 : Op 2) pointMass 1 (fun _ => 0) (1 / N)
    let err := traceNorm ((Q ^ N) (pureDensity ket) - exactChannel 1 1 (pureDensity ket)) / 2
    err ≤ 0 ∧ err ≤ (2 / 3 : ℝ) / (N : ℝ) ^ 2 := by
  have hsa : ∀ _ : Fin 1, IsSelfAdjoint (0 : Op 2) := fun _ => IsSelfAdjoint.zero (Op 2)
  have hm := driftSplit_trajectory_variance_bound 1 (IsSelfAdjoint.one (Op 2))
    (fun _ => 1) (fun _ => 0) pointMass hsa 1 1 N ket ket_norm
    zero_lt_one zero_le_one hN weight
  have hc := driftSplit_asymmetric_cubic_bound 1 (IsSelfAdjoint.one (Op 2))
    (fun _ => 1) (fun _ => 0) pointMass hsa (fun _ => by simp) 1 1 N ket ket_norm
    zero_lt_one zero_le_one hN weight
  constructor
  · simpa [strangCost, Ring.lie_def, SqDriftFormal.Stochastic.commutatorVariance,
      qdriftCubic, SqDriftFormal.Stochastic.liouvillian] using hm
  · simpa [strangCost, Ring.lie_def, SqDriftFormal.Stochastic.commutatorVariance,
      SqDriftFormal.Stochastic.liouvillian] using hc

-- A proper rank-one sector in dimension two, with nonzero sampled generator.
example (N : ℕ) :
    LinearMap.trace ℂ (Hilb 2) ((1 - pureDensity ket) *
      (driftSplitChannel 1 pointMass 1 (fun _ => 1) 1 ^ N) (pureDensity ket) : Op 2) = 0 := by
  apply driftSplit_trace_leakage_eq_zero _ _ _ _ _ (Commute.one_right _)
    (fun _ => Commute.one_right _)
  change ⟪ket, ket⟫_ℂ • ket = ket
  simp [inner_self_eq_norm_sq_to_K, ket_norm]

end DriftSplitWitness
