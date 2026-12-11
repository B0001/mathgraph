import SqDriftFormal.Algebra.Krylov
import SqDriftFormal.Stochastic.QDrift
import Mathlib.Data.Rat.Cast.Order
import Mathlib.Analysis.Complex.ExponentialBounds

/-!
# Conditional Hybrid SqDRIFT Error Budget

The hybrid and rational bounds assume contractivity under composition with every
superoperator. Composing on the left with zero and with twice the identity, then
using homogeneity, forces `dNorm Φ = 0` for every `Φ`. A nonzero diamond norm
therefore cannot instantiate these bounds. The channel-restricted hypotheses
and concrete norm instantiation are tracked in mathgraph-8mlv.

Combines:
1. `SqDriftFormal.Algebra.lanczos_krylov_exp_error_bound` (deterministic Krylov subspace
   truncation bound `‖U(t) ψ₀ - Vₘ Uₘ(t) e₁‖ ≤ t * βₘ * M`).
2. `SqDriftFormal.Stochastic.qdrift_single_step_bound` and `qdrift_n_step_telescoping`
   (stochastic randomized compilation diamond-norm bound across `N` steps of step size `τ = t / N`).
3. A computable rational-arithmetic upper bound (`sqdrift_certified_bound_rat`)
   using `Real.exp x ≤ (1 - x)⁻¹` (for `x < 1`) so Rust `certkit` can verify certificates
   over exact rationals `ℚ`.

Compiles with zero `sorry`s against Mathlib 4.
-/

noncomputable section

open scoped BigOperators ComplexConjugate InnerProductSpace
open Complex ContinuousLinearMap Finset

namespace SqDriftFormal.Hybrid

open SqDriftFormal.Algebra (KrylovSpace reducedPropagator unitaryPropagator_norm_apply lanczos_krylov_exp_error_bound)
open SqDriftFormal.Stochastic

variable {d m L : ℕ}

/-- Rank-1 pure-state density operator `|ψ⟩⟨ψ|` as a bounded operator on `Hilb d`. -/
def pureDensity (ψ : Hilb d) : Op d :=
  InnerProductSpace.rankOne ℂ ψ ψ

/-- **Lemma 1 (Pure-State Perturbation to Density Matrix Distance):**
For normalized states `‖ψ‖ = 1` and `‖φ‖ = 1` under any submultiplicative density norm `rhoNorm`
where `rhoNorm (rankOne ℂ u v) ≤ ‖u‖ * ‖v‖`, the density operator perturbation satisfies
`rhoNorm (|ψ⟩⟨ψ| - |φ⟩⟨φ|) ≤ 2 * ‖ψ - φ‖`. -/
theorem pureDensity_sub_norm_le
    (rhoNorm : Op d → ℝ)
    (h_tri : ∀ A B : Op d, rhoNorm (A + B) ≤ rhoNorm A + rhoNorm B)
    (h_rankOne : ∀ u v : Hilb d, rhoNorm (InnerProductSpace.rankOne ℂ u v) ≤ ‖u‖ * ‖v‖)
    (ψ φ : Hilb d) (hψ : ‖ψ‖ = 1) (hφ : ‖φ‖ = 1) :
    rhoNorm (pureDensity ψ - pureDensity φ) ≤ 2 * ‖ψ - φ‖ := by
  have h_decomp : pureDensity ψ - pureDensity φ =
      InnerProductSpace.rankOne ℂ (ψ - φ) ψ + InnerProductSpace.rankOne ℂ φ (ψ - φ) := by
    unfold pureDensity
    ext x
    simp [InnerProductSpace.rankOne_apply]
  rw [h_decomp]
  calc rhoNorm (InnerProductSpace.rankOne ℂ (ψ - φ) ψ + InnerProductSpace.rankOne ℂ φ (ψ - φ))
    _ ≤ rhoNorm (InnerProductSpace.rankOne ℂ (ψ - φ) ψ) +
        rhoNorm (InnerProductSpace.rankOne ℂ φ (ψ - φ)) := h_tri _ _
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

