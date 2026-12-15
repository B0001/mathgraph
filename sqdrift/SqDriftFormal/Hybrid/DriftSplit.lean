module

public import SqDriftFormal.Hybrid.SqDriftKrylov
import Mathlib.Tactic.Module

/-!
# Symmetric deterministic drift around a qDRIFT residual

The outer half steps use A. Only B is sampled. The first-order commutator terms in
the two endpoint Taylor expansions cancel. The two remainders then bound
the local splitting error using only double commutators. All integrals are Bochner
integrals in the operator norm.
-/

@[expose] public section

noncomputable section

open Complex ContinuousLinearMap Finset MeasureTheory intervalIntegral
open SqDriftFormal.Stochastic
open SqDriftFormal.Norms (traceNorm traceNorm_add_le traceNorm_rankOne_le)

namespace SqDriftFormal.Hybrid

variable {d L : ℕ}

set_option synthInstance.maxSize 256
set_option synthInstance.maxHeartbeats 100000
set_option maxHeartbeats 800000
set_option backward.isDefEq.respectTransparency false

local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedRing (SuperOp d) := inferInstance
local instance : NormedAlgebra ℂ (SuperOp d) := inferInstance

private abbrev U := @unitaryPropagator d
private def gen (H : Op d) := (-I : ℂ) • H

private theorem U_zero (H : Op d) : U H 0 = 1 := by
  simp [U, unitaryPropagator]

private theorem U_cont (H : Op d) : Continuous (U H) :=
  continuous_iff_continuousAt.mpr fun s => (hasDerivAt_unitaryPropagator H s).continuousAt

private theorem U_le (H : Op d) (hH : IsSelfAdjoint H) (t : ℝ) : ‖U H t‖ ≤ 1 := by
  apply opNorm_le_bound _ zero_le_one
  intro x
  rw [one_mul]
  exact (Algebra.unitaryPropagator_norm_apply H hH t x).le

private theorem U_sub_deriv (H : Op d) (t s : ℝ) :
    HasDerivAt (fun u => U H (t - u)) (-(U H (t - s) * gen H)) s := by
  have h : HasDerivAt (fun u => U H (t - u)) (U H (t - s) * (I • H)) s :=
    Algebra.hasDerivAt_unitaryPropagator_sub H t s
  simpa only [gen, neg_smul, mul_neg, neg_neg] using h

private def kernel (H Z : Op d) (t u : ℝ) := U H (t - u) * Z * U H u

private theorem kernel_deriv (H Z : Op d) (t u : ℝ) :
    HasDerivAt (kernel H Z t) (kernel H ⁅Z, gen H⁆ t u) u := by
  have h := ((U_sub_deriv H t u).mul (hasDerivAt_const u Z)).mul
    (hasDerivAt_unitaryPropagator H u)
  convert h using 1
  · rfl
  simp only [kernel, Ring.lie_def, gen, U, Pi.mul_apply]
  noncomm_ring

-- c=t gives the expansion at the left endpoint, c=0 at the right.
private def endpoint {R : Type} [Ring R] [Algebra ℝ R] (a X Z : R) (t c : ℝ) :=
  a * Z + c • (a * ⁅Z, X⁆) - (Z * a + (c - t) • (⁅Z, X⁆ * a))

private def remainder (H Z : Op d) (t c : ℝ) :=
  endpoint (U H t) (gen H) Z t c

