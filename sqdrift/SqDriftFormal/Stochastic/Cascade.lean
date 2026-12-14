module

public import SqDriftFormal.Stochastic.Tripotent
public import Mathlib.Data.ZMod.Basic
public import Mathlib.LinearAlgebra.LinearIndependent.Defs

/-!
# Single-mask circuits and the cascade

A step sends the basis state at `x` to a stay at `x` and a hop to `x + mask`.
The coefficients are arbitrary complex numbers, so the path argument applies to
both tripotent rotations and general single-mask blocks.
-/

@[expose] public section

noncomputable section

open scoped BigOperators Classical

namespace SqDriftFormal.Stochastic.Cascade

/-- The two outgoing coefficients of a single-mask step, indexed by the source. -/
structure Step (V : Type*) where
  mask : V
  stay : V → ℂ
  hop : V → ℂ

variable {V : Type*} [AddCommGroup V]

/-- Computational basis state with unit amplitude at `x`. -/
def basisState (x : V) (b : V) : ℂ :=
  if x = b then 1 else 0

/-- Apply the step to a state in computational basis coordinates. -/
def Step.apply (U : Step V) (ψ : V → ℂ) (b : V) : ℂ :=
  U.stay b * ψ b + U.hop (b - U.mask) * ψ (b - U.mask)

/-- The step sends a basis state to its stay and hop terms. -/
theorem step_apply_basis (U : Step V) (x b : V) :
    U.apply (basisState x) b =
      U.stay x * basisState x b + U.hop x * basisState (x + U.mask) b := by
  have h : x + U.mask = b ↔ x = b - U.mask := eq_sub_iff_add_eq.symm
  simp only [Step.apply, basisState, h]
  congr 1
  · by_cases hs : x = b <;> simp [hs]
  · by_cases hh : x = b - U.mask <;> simp [hh]

variable [Module (ZMod 2) V]

/-- Circuit amplitude. Slot zero is applied last, and successor slots form the earlier circuit. -/
def amplitude : {k : ℕ} → (Fin k → Step V) → V → V → ℂ
  | 0, _, F, b => basisState F b
  | k + 1, U, F, b => (U 0).apply (amplitude (fun i : Fin k => U i.succ) F) b

/-- The endpoint of a pattern, where a bit of one takes the hop. -/
def endpoint : {k : ℕ} → (Fin k → Step V) → V → (Fin k → ZMod 2) → V
  | 0, _, F, _ => F
  | k + 1, U, F, s =>
    endpoint (fun i : Fin k => U i.succ) F (fun i => s i.succ) + s 0 • (U 0).mask

/-- Product of the coefficients encountered along a pattern. A forbidden hop contributes zero. -/
def pathAmplitude : {k : ℕ} → (Fin k → Step V) → V → (Fin k → ZMod 2) → ℂ
  | 0, _, _, _ => 1
  | k + 1, U, F, s =>
    let earlier := fun i : Fin k => U i.succ
    let pattern := fun i : Fin k => s i.succ
    let x := endpoint earlier F pattern
    (if s 0 = 0 then (U 0).stay x else (U 0).hop x) * pathAmplitude earlier F pattern

/-- Classical cascade mass at `b`, summing the squared moduli of path amplitudes. -/
def cascadeWeight {k : ℕ} (U : Fin k → Step V) (F b : V) : ℝ :=
  ∑ s, if endpoint U F s = b then ‖pathAmplitude U F s‖ ^ 2 else 0

private theorem sum_patterns_succ {k : ℕ} {R : Type*} [AddCommMonoid R]
    (f : (Fin (k + 1) → ZMod 2) → R) :
    ∑ s, f s = (∑ s : Fin k → ZMod 2, f (Fin.cons 0 s)) +
      ∑ s : Fin k → ZMod 2, f (Fin.cons 1 s) := by
  let e := Fin.consEquiv (fun _ : Fin (k + 1) => ZMod 2)
  rw [← e.sum_comp f, Fintype.sum_prod_type]
  exact Fin.sum_univ_two (fun t : ZMod 2 => ∑ s : Fin k → ZMod 2, f (Fin.cons t s))

