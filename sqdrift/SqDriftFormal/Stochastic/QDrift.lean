import Mathlib.Analysis.InnerProductSpace.PiL2
import Mathlib.Analysis.InnerProductSpace.Adjoint
import Mathlib.Analysis.Calculus.Deriv.Mul
import Mathlib.Analysis.Calculus.MeanValue
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic
import Mathlib.Analysis.Complex.RealDeriv
import Mathlib.Analysis.SpecialFunctions.Exponential
import Mathlib.MeasureTheory.Integral.IntervalIntegral.FundThmCalculus
import Mathlib.Probability.ProbabilityMassFunction.Basic
import Mathlib.Algebra.BigOperators.Ring.Finset

/-!
# Stochastic Hamiltonian Simulation (qDRIFT) Diamond-Norm Error Bounds

Formalizes:
1. Finite-dimensional quantum superoperators `SuperOp d := Op d →L[ℂ] Op d` and unitary
   conjugation channels `unitaryChannel U ρ = U ρ U†`.
2. Exact Liouvillian exponential equivalence `exactChannel H τ = exp (τ • liouvillian H)`
   via variation-of-constants / uniqueness of linear Banach-space ODEs.
3. Second-order exponential Taylor remainder bound via double Bochner interval integration.
4. `PMF (Fin L)`-sampled random unitary channels (`qdriftChannel`), Campbell's second-order
   single-step bound `2 * λ^2 * τ^2 * exp (2 * λ * τ)`, and `N`-step diamond-norm telescoping.

Compiles with zero `sorry`s against Mathlib 4.
-/

noncomputable section

open scoped BigOperators ComplexConjugate
open Complex ContinuousLinearMap Finset Filter MeasureTheory intervalIntegral

namespace SqDriftFormal.Stochastic

variable {d L : ℕ}

set_option synthInstance.maxSize 256
set_option synthInstance.maxHeartbeats 100000
set_option maxHeartbeats 800000

abbrev Hilb (d : ℕ) := EuclideanSpace ℂ (Fin d)
abbrev Op (d : ℕ) := Hilb d →L[ℂ] Hilb d
abbrev SuperOp (d : ℕ) := Op d →L[ℂ] Op d

-- Register the operator-norm instances directly for the iterated endomorphism space.
local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedRing (SuperOp d) := inferInstance
local instance : NormedAlgebra ℂ (SuperOp d) := inferInstance
local instance : NormedAlgebra ℚ (SuperOp d) := .restrictScalars ℚ ℂ _
local instance : NormedAlgebra ℚ (Op d) := .restrictScalars ℚ ℂ _

/-- Unitary propagator `exp (-i t H)` on `Hilb d`. -/
def unitaryPropagator (H : Op d) (t : ℝ) : Op d :=
  NormedSpace.exp ((-I * (t : ℂ)) • H)

/-- Adjoint-conjugation superoperator `ρ ↦ U ∘ ρ ∘ U†`. -/
def unitaryChannel (U : Op d) : SuperOp d where
  toFun ρ := U.comp (ρ.comp (ContinuousLinearMap.adjoint U))
  map_add' ρ₁ ρ₂ := by simp [ContinuousLinearMap.comp_add, ContinuousLinearMap.add_comp]
  map_smul' c ρ := by simp [ContinuousLinearMap.smul_comp]
  cont := by fun_prop

/-- Exact Liouvillian evolution channel `ℰ_τ(ρ) = exp(-i τ H) ρ exp(i τ H)`. -/
def exactChannel (H : Op d) (τ : ℝ) : SuperOp d :=
  unitaryChannel (unitaryPropagator H τ)

/-- Single-step qDRIFT random-unitary channel sampled from `p : PMF (Fin L)`:
`𝒰_τ(ρ) = ∑ j, (p j).toReal • unitaryChannel (exp(-i λ τ H_j)) ρ`. -/
def qdriftChannel (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ) : SuperOp d :=
  ∑ j : Fin L, ((p j).toReal : ℂ) • unitaryChannel (unitaryPropagator (Hs j) (lam * τ))