/-- **Theorem 3 (Combined Continuous Hybrid SqDRIFT Error Bound):**
Splits total simulation error between the exact state `|ψ_exact(t)⟩⟨ψ_exact(t)|` and the
Krylov-projected `N`-step qDRIFT channel `𝒰_{t/N}^N(|ψ_krylov(t)⟩⟨ψ_krylov(t)|)` into:
  `(1)` Deterministic Krylov subspace projection error `2 * t * βₘ * M`
  `(2)` Stochastic `N`-step randomized compilation error `(2 * λ^2 * t^2 / N) * exp (2 * λ * t / N)`
via triangle inequality and CPTP trace-norm contractivity (`h_cptp_contractive`). -/
theorem sqdrift_hybrid_error_bound
    (rhoNorm : Op d → ℝ)
    (dNorm : SuperOp d → ℝ)
    (h_rho_tri : ∀ A B : Op d, rhoNorm (A + B) ≤ rhoNorm A + rhoNorm B)
    (h_rankOne : ∀ u v : Hilb d, rhoNorm (InnerProductSpace.rankOne ℂ u v) ≤ ‖u‖ * ‖v‖)
    (h_d_zero : dNorm 0 = 0)
    (h_d_tri : ∀ Φ Ψ : SuperOp d, dNorm (Φ + Ψ) ≤ dNorm Φ + dNorm Ψ)
    (h_d_neg : ∀ Φ : SuperOp d, dNorm (-Φ) = dNorm Φ)
    (h_d_smul : ∀ (c : ℂ) (Φ : SuperOp d), dNorm (c • Φ) = ‖c‖ * dNorm Φ)
    (h_d_sum : ∀ (s : Finset (Fin L)) (F : Fin L → SuperOp d),
      dNorm (∑ j ∈ s, F j) ≤ ∑ j ∈ s, dNorm (F j))
    (h_comp_left : ∀ (Φ Ψ₁ Ψ₂ : SuperOp d), dNorm (Φ.comp (Ψ₁ - Ψ₂)) ≤ dNorm (Ψ₁ - Ψ₂))
    (h_comp_right : ∀ (Φ₁ Φ₂ Ψ : SuperOp d), dNorm ((Φ₁ - Φ₂).comp Ψ) ≤ dNorm (Φ₁ - Φ₂))
    (h_exp_rem : ∀ (A : Op d), IsSelfAdjoint A → ∀ τ : ℝ, 0 ≤ τ →
      dNorm (exactChannel A τ - (1 + (τ : ℂ) • liouvillian A)) ≤
        1 * (‖A‖ * τ) ^ 2 * Real.exp (2 * ‖A‖ * τ))
    (h_diamond_apply : ∀ (Φ : SuperOp d) (ρ : Op d), rhoNorm ρ ≤ 1 → rhoNorm (Φ ρ) ≤ dNorm Φ)
    (h_cptp_contractive : ∀ (Φ : SuperOp d) (A : Op d), rhoNorm (Φ A) ≤ rhoNorm A)
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hh_nonneg : ∀ j : Fin L, 0 ≤ h j)
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam t : ℝ) (N : ℕ)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hlam_eq : lam = ∑ j : Fin L, h j)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (Hm : KrylovSpace m →L[ℂ] KrylovSpace m)
    (Vm : KrylovSpace m →L[ℂ] Hilb d)
    (ψ₀ rₘ : Hilb d) (e₁ eₘ : KrylovSpace m)
    (βₘ M : ℝ)
    (hψ₀_norm : ‖ψ₀‖ = 1)
    (h_krylov_norm : ‖Vm (reducedPropagator Hm t e₁)‖ = 1)
    (hβ : ‖rₘ‖ = βₘ)
    (h_init : Vm e₁ = ψ₀)
    (h_arnoldi : ∀ y : KrylovSpace m,
      ((∑ j : Fin L, (h j : ℂ) • Hs j).comp Vm - Vm.comp Hm) y = ⟪eₘ, y⟫_ℂ • rₘ)
    (h_tail_bound : ∀ s ∈ Set.Icc (0 : ℝ) t, ‖⟪eₘ, reducedPropagator Hm s e₁⟫_ℂ‖ ≤ M)
    (h_rho_init : rhoNorm (pureDensity (unitaryPropagator (∑ j : Fin L, (h j : ℂ) • Hs j) t ψ₀)) ≤ 1) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let ψ_exact := unitaryPropagator H t ψ₀
    let ψ_krylov := Vm (reducedPropagator Hm t e₁)
    let ℰ_step := exactChannel H τ
    let 𝒰_step := qdriftChannel p lam Hs τ
    rhoNorm ((ℰ_step ^ N) (pureDensity ψ_exact) - (𝒰_step ^ N) (pureDensity ψ_krylov)) ≤
      2 * (t * (βₘ * M)) + (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) := by
  intro H τ ψ_exact ψ_krylov ℰ_step 𝒰_step
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hτ_nonneg : 0 ≤ τ := div_nonneg ht (le_of_lt hN_pos)
  have hH_sa : IsSelfAdjoint H := by
    change IsSelfAdjoint (∑ j : Fin L, (h j : ℂ) • Hs j)
    refine isSelfAdjoint_sum (Finset.univ : Finset (Fin L)) (x := fun j => (h j : ℂ) • Hs j) fun j _ => ?_
    rw [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have h_split :
      (ℰ_step ^ N) (pureDensity ψ_exact) - (𝒰_step ^ N) (pureDensity ψ_krylov) =
        (ℰ_step ^ N - 𝒰_step ^ N) (pureDensity ψ_exact) +
          (𝒰_step ^ N) (pureDensity ψ_exact - pureDensity ψ_krylov) := by
    simp [sub_eq_add_neg]
  rw [h_split]
  refine (h_rho_tri _ _).trans ?_
  have h_step_bound : dNorm (ℰ_step - 𝒰_step) ≤ 2 * lam ^ 2 * τ ^ 2 * Real.exp (2 * lam * τ) :=
    qdrift_single_step_bound dNorm h_d_tri h_d_neg h_d_smul h_d_sum h_exp_rem
      h Hs p hh_nonneg hHs_sa hHs_norm lam τ hlam_pos hτ_nonneg hlam_eq hp
  have h_n_bound : dNorm (ℰ_step ^ N - 𝒰_step ^ N) ≤
      (N : ℝ) * (2 * lam ^ 2 * τ ^ 2 * Real.exp (2 * lam * τ)) :=
    qdrift_n_step_telescoping dNorm h_d_zero h_d_tri h_comp_left h_comp_right
      ℰ_step 𝒰_step _ h_step_bound N
  have h_term1 :
      rhoNorm ((ℰ_step ^ N - 𝒰_step ^ N) (pureDensity ψ_exact)) ≤
        (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) := by
    refine (h_diamond_apply _ _ h_rho_init).trans (h_n_bound.trans ?_)
    have h_alg : (N : ℝ) * (2 * lam ^ 2 * (t / (N : ℝ)) ^ 2 * Real.exp (2 * lam * (t / (N : ℝ)))) =
        (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) := by
      have hN_ne : (N : ℝ) ≠ 0 := ne_of_gt hN_pos
      field_simp [hN_ne]
    exact le_of_eq h_alg
  have h_ψ_exact_norm : ‖ψ_exact‖ = 1 := by
    exact (unitaryPropagator_norm_apply H hH_sa t ψ₀).trans hψ₀_norm
  have h_krylov_vec : ‖ψ_exact - ψ_krylov‖ ≤ t * (βₘ * M) :=
    lanczos_krylov_exp_error_bound H hH_sa Hm Vm ψ₀ rₘ e₁ eₘ βₘ M t ht hβ h_init h_arnoldi h_tail_bound
  have h_term2 :
      rhoNorm ((𝒰_step ^ N) (pureDensity ψ_exact - pureDensity ψ_krylov)) ≤ 2 * (t * (βₘ * M)) := by
    refine (h_cptp_contractive (𝒰_step ^ N) _).trans ?_
    refine (pureDensity_sub_norm_le rhoNorm h_rho_tri h_rankOne ψ_exact ψ_krylov h_ψ_exact_norm h_krylov_norm).trans ?_
    exact mul_le_mul_of_nonneg_left h_krylov_vec (by norm_num)
  linarith

/-- **Theorem 4 (Rational Certificate Bridge for Rust `certkit`):**
Given rational witness parameters `(lam_q, t_q, beta_q, M_q, bound_q : ℚ)` and step count `N : ℕ`
that upper-bound the real solver parameters and satisfy the decidable rational inequality:
  `2 * t_q * beta_q * M_q + (2 * lam_q^2 * t_q^2 / N) * (1 - 2 * lam_q * t_q / N)⁻¹ ≤ bound_q`
with `2 * lam_q * t_q / N < 1`, the continuous hybrid SqDRIFT error is certified to be
`≤ (bound_q : ℝ)`. -/
theorem sqdrift_certified_bound_rat
    (lam t βₘ M : ℝ) (N : ℕ)
    (lam_q t_q beta_q M_q bound_q : ℚ)
    (hlam_nonneg : 0 ≤ lam) (ht_nonneg : 0 ≤ t)
    (hβ_nonneg : 0 ≤ βₘ) (hM_nonneg : 0 ≤ M)
    (hN : 0 < N)
    (h_lam_le : lam ≤ (lam_q : ℝ))
    (h_t_le : t ≤ (t_q : ℝ))
    (h_beta_le : βₘ ≤ (beta_q : ℝ))
    (h_M_le : M ≤ (M_q : ℝ))
    (h_step_small : (2 * lam_q * t_q / (N : ℚ)) < 1)
    (h_cert_check :
      2 * t_q * beta_q * M_q +
        (2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ)) * (1 - 2 * lam_q * t_q / (N : ℚ))⁻¹ ≤ bound_q) :
    2 * (t * (βₘ * M)) + (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ)) ≤
      (bound_q : ℝ) := by
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hlam_q_nonneg : (0 : ℝ) ≤ (lam_q : ℝ) := hlam_nonneg.trans h_lam_le
  have ht_q_nonneg : (0 : ℝ) ≤ (t_q : ℝ) := ht_nonneg.trans h_t_le
  have hβ_q_nonneg : (0 : ℝ) ≤ (beta_q : ℝ) := hβ_nonneg.trans h_beta_le
  have hM_q_nonneg : (0 : ℝ) ≤ (M_q : ℝ) := hM_nonneg.trans h_M_le
  have h_krylov_rat : 2 * (t * (βₘ * M)) ≤ ((2 * t_q * beta_q * M_q : ℚ) : ℝ) := by
    push_cast
    have h1 : βₘ * M ≤ (beta_q : ℝ) * (M_q : ℝ) :=
      mul_le_mul h_beta_le h_M_le hM_nonneg hβ_q_nonneg
    have h2 : t * (βₘ * M) ≤ (t_q : ℝ) * ((beta_q : ℝ) * (M_q : ℝ)) :=
      mul_le_mul h_t_le h1 (mul_nonneg hβ_nonneg hM_nonneg) ht_q_nonneg
    linarith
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
  have h_cert_real :
      ((2 * t_q * beta_q * M_q +
          (2 * lam_q ^ 2 * t_q ^ 2 / (N : ℚ)) * (1 - 2 * lam_q * t_q / (N : ℚ))⁻¹ : ℚ) : ℝ) ≤
        (bound_q : ℝ) := by
    exact_mod_cast h_cert_check
  rw [Rat.cast_add] at h_cert_real
  exact (add_le_add h_krylov_rat h_qdrift_rat).trans h_cert_real

end SqDriftFormal.Hybrid
