module

public import Wkg29Law.DiamondQuotient
public import Mathlib.Algebra.BigOperators.Fin
public import Mathlib.Tactic.FinCases

/-!
# Order Complex $\Delta(P_G)$ and Transitive Closure Identity (c)

Formalizes the simplicial order complex of any finite poset `(P, ≤)` over
$\mathrm{GF}(2) = \text{ZMod } 2$ and proves **Shortcut Law (c)**:
- For `k : ℕ`, `OrderSimplex P k = {σ : Fin (k + 1) → P // StrictMono σ}` is the
  type of strictly increasing `(k + 1)`-element chains `x₀ < x₁ < … < x_k` in `P`.
- `OrderChain P k = OrderSimplex P k → ZMod 2`, with face maps `face i σ` and
  alternating simplicial boundary operator `orderBoundary P k : OrderChain P (k + 1) →ₗ[ZMod 2] OrderChain P k`
  satisfying `(orderBoundary P 0) ∘ₗ (orderBoundary P 1) = 0`.
- First simplicial homology `OrderH1 P = ker(∂₀) ⧸ im(∂₁)` and first Betti number
  `orderComplexBeta1Nat P = finrank (OrderH1 P)` (`orderComplexBeta1 P : ℤ`), along
  with the explicit rank formula `#1-simplices - rank ∂₁ - rank ∂₂`.
- For any finite simple DAG `G` (`hDAG : G.IsDAG`), `transitiveClosureQuotientEquivOrderH1`
  constructs an explicit `ZMod 2`-linear isomorphism
  `G.transitiveClosure.DiamondQuotient ≃ₗ[ZMod 2] OrderH1 (ReachPoset G hDAG)`,
  yielding `G.transitiveClosure.q = orderComplexBeta1 (ReachPoset G hDAG)`.
-/

@[expose] public section

namespace Wkg29Law

open Classical BigOperators

section PosetOrderComplex

/-- `Fin.succAbove p : Fin n → Fin (n + 1)` is strictly monotone. -/
theorem strictMono_fin_succAbove {n : ℕ} (p : Fin (n + 1)) : StrictMono p.succAbove := by
  intro a b hab
  simp only [Fin.succAbove, Fin.lt_def] at hab ⊢
  split_ifs <;> simp only [Fin.val_castSucc, Fin.val_succ] at * <;> omega