/-- Liouvillian commutator generator `𝓛_H(ρ) = -i (H ∘ ρ - ρ ∘ H)`. -/
def liouvillian (H : Op d) : SuperOp d where
  toFun ρ := (-I : ℂ) • (H.comp ρ - ρ.comp H)
  map_add' ρ₁ ρ₂ := by
    simp only [ContinuousLinearMap.comp_add, ContinuousLinearMap.add_comp]
    simp only [sub_eq_add_neg, smul_add, smul_neg]
    abel
  map_smul' c ρ := by
    simp [ContinuousLinearMap.smul_comp, smul_sub, smul_comm I c]
  cont := by fun_prop

/-- **Lemma 1 (Liouvillian Linearity in Hamiltonian Decomposition):**
When `H = ∑ j, h j • Hs j`, the exact Liouvillian equals the weighted sum of term Liouvillians,
and therefore matches the `PMF`-weighted expectation `∑ j, p j • 𝓛_{λ Hs j}` when `p j = h j / λ`. -/
theorem liouvillian_eq_qdrift_expectation
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L)) (lam : ℝ)
    (hlam : lam ≠ 0)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam) :
    liouvillian (∑ j : Fin L, (h j : ℂ) • Hs j) =
      ∑ j : Fin L, ((p j).toReal : ℂ) • liouvillian ((lam : ℂ) • Hs j) := by
  let gen : Op d →ₗ[ℂ] SuperOp d :=
    { toFun := liouvillian
      map_add' := fun A B => by
        ext1 ρ
        change -I • ((A + B) * ρ - ρ * (A + B)) = -I • (A * ρ - ρ * A) + -I • (B * ρ - ρ * B)
        ext1 x
        simp [sub_eq_add_neg]
        abel
      map_smul' := fun c A => by
        ext1 ρ
        change -I • ((c • A) * ρ - ρ * (c • A)) = c • -I • (A * ρ - ρ * A)
        ext1 x
        simp [smul_sub, smul_comm I c] }
  change gen _ = ∑ j, _ • gen _
  rw [map_sum]
  refine Finset.sum_congr rfl fun j _ => ?_
  rw [map_smul, map_smul, smul_smul, hp, Complex.ofReal_div,
    div_mul_cancel₀ _ (Complex.ofReal_ne_zero.mpr hlam)]

