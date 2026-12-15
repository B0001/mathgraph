module

public import SqDriftFormal.Stochastic.CoherentFloor

/-!
# PRX Trajectory Commutator-Variance & Hybrid SqDRIFT-Krylov Error Bounds

Formalizes:
1. State-dependent trajectory commutator-variance & third-order Liouvillian master bound
   (`sqdrift_trajectory_variance_master_bound`).
2. Asymmetric `‖H‖³ + λ³` (`sqdrift_trajectory_asymmetric_cubic_bound`) and preregistered
   `(4/3)(λt)³/N²` (`sqdrift_trajectory_preregistered_bound`) trajectory corollaries.
3. Dominant-term weight-skew cancellation (`commutatorVariance_skewed_le`) and effective
   variance sample-complexity depth bound (`sqdrift_effective_variance_sample_complexity`).
4. Born-rule computational-basis total-variation sampling bound (`sqdrift_sampling_tv_bound`).
5. Hybrid SqDRIFT-Krylov compression (`sqdrift_krylov_hybrid_bound`) and *a posteriori*
   reduced-propagator trajectory variance certificate (`sqdrift_krylov_aposteriori_variance_bound`).
-/

@[expose] public section

noncomputable section

open scoped BigOperators ComplexConjugate InnerProductSpace InnerProduct
open Complex ContinuousLinearMap Finset MeasureTheory intervalIntegral
open SqDriftFormal.Norms (toMat ofMat traceNorm traceNorm_nonneg traceNorm_smul traceNorm_neg
  traceNorm_add_le traceNorm_sub_le traceNorm_sum_le traceNorm_comp_le_left
  traceNorm_comp_le_right traceNorm_conj_le traceNorm_continuous
  traceNorm_intervalIntegral_le sum_norm_diag_le_traceNorm traceNorm_rankOne_le)
open SqDriftFormal.Stochastic

namespace SqDriftFormal.Hybrid

variable {d L m : ℕ}

set_option synthInstance.maxSize 256
set_option synthInstance.maxHeartbeats 100000
set_option maxHeartbeats 800000
set_option backward.isDefEq.respectTransparency false

local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedRing (SuperOp d) := inferInstance
local instance : NormedAlgebra ℂ (SuperOp d) := inferInstance
local instance : NormedAlgebra ℚ (SuperOp d) := .restrictScalars ℚ ℂ _
local instance : NormedAlgebra ℚ (Op d) := .restrictScalars ℚ ℂ _

/-- Schatten 1-norm bound for a single Liouvillian commutator application. -/
theorem liouvillian_traceNorm_le (A X : Op d) :
    traceNorm (liouvillian A X) ≤ 2 * ‖A‖ * traceNorm X := by
  change traceNorm ((-I : ℂ) • (A.comp X - X.comp A)) ≤ _
  rw [traceNorm_smul, norm_neg, Complex.norm_I, one_mul]
  calc traceNorm (A.comp X - X.comp A)
    _ ≤ traceNorm (A.comp X) + traceNorm (X.comp A) := traceNorm_sub_le _ _
    _ ≤ ‖A‖ * traceNorm X + traceNorm X * ‖A‖ :=
        add_le_add (traceNorm_comp_le_left A X) (traceNorm_comp_le_right X A)
    _ = 2 * ‖A‖ * traceNorm X := by ring

theorem liouvillian_sq_traceNorm_le (A X : Op d) :
    traceNorm (liouvillian A (liouvillian A X)) ≤ 4 * ‖A‖ ^ 2 * traceNorm X := by
  calc traceNorm (liouvillian A (liouvillian A X))
    _ ≤ 2 * ‖A‖ * traceNorm (liouvillian A X) := liouvillian_traceNorm_le A _
    _ ≤ 2 * ‖A‖ * (2 * ‖A‖ * traceNorm X) :=
        mul_le_mul_of_nonneg_left (liouvillian_traceNorm_le A X) (by positivity)
    _ = 4 * ‖A‖ ^ 2 * traceNorm X := by ring

theorem liouvillian_cube_traceNorm_le (A X : Op d) :
    traceNorm (liouvillian A (liouvillian A (liouvillian A X))) ≤
      8 * ‖A‖ ^ 3 * traceNorm X := by
  calc traceNorm (liouvillian A (liouvillian A (liouvillian A X)))
    _ ≤ 2 * ‖A‖ * traceNorm (liouvillian A (liouvillian A X)) := liouvillian_traceNorm_le A _
    _ ≤ 2 * ‖A‖ * (4 * ‖A‖ ^ 2 * traceNorm X) :=
        mul_le_mul_of_nonneg_left (liouvillian_sq_traceNorm_le A X) (by positivity)
    _ = 8 * ‖A‖ ^ 3 * traceNorm X := by ring

/-- Exact unitary conjugation contracts (and preserves) the Schatten 1-norm. -/
theorem exactChannel_traceNorm_le (A : Op d) (hA : IsSelfAdjoint A) (s : ℝ) (X : Op d) :
    traceNorm (exactChannel A s X) ≤ traceNorm X := by
  have hU : ‖unitaryPropagator A s‖ ≤ 1 := by
    apply opNorm_le_bound _ zero_le_one
    intro x
    rw [one_mul]
    exact (Algebra.unitaryPropagator_norm_apply A hA s x).le
  exact traceNorm_conj_le (unitaryPropagator A s) X hU

/-- Single-step averaged qDRIFT channel contracts the Schatten 1-norm. -/
theorem qdriftChannel_traceNorm_le
    (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d)
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j)) (τ : ℝ) (X : Op d) :
    traceNorm (qdriftChannel p lam Hs τ X) ≤ traceNorm X := by
  have hQ : qdriftChannel p lam Hs τ X =
      ∑ j : Fin L, ((p j).toReal : ℂ) • exactChannel (Hs j) (lam * τ) X := by
    simp [qdriftChannel, exactChannel, sum_apply, smul_apply]
  rw [hQ]
  refine (traceNorm_sum_le _ _).trans ?_
  calc ∑ j : Fin L, traceNorm (((p j).toReal : ℂ) • exactChannel (Hs j) (lam * τ) X)
    _ ≤ ∑ j : Fin L, (p j).toReal * traceNorm X := by
        refine Finset.sum_le_sum fun j _ => ?_
        rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
        exact mul_le_mul_of_nonneg_left
          (exactChannel_traceNorm_le (Hs j) (hHs_sa j) (lam * τ) X)
          ENNReal.toReal_nonneg
    _ = traceNorm X := by
        rw [← Finset.sum_mul, pmf_toReal_sum p, one_mul]