/-- T1: the circuit amplitude is the sum over patterns reaching the output. -/
theorem amplitude_eq_sum_paths {k : ℕ} (U : Fin k → Step V) (F b : V) :
    amplitude U F b = ∑ s, if endpoint U F s = b then pathAmplitude U F s else 0 := by
  induction k generalizing b with
  | zero =>
    by_cases h : F = b <;> simp [amplitude, basisState, endpoint, pathAmplitude, h]
  | succ k ih =>
    let earlier := fun i : Fin k => U i.succ
    change (U 0).apply (amplitude earlier F) b = _
    rw [Step.apply, ih earlier b, ih earlier (b - (U 0).mask),
      Finset.mul_sum, Finset.mul_sum, sum_patterns_succ]
    congr 1
    · apply Finset.sum_congr rfl
      intro s _
      simp only [endpoint, pathAmplitude, Fin.cons_zero, Fin.cons_succ, zero_smul, add_zero]
      change _ = if endpoint earlier F s = b then
        (U 0).stay (endpoint earlier F s) * pathAmplitude earlier F s else 0
      by_cases h : endpoint earlier F s = b <;> simp [h]
    · apply Finset.sum_congr rfl
      intro s _
      have he : endpoint earlier F s + (U 0).mask = b ↔
          endpoint earlier F s = b - (U 0).mask := eq_sub_iff_add_eq.symm
      simp only [endpoint, pathAmplitude, Fin.cons_zero, Fin.cons_succ, one_smul,
        one_ne_zero, ite_false]
      change _ = if endpoint earlier F s + (U 0).mask = b then
        (U 0).hop (endpoint earlier F s) * pathAmplitude earlier F s else 0
      by_cases h : endpoint earlier F s = b - (U 0).mask <;> simp [he, h]

/-- In bit coordinates the endpoint is the input plus the mask linear combination. -/
theorem endpoint_eq_linearCombination {k : ℕ} (U : Fin k → Step V)
    (F : V) (s : Fin k → ZMod 2) :
    endpoint U F s = F + Fintype.linearCombination (ZMod 2) (fun i => (U i).mask) s := by
  induction k with
  | zero => simp [endpoint, Fintype.linearCombination_apply]
  | succ k ih =>
    rw [endpoint, ih, Fintype.linearCombination_apply, Fintype.linearCombination_apply,
      Fin.sum_univ_succ]
    ac_rfl

/-- Under mask independence, distinct hop patterns have distinct endpoints. -/
theorem endpoint_injective {k : ℕ} (U : Fin k → Step V) (F : V)
    (hU : LinearIndependent (ZMod 2) (fun i => (U i).mask)) :
    Function.Injective (endpoint U F) := by
  intro s t h
  rw [endpoint_eq_linearCombination, endpoint_eq_linearCombination] at h
  exact hU.fintypeLinearCombination_injective (add_left_cancel h)

/-- T3: independent masks make the circuit probability equal the cascade mass. -/
theorem amplitude_norm_sq_eq_cascadeWeight {k : ℕ} (U : Fin k → Step V) (F b : V)
    (hU : LinearIndependent (ZMod 2) (fun i => (U i).mask)) :
    ‖amplitude U F b‖ ^ 2 = cascadeWeight U F b := by
  rw [amplitude_eq_sum_paths, cascadeWeight]
  by_cases h : ∃ s, endpoint U F s = b
  · obtain ⟨s, hs⟩ := h
    have hne (t : Fin k → ZMod 2) (ht : t ≠ s) : endpoint U F t ≠ b :=
      fun htb => ht (endpoint_injective U F hU (htb.trans hs.symm))
    rw [Finset.sum_eq_single_of_mem s (Finset.mem_univ s) (fun t _ ht => ite_eq_right (hne t ht)),
      Finset.sum_eq_single_of_mem s (Finset.mem_univ s) (fun t _ ht => ite_eq_right (hne t ht)),
      ite_eq_left hs, ite_eq_left hs]
  · push Not at h
    simp [h]

end SqDriftFormal.Stochastic.Cascade
