module

public import Mathlib.Analysis.CStarAlgebra.Matrix
public import Mathlib.Analysis.InnerProductSpace.PiL2
public import Mathlib.Analysis.InnerProductSpace.Adjoint
public import Mathlib.Analysis.Matrix.PosDef
public import Mathlib.Analysis.Matrix.Order
public import Mathlib.Analysis.Matrix.Spectrum
public import Mathlib.LinearAlgebra.Matrix.Trace
public import Mathlib.LinearAlgebra.UnitaryGroup
public import Mathlib.MeasureTheory.Integral.IntervalIntegral.FundThmCalculus

/-!
# Concrete Trace (Schatten-1) and Diamond Norm Instantiations

Formalizes:
1. The sum of singular values and its equality to `Re (Tr (sqrt (A† A)))`.
2. Polar decomposition (`exists_polar_unitary`) and unitary duality
   `traceNorm A = sSup { Re (Tr (U† A)) | U ∈ unitaryGroup (Fin d) ℂ }`.
3. Subadditivity (`traceNorm_add_le`), rank-1 bound (`traceNorm_rankOne_le`),
   trace-operator Hölder inequality (`re_trace_mul_le_opNorm_mul_traceNorm`), and
   CPTP trace-norm contractivity (`cptp_traceNorm_contractive`).
4. Stabilized diamond norm (`diamondNorm Φ`), entrywise coercivity (`abs_toMat_entry_le_traceNorm`),
   uniform boundedness (`diamondNorm_bddAbove`), and CPTP composition contractivity
   (`diamondNorm_comp_cptp_left`).
-/

@[expose] public section

noncomputable section

open scoped BigOperators ComplexConjugate InnerProductSpace Matrix
open scoped MatrixOrder ComplexOrder Matrix.Norms.L2Operator
open Complex ContinuousLinearMap Matrix

namespace SqDriftFormal.Norms

variable {d : ℕ}

abbrev Hilb (d : ℕ) := EuclideanSpace ℂ (Fin d)
abbrev Op (d : ℕ) := Hilb d →L[ℂ] Hilb d
abbrev SuperOp (d : ℕ) := Op d →L[ℂ] Op d

/-- Convert a bounded operator on `EuclideanSpace ℂ (Fin d)` to its standard-basis matrix. -/
def toMat (A : Op d) : Matrix (Fin d) (Fin d) ℂ :=
  (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm A

/-- Convert a matrix `M : Matrix (Fin d) (Fin d) ℂ` back to an operator on `Hilb d`. -/
def ofMat (M : Matrix (Fin d) (Fin d) ℂ) : Op d :=
  (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)) M

@[simp]
theorem toMat_ofMat (M : Matrix (Fin d) (Fin d) ℂ) : toMat (ofMat M) = M := by
  simp [toMat, ofMat]

@[simp]
theorem ofMat_toMat (A : Op d) : ofMat (toMat A) = A := by
  exact (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).apply_symm_apply A

theorem toMat_injective : Function.Injective (@toMat d) := by
  intro A B h
  rw [← ofMat_toMat A, ← ofMat_toMat B, h]

