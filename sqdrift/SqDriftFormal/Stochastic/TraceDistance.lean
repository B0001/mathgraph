module

public import SqDriftFormal.Algebra.Krylov
public import SqDriftFormal.Norms.SchattenDiamond
public import SqDriftFormal.Stochastic.QDrift

/-!
# Trace distance for averaged qDRIFT evolution

Cyclicity of the trace sends each forward channel to evolution under the negated
Hamiltonian on observables. Telescoping those contractions in operator norm
gives a dimension-independent trace-norm estimate by duality.
-/

@[expose] public section

noncomputable section

open scoped BigOperators
open ContinuousLinearMap
open SqDriftFormal.Norms (toMat ofMat traceNorm)

namespace SqDriftFormal.Stochastic

variable {d L : ℕ}

set_option synthInstance.maxSize 256
set_option synthInstance.maxHeartbeats 100000
set_option maxHeartbeats 800000
set_option backward.isDefEq.respectTransparency false

local instance : NormedRing (Op d) := inferInstance
local instance : NormedAlgebra ℂ (Op d) := inferInstance
local instance : NormedRing (SuperOp d) := inferInstance
local instance : NormedAlgebra ℂ (SuperOp d) := inferInstance

/-- Repeating an exact step advances the clock by the sum of its durations. -/
theorem exactChannel_pow (H : Op d) (hH : IsSelfAdjoint H) (τ : ℝ) (n : ℕ) :
    exactChannel H τ ^ n = exactChannel H (n * τ) := by
  let : NormedAlgebra ℚ (SuperOp d) := .restrictScalars ℚ ℂ _
  rw [exactChannel_eq_exp_liouvillian _ hH, exactChannel_eq_exp_liouvillian _ hH,
    ← NormedSpace.exp_nsmul n ((τ : ℂ) • liouvillian H)]
  congr 1
  rw [← Nat.cast_smul_eq_nsmul ℂ, smul_smul]
  push_cast
  rfl

private theorem exactChannel_norm_le_one (H : Op d) (hH : IsSelfAdjoint H) (τ : ℝ) :
    ‖exactChannel H τ‖ ≤ 1 := by
  have hU (s : ℝ) : ‖unitaryPropagator H s‖ ≤ 1 := by
    apply opNorm_le_bound _ zero_le_one
    intro x
    rw [one_mul]
    exact (Algebra.unitaryPropagator_norm_apply H hH s x).le
  apply opNorm_le_bound _ zero_le_one
  intro X
  change ‖unitaryPropagator H τ * (X * adjoint (unitaryPropagator H τ))‖ ≤ _
  rw [adjoint_unitaryPropagator H hH]
  calc _ ≤ ‖unitaryPropagator H τ‖ * (‖X‖ * ‖unitaryPropagator H (-τ)‖) :=
          (norm_mul_le ..).trans (mul_le_mul_of_nonneg_left (norm_mul_le ..) (norm_nonneg _))
       _ ≤ 1 * (‖X‖ * 1) := by gcongr <;> apply hU
       _ = _ := by rw [mul_one]

private theorem qdriftChannel_norm_le_one (Hs : Fin L → Op d)
    (hsa : ∀ j, IsSelfAdjoint (Hs j)) (p : PMF (Fin L))
    (hp : ∑ j, (p j).toReal = 1) (lam τ : ℝ) :
    ‖qdriftChannel p lam Hs τ‖ ≤ 1 := by
  unfold qdriftChannel
  apply (norm_sum_le Finset.univ (fun j => ((p j).toReal : ℂ) •
    unitaryChannel (unitaryPropagator (Hs j) (lam * τ)))).trans
  rw [← hp]
  apply Finset.sum_le_sum
  intro j _
  rw [norm_smul, Complex.norm_real, Real.norm_of_nonneg ENNReal.toReal_nonneg]
  exact mul_le_of_le_one_right ENNReal.toReal_nonneg (exactChannel_norm_le_one _ (hsa j) _)

private def pairing (B X : Op d) : ℂ := (toMat B * toMat X).trace