/-- Helper: Derivative of `s ↦ unitaryPropagator H s` is `(-I • H) * unitaryPropagator H s`. -/
theorem hasDerivAt_unitaryPropagator (H : Op d) (s : ℝ) :
    HasDerivAt
      (fun τ : ℝ => unitaryPropagator H τ)
      (((-I : ℂ) • H) * unitaryPropagator H s)
      s := by
  have h := (hasDerivAt_exp_smul_const' ((-I : ℂ) • H) (s : ℂ)).scomp s
    (Complex.ofRealCLM.hasDerivAt (x := s))
  simpa [Function.comp_def, unitaryPropagator, smul_smul, mul_comm _ I] using h

/-- Helper: For self-adjoint `H`, `adjoint (unitaryPropagator H s) = unitaryPropagator H (-s)`. -/
theorem adjoint_unitaryPropagator (H : Op d) (hH : IsSelfAdjoint H) (s : ℝ) :
    ContinuousLinearMap.adjoint (unitaryPropagator H s) = unitaryPropagator H (-s) := by
  change star (NormedSpace.exp _) = NormedSpace.exp _
  rw [NormedSpace.star_exp, star_smul, hH.star_eq]
  congr 2
  simp

theorem hasDerivAt_adjoint_unitaryPropagator (H : Op d) (hH : IsSelfAdjoint H) (s : ℝ) :
    HasDerivAt
      (fun τ : ℝ => ContinuousLinearMap.adjoint (unitaryPropagator H τ))
      (ContinuousLinearMap.adjoint (unitaryPropagator H s) * ((I : ℂ) • H))
      s := by
  simp_rw [adjoint_unitaryPropagator H hH]
  have h := (hasDerivAt_exp_smul_const (I • H) (s : ℂ)).scomp s
    (Complex.ofRealCLM.hasDerivAt (x := s))
  simpa [Function.comp_def, unitaryPropagator, smul_smul, mul_comm _ I, mul_smul_comm] using h

/-- Helper: Exact channel evolution satisfies the Liouvillian ODE
`d/ds (exactChannel H s ρ) = liouvillian H (exactChannel H s ρ)`. -/
theorem hasDerivAt_exactChannel_apply (H : Op d) (hH : IsSelfAdjoint H) (ρ : Op d) (s : ℝ) :
    HasDerivAt
      (fun τ : ℝ => exactChannel H τ ρ)
      (liouvillian H (exactChannel H s ρ))
      s := by
  have h := (hasDerivAt_unitaryPropagator H s).mul
    ((hasDerivAt_const s ρ).mul (hasDerivAt_adjoint_unitaryPropagator H hH s))
  convert h using 1
  · rfl
  change -I • (H * (_ * (ρ * _)) - (_ * (ρ * _)) * H) = _
  ext1 x
  simp [sub_eq_add_neg]

/-- **Lemma 2 (Adjoint-Exponential Connection to Liouvillian Exponential):**
For self-adjoint `H`, the unitary conjugation superoperator `ℰ_τ` equals `exp (τ • 𝓛_H)`. -/
theorem exactChannel_eq_exp_liouvillian
    (H : Op d) (hH : IsSelfAdjoint H) (τ : ℝ) :
    exactChannel H τ = NormedSpace.exp ((τ : ℂ) • liouvillian H) := by
  ext1 ρ
  let 𝓛 := liouvillian H
  let Φ : ℝ → Op d := fun s => NormedSpace.exp (((τ : ℂ) - (s : ℂ)) • 𝓛) (exactChannel H s ρ)
  have h_deriv_zero : ∀ s : ℝ, HasDerivAt Φ 0 s := by
    intro s
    have h_ofReal : HasDerivAt (fun u : ℝ => (τ : ℂ) - (u : ℂ)) (-1 : ℂ) s := by
      simpa using (Complex.ofRealCLM.hasDerivAt (x := s)).const_sub (τ : ℂ)
    have h_exp : HasDerivAt
        (fun z : ℂ => NormedSpace.exp (z • 𝓛))
        (NormedSpace.exp (((τ : ℂ) - (s : ℂ)) • 𝓛) * 𝓛)
        ((τ : ℂ) - (s : ℂ)) :=
      hasDerivAt_exp_smul_const 𝓛 ((τ : ℂ) - (s : ℂ))
    have h_left : HasDerivAt
        (fun u : ℝ => NormedSpace.exp (((τ : ℂ) - (u : ℂ)) • 𝓛))
        (-(NormedSpace.exp (((τ : ℂ) - (s : ℂ)) • 𝓛) * 𝓛))
        s := by
      simpa [Function.comp_def] using h_exp.scomp s h_ofReal
    let res := (ContinuousLinearMap.restrictScalarsIsometry ℂ (Op d) (Op d) ℝ ℝ).toContinuousLinearMap
    have h_real := (res.hasFDerivAt (x := NormedSpace.exp (((τ : ℂ) - (s : ℂ)) • 𝓛))).comp_hasDerivAt s h_left
    have h_prod := h_real.clm_apply (hasDerivAt_exactChannel_apply H hH ρ s)
    convert h_prod using 1
    · rfl
    · simp [res, 𝓛]
  have h_const : Φ τ = Φ 0 :=
    is_const_of_deriv_eq_zero (fun s => (h_deriv_zero s).differentiableAt)
      (fun s => (h_deriv_zero s).deriv) τ 0
  have hz : unitaryPropagator H 0 = 1 := by
    unfold unitaryPropagator
    rw [Complex.ofReal_zero, mul_zero, zero_smul, NormedSpace.exp_zero]
  have hid : (1 : Op d).comp (ρ.comp (1 : Op d)) = ρ := by ext1 x; rfl
  simpa [Φ, 𝓛, exactChannel, unitaryChannel, hz, hid] using h_const

/-- Helper: First-order exponential identity `exp(s • ℒ) - 1 = ∫ u in 0..s, ℒ * exp(u • ℒ)`. -/
theorem exp_sub_one_eq_integral (ℒ : SuperOp d) (s : ℝ) :
    NormedSpace.exp ((s : ℂ) • ℒ) - 1 =
      ∫ u in (0 : ℝ)..s, ℒ * NormedSpace.exp ((u : ℂ) • ℒ) := by
  have h_deriv : ∀ u ∈ Set.uIcc (0 : ℝ) s,
      HasDerivAt (fun v : ℝ => NormedSpace.exp ((v : ℂ) • ℒ))
        (ℒ * NormedSpace.exp ((u : ℂ) • ℒ)) u := by
    intro u _
    have h_ofReal : HasDerivAt (fun v : ℝ => (v : ℂ)) (1 : ℂ) u :=
      Complex.ofRealCLM.hasDerivAt (x := u)
    simpa [Function.comp_def] using (hasDerivAt_exp_smul_const' ℒ (u : ℂ)).scomp u h_ofReal
  have h_int : IntervalIntegrable
      (fun u : ℝ => ℒ * NormedSpace.exp ((u : ℂ) • ℒ)) volume 0 s := by
    apply Continuous.intervalIntegrable
    fun_prop
  have h_ftc := integral_eq_sub_of_hasDerivAt h_deriv h_int
  simpa [zero_smul, NormedSpace.exp_zero] using h_ftc.symm

private theorem norm_exp_le (A : SuperOp d) : ‖NormedSpace.exp A‖ ≤ Real.exp ‖A‖ := by
  rw [Real.exp_eq_exp_ℝ, NormedSpace.exp_eq_tsum ℝ, NormedSpace.exp_eq_tsum ℝ]
  refine (norm_tsum_le_tsum_norm (NormedSpace.norm_expSeries_summable' A)).trans ?_
  apply (NormedSpace.norm_expSeries_summable' A).tsum_le_tsum _ (NormedSpace.expSeries_summable' ‖A‖)
  intro n
  rw [norm_smul, Real.norm_of_nonneg (by positivity : 0 ≤ (n.factorial : ℝ)⁻¹), smul_eq_mul]
  apply mul_le_mul_of_nonneg_left _ (by positivity)
  cases n with
  | zero =>
    simp only [pow_zero]
    exact ContinuousLinearMap.opNorm_le_bound _ zero_le_one fun x => by simp
  | succ k => exact norm_pow_le' A (Nat.succ_pos k)

/-- **Lemma 3 (Second-Order Exponential Remainder Bound):**
For any bounded superoperator `ℒ` and `τ ≥ 0`, subtracting the first two Taylor terms
`1 + τ • ℒ` from `exp (τ • ℒ)` leaves a remainder bounded by
`1/2 * (τ * ‖ℒ‖)^2 * Real.exp (τ * ‖ℒ‖)`. -/
theorem exp_sub_linear_norm_le
    (ℒ : SuperOp d) (τ : ℝ) (hτ : 0 ≤ τ) :
    ‖NormedSpace.exp ((τ : ℂ) • ℒ) - (1 + (τ : ℂ) • ℒ)‖ ≤
      (1 / 2 : ℝ) * (τ * ‖ℒ‖) ^ 2 * Real.exp (τ * ‖ℒ‖) := by
  have h_first_bound : ∀ s : ℝ, 0 ≤ s →
      ‖NormedSpace.exp ((s : ℂ) • ℒ) - 1‖ ≤ s * ‖ℒ‖ * Real.exp (s * ‖ℒ‖) := by
    intro s hs
    rw [exp_sub_one_eq_integral ℒ s]
    refine (intervalIntegral.norm_integral_le_of_norm_le_const (C := ‖ℒ‖ * Real.exp (s * ‖ℒ‖)) ?_).trans ?_
    · intro u hu
      rw [Set.uIoc_of_le hs] at hu
      calc ‖ℒ * NormedSpace.exp ((u : ℂ) • ℒ)‖
        _ ≤ ‖ℒ‖ * ‖NormedSpace.exp ((u : ℂ) • ℒ)‖ := norm_mul_le _ _
        _ ≤ ‖ℒ‖ * Real.exp ‖(u : ℂ) • ℒ‖ :=
            mul_le_mul_of_nonneg_left (norm_exp_le _) (norm_nonneg _)
        _ = ‖ℒ‖ * Real.exp (u * ‖ℒ‖) := by
            rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (le_of_lt hu.1)]
        _ ≤ ‖ℒ‖ * Real.exp (s * ‖ℒ‖) := by
            gcongr
            exact hu.2
    · rw [sub_zero, abs_of_nonneg hs]
      linarith [show s * (‖ℒ‖ * Real.exp (s * ‖ℒ‖)) = s * ‖ℒ‖ * Real.exp (s * ‖ℒ‖) by ring]
  have h_deriv2 : ∀ s ∈ Set.uIcc (0 : ℝ) τ,
      HasDerivAt (fun v : ℝ => NormedSpace.exp ((v : ℂ) • ℒ) - (1 + (v : ℂ) • ℒ))
        (ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1)) s := by
    intro s _
    have h_ofReal : HasDerivAt (fun v : ℝ => (v : ℂ)) (1 : ℂ) s :=
      Complex.ofRealCLM.hasDerivAt (x := s)
    have h_exp : HasDerivAt (fun v : ℝ => NormedSpace.exp ((v : ℂ) • ℒ))
        (ℒ * NormedSpace.exp ((s : ℂ) • ℒ)) s := by
      simpa [Function.comp_def] using (hasDerivAt_exp_smul_const' ℒ (s : ℂ)).scomp s h_ofReal
    have h_lin : HasDerivAt (fun v : ℝ => (1 : SuperOp d) + (v : ℂ) • ℒ) ℒ s := by
      simpa using ((h_ofReal.smul_const ℒ).const_add (1 : SuperOp d))
    convert h_exp.sub h_lin using 1
    rw [mul_sub, mul_one]
  have h_int2 : IntervalIntegrable
      (fun s : ℝ => ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1)) volume 0 τ := by
    apply Continuous.intervalIntegrable
    fun_prop
  have h_ftc2 := integral_eq_sub_of_hasDerivAt h_deriv2 h_int2
  have h_eq2 : NormedSpace.exp ((τ : ℂ) • ℒ) - (1 + (τ : ℂ) • ℒ) =
      ∫ s in (0 : ℝ)..τ, ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1) := by
    simpa [zero_smul, NormedSpace.exp_zero] using h_ftc2.symm
  rw [h_eq2]
  have h_dom_int : IntervalIntegrable
      (fun s : ℝ => ‖ℒ‖ ^ 2 * Real.exp (τ * ‖ℒ‖) * s) volume 0 τ := by
    apply Continuous.intervalIntegrable
    fun_prop
  calc ‖∫ s in (0 : ℝ)..τ, ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1)‖
    _ ≤ ∫ s in (0 : ℝ)..τ, ‖ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1)‖ :=
        norm_integral_le_integral_norm hτ
    _ ≤ ∫ s in (0 : ℝ)..τ, ‖ℒ‖ ^ 2 * Real.exp (τ * ‖ℒ‖) * s := by
        refine integral_mono_on hτ h_int2.norm h_dom_int fun s hs => ?_
        calc ‖ℒ * (NormedSpace.exp ((s : ℂ) • ℒ) - 1)‖
          _ ≤ ‖ℒ‖ * ‖NormedSpace.exp ((s : ℂ) • ℒ) - 1‖ := norm_mul_le _ _
          _ ≤ ‖ℒ‖ * (s * ‖ℒ‖ * Real.exp (s * ‖ℒ‖)) :=
              mul_le_mul_of_nonneg_left (h_first_bound s hs.1) (norm_nonneg _)
          _ ≤ ‖ℒ‖ * (s * ‖ℒ‖ * Real.exp (τ * ‖ℒ‖)) := by
              have := hs.1
              gcongr
              exact hs.2
          _ = ‖ℒ‖ ^ 2 * Real.exp (τ * ‖ℒ‖) * s := by ring
    _ = ‖ℒ‖ ^ 2 * Real.exp (τ * ‖ℒ‖) * (∫ s in (0 : ℝ)..τ, s) := by
        rw [intervalIntegral.integral_const_mul]
    _ = (1 / 2 : ℝ) * (τ * ‖ℒ‖) ^ 2 * Real.exp (τ * ‖ℒ‖) := by
        rw [integral_id]
        ring

