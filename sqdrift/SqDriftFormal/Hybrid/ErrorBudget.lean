module

public import SqDriftFormal.Stochastic.TraceDistance
public import Mathlib.Data.Rat.Cast.Order
public import Mathlib.Analysis.Complex.ExponentialBounds

/-!
# SqDRIFT reference-state error budget

At each Krylov sampling time, compare the averaged qDRIFT output with exact
evolution of the same normalized reference. The distance is half the Schatten
trace norm. Classical Lanczos propagation is treated separately in `Algebra.Krylov`.
-/

@[expose] public section

noncomputable section

open scoped BigOperators ComplexConjugate InnerProductSpace
open Complex ContinuousLinearMap Finset

namespace SqDriftFormal.Hybrid

open SqDriftFormal.Stochastic

variable {d : ℕ}

/-- Rank-1 pure-state density operator `|ψ⟩⟨ψ|` as a bounded operator on `Hilb d`. -/
def pureDensity (ψ : Hilb d) : Op d :=
  ContinuousLinearMap.smulRight (innerSL ℂ ψ) ψ

/-- **Lemma 1 (Pure-State Perturbation to Density Matrix Distance):**
For normalized states `‖ψ‖ = 1` and `‖φ‖ = 1` under any submultiplicative density norm `rhoNorm`
where `rhoNorm (rankOne ℂ u v) ≤ ‖u‖ * ‖v‖`, the density operator perturbation satisfies
`rhoNorm (|ψ⟩⟨ψ| - |φ⟩⟨φ|) ≤ 2 * ‖ψ - φ‖`. -/
theorem pureDensity_sub_norm_le
    (rhoNorm : Op d → ℝ)
    (h_tri : ∀ A B : Op d, rhoNorm (A + B) ≤ rhoNorm A + rhoNorm B)
    (h_rankOne : ∀ u v : Hilb d, rhoNorm (ContinuousLinearMap.smulRight (innerSL ℂ v) u) ≤ ‖u‖ * ‖v‖)
    (ψ φ : Hilb d) (hψ : ‖ψ‖ = 1) (hφ : ‖φ‖ = 1) :
    rhoNorm (pureDensity ψ - pureDensity φ) ≤ 2 * ‖ψ - φ‖ := by
  have h_decomp : pureDensity ψ - pureDensity φ =
      (innerSL ℂ ψ).smulRight (ψ - φ) + (innerSL ℂ (ψ - φ)).smulRight φ := by
    unfold pureDensity
    ext x
    simp [ContinuousLinearMap.smulRight_apply]
    ring
  rw [h_decomp]
  calc rhoNorm ((innerSL ℂ ψ).smulRight (ψ - φ) + (innerSL ℂ (ψ - φ)).smulRight φ)
    _ ≤ rhoNorm ((innerSL ℂ ψ).smulRight (ψ - φ)) +
        rhoNorm ((innerSL ℂ (ψ - φ)).smulRight φ) := h_tri _ _
    _ ≤ ‖ψ - φ‖ * ‖ψ‖ + ‖φ‖ * ‖ψ - φ‖ :=
        add_le_add (h_rankOne (ψ - φ) ψ) (h_rankOne φ (ψ - φ))
    _ = 2 * ‖ψ - φ‖ := by rw [hψ, hφ]; ring

/-- **Lemma 2 (Rational Exponential Upper Bound for `0 ≤ x < 1`):**
Bounds `Real.exp x ≤ (1 - x)⁻¹` in pure rational arithmetic so `certkit` avoids transcendental
evaluation when certifying `exp (2 * λ * t / N)`. -/
theorem exp_le_inv_one_sub_rat (q : ℚ) (hq_lt : q < 1) :
    Real.exp (q : ℝ) ≤ ((1 - q : ℚ)⁻¹ : ℚ) := by
  have h_pos : (0 : ℝ) < 1 - (q : ℝ) := by
    have : ((1 - q : ℚ) : ℝ) > 0 := by exact_mod_cast sub_pos.mpr hq_lt
    simpa using this
  have h_exp_neg : Real.exp (-(q : ℝ)) ≥ 1 - (q : ℝ) := by
    linarith [Real.add_one_le_exp (-(q : ℝ))]
  calc Real.exp (q : ℝ)
    _ = (Real.exp (-(q : ℝ)))⁻¹ := by rw [Real.exp_neg, inv_inv]
    _ ≤ (1 - (q : ℝ))⁻¹ := inv_anti₀ h_pos h_exp_neg
    _ = (((1 - q : ℚ)⁻¹ : ℚ) : ℝ) := by push_cast; rfl