private theorem exact_pairing (H : Op d) (hH : IsSelfAdjoint H) (τ : ℝ) (B X : Op d) :
    pairing B (exactChannel H τ X) = pairing (exactChannel (-H) τ B) X := by
  have hu : unitaryPropagator (-H) τ = adjoint (unitaryPropagator H τ) := by
    rw [adjoint_unitaryPropagator H hH]
    simp [unitaryPropagator]
  change (toMat B * toMat ((_ : Op d).comp (X.comp _))).trace =
    (toMat ((unitaryPropagator (-H) τ).comp (B.comp _)) * toMat X).trace
  rw [hu, adjoint_adjoint]
  simp only [Norms.toMat_comp, ← mul_assoc]
  rw [Matrix.trace_mul_comm _ (toMat (adjoint (unitaryPropagator H τ)))]
  simp only [mul_assoc]

private theorem pairing_sum (B : Op d) (F : Fin L → Op d) (c : Fin L → ℂ) :
    pairing B (∑ j, c j • F j) = ∑ j, c j * pairing B (F j) := by
  unfold pairing toMat
  simp [map_sum, Matrix.mul_sum, Matrix.trace_sum, Matrix.trace_smul]

private theorem pairing_comm (B X : Op d) : pairing B X = pairing X B :=
  Matrix.trace_mul_comm ..

private theorem qdrift_pairing (Hs : Fin L → Op d) (hsa : ∀ j, IsSelfAdjoint (Hs j))
    (p : PMF (Fin L)) (lam τ : ℝ) (B X : Op d) :
    pairing B (qdriftChannel p lam Hs τ X) =
      pairing (qdriftChannel p lam (fun j => -Hs j) τ B) X := by
  simp only [qdriftChannel, _root_.sum_apply, smul_apply]
  rw [pairing_comm _ X, pairing_sum, pairing_sum]
  exact Finset.sum_congr rfl fun j _ => congrArg (_ * ·)
    ((exact_pairing _ (hsa j) _ _ _).trans (pairing_comm _ _))

