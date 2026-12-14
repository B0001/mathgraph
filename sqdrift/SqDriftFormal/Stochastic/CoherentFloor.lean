module

public import SqDriftFormal.Hybrid.ErrorBudget
public import Mathlib.Analysis.InnerProductSpace.Positive
public import Mathlib.Analysis.InnerProductSpace.Trace

/-!
# Coherent floor of averaged qDRIFT

Let `Uⱼ = exp(-i λ τ Hⱼ)` be the sampled qDRIFT unitaries, `𝒬 = ∑ⱼ pⱼ Uⱼ (·) Uⱼ†` the averaged
channel and `Ū = ∑ⱼ pⱼ Uⱼ` (`qdriftMean`) the first moment of one sampled step. For the random
product `W` of `N` independent steps,

  `E[W ρ W†] = 𝒬^N ρ = Ū^N ρ Ū^N† + C_N`,  `C_N ⪰ 0`  (`coherent_floor`).

The averaged state never drops below the coherent part evolved by the averaged step. Hence
`|⟪b, Ū^N ψ₀⟫|² ≤ ⟪b, 𝒬^N(|ψ₀⟩⟨ψ₀|) b⟫` for every vector `b` (`coverage_floor`).

For Pauli-type terms (`Hⱼ² = 1`) with `pⱼ = hⱼ / λ`, the first moment is
`Ū = cos(λτ) 1 - i (sin(λτ)/λ) H` with `H = ∑ⱼ hⱼ Hⱼ` (`qdriftMean_pauli`; Günther et al.,
arXiv:2503.05647, Eq. (8)). So `Ū` commutes with every symmetry of `H` and keeps a fixed vector
of that symmetry fixed (`qdriftMean_pow_apply_of_fixed`). If the terms are also self-adjoint, the
averaged state of a unit reference fixed by an orthogonal projection `S` commuting with `H` has
trace at most `1 - ‖Ū^N ψ₀‖²` outside the range of `S` (`trace_leakage_le`).

`miss_prob_le` bounds the averaged miss probability after `S ≥ 1` independent tries by the
one-try miss probability.
-/

@[expose] public section

noncomputable section

open scoped BigOperators InnerProductSpace InnerProduct ComplexOrder
open Complex ContinuousLinearMap

namespace SqDriftFormal.Stochastic

open SqDriftFormal.Hybrid (pureDensity)

variable {d L : ℕ}

-- Same operator-norm instance path as `QDrift`; the big-operator ring lemmas below need it.
local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedAlgebra ℚ (Op d) := .restrictScalars ℚ ℂ _

/-- The averaged qDRIFT step `Ū = ∑ⱼ pⱼ exp(-i λ τ Hⱼ)`: the first moment of one sampled unitary. -/
def qdriftMean (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ) : Op d :=
  ∑ j, ((p j).toReal : ℂ) • unitaryPropagator (Hs j) (lam * τ)

/-- The real weights of a `PMF` on `Fin L` sum to one. -/
theorem pmf_toReal_sum (p : PMF (Fin L)) : ∑ j, (p j).toReal = 1 := by
  have h := p.tsum_coe
  rw [tsum_fintype] at h
  rw [← ENNReal.toReal_sum fun j _ => p.apply_ne_top j, h, ENNReal.toReal_one]

private theorem weight_nonneg (p : PMF (Fin L)) (j : Fin L) : (0 : ℂ) ≤ ((p j).toReal : ℂ) :=
  Complex.zero_le_real.mpr ENNReal.toReal_nonneg