/-- The half-trace-distance guarantee at any nonnegative Krylov sampling time. -/
def SqDriftReferenceStateBound : Prop :=
  ∀ {d L : ℕ} (h : Fin L → ℝ) (Hs : Fin L → Op d)
    (p : PMF (Fin L)) (lam t : ℝ) (N : ℕ) (ψ₀ : Hilb d),
    (∀ j, 0 ≤ h j) → (∀ j, IsSelfAdjoint (Hs j)) →
    (∀ j, ‖Hs j‖ ≤ 1) → lam = ∑ j, h j → 0 < lam →
    (∀ j, (p j).toReal = h j / lam) →
    0 ≤ t → 0 < N → ‖ψ₀‖ = 1 →
    let H : Op d := ∑ j, (h j : ℂ) • Hs j
    let ρ₀ := pureDensity ψ₀
    let Q := qdriftChannel p lam Hs (t / (N : ℝ))
    Norms.traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ))

/-- The averaged channel and exact evolution each start at the reference density. -/
theorem sqdrift_reference_state_bound : SqDriftReferenceStateBound := by
  intro d L h Hs p lam t N ψ₀ hh hsa hnorm hlam hlam_pos hp ht hN hψ
  have hρ : Norms.traceNorm (pureDensity ψ₀) ≤ 1 := by
    simpa only [pureDensity, hψ, one_mul] using Norms.traceNorm_rankOne_le ψ₀ ψ₀
  have hfull := qdrift_traceNorm_bound h Hs p lam t N (pureDensity ψ₀)
    hh hsa hnorm hlam hlam_pos hp ht hN hρ
  dsimp only
  refine (div_le_div_of_nonneg_right hfull (by norm_num : (0 : ℝ) ≤ 2)).trans_eq ?_
  ring

/-- Rational upper certificate for the reference-state half-trace-distance budget. -/
theorem sqdrift_certified_bound_rat
    (lam t : ℝ) (N : ℕ)
    (lam_q t_q bound_q : ℚ)
    (hlam_nonneg : 0 ≤ lam) (ht_nonneg : 0 ≤ t)
    (hN : 0 < N)
    (h_lam_le : lam ≤ (lam_q : ℝ))
    (h_t_le : t ≤ (t_q : ℝ))
    (h_step_small : (2 * lam_q * t_q / (N : ℚ)) < 1)
    (h_cert_check :
        (2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ)) * (1 - 2 * lam_q * t_q / (N : ℚ))⁻¹ ≤ bound_q) :
    (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) ≤
      (bound_q : ℝ) := by
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hlam_q_nonneg : (0 : ℝ) ≤ (lam_q : ℝ) := hlam_nonneg.trans h_lam_le
  have ht_q_nonneg : (0 : ℝ) ≤ (t_q : ℝ) := ht_nonneg.trans h_t_le
  set x_q : ℚ := 2 * lam_q * t_q / (N : ℚ)
  have hx_le : 2 * lam * t / (N : ℝ) ≤ (x_q : ℝ) := by
    dsimp [x_q]
    push_cast
    refine div_le_div_of_nonneg_right ?_ (le_of_lt hN_pos)
    have h_lt : lam * t ≤ (lam_q : ℝ) * (t_q : ℝ) :=
      mul_le_mul h_lam_le h_t_le ht_nonneg hlam_q_nonneg
    linarith
  have h_exp_bound : Real.exp (2 * lam * t / (N : ℝ)) ≤ (((1 - x_q : ℚ)⁻¹ : ℚ) : ℝ) :=
    (Real.exp_le_exp.mpr hx_le).trans (exp_le_inv_one_sub_rat x_q h_step_small)
  have h_prefactor :
      2 * lam ^ 2 * t ^ 2 / (N : ℝ) ≤ ((2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ) : ℚ) : ℝ) := by
    push_cast
    refine div_le_div_of_nonneg_right ?_ (le_of_lt hN_pos)
    have hlam2 : lam ^ 2 ≤ (lam_q : ℝ) ^ 2 := by nlinarith
    have ht2 : t ^ 2 ≤ (t_q : ℝ) ^ 2 := by nlinarith
    have hprod : lam ^ 2 * t ^ 2 ≤ (lam_q : ℝ) ^ 2 * (t_q : ℝ) ^ 2 :=
      mul_le_mul hlam2 ht2 (sq_nonneg t) (sq_nonneg (lam_q : ℝ))
    linarith
  have h_qdrift_rat :
      (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) ≤
        (((2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ)) * (1 - 2 * lam_q * t_q / (N : ℚ))⁻¹ : ℚ) : ℝ) := by
    calc (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ))
      _ ≤ ((2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ) : ℚ) : ℝ) * (((1 - x_q : ℚ)⁻¹ : ℚ) : ℝ) :=
          mul_le_mul h_prefactor h_exp_bound (Real.exp_pos _).le
            ((by positivity : 0 ≤ 2 * lam ^ 2 * t ^ 2 / (N : ℝ)).trans h_prefactor)
      _ = (((2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ)) * (1 - 2 * lam_q * t_q / (N : ℚ))⁻¹ : ℚ) : ℝ) := by
          dsimp [x_q]
          push_cast
          rfl
  exact h_qdrift_rat.trans (by exact_mod_cast h_cert_check)

end SqDriftFormal.Hybrid