private theorem integral_half_sub_sq (τ : ℝ) :
    ∫ s in (0 : ℝ)..τ, (τ - s) ^ 2 / 2 = τ ^ 3 / 6 := by
  have h_deriv : ∀ s ∈ Set.uIcc (0 : ℝ) τ,
      HasDerivAt (fun u : ℝ => -((τ - u) ^ 3 / 6)) ((τ - s) ^ 2 / 2) s := by
    intro s _
    have hc : HasDerivAt (fun u : ℝ => τ - u) (-1 : ℝ) s :=
      (hasDerivAt_id s).const_sub τ
    convert ((hc.pow 3).div_const (6 : ℝ)).neg using 1
    ring
  have h_int : IntervalIntegrable (fun s : ℝ => (τ - s) ^ 2 / 2) volume 0 τ :=
    (by fun_prop : Continuous fun s : ℝ => (τ - s) ^ 2 / 2).intervalIntegrable 0 τ
  have h_ftc := integral_eq_sub_of_hasDerivAt h_deriv h_int
  linarith [show -((τ - τ) ^ 3 / 6) - -((τ - 0) ^ 3 / 6) = τ ^ 3 / 6 by ring]

private theorem traceNorm_third_order_integral_le
    (A : Op d) (hA : IsSelfAdjoint A) (τ : ℝ) (hτ : 0 ≤ τ) (σ : Op d) :
    traceNorm (∫ s in (0 : ℝ)..τ,
      ((((τ - s) ^ 2 / 2 : ℝ) : ℂ)) •
        exactChannel A s (liouvillian A (liouvillian A (liouvillian A σ)))) ≤
      (τ ^ 3 / 6) * traceNorm (liouvillian A (liouvillian A (liouvillian A σ))) := by
  let Y := liouvillian A (liouvillian A (liouvillian A σ))
  let F : ℝ → Op d := fun s => ((((τ - s) ^ 2 / 2 : ℝ) : ℂ)) • exactChannel A s Y
  have hF_cont : Continuous F :=
    (by fun_prop : Continuous fun s : ℝ => ((((τ - s) ^ 2 / 2 : ℝ) : ℂ))).smul
      (continuous_exactChannel_apply A hA Y)
  refine (traceNorm_intervalIntegral_le F hτ hF_cont.continuousOn).trans ?_
  have h_dom : IntervalIntegrable
      (fun s : ℝ => ((τ - s) ^ 2 / 2) * traceNorm Y) volume 0 τ :=
    (by fun_prop : Continuous fun s : ℝ => ((τ - s) ^ 2 / 2) * traceNorm Y).intervalIntegrable 0 τ
  have hF_tn : IntervalIntegrable (fun s : ℝ => traceNorm (F s)) volume 0 τ :=
    (traceNorm_continuous.comp hF_cont).intervalIntegrable 0 τ
  calc ∫ s in (0 : ℝ)..τ, traceNorm (F s)
    _ ≤ ∫ s in (0 : ℝ)..τ, ((τ - s) ^ 2 / 2) * traceNorm Y := by
        refine intervalIntegral.integral_mono_on hτ hF_tn h_dom fun s _ => ?_
        dsimp only [F]
        rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg (by positivity)]
        exact mul_le_mul_of_nonneg_left (exactChannel_traceNorm_le A hA s Y) (by positivity)
    _ = (∫ s in (0 : ℝ)..τ, (τ - s) ^ 2 / 2) * traceNorm Y :=
        intervalIntegral.integral_mul_const _ _
    _ = (τ ^ 3 / 6) * traceNorm Y := by rw [integral_half_sub_sq τ]

/-- Single-step Schatten 1-norm master bound isolating state-dependent variance and 3rd derivatives. -/
theorem qdrift_single_step_traceNorm_master_le
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (lam τ : ℝ) (hlam_pos : 0 < lam) (hτ : 0 ≤ τ)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (σ : Op d) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    traceNorm (exactChannel H τ σ - qdriftChannel p lam Hs τ σ) ≤
      (τ ^ 2 / 2) * traceNorm (commutatorVariance p lam Hs H σ) +
        (τ ^ 3 / 6) *
          (traceNorm (liouvillian H (liouvillian H (liouvillian H σ))) +
            ∑ j : Fin L, (p j).toReal *
              traceNorm (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j)
                  (liouvillian ((lam : ℂ) • Hs j) σ)))) := by
  intro H
  have hH_sa : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have h_sa_j : ∀ j : Fin L, IsSelfAdjoint ((lam : ℂ) • Hs j) := fun j => by
    rw [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  rw [qdrift_single_step_quadratic_decomp h Hs p hHs_sa lam τ hlam_pos.ne'
    (pmf_toReal_sum p) hp σ]
  refine (traceNorm_sub_le _ _).trans ?_
  refine (add_le_add (traceNorm_add_le _ _) (traceNorm_sum_le _ _)).trans ?_
  have h_quad :
      traceNorm ((((τ ^ 2 / 2 : ℝ) : ℂ)) • commutatorVariance p lam Hs H σ) =
        (τ ^ 2 / 2) * traceNorm (commutatorVariance p lam Hs H σ) := by
    rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg (by positivity)]
  have h_rem_H := traceNorm_third_order_integral_le H hH_sa τ hτ σ
  have h_rem_terms :
      ∑ j : Fin L, traceNorm (((p j).toReal : ℂ) •
        ∫ s in (0 : ℝ)..τ,
          ((((τ - s) ^ 2 / 2 : ℝ) : ℂ)) •
            exactChannel ((lam : ℂ) • Hs j) s
              (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ)))) ≤
        (τ ^ 3 / 6) * ∑ j : Fin L, (p j).toReal *
          traceNorm (liouvillian ((lam : ℂ) • Hs j)
            (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ))) := by
    rw [Finset.mul_sum]
    refine Finset.sum_le_sum fun j _ => ?_
    rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
    calc (p j).toReal * traceNorm _
      _ ≤ (p j).toReal * ((τ ^ 3 / 6) *
          traceNorm (liouvillian ((lam : ℂ) • Hs j)
            (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ)))) :=
          mul_le_mul_of_nonneg_left
            (traceNorm_third_order_integral_le ((lam : ℂ) • Hs j) (h_sa_j j) τ hτ σ)
            ENNReal.toReal_nonneg
      _ = (τ ^ 3 / 6) * ((p j).toReal *
          traceNorm (liouvillian ((lam : ℂ) • Hs j)
            (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ)))) := by ring
  linarith [h_quad, h_rem_H, h_rem_terms]