private theorem pow_pairing {F G : SuperOp d}
    (h : ∀ B X, pairing B (F X) = pairing (G B) X) (n : ℕ) (B X : Op d) :
    pairing B ((F ^ n) X) = pairing ((G ^ n) B) X := by
  induction n generalizing B with
  | zero => rfl
  | succ n ih =>
    rw [pow_succ' F, pow_succ G]
    exact (h B _).trans (ih _)

private theorem traceNorm_le_dual_norm (F G : SuperOp d)
    (h : ∀ B X, pairing B (F X) = pairing (G B) X) (X : Op d) :
    traceNorm (F X) ≤ ‖G‖ * traceNorm X := by
  rw [Norms.traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  let B := ofMat (star U).val
  have hB : ‖B‖ ≤ 1 := by
    apply opNorm_le_bound _ zero_le_one
    intro x
    rw [one_mul]
    exact (Norms.unitary_mulVec_norm (star U) x).le
  have hpair := h B X
  unfold pairing at hpair
  rw [show toMat B = (star U).val from Norms.toMat_ofMat _] at hpair
  rw [← Unitary.coe_star, hpair]
  refine (Norms.re_trace_mul_le_opNorm_mul_traceNorm (G B) X).trans ?_
  exact mul_le_mul_of_nonneg_right ((G.le_opNorm B).trans
    (mul_le_of_le_one_right (norm_nonneg _) hB)) (Norms.traceNorm_nonneg _)

private theorem sub_pairing {F G F' G' : SuperOp d}
    (hf : ∀ B X, pairing B (F X) = pairing (F' B) X)
    (hg : ∀ B X, pairing B (G X) = pairing (G' B) X) (B X : Op d) :
    pairing B ((F - G) X) = pairing ((F' - G') B) X := by
  have hsub (A C : Op d) : toMat (A - C) = toMat A - toMat C :=
    map_sub Matrix.toEuclideanCLM.symm A C
  simpa only [pairing, sub_apply, hsub, mul_sub, sub_mul, Matrix.trace_sub] using
    (show pairing B (F X) - pairing B (G X) = pairing (F' B) X - pairing (G' B) X
      from congrArg₂ (· - ·) (hf B X) (hg B X))

/-- Full trace-norm error after independent qDRIFT steps from a common input
in the trace-norm unit ball. The exact evolution runs once for total time `t`. -/
theorem qdrift_traceNorm_bound (h : Fin L → ℝ) (Hs : Fin L → Op d)
    (p : PMF (Fin L)) (lam t : ℝ) (N : ℕ) (X : Op d)
    (hh : ∀ j, 0 ≤ h j) (hsa : ∀ j, IsSelfAdjoint (Hs j))
    (hnorm : ∀ j, ‖Hs j‖ ≤ 1) (hlam : lam = ∑ j, h j) (hlam_pos : 0 < lam)
    (hp : ∀ j, (p j).toReal = h j / lam) (ht : 0 ≤ t) (hN : 0 < N)
    (hX : traceNorm X ≤ 1) :
    traceNorm ((qdriftChannel p lam Hs (t / N) ^ N) X -
      exactChannel (∑ j, (h j : ℂ) • Hs j) t X) ≤
        (4 * lam ^ 2 * t ^ 2 / N) * Real.exp (2 * lam * t / N) := by
  let H := ∑ j, (h j : ℂ) • Hs j
  let τ := t / (N : ℝ)
  have hN' : (0 : ℝ) < N := Nat.cast_pos.mpr hN
  have hτ : 0 ≤ τ := div_nonneg ht hN'.le
  have htime : (N : ℝ) * τ = t := by dsimp [τ]; field_simp
  have hH : IsSelfAdjoint H := by
    apply isSelfAdjoint_sum
    intro j _
    simp only [IsSelfAdjoint, star_smul, Complex.star_def, Complex.conj_ofReal, (hsa j).star_eq]
  let E := exactChannel (-H) τ
  let Q := qdriftChannel p lam (fun j => -Hs j) τ
  have hQ : ‖Q‖ ≤ 1 := by
    apply qdriftChannel_norm_le_one _ (fun j => (hsa j).neg)
    simp_rw [hp]
    rw [← Finset.sum_div, ← hlam, div_self hlam_pos.ne']
  have hstep : ‖E - Q‖ ≤ 4 * lam ^ 2 * τ ^ 2 * Real.exp (2 * lam * τ) := by
    simpa only [E, H, Q, smul_neg, Finset.sum_neg_distrib] using
      qdrift_single_step_bound (d := d) (L := L) norm norm_add_le norm_neg norm_smul norm_sum_le
        exactChannel_sub_linear_opNorm_le h (fun j => -Hs j) p hh (fun j => (hsa j).neg)
        (fun j => by simpa only [norm_neg] using hnorm j) lam τ hlam_pos hτ hlam hp
  have hEpow (n : ℕ) : ‖E ^ n‖ ≤ 1 := by
    rw [show E ^ n = exactChannel (-H) (n * τ) from exactChannel_pow _ hH.neg _ _]
    exact exactChannel_norm_le_one _ hH.neg _
  have hpow := qdrift_n_step_telescoping norm norm_zero norm_add_le E Q
    (fun Δ => (opNorm_comp_le Q Δ).trans (mul_le_of_le_one_left (norm_nonneg _) hQ))
    (fun Δ n => (opNorm_comp_le Δ (E ^ n)).trans (mul_le_of_le_one_right (norm_nonneg _) (hEpow n)))
    _ hstep N
  let F := qdriftChannel p lam Hs τ
  let G := exactChannel H τ
  have hdual := traceNorm_le_dual_norm (F ^ N - G ^ N) (Q ^ N - E ^ N)
    (sub_pairing (pow_pairing (qdrift_pairing Hs hsa p lam τ) N)
      (pow_pairing (exact_pairing H hH τ) N)) X
  change traceNorm ((F ^ N) X - (G ^ N) X) ≤ _ at hdual
  change traceNorm ((F ^ N) X - exactChannel H t X) ≤ _
  have hG : G ^ N = exactChannel H t := by
    simpa only [htime] using exactChannel_pow H hH τ N
  rw [hG] at hdual
  refine hdual.trans ((mul_le_of_le_one_right (norm_nonneg _) hX).trans ?_)
  rw [norm_sub_rev]
  refine hpow.trans (le_of_eq ?_)
  dsimp [τ]
  field_simp

end SqDriftFormal.Stochastic
