import SqDriftFormal.Stochastic.CoherentFloor

/-!
# One qDRIFT step for tripotent generators

For a signed partial swap, the square projects onto the active basis states. The rotation
therefore acts as an involution's rotation on that subspace and fixes its complement.
For an orthogonal pair with zero transition under each square, the averaged channel
uses the second moment of the transition amplitudes and the averaged step uses the first.
-/

noncomputable section

open scoped InnerProductSpace InnerProduct
open Complex ContinuousLinearMap

namespace SqDriftFormal.Stochastic

open SqDriftFormal.Hybrid (pureDensity)

variable {d L : ℕ}

local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedAlgebra ℚ (Op d) := .restrictScalars ℚ ℂ _

/-- The exponential of a tripotent is quadratic in the generator. -/
theorem unitaryPropagator_of_tripotent (P : Op d) (hP : P * P * P = P) (s : ℝ) :
    unitaryPropagator P s =
      1 - (I * Real.sin s) • P - (1 - (Real.cos s : ℂ)) • (P * P) := by
  -- Extend P to an involution J by acting as the identity on its kernel.
  let Q := 1 - P * P
  let J := P + Q
  have hPQ : P * Q = 0 := by simp [Q, mul_sub, ← mul_assoc, hP]
  have hQP : Q * P = 0 := by simp [Q, sub_mul, hP]
  have hJ : J * J = 1 := by
    have hQQ : Q * Q = Q := by
      change Q * (1 - P * P) = Q
      rw [mul_sub, mul_one, ← mul_assoc, hQP, zero_mul, sub_zero]
    unfold J
    rw [add_mul, mul_add, mul_add, hPQ, hQP, hQQ, add_zero, zero_add]
    exact add_sub_cancel _ _
  have active : SemiconjBy (P * P) J P := by
    change P * P * (P + Q) = P * (P * P)
    rw [mul_add, mul_assoc P P Q, hPQ, mul_zero, add_zero, mul_assoc]
  have fixed : SemiconjBy Q (0 : Op d) P := by rw [SemiconjBy, mul_zero, hPQ]
  have h₁ : unitaryPropagator P s * (P * P) = P * P * unitaryPropagator J s :=
    (active.smul_right (-I * (s : ℂ))).exp_right.eq.symm
  have h₂ : unitaryPropagator P s * Q = Q := by
    simpa [unitaryPropagator] using (fixed.smul_right (-I * (s : ℂ))).exp_right.eq.symm
  calc
    unitaryPropagator P s = unitaryPropagator P s * (P * P) + unitaryPropagator P s * Q := by
      rw [← mul_add, show P * P + Q = 1 from add_sub_cancel _ _, mul_one]
    _ = _ := by
      rw [h₁, h₂, unitaryPropagator_of_involution J hJ, mul_sub, mul_smul_comm,
        mul_one, mul_smul_comm, active.eq, ← mul_assoc, hP, sub_smul, one_smul]
      unfold Q
      abel

/-- Only the linear term of the rotation contributes to this transition. -/
theorem inner_unitaryPropagator_of_tripotent (P : Op d) (hP : P * P * P = P) (s : ℝ)
    {ψ b : Hilb d} (horth : ⟪b, ψ⟫_ℂ = 0) (hsq : ⟪b, (P * P) ψ⟫_ℂ = 0) :
    ⟪b, unitaryPropagator P s ψ⟫_ℂ = -I * Real.sin s * ⟪b, P ψ⟫_ℂ := by
  rw [unitaryPropagator_of_tripotent P hP]
  simp only [sub_apply, smul_apply, show (1 : Op d) ψ = ψ from rfl, inner_sub_right,
    inner_smul_right, horth, hsq, mul_zero, sub_zero, zero_sub, neg_mul]