/-- Hybrid trajectory telescoping in Schatten 1-norm: when `𝒰` contracts `traceNorm`,
the `N`-step error `(𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀` is bounded by the sum of one-step errors
evaluated along the exact trajectory `(ℰ ^ r) ρ₀` for `r ∈ Finset.range N`. -/
theorem trajectory_telescoping_traceNorm_le
    (ℰ 𝒰 : SuperOp d)
    (h𝒰 : ∀ Y : Op d, traceNorm (𝒰 Y) ≤ traceNorm Y)
    (ρ₀ : Op d) :
    ∀ N : ℕ,
      traceNorm ((𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀) ≤
        ∑ r ∈ Finset.range N, traceNorm (ℰ ((ℰ ^ r) ρ₀) - 𝒰 ((ℰ ^ r) ρ₀))
  | 0 => by simp
  | N + 1 => by
      have h_split :
          (𝒰 ^ (N + 1)) ρ₀ - (ℰ ^ (N + 1)) ρ₀ =
            𝒰 ((𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀) - (ℰ ((ℰ ^ N) ρ₀) - 𝒰 ((ℰ ^ N) ρ₀)) := by
        rw [pow_succ' 𝒰, pow_succ' ℰ, mul_apply_eq_comp, mul_apply_eq_comp, map_sub]
        abel
      rw [h_split, Finset.sum_range_succ]
      calc traceNorm (𝒰 ((𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀) - (ℰ ((ℰ ^ N) ρ₀) - 𝒰 ((ℰ ^ N) ρ₀)))
        _ ≤ traceNorm (𝒰 ((𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀)) +
            traceNorm (ℰ ((ℰ ^ N) ρ₀) - 𝒰 ((ℰ ^ N) ρ₀)) := traceNorm_sub_le _ _
        _ ≤ traceNorm ((𝒰 ^ N) ρ₀ - (ℰ ^ N) ρ₀) +
            traceNorm (ℰ ((ℰ ^ N) ρ₀) - 𝒰 ((ℰ ^ N) ρ₀)) :=
            add_le_add (h𝒰 _) le_rfl
        _ ≤ (∑ r ∈ Finset.range N, traceNorm (ℰ ((ℰ ^ r) ρ₀) - 𝒰 ((ℰ ^ r) ρ₀))) +
            traceNorm (ℰ ((ℰ ^ N) ρ₀) - 𝒰 ((ℰ ^ N) ρ₀)) :=
            add_le_add (trajectory_telescoping_traceNorm_le ℰ 𝒰 h𝒰 ρ₀ N) le_rfl

/-- **Main PRX Theorem (`sqdrift_trajectory_variance_master_bound`):**
Half-trace-distance error between `N`-step randomized qDRIFT evolution and exact Hamiltonian
evolution is bounded by the trajectory commutator-variance sum plus the state-dependent
third-order Liouvillian remainder along `exactChannel H (r * (t / N)) ρ₀`. -/
theorem sqdrift_trajectory_variance_master_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (lam t : ℝ) (N : ℕ) (ρ₀ : Op d)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (τ ^ 3 / 12) * ∑ r ∈ Finset.range N,
        (traceNorm (liouvillian H (liouvillian H (liouvillian H
            (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
          ∑ j : Fin L, (p j).toReal *
            traceNorm (liouvillian ((lam : ℂ) • Hs j)
              (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) := by
  intro H τ Q
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hN_pos.le
  have hH_sa : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have h_time : (N : ℝ) * τ = t := by dsimp [τ]; field_simp [hN_pos.ne']
  have hE_N : (exactChannel H τ ^ N) ρ₀ = exactChannel H t ρ₀ := by
    rw [exactChannel_pow H hH_sa τ N, h_time]
  rw [← hE_N]
  have h_tele := trajectory_telescoping_traceNorm_le (exactChannel H τ) Q
    (qdriftChannel_traceNorm_le p lam Hs hHs_sa τ) ρ₀ N
  have h_sum_bound :
      ∑ r ∈ Finset.range N,
        traceNorm (exactChannel H τ ((exactChannel H τ ^ r) ρ₀) -
          Q ((exactChannel H τ ^ r) ρ₀)) ≤
      (τ ^ 2 / 2) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (τ ^ 3 / 6) * ∑ r ∈ Finset.range N,
        (traceNorm (liouvillian H (liouvillian H (liouvillian H
            (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
          ∑ j : Fin L, (p j).toReal *
            traceNorm (liouvillian ((lam : ℂ) • Hs j)
              (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) := by
    rw [Finset.mul_sum, Finset.mul_sum, ← Finset.sum_add_distrib]
    refine Finset.sum_le_sum fun r _ => ?_
    rw [exactChannel_pow H hH_sa τ r]
    exact qdrift_single_step_traceNorm_master_le h Hs p hHs_sa lam τ hlam_pos hτ hp
      (exactChannel H ((r : ℝ) * τ) ρ₀)
  have h_full := h_tele.trans h_sum_bound
  linarith

/-- State-dependent cubic remainder coefficient before the Taylor factor. -/
def qdriftCubic (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (H σ : Op d) : ℝ :=
  traceNorm (liouvillian H (liouvillian H (liouvillian H σ))) +
    ∑ j : Fin L, (p j).toReal *
      traceNorm (liouvillian ((lam : ℂ) • Hs j)
        (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ)))

theorem qdriftCubic_le (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (H σ : Op d)
    (hlam_pos : 0 < lam) (hHs_norm : ∀ j, ‖Hs j‖ ≤ 1) (hσ : traceNorm σ ≤ 1) :
    qdriftCubic p lam Hs H σ ≤ 8 * ‖H‖ ^ 3 + 8 * lam ^ 3 := by
  have h1 : traceNorm (liouvillian H (liouvillian H (liouvillian H σ))) ≤ 8 * ‖H‖ ^ 3 :=
    (liouvillian_cube_traceNorm_le H σ).trans
      (mul_le_of_le_one_right (by positivity) hσ)
  have h2 : ∑ j : Fin L, (p j).toReal *
      traceNorm (liouvillian ((lam : ℂ) • Hs j)
        (liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) σ))) ≤
      8 * lam ^ 3 := by
    calc ∑ j : Fin L, (p j).toReal * traceNorm _
      _ ≤ ∑ j : Fin L, (p j).toReal * (8 * lam ^ 3) := by
          refine Finset.sum_le_sum fun j _ =>
            mul_le_mul_of_nonneg_left ?_ ENNReal.toReal_nonneg
          have hnj : ‖(lam : ℂ) • Hs j‖ ≤ lam := by
            rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg hlam_pos.le]
            exact mul_le_of_le_one_right hlam_pos.le (hHs_norm j)
          refine (liouvillian_cube_traceNorm_le ((lam : ℂ) • Hs j) σ).trans ?_
          calc 8 * ‖(lam : ℂ) • Hs j‖ ^ 3 * traceNorm σ
            _ ≤ 8 * lam ^ 3 * 1 :=
                mul_le_mul
                  (mul_le_mul_of_nonneg_left (pow_le_pow_left₀ (norm_nonneg _) hnj 3) (by norm_num))
                  hσ (traceNorm_nonneg σ) (by positivity)
            _ = 8 * lam ^ 3 := mul_one _
      _ = 8 * lam ^ 3 := by rw [← Finset.sum_mul, pmf_toReal_sum p, one_mul]
  exact add_le_add h1 h2

/-- **Corollary 1a (Asymmetric `‖H‖³ + λ³` Cubic Remainder Trajectory Bound):**
Collapses the third-order Liouvillian sum uniformly for any `traceNorm ρ₀ ≤ 1` to
`(2 / 3) * (‖H‖³ + λ³) * t³ / N²`. -/
theorem sqdrift_trajectory_asymmetric_cubic_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam t : ℝ) (N : ℕ) (ρ₀ : Op d)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (hρ₀ : traceNorm ρ₀ ≤ 1) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 := by
  intro H τ Q
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hN_pos.le
  have hH_sa : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have h_master :
      traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
        (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
        (τ ^ 3 / 12) * ∑ r ∈ Finset.range N,
          (traceNorm (liouvillian H (liouvillian H (liouvillian H
              (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
            ∑ j : Fin L, (p j).toReal *
              traceNorm (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j)
                  (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) :=
    sqdrift_trajectory_variance_master_bound h Hs p hHs_sa lam t N ρ₀ hlam_pos ht hN hp
  refine h_master.trans (add_le_add le_rfl ?_)
  have h_each : ∀ r ∈ Finset.range N,
      traceNorm (liouvillian H (liouvillian H (liouvillian H
          (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
        ∑ j : Fin L, (p j).toReal *
          traceNorm (liouvillian ((lam : ℂ) • Hs j)
            (liouvillian ((lam : ℂ) • Hs j)
              (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀)))) ≤
        8 * ‖H‖ ^ 3 + 8 * lam ^ 3 := by
    intro r _
    set σ := exactChannel H ((r : ℝ) * τ) ρ₀
    have hσ : traceNorm σ ≤ 1 :=
      (exactChannel_traceNorm_le H hH_sa ((r : ℝ) * τ) ρ₀).trans hρ₀
    exact qdriftCubic_le p lam Hs H σ hlam_pos hHs_norm hσ
  calc (τ ^ 3 / 12) * ∑ r ∈ Finset.range N, _
    _ ≤ (τ ^ 3 / 12) * ∑ _r ∈ Finset.range N, (8 * ‖H‖ ^ 3 + 8 * lam ^ 3) :=
        mul_le_mul_of_nonneg_left (Finset.sum_le_sum h_each)
          (div_nonneg (pow_nonneg hτ 3) (by norm_num))
    _ = (τ ^ 3 / 12) * ((N : ℝ) * (8 * ‖H‖ ^ 3 + 8 * lam ^ 3)) := by
        simp only [Finset.sum_const, Finset.card_range, nsmul_eq_mul]
    _ = (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 := by
        dsimp [τ]
        field_simp [hN_pos.ne']
        ring

/-- **Corollary 1b (Preregistered Trajectory Variance Bound):**
Matches the exact empirical candidate `(t/N)²/4 ∑_{r=0}^{N-1} ‖V(ℰ_{rt/N}(ρ₀))‖₁ + (4/3)(λt)³/N²`
verified in `results/sqdrift_krylov_falsification.json`. -/
theorem sqdrift_trajectory_preregistered_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hh_nonneg : ∀ j : Fin L, 0 ≤ h j)
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam t : ℝ) (N : ℕ) (ρ₀ : Op d)
    (hlam_eq : lam = ∑ j : Fin L, h j)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (hρ₀ : traceNorm ρ₀ ≤ 1) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (4 / 3 : ℝ) * (lam * t) ^ 3 / (N : ℝ) ^ 2 := by
  intro H τ Q
  have hH_norm : ‖H‖ ≤ lam := by
    calc ‖∑ j : Fin L, (h j : ℂ) • Hs j‖
      _ ≤ ∑ j : Fin L, ‖(h j : ℂ) • Hs j‖ := norm_sum_le _ _
      _ ≤ ∑ j : Fin L, h j * 1 := by
          refine Finset.sum_le_sum fun j _ => ?_
          rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (hh_nonneg j)]
          exact mul_le_mul_of_nonneg_left (hHs_norm j) (hh_nonneg j)
      _ = lam := by simp [hlam_eq]
  have h_asym :
      traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
        (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
        (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 :=
    sqdrift_trajectory_asymmetric_cubic_bound h Hs p hHs_sa hHs_norm lam t N ρ₀
      hlam_pos ht hN hp hρ₀
  refine h_asym.trans (add_le_add le_rfl ?_)
  calc (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2
    _ ≤ (2 / 3 : ℝ) * (lam ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 := by gcongr
    _ = (4 / 3 : ℝ) * (lam * t) ^ 3 / (N : ℝ) ^ 2 := by ring

/-- **Corollary 2a (Dominant-Term Skew Separation):**
When one dominant term `j₀` carries weight `h j₀` and the remaining terms sum to
`λ_rest = λ - h j₀`, centered commutator variance cancels the `O(h_{j₀}²)` self-weight and scales
as `O(λ · λ_rest)` rather than `O(λ²)`. -/
theorem commutatorVariance_skewed_le
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hh_nonneg : ∀ j : Fin L, 0 ≤ h j)
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam : ℝ) (hlam_eq : lam = ∑ j : Fin L, h j) (hlam_pos : 0 < lam)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (j₀ : Fin L) (ρ : Op d) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let lam_rest : ℝ := lam - h j₀
    traceNorm (commutatorVariance p lam Hs H ρ) ≤
      16 * lam_rest * (lam + h j₀ * lam_rest / lam) * traceNorm ρ := by
  intro H lam_rest
  have h_rest_eq : lam_rest = ∑ j ∈ Finset.univ.erase j₀, h j := by
    dsimp [lam_rest]
    rw [hlam_eq, ← Finset.add_sum_erase Finset.univ h (Finset.mem_univ j₀)]
    ring
  have h_rest_nonneg : 0 ≤ lam_rest := by
    rw [h_rest_eq]
    exact Finset.sum_nonneg fun j _ => hh_nonneg j
  have hH_norm : ‖H‖ ≤ lam := by
    calc ‖∑ j : Fin L, (h j : ℂ) • Hs j‖
      _ ≤ ∑ j : Fin L, ‖(h j : ℂ) • Hs j‖ := norm_sum_le _ _
      _ ≤ ∑ j : Fin L, h j * 1 := by
          refine Finset.sum_le_sum fun j _ => ?_
          rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (hh_nonneg j)]
          exact mul_le_mul_of_nonneg_left (hHs_norm j) (hh_nonneg j)
      _ = lam := by simp [hlam_eq]
  rw [commutatorVariance_eq_neg_sum_centered_sq h Hs p lam hlam_pos.ne' (pmf_toReal_sum p) hp]
  simp only [neg_apply, traceNorm_neg, sum_apply, smul_apply, mul_apply_eq_comp]
  refine (traceNorm_sum_le _ _).trans ?_
  rw [← Finset.add_sum_erase Finset.univ _ (Finset.mem_univ j₀)]
  have h_dom_op : ‖(lam : ℂ) • Hs j₀ - H‖ ≤ 2 * lam_rest := by
    have h_split_H : H = (h j₀ : ℂ) • Hs j₀ + ∑ j ∈ Finset.univ.erase j₀, (h j : ℂ) • Hs j := by
      dsimp [H]
      rw [← Finset.add_sum_erase Finset.univ _ (Finset.mem_univ j₀)]
    have h_diff : (lam : ℂ) • Hs j₀ - H =
        (lam_rest : ℂ) • Hs j₀ - ∑ j ∈ Finset.univ.erase j₀, (h j : ℂ) • Hs j := by
      rw [h_split_H]
      dsimp [lam_rest]
      rw [sub_smul]
      abel
    rw [h_diff]
    calc ‖(lam_rest : ℂ) • Hs j₀ - ∑ j ∈ Finset.univ.erase j₀, (h j : ℂ) • Hs j‖
      _ ≤ ‖(lam_rest : ℂ) • Hs j₀‖ + ‖∑ j ∈ Finset.univ.erase j₀, (h j : ℂ) • Hs j‖ :=
          norm_sub_le _ _
      _ ≤ lam_rest + lam_rest := by
          apply add_le_add
          · rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg h_rest_nonneg]
            exact mul_le_of_le_one_right h_rest_nonneg (hHs_norm j₀)
          · calc ‖∑ j ∈ Finset.univ.erase j₀, (h j : ℂ) • Hs j‖
              _ ≤ ∑ j ∈ Finset.univ.erase j₀, ‖(h j : ℂ) • Hs j‖ := norm_sum_le _ _
              _ ≤ ∑ j ∈ Finset.univ.erase j₀, h j * 1 := by
                  refine Finset.sum_le_sum fun j _ => ?_
                  rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (hh_nonneg j)]
                  exact mul_le_mul_of_nonneg_left (hHs_norm j) (hh_nonneg j)
              _ = lam_rest := by simp [h_rest_eq]
      _ = 2 * lam_rest := by ring
  have h_dom_tn :
      traceNorm (((p j₀).toReal : ℂ) •
        liouvillian ((lam : ℂ) • Hs j₀ - H) (liouvillian ((lam : ℂ) • Hs j₀ - H) ρ)) ≤
      (h j₀ / lam) * (16 * lam_rest ^ 2 * traceNorm ρ) := by
    rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg, hp j₀]
    refine mul_le_mul_of_nonneg_left ?_ (div_nonneg (hh_nonneg j₀) hlam_pos.le)
    refine (liouvillian_sq_traceNorm_le _ ρ).trans ?_
    calc 4 * ‖(lam : ℂ) • Hs j₀ - H‖ ^ 2 * traceNorm ρ
      _ ≤ 4 * (2 * lam_rest) ^ 2 * traceNorm ρ :=
          mul_le_mul_of_nonneg_right
            (mul_le_mul_of_nonneg_left (pow_le_pow_left₀ (norm_nonneg _) h_dom_op 2) (by norm_num))
            (traceNorm_nonneg ρ)
      _ = 16 * lam_rest ^ 2 * traceNorm ρ := by ring
  have h_rest_tn :
      ∑ j ∈ Finset.univ.erase j₀,
        traceNorm (((p j).toReal : ℂ) •
          liouvillian ((lam : ℂ) • Hs j - H) (liouvillian ((lam : ℂ) • Hs j - H) ρ)) ≤
      (lam_rest / lam) * (16 * lam ^ 2 * traceNorm ρ) := by
    have h_sum_p : ∑ j ∈ Finset.univ.erase j₀, (p j).toReal = lam_rest / lam := by
      simp_rw [hp]
      rw [← Finset.sum_div, h_rest_eq]
    rw [← h_sum_p, Finset.sum_mul]
    refine Finset.sum_le_sum fun j _ => ?_
    rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
    refine mul_le_mul_of_nonneg_left ?_ ENNReal.toReal_nonneg
    have h_op_j : ‖(lam : ℂ) • Hs j - H‖ ≤ 2 * lam := by
      calc ‖(lam : ℂ) • Hs j - H‖
        _ ≤ ‖(lam : ℂ) • Hs j‖ + ‖H‖ := norm_sub_le _ _
        _ ≤ lam + lam := by
            apply add_le_add _ hH_norm
            rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg hlam_pos.le]
            exact mul_le_of_le_one_right hlam_pos.le (hHs_norm j)
        _ = 2 * lam := by ring
    refine (liouvillian_sq_traceNorm_le _ ρ).trans ?_
    calc 4 * ‖(lam : ℂ) • Hs j - H‖ ^ 2 * traceNorm ρ
      _ ≤ 4 * (2 * lam) ^ 2 * traceNorm ρ :=
          mul_le_mul_of_nonneg_right
            (mul_le_mul_of_nonneg_left (pow_le_pow_left₀ (norm_nonneg _) h_op_j 2) (by norm_num))
            (traceNorm_nonneg ρ)
      _ = 16 * lam ^ 2 * traceNorm ρ := by ring
  refine (add_le_add h_dom_tn h_rest_tn).trans_eq ?_
  field_simp [hlam_pos.ne']
  ring

/-- **Corollary 2b (Effective Commutator-Variance Sample/Depth Complexity):**
If `(1/4) ‖V(ℰ_{rt/N}(ρ₀))‖₁ ≤ Λ_eff²` along the trajectory, any circuit depth `N` satisfying
`Λ_eff² t² / N ≤ ε / 2` and `(2/3)(‖H‖³ + λ³) t³ / N² ≤ ε / 2` certifies half-trace error `≤ ε`. -/
theorem sqdrift_effective_variance_sample_complexity
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam t Λ_eff ε : ℝ) (N : ℕ) (ρ₀ : Op d)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (hρ₀ : traceNorm ρ₀ ≤ 1)
    (h_var_env : ∀ r ∈ Finset.range N,
      traceNorm (commutatorVariance p lam Hs (∑ j : Fin L, (h j : ℂ) • Hs j)
        (exactChannel (∑ j : Fin L, (h j : ℂ) • Hs j) ((r : ℝ) * (t / (N : ℝ))) ρ₀)) ≤
        4 * Λ_eff ^ 2)
    (h_depth_quad : Λ_eff ^ 2 * t ^ 2 / (N : ℝ) ≤ ε / 2)
    (h_depth_cubic :
      (2 / 3 : ℝ) * (‖∑ j : Fin L, (h j : ℂ) • Hs j‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 ≤
        ε / 2) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let Q : SuperOp d := qdriftChannel p lam Hs (t / (N : ℝ))
    traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤ ε := by
  intro H Q
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have h_asym :
      traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
        ((t / (N : ℝ)) ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * (t / (N : ℝ))) ρ₀)) +
        (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 :=
    sqdrift_trajectory_asymmetric_cubic_bound h Hs p hHs_sa hHs_norm lam t N ρ₀
      hlam_pos ht hN hp hρ₀
  have h_q :
      ((t / (N : ℝ)) ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * (t / (N : ℝ))) ρ₀)) ≤
      Λ_eff ^ 2 * t ^ 2 / (N : ℝ) := by
    calc ((t / (N : ℝ)) ^ 2 / 4) * ∑ r ∈ Finset.range N, traceNorm _
      _ ≤ ((t / (N : ℝ)) ^ 2 / 4) * ∑ _r ∈ Finset.range N, (4 * Λ_eff ^ 2) :=
          mul_le_mul_of_nonneg_left (Finset.sum_le_sum h_var_env) (by positivity)
      _ = ((t / (N : ℝ)) ^ 2 / 4) * ((N : ℝ) * (4 * Λ_eff ^ 2)) := by simp [Finset.sum_const]
      _ = Λ_eff ^ 2 * t ^ 2 / (N : ℝ) := by field_simp [hN_pos.ne']
  have h_cubic : (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 ≤ ε / 2 := h_depth_cubic
  linarith [h_asym, h_q, h_depth_quad, h_cubic]

/-- **Corollary 3 (Born-Rule Computational-Basis Total-Variation Bound):**
Bounds the computational-basis sampling distribution TV distance `(1/2) ∑_b |P_qDRIFT(b) - P_exact(b)|`
by the trajectory commutator-variance master bound at every Krylov sampling time `t`. -/
theorem sqdrift_sampling_tv_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (lam t : ℝ) (N : ℕ) (ρ₀ : Op d)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    (∑ b : Fin d, ‖toMat ((Q ^ N) ρ₀ - exactChannel H t ρ₀) b b‖) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (τ ^ 3 / 12) * ∑ r ∈ Finset.range N,
        (traceNorm (liouvillian H (liouvillian H (liouvillian H
            (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
          ∑ j : Fin L, (p j).toReal *
            traceNorm (liouvillian ((lam : ℂ) • Hs j)
              (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) := by
  have h_tv :
      (∑ b : Fin d, ‖toMat ((qdriftChannel p lam Hs (t / (N : ℝ)) ^ N) ρ₀ -
        exactChannel (∑ j : Fin L, (h j : ℂ) • Hs j) t ρ₀) b b‖) / 2 ≤
      traceNorm ((qdriftChannel p lam Hs (t / (N : ℝ)) ^ N) ρ₀ -
        exactChannel (∑ j : Fin L, (h j : ℂ) • Hs j) t ρ₀) / 2 :=
    div_le_div_of_nonneg_right (sum_norm_diag_le_traceNorm _) (by norm_num)
  exact h_tv.trans
    (sqdrift_trajectory_variance_master_bound h Hs p hHs_sa lam t N ρ₀ hlam_pos ht hN hp)

/-- Exact unitary conjugation sends `pureDensity ψ` to `pureDensity (unitaryPropagator H s ψ)`. -/
theorem exactChannel_pureDensity (H : Op d) (s : ℝ) (ψ : Hilb d) :
    exactChannel H s (pureDensity ψ) = pureDensity (unitaryPropagator H s ψ) := by
  change unitaryPropagator H s ∘L pureDensity ψ ∘L (unitaryPropagator H s)† = _
  simp only [pureDensity, ← InnerProductSpace.rankOne_def,
    InnerProductSpace.rankOne_comp, InnerProductSpace.comp_rankOne, adjoint_adjoint]

/-- **Corollary 4a (Hybrid SqDRIFT-Krylov State Compression Bound):**
Couples the `N`-step randomized qDRIFT channel trajectory bound with the `m`-dimensional
Saad/Lanczos `reducedPropagator` tail bound `t * (βₘ * M)`. -/
theorem sqdrift_krylov_hybrid_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (Hm : Algebra.KrylovSpace m →L[ℂ] Algebra.KrylovSpace m) (hHm : IsSelfAdjoint Hm)
    (Vm : Algebra.KrylovSpace m →L[ℂ] Hilb d) (hVm : ∀ y, ‖Vm y‖ = ‖y‖)
    (ψ₀ rₘ : Hilb d) (e₁ eₘ : Algebra.KrylovSpace m)
    (lam βₘ M t : ℝ) (N : ℕ)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (he₁ : ‖e₁‖ = 1) (h_init : Vm e₁ = ψ₀) (hβ : ‖rₘ‖ = βₘ)
    (h_arnoldi : ∀ y : Algebra.KrylovSpace m,
      ((∑ j : Fin L, (h j : ℂ) • Hs j).comp Vm - Vm.comp Hm) y = ⟪eₘ, y⟫_ℂ • rₘ)
    (h_tail : ∀ s ∈ Set.Icc (0 : ℝ) t, ‖⟪eₘ, Algebra.reducedPropagator Hm s e₁⟫_ℂ‖ ≤ M) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let ρ₀ : Op d := pureDensity ψ₀
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    traceNorm ((Q ^ N) ρ₀ - pureDensity (Vm (Algebra.reducedPropagator Hm t e₁))) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
      (τ ^ 3 / 12) * ∑ r ∈ Finset.range N,
        (traceNorm (liouvillian H (liouvillian H (liouvillian H
            (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
          ∑ j : Fin L, (p j).toReal *
            traceNorm (liouvillian ((lam : ℂ) • Hs j)
              (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) +
      t * (βₘ * M) := by
  intro H τ ρ₀ Q
  have hH_sa : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have hψ₀ : ‖ψ₀‖ = 1 := by rw [← h_init, hVm e₁, he₁]
  have h_psi_t : ‖unitaryPropagator H t ψ₀‖ = 1 :=
    (Algebra.unitaryPropagator_norm_apply H hH_sa t ψ₀).trans hψ₀
  have h_kry_t : ‖Vm (Algebra.reducedPropagator Hm t e₁)‖ = 1 :=
    Algebra.isometry_reducedPropagator_norm Hm hHm Vm hVm e₁ he₁ t
  have h_split :
      (Q ^ N) ρ₀ - pureDensity (Vm (Algebra.reducedPropagator Hm t e₁)) =
        ((Q ^ N) ρ₀ - exactChannel H t ρ₀) +
          (pureDensity (unitaryPropagator H t ψ₀) -
            pureDensity (Vm (Algebra.reducedPropagator Hm t e₁))) := by
    dsimp [ρ₀]
    rw [exactChannel_pureDensity H t ψ₀]
    abel
  have h_tri := (div_le_div_of_nonneg_right
    (h_split ▸ traceNorm_add_le ((Q ^ N) ρ₀ - exactChannel H t ρ₀)
      (pureDensity (unitaryPropagator H t ψ₀) -
        pureDensity (Vm (Algebra.reducedPropagator Hm t e₁))))
    (by norm_num : (0 : ℝ) ≤ 2))
  have h_pure := pureDensity_sub_norm_le traceNorm traceNorm_add_le traceNorm_rankOne_le
    (unitaryPropagator H t ψ₀) (Vm (Algebra.reducedPropagator Hm t e₁)) h_psi_t h_kry_t
  have h_lan :
      ‖unitaryPropagator H t ψ₀ - Vm (Algebra.reducedPropagator Hm t e₁)‖ ≤ t * (βₘ * M) :=
    Algebra.lanczos_krylov_exp_error_bound H hH_sa Hm Vm ψ₀ rₘ e₁ eₘ
      βₘ M t ht hβ h_init h_arnoldi h_tail
  have h_master :
      traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
        (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
        (τ ^ 3 / 12) * ∑ r ∈ Finset.range N,
          (traceNorm (liouvillian H (liouvillian H (liouvillian H
              (exactChannel H ((r : ℝ) * τ) ρ₀)))) +
            ∑ j : Fin L, (p j).toReal *
              traceNorm (liouvillian ((lam : ℂ) • Hs j)
                (liouvillian ((lam : ℂ) • Hs j)
                  (liouvillian ((lam : ℂ) • Hs j) (exactChannel H ((r : ℝ) * τ) ρ₀))))) :=
    sqdrift_trajectory_variance_master_bound h Hs p hHs_sa lam t N ρ₀ hlam_pos ht hN hp
  linarith

private theorem two_mul_sum_range_le_sq (N : ℕ) :
    2 * (∑ r ∈ Finset.range N, (r : ℝ)) ≤ (N : ℝ) ^ 2 := by
  induction N with
  | zero => simp
  | succ N ih =>
      rw [Finset.sum_range_succ, Nat.cast_add, Nat.cast_one]
      nlinarith

/-- **Corollary 4b (*A Posteriori* Reduced-Propagator Trajectory Variance Certificate):**
Replaces the full-Hilbert-space exact states inside `commutatorVariance` by the `m`-dimensional
compressed Krylov states `pureDensity (Vm (reducedPropagator Hm (r * (t / N)) e₁))`. -/
theorem sqdrift_krylov_aposteriori_variance_bound
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (Hm : Algebra.KrylovSpace m →L[ℂ] Algebra.KrylovSpace m) (hHm : IsSelfAdjoint Hm)
    (Vm : Algebra.KrylovSpace m →L[ℂ] Hilb d) (hVm : ∀ y, ‖Vm y‖ = ‖y‖)
    (ψ₀ rₘ : Hilb d) (e₁ eₘ : Algebra.KrylovSpace m)
    (lam βₘ M t : ℝ) (N : ℕ)
    (hlam_pos : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam)
    (he₁ : ‖e₁‖ = 1) (h_init : Vm e₁ = ψ₀) (hβ : ‖rₘ‖ = βₘ)
    (h_arnoldi : ∀ y : Algebra.KrylovSpace m,
      ((∑ j : Fin L, (h j : ℂ) • Hs j).comp Vm - Vm.comp Hm) y = ⟪eₘ, y⟫_ℂ • rₘ)
    (h_tail : ∀ s ∈ Set.Icc (0 : ℝ) t, ‖⟪eₘ, Algebra.reducedPropagator Hm s e₁⟫_ℂ‖ ≤ M) :
    let H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
    let τ : ℝ := t / (N : ℝ)
    let ρ₀ : Op d := pureDensity ψ₀
    let Q : SuperOp d := qdriftChannel p lam Hs τ
    traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H
          (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
      (‖H‖ ^ 2 + lam ^ 2) * (βₘ * M) * t ^ 3 / (N : ℝ) +
      (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 := by
  intro H τ ρ₀ Q
  have hN_pos : (0 : ℝ) < (N : ℝ) := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hN_pos.le
  have hH_sa : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
  have hψ₀ : ‖ψ₀‖ = 1 := by rw [← h_init, hVm e₁, he₁]
  have hρ₀ : traceNorm ρ₀ ≤ 1 := by
    simpa only [ρ₀, pureDensity, hψ₀, one_mul] using traceNorm_rankOne_le ψ₀ ψ₀
  have hM_nonneg : 0 ≤ M :=
    (norm_nonneg _).trans (h_tail 0 ⟨le_rfl, ht⟩)
  have hβ_nonneg : 0 ≤ βₘ := hβ ▸ norm_nonneg rₘ
  have hV_lip : ∀ δ : Op d,
      traceNorm (commutatorVariance p lam Hs H δ) ≤
        4 * (‖H‖ ^ 2 + lam ^ 2) * traceNorm δ := by
    intro δ
    unfold commutatorVariance
    simp only [sub_apply, mul_apply_eq_comp, sum_apply, smul_apply]
    refine (traceNorm_sub_le _ _).trans ?_
    have h1 := liouvillian_sq_traceNorm_le H δ
    have h2 : traceNorm (∑ j : Fin L, ((p j).toReal : ℂ) •
        liouvillian ((lam : ℂ) • Hs j) (liouvillian ((lam : ℂ) • Hs j) δ)) ≤
        4 * lam ^ 2 * traceNorm δ := by
      refine (traceNorm_sum_le _ _).trans ?_
      calc ∑ j : Fin L, traceNorm _
        _ ≤ ∑ j : Fin L, (p j).toReal * (4 * lam ^ 2 * traceNorm δ) := by
            refine Finset.sum_le_sum fun j _ => ?_
            rw [traceNorm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
            refine mul_le_mul_of_nonneg_left ?_ ENNReal.toReal_nonneg
            have hnj : ‖(lam : ℂ) • Hs j‖ ≤ lam := by
              rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg hlam_pos.le]
              exact mul_le_of_le_one_right hlam_pos.le (hHs_norm j)
            refine (liouvillian_sq_traceNorm_le _ δ).trans ?_
            exact mul_le_mul_of_nonneg_right
              (mul_le_mul_of_nonneg_left (pow_le_pow_left₀ (norm_nonneg _) hnj 2) (by norm_num))
              (traceNorm_nonneg δ)
        _ = 4 * lam ^ 2 * traceNorm δ := by rw [← Finset.sum_mul, pmf_toReal_sum p, one_mul]
    linarith
  have h_step_var : ∀ r ∈ Finset.range N,
      traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) ≤
        traceNorm (commutatorVariance p lam Hs H
          (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
        8 * (‖H‖ ^ 2 + lam ^ 2) * (((r : ℝ) * τ) * (βₘ * M)) := by
    intro r hr
    have hr_lt : (r : ℝ) ≤ (N : ℝ) := Nat.cast_le.mpr (Nat.le_of_lt (Finset.mem_range.mp hr))
    have hrs_nonneg : 0 ≤ (r : ℝ) * τ := by positivity
    have hrs_le_t : (r : ℝ) * τ ≤ t := by
      calc (r : ℝ) * τ ≤ (N : ℝ) * (t / (N : ℝ)) := mul_le_mul_of_nonneg_right hr_lt hτ
        _ = t := by field_simp [hN_pos.ne']
    let ρ_ex := exactChannel H ((r : ℝ) * τ) ρ₀
    let ρ_kr := pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁))
    have h_lin : commutatorVariance p lam Hs H ρ_ex =
        commutatorVariance p lam Hs H ρ_kr + commutatorVariance p lam Hs H (ρ_ex - ρ_kr) := by
      rw [← map_add]; congr 1; abel
    rw [h_lin]
    refine (traceNorm_add_le _ _).trans (add_le_add le_rfl ?_)
    refine (hV_lip (ρ_ex - ρ_kr)).trans ?_
    have h_pure_eq : ρ_ex = pureDensity (unitaryPropagator H ((r : ℝ) * τ) ψ₀) :=
      exactChannel_pureDensity H ((r : ℝ) * τ) ψ₀
    have h_n1 : ‖unitaryPropagator H ((r : ℝ) * τ) ψ₀‖ = 1 :=
      (Algebra.unitaryPropagator_norm_apply H hH_sa ((r : ℝ) * τ) ψ₀).trans hψ₀
    have h_n2 : ‖Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)‖ = 1 :=
      Algebra.isometry_reducedPropagator_norm Hm hHm Vm hVm e₁ he₁ ((r : ℝ) * τ)
    have h_pd := pureDensity_sub_norm_le traceNorm traceNorm_add_le traceNorm_rankOne_le
      (unitaryPropagator H ((r : ℝ) * τ) ψ₀)
      (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)) h_n1 h_n2
    have h_lan :
        ‖unitaryPropagator H ((r : ℝ) * τ) ψ₀ -
            Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)‖ ≤
          ((r : ℝ) * τ) * (βₘ * M) :=
      Algebra.lanczos_krylov_exp_error_bound H hH_sa Hm Vm ψ₀ rₘ e₁ eₘ
        βₘ M ((r : ℝ) * τ) hrs_nonneg hβ h_init h_arnoldi
        (fun s hs => h_tail s ⟨hs.1, hs.2.trans hrs_le_t⟩)
    rw [h_pure_eq]
    calc 4 * (‖H‖ ^ 2 + lam ^ 2) * traceNorm (pureDensity _ - ρ_kr)
      _ ≤ 4 * (‖H‖ ^ 2 + lam ^ 2) * (2 * (((r : ℝ) * τ) * (βₘ * M))) :=
          mul_le_mul_of_nonneg_left (h_pd.trans (by linarith)) (by positivity)
      _ = 8 * (‖H‖ ^ 2 + lam ^ 2) * (((r : ℝ) * τ) * (βₘ * M)) := by ring
  have h_asym :
      traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
        (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
          traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) +
        (2 / 3 : ℝ) * (‖H‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 :=
    sqdrift_trajectory_asymmetric_cubic_bound h Hs p hHs_sa hHs_norm lam t N ρ₀
      hlam_pos ht hN hp hρ₀
  have h_var_sum :
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H (exactChannel H ((r : ℝ) * τ) ρ₀)) ≤
      (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
        traceNorm (commutatorVariance p lam Hs H
          (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
      (‖H‖ ^ 2 + lam ^ 2) * (βₘ * M) * t ^ 3 / (N : ℝ) := by
    calc (τ ^ 2 / 4) * ∑ r ∈ Finset.range N, traceNorm _
      _ ≤ (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
          (traceNorm (commutatorVariance p lam Hs H
            (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
           8 * (‖H‖ ^ 2 + lam ^ 2) * (((r : ℝ) * τ) * (βₘ * M))) :=
          mul_le_mul_of_nonneg_left (Finset.sum_le_sum h_step_var) (by positivity)
      _ = (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
            traceNorm (commutatorVariance p lam Hs H
              (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
          (‖H‖ ^ 2 + lam ^ 2) * (βₘ * M) * τ ^ 3 * (2 * ∑ r ∈ Finset.range N, (r : ℝ)) := by
          rw [Finset.sum_add_distrib, mul_add]
          congr 1
          have h_pull :
              ∑ r ∈ Finset.range N, 8 * (‖H‖ ^ 2 + lam ^ 2) * (((r : ℝ) * τ) * (βₘ * M)) =
                (8 * (‖H‖ ^ 2 + lam ^ 2) * τ * (βₘ * M)) * ∑ r ∈ Finset.range N, (r : ℝ) := by
            rw [Finset.mul_sum]
            refine Finset.sum_congr rfl fun r _ => by ring
          rw [h_pull]
          ring
      _ ≤ (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
            traceNorm (commutatorVariance p lam Hs H
              (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
          (‖H‖ ^ 2 + lam ^ 2) * (βₘ * M) * τ ^ 3 * (N : ℝ) ^ 2 := by
          refine add_le_add le_rfl ?_
          exact mul_le_mul_of_nonneg_left (two_mul_sum_range_le_sq N)
            (mul_nonneg (mul_nonneg (by positivity) (mul_nonneg hβ_nonneg hM_nonneg))
              (pow_nonneg hτ 3))
      _ = (τ ^ 2 / 4) * ∑ r ∈ Finset.range N,
            traceNorm (commutatorVariance p lam Hs H
              (pureDensity (Vm (Algebra.reducedPropagator Hm ((r : ℝ) * τ) e₁)))) +
          (‖H‖ ^ 2 + lam ^ 2) * (βₘ * M) * t ^ 3 / (N : ℝ) := by
          congr 1
          dsimp [τ]
          field_simp [hN_pos.ne']
  linarith [h_asym, h_var_sum]

end SqDriftFormal.Hybrid