/-- Weighted variance identity: averaging `Aⱼ X A'ⱼ` and subtracting the product of the averages
leaves the weighted average of the centered products. -/
private theorem sum_conj_sub_conj_mean {ι : Type*} (s : Finset ι) (w : ι → ℂ)
    (hw : ∑ j ∈ s, w j = 1) (A A' : ι → Op d) (X : Op d) :
    ∑ j ∈ s, w j • (A j * (X * A' j)) -
        (∑ j ∈ s, w j • A j) * (X * ∑ j ∈ s, w j • A' j) =
      ∑ j ∈ s, w j • ((A j - ∑ i ∈ s, w i • A i) * (X * (A' j - ∑ i ∈ s, w i • A' i))) := by
  set M := ∑ i ∈ s, w i • A i
  set M' := ∑ i ∈ s, w i • A' i
  have h1 : ∑ j ∈ s, w j • (A j * (X * M')) = M * (X * M') := by
    simp only [M, Finset.sum_mul, smul_mul_assoc]
  have h2 : ∑ j ∈ s, w j • (M * (X * A' j)) = M * (X * M') := by
    simp only [M', Finset.mul_sum, mul_smul_comm]
  have h3 : ∑ j ∈ s, w j • (M * (X * M')) = M * (X * M') := by
    rw [← Finset.sum_smul, hw, one_smul]
  simp only [sub_mul, mul_sub, smul_sub, Finset.sum_sub_distrib, h1, h2, h3, sub_self, sub_zero]

/-- **One-step identity.** The averaged channel exceeds conjugation by the mean step by the
weighted average of conjugations by the centered steps `Uⱼ - Ū`. No unitarity is needed. -/
theorem qdriftChannel_sub_conj_mean (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    (X : Op d) :
    qdriftChannel p lam Hs τ X - qdriftMean p lam Hs τ ∘L X ∘L (qdriftMean p lam Hs τ)† =
      ∑ j, ((p j).toReal : ℂ) •
        ((unitaryPropagator (Hs j) (lam * τ) - qdriftMean p lam Hs τ) ∘L X ∘L
          (unitaryPropagator (Hs j) (lam * τ) - qdriftMean p lam Hs τ)†) := by
  have hM : qdriftMean p lam Hs τ =
      ∑ j, ((p j).toReal : ℂ) • unitaryPropagator (Hs j) (lam * τ) := rfl
  have hQ : qdriftChannel p lam Hs τ X = ∑ j, ((p j).toReal : ℂ) •
      (unitaryPropagator (Hs j) (lam * τ) * (X * (unitaryPropagator (Hs j) (lam * τ))†)) := by
    simp only [qdriftChannel, sum_apply, smul_apply]
    rfl
  have hadj : (qdriftMean p lam Hs τ)† =
      ∑ j, ((p j).toReal : ℂ) • (unitaryPropagator (Hs j) (lam * τ))† := by
    simp only [hM, map_sum, map_smulₛₗ, Complex.conj_ofReal]
  have h := sum_conj_sub_conj_mean Finset.univ (fun j => ((p j).toReal : ℂ))
    (by exact_mod_cast pmf_toReal_sum p) (fun j => unitaryPropagator (Hs j) (lam * τ))
    (fun j => (unitaryPropagator (Hs j) (lam * τ))†) X
  rw [← hM, ← hadj, ← hQ] at h
  simp only [← mul_def, LinearIsometryEquiv.map_sub]
  exact h

/-- The averaged channel maps positive operators to positive operators. -/
theorem qdriftChannel_isPositive (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    {X : Op d} (hX : X.IsPositive) : (qdriftChannel p lam Hs τ X).IsPositive := by
  simp only [qdriftChannel, sum_apply, smul_apply]
  exact isPositive_sum _ fun j _ => (hX.conj_adjoint _).smul_of_nonneg (weight_nonneg p j)

/-- One averaged step dominates conjugation by the mean step on positive operators. -/
theorem qdriftChannel_sub_conj_mean_isPositive (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d)
    (τ : ℝ) {X : Op d} (hX : X.IsPositive) :
    (qdriftChannel p lam Hs τ X -
      qdriftMean p lam Hs τ ∘L X ∘L (qdriftMean p lam Hs τ)†).IsPositive := by
  rw [qdriftChannel_sub_conj_mean]
  exact isPositive_sum _ fun j _ => (hX.conj_adjoint _).smul_of_nonneg (weight_nonneg p j)

/-- **Coherent floor.** After `N` averaged steps, `𝒬^N X = Ū^N X Ū^N† + C_N` with `C_N ⪰ 0`
for every positive `X`. -/
theorem coherent_floor (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    {X : Op d} (hX : X.IsPositive) (N : ℕ) :
    ((qdriftChannel p lam Hs τ ^ N) X -
      (qdriftMean p lam Hs τ ^ N) ∘L X ∘L (qdriftMean p lam Hs τ ^ N)†).IsPositive := by
  set Q := qdriftChannel p lam Hs τ
  set M := qdriftMean p lam Hs τ
  induction N with
  | zero =>
    simp [← mul_def]
  | succ N ih =>
    set Y := (M ^ N) ∘L X ∘L (M ^ N)†
    have key : (Q ^ (N + 1)) X - (M ^ (N + 1)) ∘L X ∘L (M ^ (N + 1))† =
        Q ((Q ^ N) X - Y) + (Q Y - M ∘L Y ∘L M†) := by
      rw [pow_succ' Q, pow_succ' M, mul_apply_eq_comp, map_sub, mul_def, adjoint_comp]
      simp only [Y, comp_assoc]
      abel
    rw [key]
    exact (qdriftChannel_isPositive p lam Hs τ ih).add
      (qdriftChannel_sub_conj_mean_isPositive p lam Hs τ (hX.conj_adjoint _))

private theorem pureDensity_isPositive (ψ : Hilb d) : (pureDensity ψ).IsPositive :=
  InnerProductSpace.isPositive_rankOne_self ψ

/-- Conjugating a pure density gives the squared overlap with the evolved vector. -/
theorem inner_conj_pureDensity (A : Op d) (ψ b : Hilb d) :
    ⟪b, (A ∘L pureDensity ψ ∘L A†) b⟫_ℂ = ((‖⟪b, A ψ⟫_ℂ‖ ^ 2 : ℝ) : ℂ) := by
  simp only [comp_apply, pureDensity, smulRight_apply, innerSL_apply_apply, map_smul,
    inner_smul_right, adjoint_inner_right]
  rw [← inner_conj_symm, Complex.conj_mul', Complex.ofReal_pow]

/-- **Coverage floor.** The averaged weight on any vector `b` is at least the squared overlap of
`b` with the coherently evolved reference `Ū^N ψ₀`. -/
theorem coverage_floor (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    (ψ₀ b : Hilb d) (N : ℕ) :
    ‖⟪b, (qdriftMean p lam Hs τ ^ N) ψ₀⟫_ℂ‖ ^ 2 ≤
      (⟪b, ((qdriftChannel p lam Hs τ ^ N) (pureDensity ψ₀)) b⟫_ℂ).re := by
  have h := (coherent_floor p lam Hs τ (pureDensity_isPositive ψ₀) N
    ).re_inner_nonneg_right b
  rw [sub_apply, inner_sub_right, map_sub, sub_nonneg] at h
  rw [inner_conj_pureDensity, RCLike.re_to_complex, RCLike.re_to_complex, Complex.ofReal_re] at h
  exact h

/-- An involution generates a rotation between `1` and itself:
`exp(-i s P) = cos s • 1 - (i sin s) • P` whenever `P * P = 1`. -/
theorem unitaryPropagator_of_involution (P : Op d) (hP : P * P = 1) (s : ℝ) :
    unitaryPropagator P s = (Real.cos s : ℂ) • 1 - (I * Real.sin s) • P := by
  set F : ℝ → Op d := fun u => (Real.cos u : ℂ) • 1 - (I * Real.sin u) • P
  have hF : ∀ u, HasDerivAt F (((-I : ℂ) • P) * F u) u := by
    intro u
    have hc := (Real.hasDerivAt_cos u).ofReal_comp
    have hs := (Real.hasDerivAt_sin u).ofReal_comp
    have h := (hc.smul_const (1 : Op d)).sub ((hs.const_mul I).smul_const P)
    convert h using 1
    simp only [F, mul_sub, mul_smul_comm, smul_mul_assoc, hP, mul_one, smul_smul]
    have e1 : (Real.cos u : ℂ) * -I = -(I * Real.cos u) := by ring
    have e2 : I * (Real.sin u : ℂ) * -I = Real.sin u := by
      linear_combination (-(Real.sin u : ℂ)) * I_sq
    rw [e1, e2, Complex.ofReal_neg, neg_smul, neg_smul]
    abel
  set A : Op d := (I : ℂ) • P
  have hG : ∀ u : ℝ, HasDerivAt (fun u : ℝ => NormedSpace.exp ((u : ℂ) • A) * F u) 0 u := by
    intro u
    have hE : HasDerivAt (fun u : ℝ => NormedSpace.exp ((u : ℂ) • A))
        (NormedSpace.exp ((u : ℂ) • A) * A) u := by
      simpa [Function.comp_def] using
        (hasDerivAt_exp_smul_const A (u : ℂ)).scomp u (Complex.ofRealCLM.hasDerivAt (x := u))
    convert hE.mul (hF u) using 1
    rw [mul_assoc, ← mul_add, ← add_mul, show A + (-I : ℂ) • P = 0 by simp [A], zero_mul,
      mul_zero]
  have hconst := is_const_of_deriv_eq_zero (fun u => (hG u).differentiableAt)
    (fun u => (hG u).deriv) s 0
  have h1 : NormedSpace.exp ((s : ℂ) • A) * F s = 1 := by
    rw [hconst]
    simp [F]
  have h2 : unitaryPropagator P s = NormedSpace.exp (-((s : ℂ) • A)) := by
    unfold unitaryPropagator
    congr 1
    simp only [A, smul_smul, ← neg_smul]
    ring_nf
  calc unitaryPropagator P s = NormedSpace.exp (-((s : ℂ) • A)) := h2
    _ = NormedSpace.exp (-((s : ℂ) • A)) * (NormedSpace.exp ((s : ℂ) • A) * F s) := by
      rw [h1, mul_one]
    _ = F s := by
      rw [← mul_assoc, ← NormedSpace.exp_add_of_commute (Commute.refl _).neg_left,
        neg_add_cancel, NormedSpace.exp_zero, one_mul]

/-- **Pauli first moment** (Günther et al., arXiv:2503.05647, Eq. (8)). For involutive terms and
`pⱼ = hⱼ / λ`, the averaged step is `cos(λτ) 1 - i (sin(λτ)/λ) H` with `H = ∑ⱼ hⱼ Hⱼ`. -/
theorem qdriftMean_pauli (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L)) (lam τ : ℝ)
    (hinv : ∀ j, Hs j * Hs j = 1) (hp : ∀ j, (p j).toReal = h j / lam) :
    qdriftMean p lam Hs τ = (Real.cos (lam * τ) : ℂ) • 1 -
      (I * (Real.sin (lam * τ) / lam : ℝ)) • ∑ j, (h j : ℂ) • Hs j := by
  have hw : ∑ j, ((p j).toReal : ℂ) = 1 := by exact_mod_cast pmf_toReal_sum p
  simp only [qdriftMean, unitaryPropagator_of_involution _ (hinv _), smul_sub,
    Finset.sum_sub_distrib, Finset.smul_sum, smul_smul]
  congr 1
  · rw [← Finset.sum_smul, ← Finset.sum_mul, hw, one_mul]
  · refine Finset.sum_congr rfl fun j _ => ?_
    rw [hp j]
    congr 1
    push_cast
    ring

/-- A symmetry of the Pauli Hamiltonian commutes with the averaged step. -/
theorem commute_qdriftMean_pauli (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (lam τ : ℝ) (hinv : ∀ j, Hs j * Hs j = 1) (hp : ∀ j, (p j).toReal = h j / lam)
    {S : Op d} (hS : Commute S (∑ j, (h j : ℂ) • Hs j)) :
    Commute S (qdriftMean p lam Hs τ) := by
  rw [qdriftMean_pauli h Hs p lam τ hinv hp]
  exact ((Commute.one_right S).smul_right _).sub_right (hS.smul_right _)

/-- A vector fixed by a symmetry of the Pauli Hamiltonian stays fixed under every power of the
averaged step. -/
theorem qdriftMean_pow_apply_of_fixed (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L))
    (lam τ : ℝ) (hinv : ∀ j, Hs j * Hs j = 1) (hp : ∀ j, (p j).toReal = h j / lam)
    {S : Op d} (hS : Commute S (∑ j, (h j : ℂ) • Hs j)) {ψ₀ : Hilb d} (hψ : S ψ₀ = ψ₀) (N : ℕ) :
    S ((qdriftMean p lam Hs τ ^ N) ψ₀) = (qdriftMean p lam Hs τ ^ N) ψ₀ := by
  have hc := (commute_qdriftMean_pauli h Hs p lam τ hinv hp hS).pow_right N
  calc S ((qdriftMean p lam Hs τ ^ N) ψ₀) = (S * qdriftMean p lam Hs τ ^ N) ψ₀ := rfl
    _ = (qdriftMean p lam Hs τ ^ N * S) ψ₀ := by rw [hc.eq]
    _ = (qdriftMean p lam Hs τ ^ N) ψ₀ := by rw [mul_apply_eq_comp, hψ]

/-- Missing probability after `S ≥ 1` independent tries is at most the one-try miss probability:
`∑ᵢ wᵢ (1 - qᵢ)^S ≤ 1 - ∑ᵢ wᵢ qᵢ` for weights summing to one and `qᵢ ∈ [0, 1]`. -/
theorem miss_prob_le {ι : Type*} (s : Finset ι) (w q : ι → ℝ) (S : ℕ)
    (hw : ∀ i ∈ s, 0 ≤ w i) (hw1 : ∑ i ∈ s, w i = 1)
    (hq0 : ∀ i ∈ s, 0 ≤ q i) (hq1 : ∀ i ∈ s, q i ≤ 1) (hS : 1 ≤ S) :
    ∑ i ∈ s, w i * (1 - q i) ^ S ≤ 1 - ∑ i ∈ s, w i * q i := by
  calc ∑ i ∈ s, w i * (1 - q i) ^ S ≤ ∑ i ∈ s, w i * (1 - q i) :=
        Finset.sum_le_sum fun i hi => mul_le_mul_of_nonneg_left
          (pow_le_of_le_one (sub_nonneg.2 (hq1 i hi)) (by linarith [hq0 i hi]) (by omega))
          (hw i hi)
    _ = 1 - ∑ i ∈ s, w i * q i := by
      simp only [mul_sub, mul_one, Finset.sum_sub_distrib, hw1]

/-! ### Trace-level leakage out of a symmetry sector -/

/-- `exp(-i t H)` is an isometry for self-adjoint `H`. -/
theorem adjoint_mul_unitaryPropagator (H : Op d) (hH : IsSelfAdjoint H) (t : ℝ) :
    (unitaryPropagator H t)† * unitaryPropagator H t = 1 := by
  rw [adjoint_unitaryPropagator H hH]
  unfold unitaryPropagator
  rw [← NormedSpace.exp_add_of_commute (((Commute.refl H).smul_left _).smul_right _), ← add_smul,
    show -I * ((-t : ℝ) : ℂ) + -I * (t : ℂ) = 0 by push_cast; ring, zero_smul,
    NormedSpace.exp_zero]

private theorem trace_comp_comm (A B : Op d) :
    LinearMap.trace ℂ (Hilb d) (A ∘L B) = LinearMap.trace ℂ (Hilb d) (B ∘L A) :=
  LinearMap.trace_mul_comm ℂ (A : Hilb d →ₗ[ℂ] Hilb d) B

private theorem trace_conj (U X : Op d) (hU : U† * U = 1) :
    LinearMap.trace ℂ (Hilb d) (U ∘L X ∘L U†) = LinearMap.trace ℂ (Hilb d) X := by
  rw [trace_comp_comm, comp_assoc]
  change LinearMap.trace ℂ (Hilb d) (X * (U† * U) : Op d) = _
  rw [hU, mul_one]

/-- The averaged channel preserves the trace when every term is self-adjoint. -/
theorem trace_qdriftChannel (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (X : Op d) :
    LinearMap.trace ℂ (Hilb d) (qdriftChannel p lam Hs τ X) = LinearMap.trace ℂ (Hilb d) X := by
  have hj (j : Fin L) : LinearMap.trace ℂ (Hilb d)
      (unitaryChannel (unitaryPropagator (Hs j) (lam * τ)) X) = LinearMap.trace ℂ (Hilb d) X :=
    trace_conj _ X (adjoint_mul_unitaryPropagator _ (hsa j) _)
  simp only [qdriftChannel, sum_apply, smul_apply, ContinuousLinearMap.toLinearMap_sum,
    ContinuousLinearMap.toLinearMap_smul, map_sum, map_smul, hj, smul_eq_mul, ← Finset.sum_mul]
  rw [(by exact_mod_cast pmf_toReal_sum p : ∑ j, ((p j).toReal : ℂ) = 1), one_mul]

/-- Every power of the averaged channel preserves the trace when every term is self-adjoint. -/
theorem trace_qdriftChannel_pow (p : PMF (Fin L)) (lam : ℝ) (Hs : Fin L → Op d) (τ : ℝ)
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (N : ℕ) (X : Op d) :
    LinearMap.trace ℂ (Hilb d) ((qdriftChannel p lam Hs τ ^ N) X) =
      LinearMap.trace ℂ (Hilb d) X := by
  induction N with
  | zero => rfl
  | succ N ih => rw [pow_succ', mul_apply_eq_comp, trace_qdriftChannel p lam Hs τ hsa, ih]

/-- **Leakage bound.** For self-adjoint involutive terms, let `S` be an orthogonal projection that
commutes with `H` and fixes the unit reference `ψ₀`. The averaged state puts weight at most
`1 - ‖Ū^N ψ₀‖²` outside the range of `S`. -/
theorem trace_leakage_le (h : Fin L → ℝ) (Hs : Fin L → Op d) (p : PMF (Fin L)) (lam τ : ℝ)
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (hinv : ∀ j, Hs j * Hs j = 1)
    (hp : ∀ j, (p j).toReal = h j / lam) {S : Op d} (hS : IsStarProjection S)
    (hSH : Commute S (∑ j, (h j : ℂ) • Hs j)) {ψ₀ : Hilb d} (hψ : S ψ₀ = ψ₀) (hψ1 : ‖ψ₀‖ = 1)
    (N : ℕ) :
    (LinearMap.trace ℂ (Hilb d)
        ((1 - S) * (qdriftChannel p lam Hs τ ^ N) (pureDensity ψ₀) : Op d)).re ≤
      1 - ‖(qdriftMean p lam Hs τ ^ N) ψ₀‖ ^ 2 := by
  set A := qdriftMean p lam Hs τ ^ N
  set ρ := (qdriftChannel p lam Hs τ ^ N) (pureDensity ψ₀)
  set σ := pureDensity (A ψ₀)
  have hσ : A ∘L pureDensity ψ₀ ∘L A† = σ := by
    simp only [σ, pureDensity, ← InnerProductSpace.rankOne_def,
      InnerProductSpace.rankOne_comp, InnerProductSpace.comp_rankOne, adjoint_adjoint]
  have hC : (ρ - σ).IsPositive := by
    have := coherent_floor p lam Hs τ (pureDensity_isPositive ψ₀) N
    rwa [hσ] at this
  have htr_ρ : LinearMap.trace ℂ (Hilb d) ρ = 1 := by
    rw [trace_qdriftChannel_pow p lam Hs τ hsa, pureDensity, ← InnerProductSpace.rankOne_def,
      InnerProductSpace.trace_rankOne,
      inner_self_eq_norm_sq_to_K, hψ1]
    simp
  have htr_σ : LinearMap.trace ℂ (Hilb d) (S ∘L σ) = ((‖A ψ₀‖ ^ 2 : ℝ) : ℂ) := by
    rw [show σ = pureDensity (A ψ₀) from rfl, pureDensity, ← InnerProductSpace.rankOne_def,
      InnerProductSpace.comp_rankOne, qdriftMean_pow_apply_of_fixed h Hs p lam τ hinv hp hSH hψ N,
      InnerProductSpace.trace_rankOne, inner_self_eq_norm_sq_to_K]
    push_cast
    rfl
  have htr_C : 0 ≤ (LinearMap.trace ℂ (Hilb d) (S ∘L (ρ - σ))).re := by
    have hSS : S ∘L S = S := hS.isIdempotentElem.eq
    have hSa : S† = S := by rw [← star_eq_adjoint]; exact hS.isSelfAdjoint
    have h1 : LinearMap.trace ℂ (Hilb d) (S ∘L (ρ - σ)) =
        LinearMap.trace ℂ (Hilb d) (S ∘L (ρ - σ) ∘L S†) := by
      rw [hSa, ← comp_assoc, trace_comp_comm (S ∘L (ρ - σ)) S, ← comp_assoc, hSS]
    rw [h1]
    exact (Complex.nonneg_iff.mp (hC.conj_adjoint S).toLinearMap.trace_nonneg).1
  have hsplit : ((1 - S) * ρ : Op d) = ρ - S ∘L σ - S ∘L (ρ - σ) := by
    simp only [← mul_def]
    noncomm_ring
  rw [hsplit, ContinuousLinearMap.toLinearMap_sub, ContinuousLinearMap.toLinearMap_sub, map_sub,
    map_sub, htr_ρ, htr_σ, Complex.sub_re, Complex.sub_re, Complex.one_re, Complex.ofReal_re]
  linarith

end SqDriftFormal.Stochastic