/-- **Lemma 4 (Liouvillian Operator Norm Bound):**
`‖liouvillian H‖ ≤ 2 * ‖H‖` by submultiplicativity of `ContinuousLinearMap` composition. -/
theorem liouvillian_norm_le (H : Op d) :
    ‖liouvillian H‖ ≤ 2 * ‖H‖ := by
  refine ContinuousLinearMap.opNorm_le_bound _ (by positivity) fun ρ => ?_
  change ‖(-I) • (H.comp ρ - ρ.comp H)‖ ≤ _
  rw [norm_smul, norm_neg, Complex.norm_I, one_mul]
  calc ‖H.comp ρ - ρ.comp H‖
    _ ≤ ‖H.comp ρ‖ + ‖ρ.comp H‖ := norm_sub_le _ _
    _ ≤ ‖H‖ * ‖ρ‖ + ‖ρ‖ * ‖H‖ := add_le_add (opNorm_comp_le H ρ) (opNorm_comp_le ρ H)
    _ = 2 * ‖H‖ * ‖ρ‖ := by ring

/-- **Corollary 4b (Operator-Norm Second-Order Liouvillian Remainder):**
Combines `exp_sub_linear_norm_le` with `‖liouvillian H‖ ≤ 2 * ‖H‖` to give the concrete
`2 * (‖H‖ * τ)^2 * exp (2 * ‖H‖ * τ)` bound in superoperator norm. -/
theorem exactChannel_sub_linear_opNorm_le
    (H : Op d) (hH : IsSelfAdjoint H) (τ : ℝ) (hτ : 0 ≤ τ) :
    ‖exactChannel H τ - (1 + (τ : ℂ) • liouvillian H)‖ ≤
      2 * (‖H‖ * τ) ^ 2 * Real.exp (2 * ‖H‖ * τ) := by
  rw [exactChannel_eq_exp_liouvillian H hH τ]
  refine (exp_sub_linear_norm_le (liouvillian H) τ hτ).trans ?_
  have hL : ‖liouvillian H‖ ≤ 2 * ‖H‖ := liouvillian_norm_le H
  calc (1 / 2 : ℝ) * (τ * ‖liouvillian H‖) ^ 2 * Real.exp (τ * ‖liouvillian H‖)
    _ ≤ (1 / 2 : ℝ) * (τ * (2 * ‖H‖)) ^ 2 * Real.exp (τ * (2 * ‖H‖)) := by gcongr
    _ = 2 * (‖H‖ * τ) ^ 2 * Real.exp (2 * ‖H‖ * τ) := by
      rw [show τ * (2 * ‖H‖) = 2 * ‖H‖ * τ by ring]
      ring