private theorem remainder_integral (H Z : Op d) (t c : ℝ) :
    remainder H Z t c =
      ∫ u in (0 : ℝ)..t, (u - c) • kernel H ⁅⁅Z, gen H⁆, gen H⁆ t u := by
  let F := fun u => (u - c) • kernel H ⁅Z, gen H⁆ t u - kernel H Z t u
  have hd : ∀ u ∈ Set.uIcc 0 t, HasDerivAt F
      ((u - c) • kernel H ⁅⁅Z, gen H⁆, gen H⁆ t u) u := by
    intro u _
    have h := (((hasDerivAt_id' u).sub_const c).smul
      (kernel_deriv H ⁅Z, gen H⁆ t u)).sub (kernel_deriv H Z t u)
    simpa only [one_smul, add_sub_cancel_right] using! h
  have hc : Continuous fun u => (u - c) • kernel H ⁅⁅Z, gen H⁆, gen H⁆ t u :=
    (continuous_id.sub continuous_const).smul
      (continuous_iff_continuousAt.mpr fun u => (kernel_deriv H _ t u).continuousAt)
  rw [integral_eq_sub_of_hasDerivAt hd (hc.intervalIntegrable 0 t)]
  simp only [F, kernel, sub_self, sub_zero, zero_sub, U_zero, one_mul, mul_one, remainder, endpoint,
    neg_smul, ← neg_sub c t]
  abel

private theorem remainder_le (H Z : Op d) (hH : IsSelfAdjoint H) (t c : ℝ)
    (ht : 0 ≤ t) (hc : c = 0 ∨ c = t) :
    ‖remainder H Z t c‖ ≤ t ^ 2 / 2 * ‖⁅⁅Z, gen H⁆, gen H⁆‖ := by
  let W := ⁅⁅Z, gen H⁆, gen H⁆
  rw [remainder_integral]
  have hdom : Continuous fun u : ℝ => |u - c| * ‖W‖ := by fun_prop
  refine (norm_integral_le_of_norm_le ht (Filter.Eventually.of_forall fun u _ => ?_)
    (hdom.intervalIntegrable 0 t)).trans_eq ?_
  · rw [norm_smul, Real.norm_eq_abs]
    apply mul_le_mul_of_nonneg_left _ (abs_nonneg _)
    refine (norm_mul_le _ _).trans ((mul_le_of_le_one_right (norm_nonneg _) (U_le H hH u)).trans ?_)
    exact (norm_mul_le _ _).trans (mul_le_of_le_one_left (norm_nonneg W) (U_le H hH (t-u)))
  rw [intervalIntegral.integral_mul_const]
  congr 1
  rcases hc with hc | hc <;> subst c
  · rw [integral_congr (g := fun u => u) (by
      intro u hu
      rw [Set.uIcc_of_le ht] at hu
      simp only [sub_zero, abs_of_nonneg hu.1]), integral_id]
    ring
  · rw [integral_congr (g := fun u => t - u) (by
      intro u hu
      rw [Set.uIcc_of_le ht] at hu
      exact (abs_sub_comm u t).trans (abs_of_nonneg (sub_nonneg.mpr hu.2))),
      integral_comp_sub_left (fun u : ℝ => u) t, sub_self, sub_zero, integral_id]
    ring

private theorem norm_gen_double (H Z : Op d) :
    ‖⁅⁅gen Z, gen H⁆, gen H⁆‖ = ‖⁅H, ⁅H, Z⁆⁆‖ := by
  rw [show ⁅⁅gen Z, gen H⁆, gen H⁆ = ⁅gen H, ⁅gen H, gen Z⁆⁆ by
    simp only [Ring.lie_def]
    noncomm_ring]
  simp only [gen, Ring.lie_def, smul_mul_assoc, mul_smul_comm, ← smul_sub,
    norm_smul, norm_neg, Complex.norm_I, one_mul]

/-- Strang step with the deterministic term on the outside. -/
def strangUnitary (A B : Op d) (s : ℝ) : Op d :=
  unitaryPropagator A (s / 2) * unitaryPropagator B s * unitaryPropagator A (s / 2)

private def defect (A B : Op d) (s : ℝ) :=
  (remainder A (gen B) (s / 2) (s / 2) * U B s +
    (1 / 2 : ℝ) • (U A (s / 2) * remainder B (gen A) s 0)) * U A (s / 2)

private theorem defect_algebra {R : Type} [Ring R] [Algebra ℝ R]
    (v a b X Y : R) (s : ℝ) (hcomm : X * a = a * X) :
    v * ((endpoint a X Y (s/2) (s/2) * b +
      (1/2 : ℝ) • (a * endpoint b Y X s 0)) * a) =
    -(v * (X + Y)) * (a * b * a) + v *
      (((1/2 : ℝ) • (X * a) * b + a * (Y * b)) * a + a * b * ((1/2 : ℝ) • (X * a))) := by
  unfold endpoint
  rw [show ⁅Y, X⁆ = -⁅X, Y⁆ from (neg_sub _ _).symm]
  have hmove (z : R) : a * (X * z) = X * (a * z) := by
    rw [← mul_assoc, ← hcomm, mul_assoc]
  simp only [sub_self, zero_smul, add_zero, mul_add, add_mul, sub_mul, mul_sub, mul_neg, neg_mul,
    mul_smul_comm, smul_mul_assoc, mul_assoc, hmove]
  module

private theorem strang_deriv (A B : Op d) (t s : ℝ) :
    HasDerivAt (fun u => U (A + B) (t - u) * strangUnitary A B u)
      (U (A + B) (t - s) * defect A B s) s := by
  let a := U A (s / 2)
  let b := U B s
  let X := gen A
  let Y := gen B
  have ha := (hasDerivAt_unitaryPropagator A (s / 2)).scomp
    (h := fun u : ℝ => u / 2) s ((hasDerivAt_id' s).div_const 2)
  have hb : HasDerivAt (U B) (Y * b) s := hasDerivAt_unitaryPropagator B s
  have hv := U_sub_deriv (A + B) t s
  rw [show gen (A + B) = X + Y from smul_add (-I : ℂ) A B] at hv
  have hcomm : X * a = a * X :=
    ((Algebra.self_commute_unitaryPropagator A (s/2)).smul_left (-I : ℂ)).eq
  have h := hv.mul ((ha.mul hb).mul ha)
  convert h using 1
  · rfl
  exact defect_algebra (U (A+B) (t-s)) a b X Y s hcomm

private theorem defect_le (A B : Op d) (hA : IsSelfAdjoint A) (hB : IsSelfAdjoint B)
    (s : ℝ) (hs : 0 ≤ s) :
    ‖defect A B s‖ ≤ s ^ 2 * (‖⁅A, ⁅A, B⁆⁆‖ / 8 + ‖⁅B, ⁅B, A⁆⁆‖ / 4) := by
  have ha := remainder_le A (gen B) hA (s/2) (s/2) (by positivity) (.inr rfl)
  have hb := remainder_le B (gen A) hB s 0 hs (.inl rfl)
  rw [norm_gen_double] at ha hb
  have hL (Z : Op d) : ‖U A (s/2) * Z‖ ≤ ‖Z‖ :=
    (norm_mul_le _ _).trans (mul_le_of_le_one_left (norm_nonneg _) (U_le A hA _))
  unfold defect
  refine (norm_mul_le _ _).trans ((mul_le_of_le_one_right (norm_nonneg _) (U_le A hA _)).trans ?_)
  refine (norm_add_le _ _).trans ?_
  rw [norm_smul, Real.norm_of_nonneg (by norm_num : (0 : ℝ) ≤ 1/2)]
  refine (add_le_add ((norm_mul_le _ _).trans
    ((mul_le_of_le_one_right (norm_nonneg _) (U_le B hB _)).trans ha))
    (mul_le_mul_of_nonneg_left ((hL _).trans hb) (by norm_num : (0 : ℝ) ≤ 1/2))).trans_eq ?_
  ring

/-- The half-step term carries 1/24 and the full-step term carries 1/12. -/
theorem strang_unitary_peano_bound (A B : Op d) (hA : IsSelfAdjoint A)
    (hB : IsSelfAdjoint B) (t : ℝ) (ht : 0 ≤ t) :
    ‖strangUnitary A B t - unitaryPropagator (A + B) t‖ ≤
      t ^ 3 * (‖⁅A, ⁅A, B⁆⁆‖ / 24 + ‖⁅B, ⁅B, A⁆⁆‖ / 12) := by
  have hcont : Continuous fun s => U (A + B) (t - s) * defect A B s := by
    have ha := U_cont A
    have hb := U_cont B
    have hab := U_cont (A + B)
    unfold defect remainder endpoint
    fun_prop
  have hid := integral_eq_sub_of_hasDerivAt
    (fun s _ => strang_deriv A B t s) (hcont.intervalIntegrable 0 t)
  have h0 : strangUnitary A B 0 = 1 := by
    simp [strangUnitary, unitaryPropagator]
  rw [sub_self, U_zero, one_mul, sub_zero, h0, mul_one] at hid
  change ‖strangUnitary A B t - U (A+B) t‖ ≤ _
  rw [← hid]
  let C := ‖⁅A, ⁅A, B⁆⁆‖ / 8 + ‖⁅B, ⁅B, A⁆⁆‖ / 4
  have hdom : Continuous fun s : ℝ => s ^ 2 * C := by fun_prop
  refine (norm_integral_le_of_norm_le ht (Filter.Eventually.of_forall fun s hs => ?_)
    (hdom.intervalIntegrable 0 t)).trans_eq ?_
  · exact (norm_mul_le _ _).trans ((mul_le_of_le_one_left (norm_nonneg _)
      (U_le _ (hA.add hB) _)).trans (defect_le A B hA hB s hs.1.le))
  rw [intervalIntegral.integral_mul_const, integral_pow]
  dsimp [C]
  norm_num
  ring

/-- One averaged step. The sampled rotations use only the residual mass λ. -/
def driftSplitChannel (A : Op d) (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d)
    (τ : ℝ) : SuperOp d :=
  (exactChannel A (τ / 2)).comp ((qdriftChannel p lam Hs τ).comp (exactChannel A (τ / 2)))

/-- Local coefficient in the deterministic operator-norm error. -/
def strangCost (A B : Op d) :=
  ‖⁅A, ⁅A, B⁆⁆‖ / 24 + ‖⁅B, ⁅B, A⁆⁆‖ / 12

private theorem strang_trace_le (A B : Op d) (hA : IsSelfAdjoint A)
    (hB : IsSelfAdjoint B) (τ : ℝ) (hτ : 0 ≤ τ) (ψ : Hilb d) (hψ : ‖ψ‖ = 1) :
    traceNorm (exactChannel (A+B) τ (pureDensity ψ) -
      exactChannel A (τ/2) (exactChannel B τ (exactChannel A (τ/2) (pureDensity ψ)))) ≤
      2 * (τ ^ 3 * strangCost A B) := by
  simp only [exactChannel_pureDensity]
  have hex : ‖U (A+B) τ ψ‖ = 1 :=
    (Algebra.unitaryPropagator_norm_apply _ (hA.add hB) _ _).trans hψ
  have hs : ‖strangUnitary A B τ ψ‖ = 1 := by
    exact (Algebra.unitaryPropagator_norm_apply A hA (τ/2)
      (U B τ (U A (τ/2) ψ))).trans
        ((Algebra.unitaryPropagator_norm_apply B hB τ (U A (τ/2) ψ)).trans
          ((Algebra.unitaryPropagator_norm_apply A hA (τ/2) ψ).trans hψ))
  refine (pureDensity_sub_norm_le traceNorm traceNorm_add_le traceNorm_rankOne_le
    _ _ hex hs).trans (mul_le_mul_of_nonneg_left ?_ (by norm_num))
  rw [norm_sub_rev]
  change ‖(strangUnitary A B τ - U (A+B) τ) ψ‖ ≤ _
  refine (ContinuousLinearMap.le_opNorm _ _).trans ?_
  rw [hψ, mul_one]
  exact strang_unitary_peano_bound A B hA hB τ hτ

private theorem residual_sa (h : Fin L → ℝ) (Hs : Fin L → Op d)
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) :
    IsSelfAdjoint (∑ j, (h j : ℂ) • Hs j) := by
  apply isSelfAdjoint_sum
  intro j _
  simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hsa j).star_eq]

private theorem driftSplit_step (A : Op d) (hA : IsSelfAdjoint A)
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (lam τ : ℝ) (hlam : 0 < lam) (hτ : 0 ≤ τ)
    (hp : ∀ j, (p j).toReal = h j / lam) (ψ : Hilb d) (hψ : ‖ψ‖ = 1) :
    let B := ∑ j, (h j : ℂ) • Hs j
    let σ := exactChannel A (τ/2) (pureDensity ψ)
    traceNorm (exactChannel (A+B) τ (pureDensity ψ) -
      driftSplitChannel A p lam Hs τ (pureDensity ψ)) ≤
      2 * (τ ^ 3 * strangCost A B) +
        (τ ^ 2 / 2 * traceNorm (commutatorVariance p lam Hs B σ) +
         τ ^ 3 / 6 * qdriftCubic p lam Hs B σ) := by
  intro B σ
  let E := exactChannel A (τ/2)
  let X := exactChannel (A+B) τ (pureDensity ψ)
  let Y := exactChannel B τ σ
  let Z := qdriftChannel p lam Hs τ σ
  change traceNorm (X - E Z) ≤ _
  rw [show X - E Z = X - E Y + E (Y - Z) by rw [map_sub]; abel]
  exact (traceNorm_add_le _ _).trans (add_le_add
    (strang_trace_le A B hA (residual_sa h Hs hsa) τ hτ ψ hψ)
    ((exactChannel_traceNorm_le A hA _ _).trans
      (qdrift_single_step_traceNorm_master_le h Hs p hsa lam τ hlam hτ hp σ)))

/-- The ideal trajectory is propagated by A+B. Evaluate both stochastic terms
after the first deterministic half step of each local comparison. -/
theorem driftSplit_trajectory_variance_bound (A : Op d) (hA : IsSelfAdjoint A)
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (lam t : ℝ) (N : ℕ)
    (ψ : Hilb d) (hψ : ‖ψ‖ = 1) (hlam : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j, (p j).toReal = h j / lam) :
    let B := ∑ j, (h j : ℂ) • Hs j
    let τ := t / (N : ℝ)
    let σ := fun r : ℕ => exactChannel A (τ/2)
      (exactChannel (A+B) (r * τ) (pureDensity ψ))
    traceNorm ((driftSplitChannel A p lam Hs τ ^ N) (pureDensity ψ) -
        exactChannel (A+B) t (pureDensity ψ)) / 2 ≤
      t ^ 3 / (N : ℝ) ^ 2 * strangCost A B +
      (τ ^ 2 / 4) * ∑ r ∈ range N, traceNorm (commutatorVariance p lam Hs B (σ r)) +
      (τ ^ 3 / 12) * ∑ r ∈ range N, qdriftCubic p lam Hs B (σ r) := by
  intro B τ σ
  let Q := driftSplitChannel A p lam Hs τ
  have hAB : IsSelfAdjoint (A+B) := hA.add (residual_sa h Hs hsa)
  have hn : (0 : ℝ) < N := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hn.le
  have hQ (X : Op d) : traceNorm (Q X) ≤ traceNorm X :=
    (exactChannel_traceNorm_le A hA (τ/2) (qdriftChannel p lam Hs τ
      (exactChannel A (τ/2) X))).trans
      ((qdriftChannel_traceNorm_le p lam Hs hsa τ _).trans
        (exactChannel_traceNorm_le A hA _ _))
  have htel := trajectory_telescoping_traceNorm_le (exactChannel (A+B) τ) Q hQ
    (pureDensity ψ) N
  rw [exactChannel_pow _ hAB τ N, show (N : ℝ) * τ = t by dsimp [τ]; field_simp] at htel
  refine (div_le_div_of_nonneg_right htel (by norm_num : (0 : ℝ) ≤ 2)).trans ?_
  let V := fun r => traceNorm (commutatorVariance p lam Hs B (σ r))
  let C := fun r => qdriftCubic p lam Hs B (σ r)
  calc
    _ ≤ (∑ r ∈ range N, (2 * (τ ^ 3 * strangCost A B) +
        (τ ^ 2 / 2 * V r + τ ^ 3 / 6 * C r))) / 2 := by
      refine div_le_div_of_nonneg_right (Finset.sum_le_sum fun r _ => ?_) (by norm_num)
      rw [exactChannel_pow _ hAB τ r]
      dsimp only [V, C, σ]
      rw [exactChannel_pureDensity]
      exact driftSplit_step A hA h Hs p hsa lam τ hlam hτ hp _
        ((Algebra.unitaryPropagator_norm_apply _ hAB _ ψ).trans hψ)
    _ = _ := by
      rw [Finset.sum_add_distrib, Finset.sum_const, card_range, nsmul_eq_mul,
        Finset.sum_add_distrib, ← Finset.mul_sum, ← Finset.mul_sum]
      have ht3 : (N : ℝ) * τ ^ 3 = t ^ 3 / (N : ℝ) ^ 2 := by
        dsimp [τ]
        field_simp
      rw [← ht3]
      dsimp only [V, C]
      ring

/-- For norm-bounded sampled terms the stochastic cubic coefficient involves
only the residual B and its sampling mass, even for large drift A. -/
theorem driftSplit_asymmetric_cubic_bound (A : Op d) (hA : IsSelfAdjoint A)
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (hnorm : ∀ j, ‖Hs j‖ ≤ 1)
    (lam t : ℝ) (N : ℕ) (ψ : Hilb d) (hψ : ‖ψ‖ = 1)
    (hlam : 0 < lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hp : ∀ j, (p j).toReal = h j / lam) :
    let B := ∑ j, (h j : ℂ) • Hs j
    let τ := t / (N : ℝ)
    let σ := fun r : ℕ => exactChannel A (τ/2)
      (exactChannel (A+B) (r * τ) (pureDensity ψ))
    traceNorm ((driftSplitChannel A p lam Hs τ ^ N) (pureDensity ψ) -
        exactChannel (A+B) t (pureDensity ψ)) / 2 ≤
      t ^ 3 / (N : ℝ) ^ 2 * strangCost A B +
      (τ ^ 2 / 4) * ∑ r ∈ range N, traceNorm (commutatorVariance p lam Hs B (σ r)) +
      (2 / 3 : ℝ) * (‖B‖ ^ 3 + lam ^ 3) * t ^ 3 / (N : ℝ) ^ 2 := by
  intro B τ σ
  have hAB : IsSelfAdjoint (A+B) := hA.add (residual_sa h Hs hsa)
  have hn : (0 : ℝ) < N := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hn.le
  have hρ : traceNorm (pureDensity ψ) ≤ 1 := by
    simpa only [pureDensity, hψ, one_mul] using traceNorm_rankOne_le ψ ψ
  have hσ (r : ℕ) : traceNorm (σ r) ≤ 1 :=
    (exactChannel_traceNorm_le A hA _ _).trans
      ((exactChannel_traceNorm_le _ hAB _ _).trans hρ)
  refine (driftSplit_trajectory_variance_bound A hA h Hs p hsa lam t N ψ hψ
    hlam ht hN hp).trans (add_le_add le_rfl ?_)
  refine (mul_le_mul_of_nonneg_left (Finset.sum_le_sum (s := range N)
    fun r _ => qdriftCubic_le p lam Hs B (σ r) hlam hnorm (hσ r))
      (by positivity : 0 ≤ τ ^ 3 / 12)).trans_eq ?_
  rw [Finset.sum_const, card_range, nsmul_eq_mul]
  dsimp [τ]
  field_simp
  ring

private theorem exact_supported {S H ρ : Op d} (hc : Commute S H) (t : ℝ)
    (hρ : S * ρ = ρ) : S * exactChannel H t ρ = exactChannel H t ρ := by
  have hu : Commute S (U H t) := (hc.smul_right (-I * (t : ℂ))).exp_right
  change S * (U H t * (ρ * _)) = U H t * (ρ * _)
  rw [← mul_assoc, hu.eq, mul_assoc, ← mul_assoc S, hρ]

/-- Invariance holds for every supported input, including mixed states.
Commutation is required term by term in the sampled residual. -/
theorem driftSplit_supported (A : Op d) (p : PMF (Fin L)) (lam : ℝ)
    (Hs : Fin L → Op d) (τ : ℝ) {S ρ : Op d} (hA : Commute S A)
    (hHs : ∀ j, Commute S (Hs j)) (hρ : S * ρ = ρ) (N : ℕ) :
    S * (driftSplitChannel A p lam Hs τ ^ N) ρ =
      (driftSplitChannel A p lam Hs τ ^ N) ρ := by
  induction N with
  | zero => exact hρ
  | succ n ih =>
    rw [pow_succ', mul_apply_eq_comp]
    apply exact_supported hA
    let X := exactChannel A (τ/2) ((driftSplitChannel A p lam Hs τ ^ n) ρ)
    have hx : S * X = X := exact_supported hA _ ih
    change S * qdriftChannel p lam Hs τ X = qdriftChannel p lam Hs τ X
    simp only [qdriftChannel, sum_apply, smul_apply, Finset.mul_sum, mul_smul_comm]
    exact Finset.sum_congr rfl fun j _ =>
      congrArg (fun Z : Op d => ((p j).toReal : ℂ) • Z) (exact_supported (hHs j) (lam * τ) hx)

/-- Zero leakage from a common invariant sector at every depth. The stronger
complex trace equality needs only that S fixes the reference and commutes
with the generators, so it applies in particular to orthogonal projections. -/
theorem driftSplit_trace_leakage_eq_zero (A : Op d) (p : PMF (Fin L)) (lam : ℝ)
    (Hs : Fin L → Op d) (τ : ℝ) {S : Op d} (hA : Commute S A)
    (hHs : ∀ j, Commute S (Hs j)) {ψ : Hilb d} (hψ : S ψ = ψ) (N : ℕ) :
    LinearMap.trace ℂ (Hilb d)
      ((1 - S) * (driftSplitChannel A p lam Hs τ ^ N) (pureDensity ψ) : Op d) = 0 := by
  have hρ : S * pureDensity ψ = pureDensity ψ := by
    ext1 x
    change S (innerSL ℂ ψ x • ψ) = innerSL ℂ ψ x • ψ
    rw [map_smul, hψ]
  rw [sub_mul, one_mul, driftSplit_supported A p lam Hs τ hA hHs hρ N, sub_self]
  exact map_zero (LinearMap.trace ℂ (Hilb d))

end SqDriftFormal.Hybrid