/-- A `k`-simplex of the order complex `Δ(P)` of a preorder/poset `P`:
a strictly increasing chain `σ(0) < σ(1) < … < σ(k)` of length `k + 1`. -/
abbrev OrderSimplex (P : Type*) [Preorder P] (k : ℕ) :=
  {σ : Fin (k + 1) → P // StrictMono σ}

/-- Simplicial `k`-chains `C_k(Δ(P); GF(2))` over `ZMod 2`. -/
abbrev OrderChain (P : Type*) [Preorder P] (k : ℕ) :=
  OrderSimplex P k → ZMod 2

/-- Elementary `k`-chain `δ_σ` supported on a single `k`-simplex `σ`. -/
noncomputable def simplexChain {P : Type*} [Preorder P] {k : ℕ}
    (σ : OrderSimplex P k) : OrderChain P k :=
  Pi.single σ 1

@[simp]
theorem simplexChain_apply {P : Type*} [Preorder P] {k : ℕ}
    (σ τ : OrderSimplex P k) :
    simplexChain σ τ = if τ = σ then 1 else 0 := by
  simp [simplexChain, Pi.single_apply]

/-- Decomposition of any simplicial `k`-chain into elementary simplex chains. -/
theorem orderChain_eq_sum {P : Type*} [Preorder P] [Fintype P] {k : ℕ}
    (c : OrderChain P k) :
    c = ∑ σ : OrderSimplex P k, c σ • simplexChain σ := by
  ext τ
  have h : (∑ σ : OrderSimplex P k, c σ • simplexChain σ) τ =
      ∑ σ : OrderSimplex P k, if τ = σ then c σ else 0 := by
    simp only [Finset.sum_apply, Pi.smul_apply, smul_eq_mul, simplexChain_apply]
    refine Finset.sum_congr rfl fun σ _ => ?_
    by_cases hτσ : τ = σ <;> simp [hτσ]
  rw [h, Finset.sum_ite_eq]
  simp

/-- The `i`-th face `d_i σ` of a `(k + 1)`-simplex `σ`, obtained by omitting vertex `i`. -/
def face {P : Type*} [Preorder P] {k : ℕ}
    (i : Fin (k + 2)) (σ : OrderSimplex P (k + 1)) : OrderSimplex P k :=
  ⟨σ.1 ∘ i.succAbove, σ.2.comp (strictMono_fin_succAbove i)⟩

/-- Simplicial boundary operator `∂_{k+1} : C_{k+1}(Δ(P); GF(2)) →ₗ[ZMod 2] C_k(Δ(P); GF(2))`
sending `δ_σ ↦ ∑_{i=0}^{k+1} (-1)^i δ_{face_i(σ)}`. -/
noncomputable def orderBoundary (P : Type*) [Preorder P] [Fintype P] (k : ℕ) :
    OrderChain P (k + 1) →ₗ[ZMod 2] OrderChain P k where
  toFun c :=
    ∑ σ : OrderSimplex P (k + 1),
      c σ • ∑ i : Fin (k + 2), (-1 : ZMod 2) ^ (i : ℕ) • simplexChain (face i σ)
  map_add' c₁ c₂ := by
    simp only [Pi.add_apply, add_smul, Finset.sum_add_distrib]
  map_smul' r c := by
    simp only [Pi.smul_apply, smul_eq_mul, RingHom.id_apply, mul_smul, ← Finset.smul_sum]

theorem neg_one_zmod2 : (-1 : ZMod 2) = 1 := rfl

@[simp]
theorem orderBoundary_simplexChain {P : Type*} [Preorder P] [Fintype P] {k : ℕ}
    (σ : OrderSimplex P (k + 1)) :
    orderBoundary P k (simplexChain σ) =
      ∑ i : Fin (k + 2), simplexChain (face i σ) := by
  unfold orderBoundary
  simp only [LinearMap.coe_mk, AddHom.coe_mk, simplexChain_apply, neg_one_zmod2, one_pow, one_smul]
  have h :
      (∑ τ : OrderSimplex P (k + 1),
        (if τ = σ then (1 : ZMod 2) else 0) • ∑ x : Fin (k + 2), simplexChain (face x τ)) =
      ∑ τ : OrderSimplex P (k + 1),
        if τ = σ then ∑ x : Fin (k + 2), simplexChain (face x τ) else 0 := by
    refine Finset.sum_congr rfl fun τ _ => ?_
    by_cases hτσ : τ = σ <;> simp [hτσ]
  rw [h]
  simp

theorem orderBoundary_zero_simplexChain {P : Type*} [Preorder P] [Fintype P]
    (σ : OrderSimplex P 1) :
    orderBoundary P 0 (simplexChain σ) =
      simplexChain (face 0 σ) + simplexChain (face 1 σ) := by
  rw [orderBoundary_simplexChain, Fin.sum_univ_two]

theorem orderBoundary_one_simplexChain {P : Type*} [Preorder P] [Fintype P]
    (τ : OrderSimplex P 2) :
    orderBoundary P 1 (simplexChain τ) =
      simplexChain (face 0 τ) + simplexChain (face 1 τ) + simplexChain (face 2 τ) := by
  rw [orderBoundary_simplexChain, Fin.sum_univ_three]

/-- Chain complex identity `∂₁ ∘ ∂₂ = 0` on `Δ(P)` over `ZMod 2`. -/
theorem orderBoundary_zero_apply_one {P : Type*} [Preorder P] [Fintype P]
    (c : OrderChain P 2) :
    orderBoundary P 0 (orderBoundary P 1 c) = 0 := by
  rw [orderChain_eq_sum c, map_sum, map_sum]
  refine Finset.sum_eq_zero fun τ _ => ?_
  rw [map_smul, map_smul, orderBoundary_one_simplexChain, map_add, map_add,
      orderBoundary_zero_simplexChain, orderBoundary_zero_simplexChain,
      orderBoundary_zero_simplexChain]
  have hf00_01 : face (0 : Fin 2) (face (0 : Fin 3) τ) = face 0 (face 1 τ) := by
    apply Subtype.ext
    ext i
    fin_cases i
    rfl
  have hf10_02 : face (1 : Fin 2) (face (0 : Fin 3) τ) = face 0 (face 2 τ) := by
    apply Subtype.ext
    ext i
    fin_cases i
    rfl
  have hf11_12 : face (1 : Fin 2) (face (1 : Fin 3) τ) = face 1 (face 2 τ) := by
    apply Subtype.ext
    ext i
    fin_cases i
    rfl
  rw [hf00_01, hf10_02, hf11_12]
  have hc1 : simplexChain (face 0 (face 1 τ)) + simplexChain (face 0 (face 1 τ)) = 0 :=
    ZModModule.add_self _
  have hc2 : simplexChain (face 0 (face 2 τ)) + simplexChain (face 0 (face 2 τ)) = 0 :=
    ZModModule.add_self _
  have hc3 : simplexChain (face 1 (face 2 τ)) + simplexChain (face 1 (face 2 τ)) = 0 :=
    ZModModule.add_self _
  have hsum :
      (simplexChain (face 0 (face 1 τ)) + simplexChain (face 0 (face 2 τ))) +
        (simplexChain (face 0 (face 1 τ)) + simplexChain (face 1 (face 2 τ))) +
        (simplexChain (face 0 (face 2 τ)) + simplexChain (face 1 (face 2 τ))) = 0 := by
    calc
      (simplexChain (face 0 (face 1 τ)) + simplexChain (face 0 (face 2 τ))) +
          (simplexChain (face 0 (face 1 τ)) + simplexChain (face 1 (face 2 τ))) +
          (simplexChain (face 0 (face 2 τ)) + simplexChain (face 1 (face 2 τ)))
          = (simplexChain (face 0 (face 1 τ)) + simplexChain (face 0 (face 1 τ))) +
              (simplexChain (face 0 (face 2 τ)) + simplexChain (face 0 (face 2 τ))) +
              (simplexChain (face 1 (face 2 τ)) + simplexChain (face 1 (face 2 τ))) := by abel
      _ = 0 := by rw [hc1, hc2, hc3, add_zero, add_zero]
  rw [hsum, smul_zero]

@[simp]
theorem orderBoundary_comp_eq_zero (P : Type*) [Preorder P] [Fintype P] :
    (orderBoundary P 0).comp (orderBoundary P 1) = 0 :=
  LinearMap.ext (orderBoundary_zero_apply_one (P := P))

/-- Simplicial 1-cycles `Z₁(Δ(P); GF(2)) = ker ∂₁`. -/
noncomputable def OrderZ1 (P : Type*) [PartialOrder P] [Fintype P] :
    Submodule (ZMod 2) (OrderChain P 1) :=
  LinearMap.ker (orderBoundary P 0)

/-- Simplicial 1-boundaries `B₁(Δ(P); GF(2)) = im ∂₂`. -/
noncomputable def OrderB1 (P : Type*) [PartialOrder P] [Fintype P] :
    Submodule (ZMod 2) (OrderChain P 1) :=
  LinearMap.range (orderBoundary P 1)

theorem OrderB1_le_OrderZ1 (P : Type*) [PartialOrder P] [Fintype P] :
    OrderB1 P ≤ OrderZ1 P := by
  rintro _ ⟨c, rfl⟩
  exact orderBoundary_zero_apply_one c

/-- `B₁(Δ(P))` viewed as a submodule of `Z₁(Δ(P))`. -/
noncomputable def OrderB1InZ1 (P : Type*) [PartialOrder P] [Fintype P] :
    Submodule (ZMod 2) (OrderZ1 P) :=
  (OrderB1 P).comap (OrderZ1 P).subtype

/-- First simplicial homology `H₁(Δ(P); GF(2)) = Z₁(Δ(P)) / B₁(Δ(P))` of the order complex. -/
noncomputable abbrev OrderH1 (P : Type*) [PartialOrder P] [Fintype P] :=
  OrderZ1 P ⧸ OrderB1InZ1 P

/-- Natural-number first Betti number `β₁(Δ(P); GF(2))` of the order complex of `P`. -/
noncomputable def orderComplexBeta1Nat (P : Type*) [PartialOrder P] [Fintype P] : ℕ :=
  Module.finrank (ZMod 2) (OrderH1 P)

/-- Integer-valued first Betti number `β₁(Δ(P); GF(2))`. -/
noncomputable def orderComplexBeta1 (P : Type*) [PartialOrder P] [Fintype P] : ℤ :=
  (orderComplexBeta1Nat P : ℤ)

theorem finrank_OrderB1InZ1 (P : Type*) [PartialOrder P] [Fintype P] :
    Module.finrank (ZMod 2) (OrderB1InZ1 P) = Module.finrank (ZMod 2) (OrderB1 P) := by
  have hrange : OrderB1 P ≤ LinearMap.range (OrderZ1 P).subtype := by
    rw [Submodule.range_subtype]
    exact OrderB1_le_OrderZ1 P
  have heq : (OrderB1InZ1 P).map (OrderZ1 P).subtype = OrderB1 P :=
    Submodule.map_comap_eq_self hrange
  calc
    Module.finrank (ZMod 2) (OrderB1InZ1 P)
        = Module.finrank (ZMod 2) ((OrderB1InZ1 P).map (OrderZ1 P).subtype) :=
          (Submodule.finrank_map_subtype_eq (OrderZ1 P) (OrderB1InZ1 P)).symm
    _ = Module.finrank (ZMod 2) (OrderB1 P) := by rw [heq]

theorem orderComplexBeta1Nat_add_finrank_OrderB1 (P : Type*) [PartialOrder P] [Fintype P] :
    orderComplexBeta1Nat P + Module.finrank (ZMod 2) (OrderB1 P) =
      Module.finrank (ZMod 2) (OrderZ1 P) := by
  unfold orderComplexBeta1Nat
  rw [← finrank_OrderB1InZ1 P]
  exact Submodule.finrank_quotient_add_finrank (OrderB1InZ1 P)

theorem orderComplexBeta1_eq_finrank_Z1_sub_finrank_B1 (P : Type*) [PartialOrder P] [Fintype P] :
    orderComplexBeta1 P =
      (Module.finrank (ZMod 2) (OrderZ1 P) : ℤ) -
        (Module.finrank (ZMod 2) (OrderB1 P) : ℤ) := by
  have h := orderComplexBeta1Nat_add_finrank_OrderB1 P
  unfold orderComplexBeta1
  omega

/-- Explicit chain-rank formula `β₁(Δ(P)) = #1-simplices - rank ∂₁ - rank ∂₂`
matching `preregistration.md` and `order_complex_h1` in `run.py`. -/
theorem orderComplexBeta1_eq_card_sub_ranks (P : Type*) [PartialOrder P] [Fintype P] :
    orderComplexBeta1 P =
      (Fintype.card (OrderSimplex P 1) : ℤ) -
        (Module.finrank (ZMod 2) (LinearMap.range (orderBoundary P 0)) : ℤ) -
        (Module.finrank (ZMod 2) (LinearMap.range (orderBoundary P 1)) : ℤ) := by
  have hrn := LinearMap.finrank_range_add_finrank_ker (orderBoundary P 0)
  rw [Module.finrank_fintype_fun_eq_card] at hrn
  change Module.finrank (ZMod 2) (LinearMap.range (orderBoundary P 0)) +
      Module.finrank (ZMod 2) (OrderZ1 P) = Fintype.card (OrderSimplex P 1) at hrn
  rw [orderComplexBeta1_eq_finrank_Z1_sub_finrank_B1]
  unfold OrderB1
  omega

end PosetOrderComplex

/-! ## Statement (c): `q(TC(G)) = β₁(Δ(P_G))` for Every Finite Simple DAG -/

namespace Digraph

section TransitiveClosureOrderComplex

variable {V : Type*} [Fintype V]

/-- In the transitive closure `TC(G)`, every directed 2-path has a chord, so the set
`sqGens(TC(G))` of non-chorded square generators is empty. -/
theorem transitiveClosure_sqGens_eq_empty (G : Digraph V) :
    G.transitiveClosure.sqGens = ∅ := by
  rw [Finset.eq_empty_iff_forall_notMem]
  intro g hg
  rcases mem_sqGens.mp hg with ⟨a, b, _, c, hab, hbc, _, _, _, hnot_ac, _⟩
  exact hnot_ac (hab.trans hbc)

omit [Fintype V] in
/-- Bijection between 0-simplices of `Δ(P_G)` and vertices `V`. -/
def reachSimplex0Equiv {G : Digraph V} (hDAG : G.IsDAG) :
    OrderSimplex (ReachPoset G hDAG) 0 ≃ V where
  toFun σ := (σ.1 0).val
  invFun v :=
    ⟨fun _ => ⟨v⟩, fun i j hij => by
      fin_cases i
      fin_cases j
      exact absurd hij (lt_irrefl _)⟩
  left_inv σ := by
    apply Subtype.ext
    ext i
    fin_cases i
    rfl
  right_inv _ := rfl

omit [Fintype V] in
/-- Linear isomorphism `C₀(Δ(P_G); GF(2)) ≃ₗ[ZMod 2] Chain0 V`. -/
noncomputable def reachChain0Equiv {G : Digraph V} (hDAG : G.IsDAG) :
    OrderChain (ReachPoset G hDAG) 0 ≃ₗ[ZMod 2] Chain0 V :=
  LinearEquiv.funCongrLeft (ZMod 2) (ZMod 2) (reachSimplex0Equiv hDAG).symm

omit [Fintype V] in
theorem reachChain0Equiv_simplexChain {G : Digraph V} (hDAG : G.IsDAG)
    (α : OrderSimplex (ReachPoset G hDAG) 0) :
    reachChain0Equiv hDAG (simplexChain α) = e0 (α.1 0).val := by
  ext v
  simp only [reachChain0Equiv, LinearEquiv.funCongrLeft_apply, LinearMap.funLeft_apply,
    simplexChain_apply, e0_apply]
  by_cases hv : v = (α.1 0).val
  · subst hv
    have hsymm : (reachSimplex0Equiv hDAG).symm (α.1 0).val = α :=
      (reachSimplex0Equiv hDAG).symm_apply_apply α
    simp [hsymm]
  · have hne : (reachSimplex0Equiv hDAG).symm v ≠ α := by
      intro h
      have h' := congrArg (reachSimplex0Equiv hDAG) h
      simp only [Equiv.apply_symm_apply] at h'
      exact hv h'
    simp [hne, hv]

omit [Fintype V] in
/-- Helper constructing a 1-simplex `x₀ < x₁` in `ReachPoset G hDAG`. -/
def mkReachSimplex1 {G : Digraph V} (hDAG : G.IsDAG) {a b : V} (hab : G.ReachPlus a b) :
    OrderSimplex (ReachPoset G hDAG) 1 :=
  ⟨fun i => if i = 0 then ⟨a⟩ else ⟨b⟩, by
    intro i j hij
    fin_cases i <;> fin_cases j
    · exact absurd hij (lt_irrefl _)
    · simpa using hab
    · exact absurd hij (by decide)
    · exact absurd hij (lt_irrefl _)⟩

omit [Fintype V] in
/-- Helper constructing a 2-simplex `x₀ < x₁ < x₂` in `ReachPoset G hDAG`. -/
def mkReachSimplex2 {G : Digraph V} (hDAG : G.IsDAG) {a b c : V}
    (hab : G.ReachPlus a b) (hbc : G.ReachPlus b c) :
    OrderSimplex (ReachPoset G hDAG) 2 :=
  ⟨fun i => if i = 0 then ⟨a⟩ else if i = 1 then ⟨b⟩ else ⟨c⟩, by
    have hac : G.ReachPlus a c := hab.trans hbc
    intro i j hij
    fin_cases i <;> fin_cases j
    · exact absurd hij (lt_irrefl _)
    · simpa using hab
    · simpa using hac
    · exact absurd hij (by decide)
    · exact absurd hij (lt_irrefl _)
    · simpa using hbc
    · exact absurd hij (by decide)
    · exact absurd hij (by decide)
    · exact absurd hij (lt_irrefl _)⟩

omit [Fintype V] in
/-- Bijection between 1-simplices of `Δ(P_G)` and edges of `TC(G)`. -/
def reachSimplex1EquivEdge {G : Digraph V} (hDAG : G.IsDAG) :
    OrderSimplex (ReachPoset G hDAG) 1 ≃ G.transitiveClosure.Edge where
  toFun σ := ⟨((σ.1 0).val, (σ.1 1).val), σ.2 (by decide : (0 : Fin 2) < 1)⟩
  invFun e := mkReachSimplex1 hDAG e.2
  left_inv σ := by
    apply Subtype.ext
    ext i
    fin_cases i <;> rfl
  right_inv e := by
    apply Subtype.ext
    rcases e with ⟨⟨a, b⟩, hab⟩
    rfl

omit [Fintype V] in
/-- Linear isomorphism `C₁(Δ(P_G); GF(2)) ≃ₗ[ZMod 2] 𝒜₁(TC(G))`. -/
noncomputable def reachChain1EquivA1 {G : Digraph V} (hDAG : G.IsDAG) :
    OrderChain (ReachPoset G hDAG) 1 ≃ₗ[ZMod 2] G.transitiveClosure.A1 :=
  (LinearEquiv.funCongrLeft (ZMod 2) (ZMod 2) (reachSimplex1EquivEdge hDAG).symm).trans
    G.transitiveClosure.edgeFunEquivA1

omit [Fintype V] in
/-- Ambient 1-chain embedding `ι₁ : C₁(Δ(P_G); GF(2)) →ₗ[ZMod 2] Chain1 V`. -/
noncomputable def reachChain1ToChain1 {G : Digraph V} (hDAG : G.IsDAG) :
    OrderChain (ReachPoset G hDAG) 1 →ₗ[ZMod 2] Chain1 V :=
  G.transitiveClosure.A1.subtype.comp (reachChain1EquivA1 hDAG).toLinearMap

omit [Fintype V] in
theorem reachChain1ToChain1_injective {G : Digraph V} (hDAG : G.IsDAG) :
    Function.Injective (reachChain1ToChain1 hDAG) :=
  (Submodule.injective_subtype _).comp (reachChain1EquivA1 hDAG).injective

omit [Fintype V] in
theorem reachChain1ToChain1_simplexChain {G : Digraph V} (hDAG : G.IsDAG)
    (σ : OrderSimplex (ReachPoset G hDAG) 1) :
    reachChain1ToChain1 hDAG (simplexChain σ) = e1 (σ.1 0).val (σ.1 1).val := by
  have hσ01 : G.ReachPlus (σ.1 0).val (σ.1 1).val := σ.2 (by decide : (0 : Fin 2) < 1)
  ext ⟨p, q⟩
  simp only [reachChain1ToChain1, reachChain1EquivA1, LinearMap.comp_apply,
    Submodule.coe_subtype, LinearEquiv.coe_toLinearMap, LinearEquiv.trans_apply,
    edgeFunEquivA1, LinearEquiv.coe_mk, LinearMap.coe_mk, AddHom.coe_mk,
    LinearEquiv.funCongrLeft_apply, LinearMap.funLeft_apply, simplexChain_apply,
    e1_apply, transitiveClosure_adj]
  by_cases hpq : G.ReachPlus p q
  · simp only [hpq, ↓reduceDIte]
    by_cases heq : p = (σ.1 0).val ∧ q = (σ.1 1).val
    · rcases heq with ⟨rfl, rfl⟩
      have hsymm : (reachSimplex1EquivEdge hDAG).symm ⟨((σ.1 0).val, (σ.1 1).val), hpq⟩ = σ := by
        apply (reachSimplex1EquivEdge hDAG).injective
        simp only [Equiv.apply_symm_apply]
        rfl
      simp [hsymm]
    · have hne : (reachSimplex1EquivEdge hDAG).symm ⟨(p, q), hpq⟩ ≠ σ := by
        intro h
        have h' := congrArg (reachSimplex1EquivEdge hDAG) h
        simp only [Equiv.apply_symm_apply] at h'
        exact heq (Prod.ext_iff.mp (congrArg Subtype.val h'))
      simp [hne, heq]
  · simp only [hpq, ↓reduceDIte]
    have hneq : ¬ (p = (σ.1 0).val ∧ q = (σ.1 1).val) := by
      rintro ⟨rfl, rfl⟩
      exact hpq hσ01
    simp [hneq]

/-- Boundary compatibility `d1 (ι₁ c) = chain0Equiv (∂₁ c)` for all 1-chains of `Δ(P_G)`. -/
theorem d1_reachChain1ToChain1 {G : Digraph V} (hDAG : G.IsDAG)
    (c : OrderChain (ReachPoset G hDAG) 1) :
    d1 (reachChain1ToChain1 hDAG c) =
      reachChain0Equiv hDAG (orderBoundary (ReachPoset G hDAG) 0 c) := by
  rw [orderChain_eq_sum c, map_sum, map_sum, map_sum, map_sum]
  refine Finset.sum_congr rfl fun σ _ => ?_
  rw [map_smul, map_smul, map_smul, map_smul, reachChain1ToChain1_simplexChain, d1_e1,
      orderBoundary_zero_simplexChain, map_add, reachChain0Equiv_simplexChain,
      reachChain0Equiv_simplexChain]
  rfl

/-- `ι₁` maps `OrderZ1(P_G)` onto `Z₁(TC(G))`. -/
theorem map_OrderZ1_eq_transitiveClosure_Z1 {G : Digraph V} (hDAG : G.IsDAG) :
    (OrderZ1 (ReachPoset G hDAG)).map (reachChain1ToChain1 hDAG) =
      G.transitiveClosure.Z1 := by
  ext f
  simp only [Submodule.mem_map, OrderZ1, LinearMap.mem_ker, mem_Z1]
  constructor
  · rintro ⟨c, hc0, rfl⟩
    refine ⟨(reachChain1EquivA1 hDAG c).2, ?_⟩
    rw [d1_reachChain1ToChain1, hc0, map_zero]
  · rintro ⟨hfA1, hfd1⟩
    let c := (reachChain1EquivA1 hDAG).symm ⟨f, hfA1⟩
    have hcf : reachChain1ToChain1 hDAG c = f := by
      simp [c, reachChain1ToChain1]
    refine ⟨c, ?_, hcf⟩
    apply (reachChain0Equiv hDAG).injective
    rw [← d1_reachChain1ToChain1, hcf, hfd1, map_zero]

/-- `ι₁` maps `OrderB1(P_G)` onto `B(TC(G))`. -/
theorem map_OrderB1_eq_transitiveClosure_B {G : Digraph V} (hDAG : G.IsDAG) :
    (OrderB1 (ReachPoset G hDAG)).map (reachChain1ToChain1 hDAG) =
      G.transitiveClosure.B := by
  let P := ReachPoset G hDAG
  let T := G.transitiveClosure
  apply le_antisymm
  · rintro _ ⟨_, ⟨z, rfl⟩, rfl⟩
    rw [orderChain_eq_sum z, map_sum, map_sum]
    refine Submodule.sum_mem T.B fun τ _ => ?_
    rw [map_smul, map_smul, orderBoundary_one_simplexChain, map_add, map_add,
        reachChain1ToChain1_simplexChain, reachChain1ToChain1_simplexChain,
        reachChain1ToChain1_simplexChain]
    have hab : T.adj (τ.1 0).val (τ.1 1).val := τ.2 (by decide : (0 : Fin 3) < 1)
    have hbc : T.adj (τ.1 1).val (τ.1 2).val := τ.2 (by decide : (1 : Fin 3) < 2)
    have hac : T.adj (τ.1 0).val (τ.1 2).val := τ.2 (by decide : (0 : Fin 3) < 2)
    have heq_tri :
        e1 ((face 0 τ).1 0).val ((face 0 τ).1 1).val +
          e1 ((face 1 τ).1 0).val ((face 1 τ).1 1).val +
          e1 ((face 2 τ).1 0).val ((face 2 τ).1 1).val =
          triBoundary (τ.1 0).val (τ.1 1).val (τ.1 2).val := by
      change e1 (τ.1 1).val (τ.1 2).val + e1 (τ.1 0).val (τ.1 2).val +
          e1 (τ.1 0).val (τ.1 1).val =
          triBoundary (τ.1 0).val (τ.1 1).val (τ.1 2).val
      unfold triBoundary
      abel
    rw [heq_tri]
    exact T.B.smul_mem _ (T.triBoundary_mem_B hab hbc hac)
  · rw [B, Submodule.span_le]
    intro g hg
    rw [Finset.mem_coe, mem_diamondGens, G.transitiveClosure_sqGens_eq_empty] at hg
    simp only [Finset.notMem_empty, or_false] at hg
    rcases mem_triGens.mp hg with ⟨a, b, c, hab, hbc, _, rfl⟩
    let τ : OrderSimplex P 2 := mkReachSimplex2 hDAG hab hbc
    refine ⟨orderBoundary P 1 (simplexChain τ), ⟨simplexChain τ, rfl⟩, ?_⟩
    rw [orderBoundary_one_simplexChain, map_add, map_add,
        reachChain1ToChain1_simplexChain, reachChain1ToChain1_simplexChain,
        reachChain1ToChain1_simplexChain]
    change e1 b c + e1 a c + e1 a b = triBoundary a b c
    unfold triBoundary
    abel

/-- Explicit `ZMod 2`-linear isomorphism `Z₁(Δ(P_G)) ≃ₗ[ZMod 2] Z₁(TC(G))`. -/
noncomputable def orderZ1EquivTransitiveClosureZ1 {G : Digraph V} (hDAG : G.IsDAG) :
    OrderZ1 (ReachPoset G hDAG) ≃ₗ[ZMod 2] G.transitiveClosure.Z1 :=
  (Submodule.equivMapOfInjective (reachChain1ToChain1 hDAG)
      (reachChain1ToChain1_injective hDAG) (OrderZ1 (ReachPoset G hDAG))).trans
    (LinearEquiv.ofEq _ _ (map_OrderZ1_eq_transitiveClosure_Z1 hDAG))

/-- Explicit `ZMod 2`-linear isomorphism between the diamond cycle quotient of `TC(G)`
and the first simplicial homology `H₁(Δ(P_G); GF(2))` of the order complex of `P_G`. -/
noncomputable def transitiveClosureQuotientEquivOrderH1 {G : Digraph V} (hDAG : G.IsDAG) :
    G.transitiveClosure.DiamondQuotient ≃ₗ[ZMod 2] OrderH1 (ReachPoset G hDAG) := by
  let P := ReachPoset G hDAG
  let T := G.transitiveClosure
  let ψ : OrderZ1 P ≃ₗ[ZMod 2] T.Z1 := orderZ1EquivTransitiveClosureZ1 hDAG
  have hψ_val : ∀ x : OrderZ1 P, (ψ x).1 = reachChain1ToChain1 hDAG x.1 := fun _ => rfl
  have hiff : ∀ x : OrderZ1 P, x ∈ OrderB1InZ1 P ↔ ψ x ∈ T.BInZ1 := by
    intro x
    change x.1 ∈ OrderB1 P ↔ (ψ x).1 ∈ T.B
    rw [hψ_val, ← map_OrderB1_eq_transitiveClosure_B hDAG]
    constructor
    · intro hx
      exact ⟨x.1, hx, rfl⟩
    · rintro ⟨y, hy, hyx⟩
      have heq := reachChain1ToChain1_injective hDAG hyx
      rwa [← heq]
  have hfwd : OrderB1InZ1 P ≤ T.BInZ1.comap ψ.toLinearMap :=
    fun x hx => (hiff x).mp hx
  have hbwd : T.BInZ1 ≤ (OrderB1InZ1 P).comap ψ.symm.toLinearMap := by
    intro y hy
    change ψ.symm y ∈ OrderB1InZ1 P
    rw [hiff, ψ.apply_symm_apply]
    exact hy
  let fwd := Submodule.mapQ (OrderB1InZ1 P) T.BInZ1 ψ.toLinearMap hfwd
  let bwd := Submodule.mapQ T.BInZ1 (OrderB1InZ1 P) ψ.symm.toLinearMap hbwd
  exact
    { toFun := bwd
      invFun := fwd
      left_inv := fun q => by
        induction q using Submodule.Quotient.induction_on with
        | _ y => simp [fwd, bwd]
      right_inv := fun q => by
        induction q using Submodule.Quotient.induction_on with
        | _ x => simp [fwd, bwd]
      map_add' := bwd.map_add
      map_smul' := bwd.map_smul }

/-- **Shortcut Law (c) (`ℕ` form):**
`qNat(TC(G))` equals the `GF(2)` first Betti number `β₁(Δ(P_G))` of the order complex
of the reachability poset of `G`. -/
theorem qNat_transitiveClosure_eq_orderComplexBeta1Nat {G : Digraph V} (hDAG : G.IsDAG) :
    G.transitiveClosure.qNat = orderComplexBeta1Nat (ReachPoset G hDAG) :=
  (transitiveClosureQuotientEquivOrderH1 hDAG).finrank_eq

/-- **Shortcut Law (c) (`ℤ` form):**
`q(TC(G))` equals the `GF(2)` first Betti number `β₁(Δ(P_G))` of the order complex
of the reachability poset of `G`. -/
theorem q_transitiveClosure_eq_orderComplexBeta1 {G : Digraph V} (hDAG : G.IsDAG) :
    G.transitiveClosure.q = orderComplexBeta1 (ReachPoset G hDAG) := by
  unfold q orderComplexBeta1
  rw [qNat_transitiveClosure_eq_orderComplexBeta1Nat hDAG]

end TransitiveClosureOrderComplex

end Digraph

end Wkg29Law