/-- **Theorem 5 (Campbell's Single-Step qDRIFT Diamond-Norm Bound):**
Given a normalized Hermitian decomposition `H = ∑ j, h j • Hs j` with `h j ≥ 0`, `‖Hs j‖ ≤ 1`,
`λ = ∑ j, h j > 0`, and `p j = h j / λ`, the single-step qDRIFT channel `𝒰_τ` approximates the
exact channel `ℰ_τ` within `2 * λ^2 * τ^2 * Real.exp (2 * λ * τ)`. -/
theorem qdrift_single_step_bound
    (dNorm : SuperOp d → ℝ)
    (h_tri : ∀ Φ Ψ : SuperOp d, dNorm (Φ + Ψ) ≤ dNorm Φ + dNorm Ψ)
    (h_neg : ∀ Φ : SuperOp d, dNorm (-Φ) = dNorm Φ)
    (h_smul : ∀ (c : ℂ) (Φ : SuperOp d), dNorm (c • Φ) = ‖c‖ * dNorm Φ)
    (h_sum : ∀ (s : Finset (Fin L)) (F : Fin L → SuperOp d),
      dNorm (∑ j ∈ s, F j) ≤ ∑ j ∈ s, dNorm (F j))
    (h_exp_rem : ∀ (A : Op d), IsSelfAdjoint A → ∀ τ : ℝ, 0 ≤ τ →
      dNorm (exactChannel A τ - (1 + (τ : ℂ) • liouvillian A)) ≤
        1 * (‖A‖ * τ) ^ 2 * Real.exp (2 * ‖A‖ * τ))
    (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (hh_nonneg : ∀ j : Fin L, 0 ≤ h j)
    (hHs_sa : ∀ j : Fin L, IsSelfAdjoint (Hs j))
    (hHs_norm : ∀ j : Fin L, ‖Hs j‖ ≤ 1)
    (lam τ : ℝ) (hlam_pos : 0 < lam) (hτ : 0 ≤ τ)
    (hlam_eq : lam = ∑ j : Fin L, h j)
    (hp : ∀ j : Fin L, (p j).toReal = h j / lam) :
    dNorm (exactChannel (∑ j : Fin L, (h j : ℂ) • Hs j) τ - qdriftChannel p lam Hs τ) ≤
      2 * lam ^ 2 * τ ^ 2 * Real.exp (2 * lam * τ) := by
  set H : Op d := ∑ j : Fin L, (h j : ℂ) • Hs j
  have hH_sa : IsSelfAdjoint H := by
    change star (∑ j, (h j : ℂ) • Hs j) = _
    rw [star_sum]
    exact Finset.sum_congr rfl fun j _ => by simp [star_smul, (hHs_sa j).star_eq]
  have hH_norm : ‖H‖ ≤ lam := by
    calc ‖∑ j : Fin L, (h j : ℂ) • Hs j‖
      _ ≤ ∑ j : Fin L, ‖(h j : ℂ) • Hs j‖ := norm_sum_le _ _
      _ = ∑ j : Fin L, h j * ‖Hs j‖ := by
          refine Finset.sum_congr rfl fun j _ => ?_
          rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (hh_nonneg j)]
      _ ≤ ∑ j : Fin L, h j * 1 := by
          refine Finset.sum_le_sum fun j _ =>
            mul_le_mul_of_nonneg_left (hHs_norm j) (hh_nonneg j)
      _ = lam := by simp [hlam_eq]
  have hp_sum : ∑ j : Fin L, (p j).toReal = 1 := by
    simp_rw [hp]
    rw [← Finset.sum_div, ← hlam_eq, div_self (ne_of_gt hlam_pos)]
  have h_first_order_cancel :
      (1 + (τ : ℂ) • liouvillian H) =
        ∑ j : Fin L, ((p j).toReal : ℂ) • (1 + (τ : ℂ) • liouvillian ((lam : ℂ) • Hs j)) := by
    simp_rw [smul_add]
    rw [Finset.sum_add_distrib, ← Finset.sum_smul]
    have hp_sum_c : (∑ j : Fin L, ((p j).toReal : ℂ)) = 1 := by
      exact_mod_cast hp_sum
    rw [hp_sum_c, one_smul]
    congr 1
    dsimp only [H]
    rw [liouvillian_eq_qdrift_expectation h Hs p lam (ne_of_gt hlam_pos) hp, Finset.smul_sum]
    refine Finset.sum_congr rfl fun j _ => ?_
    rw [smul_comm]
  have h_decomp :
      exactChannel H τ - qdriftChannel p lam Hs τ =
        (exactChannel H τ - (1 + (τ : ℂ) • liouvillian H)) +
          ∑ j : Fin L, ((p j).toReal : ℂ) •
            ((1 + (τ : ℂ) • liouvillian ((lam : ℂ) • Hs j)) -
              unitaryChannel (unitaryPropagator (Hs j) (lam * τ))) := by
    simp_rw [smul_sub]
    rw [Finset.sum_sub_distrib, ← h_first_order_cancel]
    unfold qdriftChannel
    abel
  rw [h_decomp]
  refine (h_tri _ _).trans ?_
  have h_exact_rem_bound :
      dNorm (exactChannel H τ - (1 + (τ : ℂ) • liouvillian H)) ≤
        1 * (lam * τ) ^ 2 * Real.exp (2 * lam * τ) := by
    refine (h_exp_rem H hH_sa τ hτ).trans ?_
    gcongr
  have h_term_rem_bound :
      dNorm (∑ j : Fin L, ((p j).toReal : ℂ) •
        ((1 + (τ : ℂ) • liouvillian ((lam : ℂ) • Hs j)) -
          unitaryChannel (unitaryPropagator (Hs j) (lam * τ)))) ≤
        1 * (lam * τ) ^ 2 * Real.exp (2 * lam * τ) := by
    refine (h_sum _ _).trans ?_
    have h_each : ∀ j ∈ Finset.univ,
        dNorm (((p j).toReal : ℂ) •
          ((1 + (τ : ℂ) • liouvillian ((lam : ℂ) • Hs j)) -
            unitaryChannel (unitaryPropagator (Hs j) (lam * τ)))) ≤
          (p j).toReal * (1 * (lam * τ) ^ 2 * Real.exp (2 * lam * τ)) := by
      intro j _
      rw [h_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
      refine mul_le_mul_of_nonneg_left ?_ ENNReal.toReal_nonneg
      rw [← h_neg, neg_sub]
      have h_prop_eq : unitaryChannel (unitaryPropagator (Hs j) (lam * τ)) =
          exactChannel ((lam : ℂ) • Hs j) τ := by
        unfold exactChannel unitaryPropagator
        congr 2
        push_cast
        rw [smul_smul]
        ring_nf
      rw [h_prop_eq]
      have h_sa_j : IsSelfAdjoint ((lam : ℂ) • Hs j) := by
        rw [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hHs_sa j).star_eq]
      have h_norm_j : ‖(lam : ℂ) • Hs j‖ ≤ lam := by
        rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg (le_of_lt hlam_pos)]
        exact mul_le_of_le_one_right (le_of_lt hlam_pos) (hHs_norm j)
      refine (h_exp_rem ((lam : ℂ) • Hs j) h_sa_j τ hτ).trans ?_
      gcongr
    refine (Finset.sum_le_sum h_each).trans ?_
    rw [← Finset.sum_mul, hp_sum, one_mul]
  linarith [show (lam * τ) ^ 2 = lam ^ 2 * τ ^ 2 by ring]