variable (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    (htri : ∀ j, Hs j * Hs j * Hs j = Hs j)
    {ψ b : Hilb d} (horth : ⟪b, ψ⟫_ℂ = 0) (hsq : ∀ j, ⟪b, (Hs j * Hs j) ψ⟫_ℂ = 0)

include htri horth hsq

/-- The mean step averages the complex amplitudes before taking any norms. -/
theorem qdriftMean_offDiag_of_tripotent :
    ⟪b, qdriftMean p lam Hs τ ψ⟫_ℂ =
      -I * Real.sin (lam * τ) * ∑ j, ((p j).toReal : ℂ) * ⟪b, Hs j ψ⟫_ℂ := by
  simp only [qdriftMean, sum_apply, inner_sum, smul_apply, inner_smul_right,
    inner_unitaryPropagator_of_tripotent _ (htri _) _ horth (hsq _), Finset.mul_sum]
  exact Finset.sum_congr rfl fun _ _ => mul_left_comm _ _ _

/-- The one-step channel averages squared magnitudes. The equality holds in ℂ. -/
theorem qdriftChannel_offDiag_of_tripotent :
    ⟪b, qdriftChannel p lam Hs τ (pureDensity ψ) b⟫_ℂ =
      ((Real.sin (lam * τ) ^ 2 * ∑ j, (p j).toReal * ‖⟪b, Hs j ψ⟫_ℂ‖ ^ 2 : ℝ) : ℂ) := by
  have hU (U : Op d) : ⟪b, unitaryChannel U (pureDensity ψ) b⟫_ℂ =
      ((‖⟪b, U ψ⟫_ℂ‖ ^ 2 : ℝ) : ℂ) := by
    change ⟪b, (U ∘L InnerProductSpace.rankOne ℂ ψ ψ ∘L U†) b⟫_ℂ = _
    simp only [comp_apply, InnerProductSpace.rankOne_apply, map_smul, inner_smul_right,
      adjoint_inner_right]
    rw [← inner_conj_symm, Complex.conj_mul', Complex.ofReal_pow]
  simp only [qdriftChannel, sum_apply, smul_apply, inner_sum, inner_smul_right, hU,
    inner_unitaryPropagator_of_tripotent _ (htri _) _ horth (hsq _), norm_mul, norm_neg,
    Complex.norm_I, one_mul, Complex.norm_real, Real.norm_eq_abs, mul_pow, sq_abs,
    Finset.mul_sum, Complex.ofReal_sum, Complex.ofReal_mul]
  exact Finset.sum_congr rfl fun _ _ => mul_left_comm _ _ _

/-- For signed partial permutations, a faithful transition comes from at most one term
and has unit magnitude when present. Its probability is proportional to the magnitude
of the Hamiltonian entry, with signs absorbed into the generators. -/
theorem qdriftChannel_offDiag_of_faithful (h : Fin L → ℝ) (hlam : 0 < lam)
    (hp : ∀ j, (p j).toReal = h j / lam)
    (hfaith : Set.Subsingleton {j | ⟪b, Hs j ψ⟫_ℂ ≠ 0})
    (hunit : ∀ j, ⟪b, Hs j ψ⟫_ℂ ≠ 0 → ‖⟪b, Hs j ψ⟫_ℂ‖ = 1) :
    ⟪b, qdriftChannel p lam Hs τ (pureDensity ψ) b⟫_ℂ =
      ((Real.sin (lam * τ) ^ 2 * (‖⟪b, (∑ j, (h j : ℂ) • Hs j) ψ⟫_ℂ‖ / lam) : ℝ) : ℂ) := by
  rw [qdriftChannel_offDiag_of_tripotent p lam Hs τ htri horth hsq]
  simp only [sum_apply, inner_sum, smul_apply, inner_smul_right]
  by_cases hex : ∃ j, ⟪b, Hs j ψ⟫_ℂ ≠ 0
  · obtain ⟨k, hk⟩ := hex
    have rest (j : Fin L) (hj : j ≠ k) : ⟪b, Hs j ψ⟫_ℂ = 0 :=
      by_contra fun hne => hj (hfaith hne hk)
    have hpos : 0 ≤ h k := by
      rw [← (eq_div_iff hlam.ne').mp (hp k)]
      exact mul_nonneg ENNReal.toReal_nonneg hlam.le
    rw [Finset.sum_eq_single_of_mem k (Finset.mem_univ k) (fun j _ hj => by simp [rest j hj]),
      Finset.sum_eq_single_of_mem k (Finset.mem_univ k) (fun j _ hj => by simp [rest j hj])]
    simp [hunit k hk, hp, abs_of_nonneg hpos]
  · push Not at hex
    simp [hex]

end SqDriftFormal.Stochastic