theorem toMat_comp (A B : Op d) : toMat (A.comp B) = toMat A * toMat B := by
  exact map_mul (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm A B

theorem toMat_adjoint (A : Op d) : toMat (ContinuousLinearMap.adjoint A) = (toMat A)ᴴ := by
  exact map_star (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm A

/-- The Schatten 1-norm is the sum of singular values, including multiplicities. -/
def traceNorm (A : Op d) : ℝ :=
  ∑ i, Real.sqrt ((Matrix.posSemidef_conjTranspose_mul_self (toMat A)).isHermitian.eigenvalues i)

/-- Diagonalize the Gram matrix to connect the spectral formula with polar decomposition. -/
theorem traceNorm_eq_trace_sqrt (A : Op d) :
    traceNorm A = (Matrix.trace (CFC.sqrt ((toMat A)ᴴ * toMat A))).re := by
  have h := Matrix.posSemidef_conjTranspose_mul_self (toMat A)
  rw [CFC.sqrt_eq_cfc, cfc_nnreal_eq_real _ _ h.nonneg, h.isHermitian.cfc_eq,
    Matrix.IsHermitian.cfc, Unitary.conjStarAlgAut_apply, Matrix.trace_mul_cycle,
    Unitary.coe_star_mul_self, one_mul, Matrix.trace_diagonal]
  simp [traceNorm, Real.coe_sqrt, Real.coe_toNNReal', h.eigenvalues_nonneg]

@[simp] theorem traceNorm_zero : traceNorm (0 : Op d) = 0 := by
  simp [traceNorm_eq_trace_sqrt, toMat]

theorem unitary_entry_norm_le_one (U : Matrix.unitaryGroup (Fin d) ℂ) (i j : Fin d) :
    ‖(U : Matrix (Fin d) (Fin d) ℂ) i j‖ ≤ 1 :=
  entry_norm_bound_of_unitary U.prop i j

theorem unitary_diag_re_le_one (Q : Matrix.unitaryGroup (Fin d) ℂ) (i : Fin d) :
    ((Q : Matrix (Fin d) (Fin d) ℂ) i i).re ≤ 1 :=
  (Complex.re_le_norm _).trans (unitary_entry_norm_le_one Q i i)

/-- Extend the isometry sending P x to A x from the range of P to the whole space. -/
private theorem factor_of_norm_eq (A P : Op d) (h : ∀ x, ‖A x‖ = ‖P x‖) :
    ∃ u : unitary (Op d), A = ↑u * P := by
  let p := P.toLinearMap
  obtain ⟨g, hg⟩ := p.rangeRestrict.exists_rightInverse_of_surjective p.range_rangeRestrict
  have hpg (y : LinearMap.range p) : P (g y) = y := by
    exact congrArg Subtype.val (LinearMap.congr_fun hg y)
  let L : LinearMap.range p →ₗᵢ[ℂ] Hilb d :=
    { A.toLinearMap.comp g with norm_map' := fun y => (h (g y)).trans (congrArg norm (hpg y)) }
  let u := Unitary.linearIsometryEquiv.symm (L.extend.toLinearIsometryEquiv rfl)
  refine ⟨u, ?_⟩
  ext1 x
  let y := p.rangeRestrict x
  change A x = L.extend (y : Hilb d)
  rw [L.extend_apply]
  change A x = A (g y)
  rw [← sub_eq_zero, ← map_sub, ← norm_eq_zero, h, map_sub, hpg]
  simp [y, p]

/-- Finite-dimensional polar decomposition, including singular matrices. -/
theorem exists_polar_unitary (M : Matrix (Fin d) (Fin d) ℂ) :
    ∃ U₀ : Matrix.unitaryGroup (Fin d) ℂ,
      M = (U₀ : Matrix (Fin d) (Fin d) ℂ) * CFC.sqrt (Mᴴ * M) := by
  let P := CFC.sqrt (Mᴴ * M)
  have hP : P.PosSemidef := (CFC.sqrt_nonneg _).posSemidef
  have hsq : P * P = Mᴴ * M := by
    exact (pow_two P).symm.trans (CFC.sq_sqrt _ (Matrix.posSemidef_conjTranspose_mul_self M).nonneg)
  have gram : (adjoint (ofMat M)).comp (ofMat M) = (adjoint (ofMat P)).comp (ofMat P) := by
    apply toMat_injective
    rw [toMat_comp, toMat_comp, toMat_adjoint, toMat_adjoint, toMat_ofMat, toMat_ofMat,
      hP.isHermitian.eq, hsq]
  obtain ⟨u, hu⟩ := factor_of_norm_eq (ofMat M) (ofMat P) fun x => by
    rw [apply_norm_eq_sqrt_inner_adjoint_left, apply_norm_eq_sqrt_inner_adjoint_left (ofMat P), gram]
  let e := (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm
  refine ⟨⟨e u.val, Unitary.map_mem e u.property⟩, ?_⟩
  simpa [e, P, ofMat] using congrArg e hu

/-- Hilbert-space operator norm dual bound for the real trace pairing. -/
theorem re_trace_mul_le_norm_mul_traceNorm (B : Matrix (Fin d) (Fin d) ℂ) (A : Op d) :
    (Matrix.trace (B * toMat A)).re ≤ ‖B‖ * traceNorm A := by
  let P := CFC.sqrt ((toMat A)ᴴ * toMat A)
  have hP : P.PosSemidef := (CFC.sqrt_nonneg _).posSemidef
  let V := hP.isHermitian.eigenvectorUnitary
  let σ := hP.isHermitian.eigenvalues
  obtain ⟨U, hU⟩ := exists_polar_unitary (toMat A)
  change toMat A = U.val * P at hU
  let K := ((star V : Matrix.unitaryGroup (Fin d) ℂ) : Matrix (Fin d) (Fin d) ℂ) *
    (B * U.val) * V.val
  have hK : ‖K‖ = ‖B‖ := by
    simp only [K, CStarRing.norm_mul_coe_unitary, CStarRing.norm_coe_unitary_mul]
  have htr : (B * toMat A).trace =
      (K * diagonal (Complex.ofReal ∘ σ)).trace := by
    have hspec := hP.isHermitian.spectral_theorem
    change P = V.val * diagonal (Complex.ofReal ∘ σ) * (star (V : Matrix (Fin d) (Fin d) ℂ)) at hspec
    rw [hU, ← mul_assoc, hspec, ← mul_assoc, ← mul_assoc, Matrix.trace_mul_comm]
    simp only [K, mul_assoc, Unitary.coe_star]
  have htrace : traceNorm A = ∑ i, σ i := by
    rw [traceNorm_eq_trace_sqrt]
    change P.trace.re = _
    rw [hP.isHermitian.trace_eq_sum_eigenvalues]
    simp [σ]
  rw [htr, htrace, Finset.mul_sum]
  simp only [Matrix.trace, Matrix.diag_apply, Matrix.mul_diagonal, Function.comp_apply,
    Complex.re_sum, Complex.mul_re, Complex.ofReal_re, Complex.ofReal_im, mul_zero, sub_zero]
  refine Finset.sum_le_sum fun i _ => mul_le_mul_of_nonneg_right ?_ (hP.eigenvalues_nonneg i)
  exact (Complex.re_le_norm _).trans ((K.norm_apply_le_l2_opNorm i i).trans_eq hK)

theorem traceNorm_nonneg (A : Op d) : 0 ≤ traceNorm A :=
  Finset.sum_nonneg fun _ _ => Real.sqrt_nonneg _

private theorem unitary_trace_le (U : Matrix.unitaryGroup (Fin d) ℂ) (A : Op d) :
    (Matrix.trace (star (U : Matrix (Fin d) (Fin d) ℂ) * toMat A)).re ≤ traceNorm A := by
  have hn : ‖star (U : Matrix (Fin d) (Fin d) ℂ)‖ ≤ 1 := by
    rcases subsingleton_or_nontrivial (Matrix (Fin d) (Fin d) ℂ) with h | h
    · rw [Subsingleton.elim (star (U : Matrix (Fin d) (Fin d) ℂ)) 0, norm_zero]
      exact zero_le_one
    · rw [norm_star, CStarRing.norm_coe_unitary]
  exact (re_trace_mul_le_norm_mul_traceNorm _ A).trans
    (mul_le_of_le_one_left (traceNorm_nonneg _) hn)

theorem traceNorm_bddAbove (A : Op d) :
    BddAbove { r : ℝ | ∃ U : Matrix.unitaryGroup (Fin d) ℂ,
      r = (Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat A)).re } := by
  refine ⟨traceNorm A, ?_⟩
  rintro _ ⟨U, rfl⟩
  exact unitary_trace_le U A

/-- Variational characterization, with the polar factor attaining the supremum. -/
theorem traceNorm_eq_sSup_unitary (A : Op d) :
    traceNorm A =
      sSup { r : ℝ | ∃ U : Matrix.unitaryGroup (Fin d) ℂ,
        r = (Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat A)).re } := by
  obtain ⟨U, hU⟩ := exists_polar_unitary (toMat A)
  have h_attain : traceNorm A = (Matrix.trace (star (U : Matrix (Fin d) (Fin d) ℂ) * toMat A)).re := by
    conv_rhs => rw [hU, ← mul_assoc, Unitary.coe_star_mul_self, one_mul]
    exact traceNorm_eq_trace_sqrt A
  refine le_antisymm (le_csSup (traceNorm_bddAbove A) ⟨U, h_attain⟩)
    (csSup_le ⟨traceNorm A, U, h_attain⟩ ?_)
  rintro _ ⟨V, rfl⟩
  exact unitary_trace_le V A

/-- Subadditivity of the trace norm. -/
theorem traceNorm_add_le (A B : Op d) :
    traceNorm (A + B) ≤ traceNorm A + traceNorm B := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  have hadd : toMat (A + B) = toMat A + toMat B := map_add Matrix.toEuclideanCLM.symm A B
  rw [hadd, mul_add, Matrix.trace_add, Complex.add_re]
  exact add_le_add (unitary_trace_le U A) (unitary_trace_le U B)

theorem unitary_mulVec_norm (U : Matrix.unitaryGroup (Fin d) ℂ) (u : Hilb d) :
    ‖WithLp.toLp 2 ((U : Matrix (Fin d) (Fin d) ℂ).mulVec u.ofLp)‖ = ‖u‖ := by
  change ‖ofMat U u‖ = ‖u‖
  apply ContinuousLinearMap.norm_map_of_mem_unitary
  exact Unitary.map_mem (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)) U.prop

theorem trace_unitary_rankOne (U : Matrix.unitaryGroup (Fin d) ℂ) (u v : Hilb d) :
    Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat (ContinuousLinearMap.smulRight (innerSL ℂ v) u)) =
      ⟪v, WithLp.toLp 2 ((star (U : Matrix (Fin d) (Fin d) ℂ)).mulVec u.ofLp)⟫_ℂ := by
  have h : toMat (ContinuousLinearMap.smulRight (innerSL ℂ v) u) = Matrix.vecMulVec u.ofLp (star v.ofLp) :=
    InnerProductSpace.symm_toEuclideanLin_rankOne u v
  rw [h, Matrix.mul_vecMulVec, Matrix.trace_vecMulVec]
  rfl

/-- The trace norm of a rank-one operator is bounded by the product of the two vector norms. -/
theorem traceNorm_rankOne_le (u v : Hilb d) :
    traceNorm (ContinuousLinearMap.smulRight (innerSL ℂ v) u) ≤ ‖u‖ * ‖v‖ := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  rw [trace_unitary_rankOne]
  exact (re_inner_le_norm (𝕜 := ℂ) _ _).trans_eq (by
    exact (congrArg (‖v‖ * ·) (unitary_mulVec_norm (star U) u)).trans (mul_comm _ _))

/-- Trace-operator Hölder inequality. -/
theorem re_trace_mul_le_opNorm_mul_traceNorm (B A : Op d) :
    (Matrix.trace (toMat B * toMat A)).re ≤ ‖B‖ * traceNorm A := by
  have h := re_trace_mul_le_norm_mul_traceNorm (toMat B) A
  rwa [← Matrix.l2_opNorm_toEuclideanCLM, ← ofMat, ofMat_toMat] at h

/-- The dual of a trace-preserving Kraus map takes unitaries to contractions. -/
theorem kraus_dual_opNorm_le_one
    {r : ℕ} (K : Fin r → Op d)
    (h_tp : ∑ k : Fin r, (ContinuousLinearMap.adjoint (K k)).comp (K k) = 1)
    (U : Matrix.unitaryGroup (Fin d) ℂ) :
    ‖∑ k : Fin r, (ContinuousLinearMap.adjoint (K k)).comp
      ((ofMat (star (U : Matrix (Fin d) (Fin d) ℂ))).comp (K k))‖ ≤ 1 := by
  let D := ofMat (star (U : Matrix (Fin d) (Fin d) ℂ))
  have hD (z : Hilb d) : ‖D z‖ = ‖z‖ := unitary_mulVec_norm (star U) z
  have hsum (z : Hilb d) : ∑ k, ‖K k z‖ ^ 2 = ‖z‖ ^ 2 := by
    have h := congrArg (fun T : Op d => (⟪T z, z⟫_ℂ).re) h_tp
    simpa [sum_inner, Complex.re_sum, ContinuousLinearMap.adjoint_inner_left,
      inner_self_eq_norm_sq_to_K, ← Complex.ofReal_pow] using h
  apply ContinuousLinearMap.opNorm_le_of_re_inner_le zero_le_one
  intro x y hx hy
  change (⟪(∑ k, (ContinuousLinearMap.adjoint (K k)).comp (D.comp (K k))) x, y⟫_ℂ).re ≤ 1
  simp only [_root_.sum_apply, sum_inner, ContinuousLinearMap.comp_apply,
    ContinuousLinearMap.adjoint_inner_left, Complex.re_sum]
  calc ∑ k, (⟪D (K k x), K k y⟫_ℂ).re
    _ ≤ ∑ k, ‖K k x‖ * ‖K k y‖ := Finset.sum_le_sum fun k _ =>
      (re_inner_le_norm (𝕜 := ℂ) _ _).trans_eq (by rw [hD])
    _ ≤ _ := Real.sum_mul_le_sqrt_mul_sqrt Finset.univ _ _
    _ = 1 := by simp [hsum, hx, hy]

/-- Every trace-preserving Kraus map is a contraction in the trace norm. -/
theorem cptp_traceNorm_contractive
    (Φ : SuperOp d) (r : ℕ) (K : Fin r → Op d)
    (h_kraus : ∀ A : Op d, Φ A = ∑ k : Fin r, (K k).comp (A.comp (ContinuousLinearMap.adjoint (K k))))
    (h_tp : ∑ k : Fin r, (ContinuousLinearMap.adjoint (K k)).comp (K k) = 1)
    (A : Op d) :
    traceNorm (Φ A) ≤ traceNorm A := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  let D := ofMat (star (U : Matrix (Fin d) (Fin d) ℂ))
  let B := ∑ k, (ContinuousLinearMap.adjoint (K k)).comp (D.comp (K k))
  have hsum (F : Fin r → Op d) : toMat (∑ k, F k) = ∑ k, toMat (F k) :=
    map_sum (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm _ _
  have htr : Matrix.trace (star (U : Matrix (Fin d) (Fin d) ℂ) * toMat (Φ A)) =
      Matrix.trace (toMat B * toMat A) := by
    simp only [h_kraus, B, D, hsum, toMat_comp, toMat_ofMat, Matrix.mul_sum,
      Matrix.sum_mul, Matrix.trace_sum]
    refine Finset.sum_congr rfl fun k _ => ?_
    rw [← mul_assoc, ← mul_assoc, Matrix.trace_mul_comm]
    simp only [mul_assoc]
  rw [htr]
  exact (re_trace_mul_le_opNorm_mul_traceNorm B A).trans
    (mul_le_of_le_one_left (traceNorm_nonneg A) (kraus_dual_opNorm_le_one K h_tp U))

/-- A single entry is bounded in modulus by the trace norm. -/
theorem abs_toMat_entry_le_traceNorm {n : ℕ} (X : Op n) (p q : Fin n) :
    ‖toMat X p q‖ ≤ traceNorm X := by
  let z := toMat X p q
  change ‖z‖ ≤ _
  by_cases hz : z = 0
  · simpa [hz] using traceNorm_nonneg X
  let c : ℂ := conj z / ‖z‖
  have hc : ‖c‖ = 1 := by simp [c, norm_ne_zero_iff.mpr hz]
  have hcz : c * z = (‖z‖ : ℂ) := by
    rw [show c * z = (conj z * z) / ‖z‖ by dsimp [c]; ring, Complex.conj_mul']
    field_simp
  let M : Matrix (Fin n) (Fin n) ℂ := Matrix.single q p c
  have hM : ‖M‖ ≤ 1 := by
    rw [← Matrix.l2_opNorm_toEuclideanCLM]
    apply ContinuousLinearMap.opNorm_le_bound _ zero_le_one
    intro x
    change ‖WithLp.toLp 2 (M *ᵥ x.ofLp)‖ ≤ 1 * ‖x‖
    rw [show M *ᵥ x.ofLp = Pi.single (M := fun _ : Fin n => ℂ) q (c * x p) by rw [Matrix.single_mulVec]; rfl, one_mul]
    change ‖PiLp.single (β := fun _ : Fin n => ℂ) 2 q (c * x p)‖ ≤ ‖x‖
    simpa [hc] using PiLp.norm_apply_le x p
  have h := re_trace_mul_le_norm_mul_traceNorm M X
  rw [show (M * toMat X).trace = c * z from Matrix.trace_single_mul .., hcz, Complex.ofReal_re] at h
  exact h.trans (mul_le_of_le_one_left (traceNorm_nonneg X) hM)

/-- Bound the operator norm by the sum of the absolute values of all entries. -/
theorem opNorm_le_sum_entries {n : ℕ} (Y : Op n) :
    ‖Y‖ ≤ ∑ i : Fin n, ∑ j : Fin n, ‖toMat Y i j‖ := by
  refine Y.opNorm_le_bound (by positivity) fun v => ?_
  have h_vec : ‖Y v‖ ≤ ∑ i, ‖(Y v) i‖ := by
    rw [EuclideanSpace.norm_eq]
    exact Real.sqrt_le_iff.mpr ⟨by positivity,
      Finset.sum_sq_le_sq_sum_of_nonneg fun _ _ => norm_nonneg _⟩
  refine h_vec.trans ?_
  rw [Finset.sum_mul]
  refine Finset.sum_le_sum fun i _ => ?_
  have h_entry : (Y v) i = ∑ j, toMat Y i j * v j := by
    change (Y v) i = (ofMat (toMat Y) v) i
    rw [ofMat_toMat]
  rw [h_entry, Finset.sum_mul]
  refine (norm_sum_le _ _).trans (Finset.sum_le_sum fun j _ => ?_)
  rw [norm_mul]
  exact mul_le_mul_of_nonneg_left (PiLp.norm_apply_le v j) (norm_nonneg _)

/-- Operator block indexed by the two ancilla coordinates. -/
def block (X : Op (d * d)) (j l : Fin d) : Op d :=
  ofMat (Matrix.of fun a b => toMat X (finProdFinEquiv (a, j)) (finProdFinEquiv (b, l)))

private theorem toMat_add (X Y : Op d) : toMat (X + Y) = toMat X + toMat Y :=
  map_add (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm X Y

private theorem toMat_smul (c : ℂ) (X : Op d) : toMat (c • X) = c • toMat X :=
  (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).symm.toLinearEquiv.map_smul c X

private theorem ofMat_add (A B : Matrix (Fin d) (Fin d) ℂ) :
    ofMat (A + B) = ofMat A + ofMat B := map_add Matrix.toEuclideanCLM A B

private theorem ofMat_smul (c : ℂ) (A : Matrix (Fin d) (Fin d) ℂ) :
    ofMat (c • A) = c • ofMat A := (Matrix.toEuclideanCLM (n := Fin d) (𝕜 := ℂ)).toLinearEquiv.map_smul c A

private theorem block_add (X Y : Op (d * d)) (j l : Fin d) :
    block (X + Y) j l = block X j l + block Y j l := by
  unfold block
  rw [← ofMat_add, toMat_add]
  rfl

private theorem block_smul (c : ℂ) (X : Op (d * d)) (j l : Fin d) :
    block (c • X) j l = c • block X j l := by
  unfold block
  rw [← ofMat_smul, toMat_smul]
  rfl

/-- Apply the channel to each block with fixed ancilla indices. -/
def tensorId (Φ : SuperOp d) : SuperOp (d * d) :=
  LinearMap.toContinuousLinearMap (𝕜 := ℂ)
    { toFun := fun X => ofMat (Matrix.of fun i k =>
        toMat (Φ (block X (finProdFinEquiv.symm i).2 (finProdFinEquiv.symm k).2))
          (finProdFinEquiv.symm i).1 (finProdFinEquiv.symm k).1)
      map_add' := by
        intro X Y
        rw [← ofMat_add]
        apply congrArg ofMat
        ext i k
        simp [block_add, toMat_add]
      map_smul' := by
        intro c X
        change ofMat _ = c • ofMat _
        rw [← ofMat_smul]
        apply congrArg ofMat
        ext i k
        simp [block_smul, toMat_smul] }

private theorem tensorId_entry (Φ : SuperOp d) (X : Op (d * d)) (i k : Fin (d * d)) :
    toMat (tensorId Φ X) i k =
      toMat (Φ (block X (finProdFinEquiv.symm i).2 (finProdFinEquiv.symm k).2))
        (finProdFinEquiv.symm i).1 (finProdFinEquiv.symm k).1 := by
  apply congrFun₂ (toMat_ofMat _) i k

private theorem block_tensorId (Φ : SuperOp d) (X : Op (d * d)) (j l : Fin d) :
    block (tensorId Φ X) j l = Φ (block X j l) := by
  apply toMat_injective
  ext a b
  simp [block, tensorId_entry]

theorem tensorId_comp (Φ Δ : SuperOp d) (X : Op (d * d)) :
    tensorId (Φ.comp Δ) X = tensorId Φ (tensorId Δ X) := by
  apply toMat_injective
  ext i k
  simp [tensorId_entry, block_tensorId]

/-- Diamond norm stabilized by an ancilla of dimension d. -/
def diamondNorm (Φ : SuperOp d) : ℝ :=
  sSup { r : ℝ | ∃ X : Op (d * d), traceNorm X ≤ 1 ∧ r = traceNorm (tensorId Φ X) }

private theorem traceNorm_le_card_mul (Y : Op d) : traceNorm Y ≤ (d : ℝ) * ‖Y‖ := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  let B := (star U).val * toMat Y
  change B.trace.re ≤ _
  rw [Matrix.trace, Complex.re_sum]
  calc ∑ i, (B.diag i).re ≤ ∑ _i : Fin d, ‖Y‖ := by
         refine Finset.sum_le_sum fun i _ => (Complex.re_le_norm _).trans ?_
         exact (B.norm_apply_le_l2_opNorm i i).trans_eq
           ((CStarRing.norm_coe_unitary_mul (star U) (toMat Y)).trans (by
             change ‖ofMat (toMat Y)‖ = ‖Y‖
             rw [ofMat_toMat]))
       _ = _ := by simp

theorem diamondNorm_bddAbove (Φ : SuperOp d) :
    BddAbove { r : ℝ | ∃ X : Op (d * d), traceNorm X ≤ 1 ∧ r = traceNorm (tensorId Φ X) } := by
  let n := d * d
  refine ⟨(n : ℝ) * (‖tensorId Φ‖ * (n : ℝ) ^ 2), ?_⟩
  rintro r ⟨X, hX, rfl⟩
  have h_op : ‖X‖ ≤ (n : ℝ) ^ 2 := by
    calc ‖X‖ ≤ ∑ i : Fin n, ∑ j : Fin n, ‖toMat X i j‖ := opNorm_le_sum_entries X
      _ ≤ ∑ _i : Fin n, ∑ _j : Fin n, (1 : ℝ) :=
        Finset.sum_le_sum fun i _ => Finset.sum_le_sum fun j _ =>
          (abs_toMat_entry_le_traceNorm X i j).trans hX
      _ = _ := by simp [sq]
  exact (traceNorm_le_card_mul _).trans (mul_le_mul_of_nonneg_left
    (((tensorId Φ).le_opNorm X).trans (mul_le_mul_of_nonneg_left h_op (norm_nonneg _)))
    (Nat.cast_nonneg _))

theorem diamondNorm_comp_cptp_left
    (Φ Ψ₁ Ψ₂ : SuperOp d)
    (hΦ_cptp : ∀ X : Op (d * d), traceNorm (tensorId Φ X) ≤ traceNorm X) :
    diamondNorm (Φ.comp (Ψ₁ - Ψ₂)) ≤ diamondNorm (Ψ₁ - Ψ₂) := by
  unfold diamondNorm
  refine csSup_le ⟨_, 0, by rw [traceNorm_zero]; norm_num, rfl⟩ ?_
  rintro r ⟨X, hX, rfl⟩
  rw [tensorId_comp]
  exact (hΦ_cptp _).trans (le_csSup (diamondNorm_bddAbove _) ⟨X, hX, rfl⟩)

/-! ### Schatten-1 algebra, Bochner integral, and diagonal total-variation helpers -/

private theorem traceNorm_smul_le (c : ℂ) (A : Op d) :
    traceNorm (c • A) ≤ ‖c‖ * traceNorm A := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  have htr :
      Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat (c • A)) =
        Matrix.trace ((c • star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat A) := by
    rw [toMat_smul, Matrix.mul_smul, Matrix.smul_mul]
  rw [htr]
  refine (re_trace_mul_le_norm_mul_traceNorm _ A).trans ?_
  apply mul_le_mul_of_nonneg_right _ (traceNorm_nonneg A)
  rw [norm_smul]
  have hn : ‖star (U : Matrix (Fin d) (Fin d) ℂ)‖ ≤ 1 := by
    rcases subsingleton_or_nontrivial (Matrix (Fin d) (Fin d) ℂ) with h | h
    · rw [Subsingleton.elim (star (U : Matrix (Fin d) (Fin d) ℂ)) 0, norm_zero]
      exact zero_le_one
    · rw [norm_star, CStarRing.norm_coe_unitary]
  exact mul_le_of_le_one_right (norm_nonneg c) hn

/-- Absolute homogeneity of the Schatten 1-norm. -/
theorem traceNorm_smul (c : ℂ) (A : Op d) :
    traceNorm (c • A) = ‖c‖ * traceNorm A := by
  by_cases hc : c = 0
  · have hz : (0 : ℂ) • A = 0 := by ext1 v; simp
    simp [hc, hz]
  refine le_antisymm (traceNorm_smul_le c A) ?_
  have h_inv := traceNorm_smul_le c⁻¹ (c • A)
  rw [inv_smul_smul₀ hc, norm_inv] at h_inv
  have hc_pos : 0 < ‖c‖ := norm_pos_iff.mpr hc
  calc ‖c‖ * traceNorm A
    _ ≤ ‖c‖ * (‖c‖⁻¹ * traceNorm (c • A)) := mul_le_mul_of_nonneg_left h_inv hc_pos.le
    _ = traceNorm (c • A) := by field_simp

@[simp]
theorem traceNorm_neg (A : Op d) : traceNorm (-A) = traceNorm A := by
  have h : (-A) = (-1 : ℂ) • A := by ext1 v; simp
  rw [h, traceNorm_smul, norm_neg, norm_one, one_mul]

theorem traceNorm_sub_le (A B : Op d) :
    traceNorm (A - B) ≤ traceNorm A + traceNorm B := by
  rw [sub_eq_add_neg, ← traceNorm_neg B]
  exact traceNorm_add_le A (-B)

theorem traceNorm_sum_le {ι : Type*} (s : Finset ι) (F : ι → Op d) :
    traceNorm (∑ i ∈ s, F i) ≤ ∑ i ∈ s, traceNorm (F i) := by
  classical
  induction s using Finset.induction_on with
  | empty =>
      simp
  | @insert a s ha ih =>
      rw [Finset.sum_insert ha, Finset.sum_insert ha]
      exact (traceNorm_add_le _ _).trans (add_le_add le_rfl ih)

/-- Left operator-norm ideal inequality for the Schatten 1-norm. -/
theorem traceNorm_comp_le_left (B A : Op d) :
    traceNorm (B.comp A) ≤ ‖B‖ * traceNorm A := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  rw [toMat_comp, ← mul_assoc]
  refine (re_trace_mul_le_norm_mul_traceNorm _ A).trans ?_
  apply mul_le_mul_of_nonneg_right _ (traceNorm_nonneg A)
  exact ((CStarRing.norm_coe_unitary_mul (star U) (toMat B)).trans (by
    change ‖ofMat (toMat B)‖ = ‖B‖
    rw [ofMat_toMat])).le

/-- Right operator-norm ideal inequality for the Schatten 1-norm. -/
theorem traceNorm_comp_le_right (A B : Op d) :
    traceNorm (A.comp B) ≤ traceNorm A * ‖B‖ := by
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  have htr :
      Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat (A.comp B)) =
        Matrix.trace ((toMat B * (star U).val) * toMat A) := by
    rw [toMat_comp, ← mul_assoc, Matrix.trace_mul_comm]
    simp [mul_assoc, Unitary.coe_star]
  rw [htr, mul_comm (traceNorm A) ‖B‖]
  refine (re_trace_mul_le_norm_mul_traceNorm _ A).trans ?_
  apply mul_le_mul_of_nonneg_right _ (traceNorm_nonneg A)
  exact ((CStarRing.norm_mul_coe_unitary (toMat B) (star U)).trans (by
    change ‖ofMat (toMat B)‖ = ‖B‖
    rw [ofMat_toMat])).le

/-- Conjugation by any contraction contracts the Schatten 1-norm. -/
theorem traceNorm_conj_le (U A : Op d) (hU : ‖U‖ ≤ 1) :
    traceNorm (U.comp (A.comp (ContinuousLinearMap.adjoint U))) ≤ traceNorm A := by
  have hadj : ‖ContinuousLinearMap.adjoint U‖ ≤ 1 := by
    simpa only [LinearIsometryEquiv.norm_map] using hU
  calc traceNorm (U.comp (A.comp (ContinuousLinearMap.adjoint U)))
    _ ≤ ‖U‖ * traceNorm (A.comp (ContinuousLinearMap.adjoint U)) := traceNorm_comp_le_left _ _
    _ ≤ 1 * (traceNorm A * ‖ContinuousLinearMap.adjoint U‖) :=
        mul_le_mul hU (traceNorm_comp_le_right _ _) (traceNorm_nonneg _) zero_le_one
    _ ≤ 1 * (traceNorm A * 1) :=
        mul_le_mul_of_nonneg_left (mul_le_mul_of_nonneg_left hadj (traceNorm_nonneg A)) zero_le_one
    _ = traceNorm A := by ring

theorem abs_traceNorm_sub_le (X Y : Op d) :
    |traceNorm X - traceNorm Y| ≤ (d : ℝ) * ‖X - Y‖ := by
  have h1 : traceNorm X - traceNorm Y ≤ traceNorm (X - Y) := by
    have := traceNorm_add_le (X - Y) Y
    rw [sub_add_cancel] at this
    linarith
  have h2 : traceNorm Y - traceNorm X ≤ traceNorm (X - Y) := by
    have := traceNorm_add_le (Y - X) X
    rw [sub_add_cancel, show Y - X = -(X - Y) by abel, traceNorm_neg] at this
    linarith
  exact (abs_sub_le_iff.mpr ⟨h1, h2⟩).trans (traceNorm_le_card_mul (X - Y))

/-- Continuity of `traceNorm` on `Op d`. -/
theorem traceNorm_continuous : Continuous (@traceNorm d) := by
  rw [Metric.continuous_iff]
  intro X ε hε
  refine ⟨ε / ((d : ℝ) + 1), div_pos hε (by positivity), ?_⟩
  intro Y hYX
  rw [Real.dist_eq]
  rw [dist_eq_norm] at hYX
  have hd : (d : ℝ) ≤ (d : ℝ) + 1 := by linarith
  calc |traceNorm Y - traceNorm X|
    _ ≤ (d : ℝ) * ‖Y - X‖ := abs_traceNorm_sub_le Y X
    _ ≤ ((d : ℝ) + 1) * ‖Y - X‖ :=
        mul_le_mul_of_nonneg_right hd (norm_nonneg _)
    _ < ((d : ℝ) + 1) * (ε / ((d : ℝ) + 1)) :=
        mul_lt_mul_of_pos_left hYX (by positivity)
    _ = ε := mul_div_cancel₀ ε (by positivity)

/-- Triangle inequality for `traceNorm` over a Bochner `intervalIntegral` via unitary duality. -/
theorem traceNorm_intervalIntegral_le
    (F : ℝ → Op d) {a b : ℝ} (hab : a ≤ b)
    (hF : ContinuousOn F (Set.Icc a b)) :
    traceNorm (∫ s in a..b, F s) ≤ ∫ s in a..b, traceNorm (F s) := by
  have hF_int : IntervalIntegrable F MeasureTheory.volume a b :=
    hF.intervalIntegrable_of_Icc hab
  have htn_int : IntervalIntegrable (fun s => traceNorm (F s)) MeasureTheory.volume a b :=
    (traceNorm_continuous.comp_continuousOn hF).intervalIntegrable_of_Icc hab
  rw [traceNorm_eq_sSup_unitary]
  refine csSup_le ⟨_, 1, rfl⟩ ?_
  rintro _ ⟨U, rfl⟩
  let ℓ_lin : Op d →ₗ[ℝ] ℝ :=
    { toFun := fun X => (Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat X)).re
      map_add' := fun X Y => by simp [toMat_add, mul_add, Matrix.trace_add]
      map_smul' := fun r X => by
        have hr : (r : ℝ) • X = ((r : ℂ) • X) := by ext1 v; simp
        simp [hr, toMat_smul, Matrix.trace_smul] }
  have hℓ_bound : ∀ X : Op d, ‖ℓ_lin X‖ ≤ (d : ℝ) * ‖X‖ := by
    intro X
    rw [Real.norm_eq_abs]
    have h_pos : ℓ_lin X ≤ traceNorm X := unitary_trace_le U X
    have h_neg : -ℓ_lin X ≤ traceNorm X := by
      have : -ℓ_lin X = ℓ_lin (-X) := by rw [map_neg]
      rw [this]
      exact (unitary_trace_le U (-X)).trans_eq (traceNorm_neg X)
    exact (abs_le.mpr ⟨by linarith, h_pos⟩).trans (traceNorm_le_card_mul X)
  let ℓ : Op d →L[ℝ] ℝ := ℓ_lin.mkContinuous (d : ℝ) hℓ_bound
  change ℓ (∫ s in a..b, F s) ≤ _
  rw [← ℓ.intervalIntegral_comp_comm hF_int]
  exact intervalIntegral.integral_mono_on hab
    ((ℓ.continuous.comp_continuousOn hF).intervalIntegrable_of_Icc hab)
    htn_int fun s _ => unitary_trace_le U (F s)

/-- The `ℓ₁` sum of computational-basis diagonal entries is bounded by the Schatten 1-norm
(Born-rule measurement total-variation contractivity). -/
theorem sum_norm_diag_le_traceNorm (X : Op d) :
    ∑ i : Fin d, ‖toMat X i i‖ ≤ traceNorm X := by
  let u : Fin d → ℂ := fun i =>
    if toMat X i i = 0 then 1 else toMat X i i / (‖toMat X i i‖ : ℂ)
  have hu_star_mul : ∀ i : Fin d, star (u i) * u i = 1 := by
    intro i
    dsimp only [u]
    split_ifs with hz
    · simp
    · have hnorm : (‖toMat X i i‖ : ℂ) ≠ 0 :=
        Complex.ofReal_ne_zero.mpr (norm_ne_zero_iff.mpr hz)
      rw [Complex.star_def, map_div₀, Complex.conj_ofReal]
      rw [show conj (toMat X i i) / ↑‖toMat X i i‖ * (toMat X i i / ↑‖toMat X i i‖) =
          (conj (toMat X i i) * toMat X i i) / (↑‖toMat X i i‖ * ↑‖toMat X i i‖) by ring]
      rw [Complex.conj_mul', sq]
      exact div_self (mul_ne_zero hnorm hnorm)
  have hU_mem : Matrix.diagonal u ∈ Matrix.unitaryGroup (Fin d) ℂ := by
    rw [Matrix.mem_unitaryGroup_iff']
    rw [Matrix.star_eq_conjTranspose, Matrix.diagonal_conjTranspose, Matrix.diagonal_mul_diagonal]
    convert Matrix.diagonal_one using 1
    ext i j
    by_cases hij : i = j
    · subst hij
      simp only [Matrix.diagonal_apply_eq, Pi.star_apply]
      have h_eq := hu_star_mul i
      rw [Complex.star_def] at h_eq
      exact h_eq
    · simp [Matrix.diagonal, hij]
  let U : Matrix.unitaryGroup (Fin d) ℂ := ⟨Matrix.diagonal u, hU_mem⟩
  have h_eq : ∑ i : Fin d, ‖toMat X i i‖ =
      (Matrix.trace ((star (U : Matrix (Fin d) (Fin d) ℂ)) * toMat X)).re := by
    change _ = (Matrix.trace (star (Matrix.diagonal u) * toMat X)).re
    rw [Matrix.star_eq_conjTranspose, Matrix.diagonal_conjTranspose]
    simp only [Matrix.trace, Matrix.diag_apply, Matrix.diagonal_mul, Complex.re_sum,
      Pi.star_apply, Complex.star_def]
    refine Finset.sum_congr rfl fun i _ => ?_
    dsimp only [u]
    split_ifs with hz
    · simp [hz]
    · have hcz : conj (toMat X i i / ↑‖toMat X i i‖) * toMat X i i = (‖toMat X i i‖ : ℂ) := by
        rw [map_div₀, Complex.conj_ofReal,
          show conj (toMat X i i) / ↑‖toMat X i i‖ * toMat X i i =
            (conj (toMat X i i) * toMat X i i) / ↑‖toMat X i i‖ by ring,
          Complex.conj_mul']
        field_simp [norm_ne_zero_iff.mpr hz]
      rw [hcz, Complex.ofReal_re]
  rw [h_eq]
  exact unitary_trace_le U X

end SqDriftFormal.Norms