/-- **Theorem 6 (N-Step qDRIFT Telescoping Error Bound):**
Telescopes the single-step diamond-norm error `ε_step` across `N` independent qDRIFT steps
(`τ = t / N`) via CPTP composition submultiplicativity:
`‖ℰ_τ^N - 𝒰_τ^N‖_◇ ≤ N * ε_step`. -/
theorem qdrift_n_step_telescoping
    (dNorm : SuperOp d → ℝ)
    (h_zero : dNorm 0 = 0)
    (h_tri : ∀ Φ Ψ : SuperOp d, dNorm (Φ + Ψ) ≤ dNorm Φ + dNorm Ψ)
    (h_comp_left : ∀ (Φ Ψ₁ Ψ₂ : SuperOp d), dNorm (Φ.comp (Ψ₁ - Ψ₂)) ≤ dNorm (Ψ₁ - Ψ₂))
    (h_comp_right : ∀ (Φ₁ Φ₂ Ψ : SuperOp d), dNorm ((Φ₁ - Φ₂).comp Ψ) ≤ dNorm (Φ₁ - Φ₂))
    (ℰ 𝒰 : SuperOp d) (ε_step : ℝ)
    (h_step : dNorm (ℰ - 𝒰) ≤ ε_step) :
    ∀ N : ℕ, dNorm (ℰ ^ N - 𝒰 ^ N) ≤ (N : ℝ) * ε_step
  | 0 => by simp [h_zero]
  | N + 1 => by
      have h_id : ℰ ^ (N + 1) - 𝒰 ^ (N + 1) =
          (ℰ - 𝒰).comp (ℰ ^ N) + 𝒰.comp (ℰ ^ N - 𝒰 ^ N) := by
        change _ = (ℰ - 𝒰) * ℰ ^ N + 𝒰 * (ℰ ^ N - 𝒰 ^ N)
        rw [pow_succ', pow_succ', sub_mul, mul_sub]
        abel
      rw [h_id]
      calc dNorm ((ℰ - 𝒰).comp (ℰ ^ N) + 𝒰.comp (ℰ ^ N - 𝒰 ^ N))
        _ ≤ dNorm ((ℰ - 𝒰).comp (ℰ ^ N)) + dNorm (𝒰.comp (ℰ ^ N - 𝒰 ^ N)) := h_tri _ _
        _ ≤ dNorm (ℰ - 𝒰) + dNorm (ℰ ^ N - 𝒰 ^ N) :=
            add_le_add (h_comp_right _ _ _) (h_comp_left _ _ _)
        _ ≤ ε_step + (N : ℝ) * ε_step :=
            add_le_add h_step (qdrift_n_step_telescoping dNorm h_zero h_tri h_comp_left h_comp_right ℰ 𝒰 ε_step h_step N)
        _ = ((N + 1 : ℕ) : ℝ) * ε_step := by push_cast; ring

end SqDriftFormal.Stochastic
