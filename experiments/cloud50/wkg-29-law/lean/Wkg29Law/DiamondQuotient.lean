module

public import Wkg29Law.DAG
public import Mathlib.Data.ZMod.Basic
public import Mathlib.Algebra.Field.ZMod
public import Mathlib.LinearAlgebra.Dimension.DivisionRing
public import Mathlib.LinearAlgebra.Dimension.RankNullity
public import Mathlib.LinearAlgebra.Dimension.Constructions
public import Mathlib.LinearAlgebra.FiniteDimensional.Lemmas

/-!
# Diamond Cycle Quotient `q(G)` over $\mathrm{GF}(2)$ (`ZMod 2`)

Formalizes the diamond cycle quotient from `mathgraph-wkg.29` and `mathgraph-lgb`
(`experiments/cloud50/wkg-29-law/preregistration.md`) over `ZMod 2` using Mathlib
`Submodule` and `Module.finrank`:
- 0-chains `Chain0 V`, 1-chains `Chain1 V`, 2-chains `Chain2 V`, incidence operator `d1`,
  and allowed edge space `A1 G`.
- Cycle space `Z1 G = A1 G ⊓ ker d1` (isomorphic to `ker(d1Edge G : (G.Edge → ZMod 2) → Chain0 V)`).
- Diamond generators `diamondGens G = triGens G ∪ sqGens G`:
  * `triGens G`: boundaries `e_{ab} + e_{bc} + e_{ac}` of all transitive triangles
    `a → b → c` with chord `a → c`;
  * `sqGens G`: boundaries `e_{ab} + e_{bc} + e_{ab'} + e_{b'c}` of all pairs of
    distinct 2-paths `a → b → c`, `a → b' → c` (`b ≠ b'`) whose endpoints are not
    joined by `a → c`.
- Filled space `B G = span_{ZMod 2}(diamondGens G) ≤ Z1 G`.
- Diamond quotient module `DiamondQuotient G = Z1 G ⧸ (B G | Z1 G)` and dimensions
  `qNat G = finrank (DiamondQuotient G) : ℕ` and `q G : ℤ` (`= dim Z1 G - dim B G`).
- Also proves exact agreement `B_eq_glmy_B` and `q_eq_glmy_beta1` with the GLMY
  directed-path homology `β₁` oracle used in `wkg-29` and `wkg-29-law`.
-/

@[expose] public section

namespace Wkg29Law

open Classical BigOperators

instance : Fact (Nat.Prime 2) := ⟨Nat.prime_two⟩

/-- Every element of `ZMod 2` is either `0` or `1`. -/
theorem zmod2_eq_zero_or_one (x : ZMod 2) : x = 0 ∨ x = 1 := by
  fin_cases x
  · exact Or.inl rfl
  · exact Or.inr rfl

theorem zmod2_ne_zero_iff_eq_one {x : ZMod 2} : x ≠ 0 ↔ x = 1 := by
  rcases zmod2_eq_zero_or_one x with rfl | rfl <;> simp

/-- 0-chains `F₂^V`. -/
abbrev Chain0 (V : Type*) := V → ZMod 2

/-- Ambient 1-chains `F₂^{V × V}`. -/
abbrev Chain1 (V : Type*) := (V × V) → ZMod 2

/-- Ambient 2-chains `F₂^{V × V × V}`. -/
abbrev Chain2 (V : Type*) := (V × V × V) → ZMod 2

section BasisChains

variable {V : Type*}

/-- Elementary 0-chain `δ_v`. -/
noncomputable def e0 (v : V) : Chain0 V :=
  Pi.single v 1

/-- Elementary 1-chain `e_{ab}`. -/
noncomputable def e1 (a b : V) : Chain1 V :=
  Pi.single (a, b) 1

/-- Elementary 2-chain `e_{abc}` (`a → b → c`). -/
noncomputable def e2 (a b c : V) : Chain2 V :=
  Pi.single (a, b, c) 1

@[simp]
theorem e0_apply (v x : V) : e0 v x = if x = v then 1 else 0 := by
  simp [e0, Pi.single_apply]

@[simp]
theorem e1_apply (a b p q : V) : e1 a b (p, q) = if p = a ∧ q = b then 1 else 0 := by
  simp [e1, Pi.single_apply, Prod.ext_iff]

@[simp]
theorem e2_apply (a b c p q r : V) :
    e2 a b c (p, q, r) = if p = a ∧ q = b ∧ r = c then 1 else 0 := by
  simp [e2, Pi.single_apply, Prod.ext_iff]

/-- Over `ZMod 2`, if `x + y ∈ M` and `y ∈ M` for a submodule `M`, then `x ∈ M`. -/
theorem mem_of_add_mem {M : Submodule (ZMod 2) (Chain1 V)} {x y : Chain1 V}
    (hxy : x + y ∈ M) (hy : y ∈ M) : x ∈ M := by
  have hx : (x + y) + y = x := by
    rw [add_assoc, ZModModule.add_self, add_zero]
  rw [← hx]
  exact M.add_mem hxy hy

end BasisChains

section BoundaryMaps

variable {V : Type*} [Fintype V]

/-- Decomposition of any 1-chain into elementary 1-chains. -/
theorem chain1_eq_sum (f : Chain1 V) :
    f = ∑ p : V × V, f p • e1 p.1 p.2 := by
  ext ⟨a, b⟩
  have h : (∑ p : V × V, f p • e1 p.1 p.2) (a, b) =
      ∑ p : V × V, if (a, b) = p then f p else 0 := by
    simp only [Finset.sum_apply, Pi.smul_apply, smul_eq_mul]
    refine Finset.sum_congr rfl fun ⟨x, y⟩ _ => ?_
    by_cases hxy : a = x ∧ b = y <;> simp [e1_apply, Prod.ext_iff, hxy]
  rw [h, Finset.sum_ite_eq]
  simp

/-- Decomposition of any 2-chain into elementary 2-chains. -/
theorem chain2_eq_sum (z : Chain2 V) :
    z = ∑ t : V × V × V, z t • e2 t.1 t.2.1 t.2.2 := by
  ext ⟨a, b, c⟩
  have h : (∑ t : V × V × V, z t • e2 t.1 t.2.1 t.2.2) (a, b, c) =
      ∑ t : V × V × V, if (a, b, c) = t then z t else 0 := by
    simp only [Finset.sum_apply, Pi.smul_apply, smul_eq_mul]
    refine Finset.sum_congr rfl fun ⟨x, y, w⟩ _ => ?_
    by_cases hxyw : a = x ∧ b = y ∧ c = w <;> simp [e2_apply, Prod.ext_iff, hxyw]
  rw [h, Finset.sum_ite_eq]
  simp

/-- Undirected/GLMY 1-incidence operator `∂₁ : Chain1 V →ₗ[ZMod 2] Chain0 V`
sending `e_{ab} ↦ e_b + e_a`. -/
noncomputable def d1 : Chain1 V →ₗ[ZMod 2] Chain0 V where
  toFun f v := (∑ a : V, f (a, v)) + (∑ b : V, f (v, b))
  map_add' f g := by
    ext v
    simp only [Pi.add_apply, Finset.sum_add_distrib]
    abel
  map_smul' c f := by
    ext v
    simp [Pi.smul_apply, smul_eq_mul, Finset.mul_sum, mul_add]

@[simp]
theorem d1_apply (f : Chain1 V) (v : V) :
    d1 f v = (∑ a : V, f (a, v)) + (∑ b : V, f (v, b)) := rfl

@[simp]
theorem d1_e1 (a b : V) : d1 (e1 a b) = e0 b + e0 a := by
  ext v
  simp only [d1_apply, Pi.add_apply, e0_apply, e1_apply]
  have h1 : (∑ x : V, if x = a ∧ v = b then (1 : ZMod 2) else 0) = if v = b then 1 else 0 := by
    by_cases hvb : v = b <;> simp [hvb]
  have h2 : (∑ x : V, if v = a ∧ x = b then (1 : ZMod 2) else 0) = if v = a then 1 else 0 := by
    by_cases hva : v = a <;> simp [hva]
  rw [h1, h2]

/-- GLMY 2-boundary `∂₂ : Chain2 V →ₗ[ZMod 2] Chain1 V` sending
`e_{abc} ↦ e_{bc} + e_{ac} + e_{ab}`. -/
noncomputable def d2 : Chain2 V →ₗ[ZMod 2] Chain1 V where
  toFun z p :=
    (∑ a : V, z (a, p.1, p.2)) + (∑ b : V, z (p.1, b, p.2)) + (∑ c : V, z (p.1, p.2, c))
  map_add' z w := by
    ext p
    simp only [Pi.add_apply, Finset.sum_add_distrib]
    abel
  map_smul' c z := by
    ext p
    simp [Pi.smul_apply, smul_eq_mul, Finset.mul_sum, mul_add]

@[simp]
theorem d2_apply (z : Chain2 V) (p q : V) :
    d2 z (p, q) =
      (∑ a : V, z (a, p, q)) + (∑ b : V, z (p, b, q)) + (∑ c : V, z (p, q, c)) := rfl

@[simp]
theorem d2_e2 (a b c : V) : d2 (e2 a b c) = e1 b c + e1 a c + e1 a b := by
  ext ⟨p, q⟩
  simp only [d2_apply, Pi.add_apply, e1_apply, e2_apply]
  have h1 : (∑ x : V, if x = a ∧ p = b ∧ q = c then (1 : ZMod 2) else 0) =
      if p = b ∧ q = c then 1 else 0 := by
    by_cases hp : p = b <;> by_cases hq : q = c <;> simp [hp, hq]
  have h2 : (∑ x : V, if p = a ∧ x = b ∧ q = c then (1 : ZMod 2) else 0) =
      if p = a ∧ q = c then 1 else 0 := by
    by_cases hp : p = a <;> by_cases hq : q = c <;> simp [hp, hq]
  have h3 : (∑ x : V, if p = a ∧ q = b ∧ x = c then (1 : ZMod 2) else 0) =
      if p = a ∧ q = b then 1 else 0 := by
    by_cases hp : p = a <;> by_cases hq : q = b <;> simp [hp, hq]
  rw [h1, h2, h3]

theorem d1_d2_eq_zero (z : Chain2 V) : d1 (d2 z) = 0 := by
  rw [chain2_eq_sum z, map_sum, map_sum]
  refine Finset.sum_eq_zero fun t _ => ?_
  rcases t with ⟨a, b, c⟩
  rw [map_smul, map_smul, d2_e2, map_add, map_add, d1_e1, d1_e1, d1_e1]
  have hzero : (e0 c + e0 b : Chain0 V) + (e0 c + e0 a) + (e0 b + e0 a) = 0 := by
    have hc : (e0 c : Chain0 V) + e0 c = 0 := ZModModule.add_self _
    have hb : (e0 b : Chain0 V) + e0 b = 0 := ZModModule.add_self _
    have ha : (e0 a : Chain0 V) + e0 a = 0 := ZModModule.add_self _
    calc
      (e0 c + e0 b : Chain0 V) + (e0 c + e0 a) + (e0 b + e0 a)
          = (e0 c + e0 c) + (e0 b + e0 b) + (e0 a + e0 a) := by abel
      _ = 0 := by rw [hc, hb, ha, add_zero, add_zero]
  rw [hzero, smul_zero]

end BoundaryMaps

section DiamondBoundaries

variable {V : Type*}

/-- Boundary `e_{ab} + e_{bc} + e_{ac}` of a transitive triangle `a → b → c` with chord `a → c`. -/
noncomputable def triBoundary (a b c : V) : Chain1 V :=
  e1 a b + e1 b c + e1 a c

/-- Boundary `e_{ab} + e_{bc} + e_{ab'} + e_{b'c}` of a pair of 2-paths `a → b → c` and `a → b' → c`. -/
noncomputable def sqBoundary (a b b' c : V) : Chain1 V :=
  e1 a b + e1 b c + e1 a b' + e1 b' c

theorem sqBoundary_comm (a b b' c : V) :
    sqBoundary a b b' c = sqBoundary a b' b c := by
  unfold sqBoundary
  abel

@[simp]
theorem sqBoundary_self (a b c : V) : sqBoundary a b b c = 0 := by
  unfold sqBoundary
  have h1 : (e1 a b : Chain1 V) + e1 a b = 0 := ZModModule.add_self _
  have h2 : (e1 b c : Chain1 V) + e1 b c = 0 := ZModModule.add_self _
  calc
    e1 a b + e1 b c + e1 a b + e1 b c
        = (e1 a b + e1 a b) + (e1 b c + e1 b c) := by abel
    _ = 0 := by rw [h1, h2, add_zero]

/-- Adding a chord `a → c` splits a square boundary into the sum of two triangle boundaries. -/
theorem triBoundary_add_triBoundary (a b b' c : V) :
    triBoundary a b c + triBoundary a b' c = sqBoundary a b b' c := by
  unfold triBoundary sqBoundary
  have hac : (e1 a c : Chain1 V) + e1 a c = 0 := ZModModule.add_self _
  calc
    (e1 a b + e1 b c + e1 a c) + (e1 a b' + e1 b' c + e1 a c)
        = e1 a b + e1 b c + e1 a b' + e1 b' c + (e1 a c + e1 a c) := by abel
    _ = e1 a b + e1 b c + e1 a b' + e1 b' c := by rw [hac, add_zero]

theorem d1_triBoundary [Fintype V] (a b c : V) : d1 (triBoundary a b c) = 0 := by
  unfold triBoundary
  rw [map_add, map_add, d1_e1, d1_e1, d1_e1]
  have ha : (e0 a : Chain0 V) + e0 a = 0 := ZModModule.add_self _
  have hb : (e0 b : Chain0 V) + e0 b = 0 := ZModModule.add_self _
  have hc : (e0 c : Chain0 V) + e0 c = 0 := ZModModule.add_self _
  calc
    (e0 b + e0 a : Chain0 V) + (e0 c + e0 b) + (e0 c + e0 a)
        = (e0 a + e0 a) + (e0 b + e0 b) + (e0 c + e0 c) := by abel
    _ = 0 := by rw [ha, hb, hc, add_zero, add_zero]

theorem d1_sqBoundary [Fintype V] (a b b' c : V) : d1 (sqBoundary a b b' c) = 0 := by
  rw [← triBoundary_add_triBoundary, map_add, d1_triBoundary, d1_triBoundary, add_zero]

theorem d2_e2_eq_triBoundary [Fintype V] (a b c : V) :
    d2 (e2 a b c) = triBoundary a b c := by
  rw [d2_e2]
  unfold triBoundary
  abel

theorem d2_e2_add_e2_eq_sqBoundary [Fintype V] (a b b' c : V) :
    d2 (e2 a b c + e2 a b' c) = sqBoundary a b b' c := by
  rw [map_add, d2_e2_eq_triBoundary, d2_e2_eq_triBoundary, triBoundary_add_triBoundary]

end DiamondBoundaries

namespace Digraph

section AllowedSpaces

variable {V : Type*}

/-- Subtype of directed edges `E(G)`. -/
abbrev Edge (G : Digraph V) := {p : V × V // G.adj p.1 p.2}

/-- Allowed 1-chain submodule `𝒜₁(G) ≤ Chain1 V`, supported on `E(G)`. -/
noncomputable def A1 (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) where
  carrier := {f | ∀ a b : V, ¬ G.adj a b → f (a, b) = 0}
  add_mem' {f g} hf hg a b h := by simp [hf a b h, hg a b h]
  zero_mem' _ _ _ := rfl
  smul_mem' c {f} hf a b h := by simp [hf a b h]

/-- Allowed 2-chain submodule `𝒜₂(G) ≤ Chain2 V`, supported on 2-paths `a → b → c` of `G`. -/
noncomputable def A2 (G : Digraph V) : Submodule (ZMod 2) (Chain2 V) where
  carrier := {z | ∀ a b c : V, ¬ (G.adj a b ∧ G.adj b c) → z (a, b, c) = 0}
  add_mem' {z w} hz hw a b c h := by simp [hz a b c h, hw a b c h]
  zero_mem' _ _ _ _ := rfl
  smul_mem' r {z} hz a b c h := by simp [hz a b c h]

theorem mem_A1 {G : Digraph V} {f : Chain1 V} :
    f ∈ G.A1 ↔ ∀ a b : V, ¬ G.adj a b → f (a, b) = 0 := Iff.rfl

theorem mem_A2 {G : Digraph V} {z : Chain2 V} :
    z ∈ G.A2 ↔ ∀ a b c : V, ¬ (G.adj a b ∧ G.adj b c) → z (a, b, c) = 0 := Iff.rfl

theorem e1_mem_A1 {G : Digraph V} {a b : V} (hab : G.adj a b) : e1 a b ∈ G.A1 := by
  intro p q hpq
  simp only [e1_apply, ite_eq_right_iff, one_ne_zero]
  rintro ⟨rfl, rfl⟩
  exact hpq hab

theorem e2_mem_A2 {G : Digraph V} {a b c : V} (hab : G.adj a b) (hbc : G.adj b c) :
    e2 a b c ∈ G.A2 := by
  intro p q r hpqr
  simp only [e2_apply, ite_eq_right_iff, one_ne_zero]
  rintro ⟨rfl, rfl, rfl⟩
  exact hpqr ⟨hab, hbc⟩

theorem A1_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) : G.A1 ≤ H.A1 :=
  fun _ hf a b hnot => hf a b (fun hg => hnot (h hg))

/-- Canonical linear equivalence `(G.Edge → ZMod 2) ≃ₗ[ZMod 2] G.A1`. -/
noncomputable def edgeFunEquivA1 (G : Digraph V) :
    (G.Edge → ZMod 2) ≃ₗ[ZMod 2] G.A1 where
  toFun f :=
    ⟨fun p => if h : G.adj p.1 p.2 then f ⟨p, h⟩ else 0,
     fun a b hnot => dite_eq_right_iff.mpr fun h => absurd h hnot⟩
  invFun g e := g.1 e.1
  left_inv f := by
    ext ⟨⟨a, b⟩, hab⟩
    simp [hab]
  right_inv g := by
    ext ⟨a, b⟩
    by_cases hab : G.adj a b
    · simp [hab]
    · simp [hab, g.2 a b hab]
  map_add' f₁ f₂ := by
    ext ⟨a, b⟩
    by_cases hab : G.adj a b <;> simp [hab]
  map_smul' c f := by
    ext ⟨a, b⟩
    by_cases hab : G.adj a b <;> simp [hab]

/-- Exact coordinate evaluation of a transitive triangle boundary in a DAG. -/
theorem triBoundary_apply_of_isDAG {G : Digraph V} (hDAG : G.IsDAG) {a b c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (p q : V) :
    triBoundary a b c (p, q) =
      if (p = a ∧ q = b) ∨ (p = b ∧ q = c) ∨ (p = a ∧ q = c) then 1 else 0 := by
  have hne_ab : a ≠ b := hDAG.ne_of_adj hab
  have hne_bc : b ≠ c := hDAG.ne_of_adj hbc
  unfold triBoundary
  simp only [Pi.add_apply, e1_apply]
  by_cases h1 : p = a ∧ q = b
  · rcases h1 with ⟨rfl, rfl⟩
    simp [hne_ab, hne_bc]
  · by_cases h2 : p = b ∧ q = c
    · rcases h2 with ⟨rfl, rfl⟩
      simp [hne_ab.symm]
    · by_cases h3 : p = a ∧ q = c
      · rcases h3 with ⟨rfl, rfl⟩
        simp [hne_ab, hne_bc.symm]
      · simp [h1, h2, h3]

/-- Exact coordinate evaluation of a distinct-mediator square boundary in a DAG:
all four directed edges `(a, b)`, `(b, c)`, `(a, b')`, `(b', c)` are distinct. -/
theorem sqBoundary_apply_of_isDAG {G : Digraph V} (hDAG : G.IsDAG) {a b b' c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hab' : G.adj a b') (hb'c : G.adj b' c)
    (hbb' : b ≠ b') (p q : V) :
    sqBoundary a b b' c (p, q) =
      if (p = a ∧ q = b) ∨ (p = b ∧ q = c) ∨ (p = a ∧ q = b') ∨ (p = b' ∧ q = c)
      then 1 else 0 := by
  have hne_ab : a ≠ b := hDAG.ne_of_adj hab
  have hne_bc : b ≠ c := hDAG.ne_of_adj hbc
  have hne_ab' : a ≠ b' := hDAG.ne_of_adj hab'
  have hne_b'c : b' ≠ c := hDAG.ne_of_adj hb'c
  unfold sqBoundary
  simp only [Pi.add_apply, e1_apply]
  by_cases h1 : p = a ∧ q = b
  · rcases h1 with ⟨rfl, rfl⟩
    simp [hne_ab, hne_bc, hbb']
  · by_cases h2 : p = b ∧ q = c
    · rcases h2 with ⟨rfl, rfl⟩
      simp [hne_ab.symm, hbb']
    · by_cases h3 : p = a ∧ q = b'
      · rcases h3 with ⟨rfl, rfl⟩
        simp [hne_ab', hne_b'c, hbb'.symm]
      · by_cases h4 : p = b' ∧ q = c
        · rcases h4 with ⟨rfl, rfl⟩
          simp [hne_ab'.symm, hbb'.symm]
        · simp [h1, h2, h3, h4]

end AllowedSpaces

section DiamondQuotient

variable {V : Type*} [Fintype V]

/-- 1-cycle space `Z₁(G) = 𝒜₁(G) ⊓ ker ∂₁ ≤ Chain1 V`. -/
noncomputable def Z1 (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) :=
  G.A1 ⊓ LinearMap.ker d1

theorem mem_Z1 {G : Digraph V} {f : Chain1 V} :
    f ∈ G.Z1 ↔ f ∈ G.A1 ∧ d1 f = 0 := Iff.rfl

/-- Edge-space incidence map `∂₁^G : (G.Edge → ZMod 2) →ₗ[ZMod 2] Chain0 V`. -/
noncomputable def d1Edge (G : Digraph V) : (G.Edge → ZMod 2) →ₗ[ZMod 2] Chain0 V :=
  (d1.domRestrict G.A1).comp G.edgeFunEquivA1.toLinearMap

/-- Canonical linear equivalence `ker ∂₁^G ≃ₗ[ZMod 2] Z₁(G)`. -/
noncomputable def kerD1EdgeEquivZ1 (G : Digraph V) :
    LinearMap.ker G.d1Edge ≃ₗ[ZMod 2] G.Z1 := by
  let φ : (G.Edge → ZMod 2) →ₗ[ZMod 2] Chain1 V :=
    G.A1.subtype.comp G.edgeFunEquivA1.toLinearMap
  have hinj : Function.Injective φ :=
    (Submodule.injective_subtype G.A1).comp G.edgeFunEquivA1.injective
  have heq : (LinearMap.ker G.d1Edge).map φ = G.Z1 := by
    ext f
    simp only [φ, Submodule.mem_map, LinearMap.mem_ker, d1Edge, LinearMap.comp_apply,
      LinearMap.domRestrict_apply, mem_Z1]
    constructor
    · rintro ⟨e, he, rfl⟩
      exact ⟨(G.edgeFunEquivA1 e).2, he⟩
    · rintro ⟨hfA1, hfd1⟩
      refine ⟨G.edgeFunEquivA1.symm ⟨f, hfA1⟩, ?_, ?_⟩
      · simpa using hfd1
      · simp
  exact (Submodule.equivMapOfInjective φ hinj (LinearMap.ker G.d1Edge)).trans
    (LinearEquiv.ofEq _ _ heq)

theorem finrank_ker_d1Edge (G : Digraph V) :
    Module.finrank (ZMod 2) (LinearMap.ker G.d1Edge) = Module.finrank (ZMod 2) G.Z1 :=
  G.kerD1EdgeEquivZ1.finrank_eq

/-- Transitive triangle triples `(a, b, c)` with `a → b`, `b → c`, and `a → c`. -/
noncomputable def triTuples (G : Digraph V) : Finset (V × V × V) :=
  Finset.univ.filter fun t => G.adj t.1 t.2.1 ∧ G.adj t.2.1 t.2.2 ∧ G.adj t.1 t.2.2

/-- Transitive triangle boundary generators of `B(G)`. -/
noncomputable def triGens (G : Digraph V) : Finset (Chain1 V) :=
  G.triTuples.image fun t => triBoundary t.1 t.2.1 t.2.2

/-- Non-chorded distinct-mediator square 4-tuples `(a, b, b', c)` with `a → b → c`,
`a → b' → c`, `b ≠ b'`, and `¬ G.adj a c`. -/
noncomputable def sqTuples (G : Digraph V) : Finset (V × V × V × V) :=
  Finset.univ.filter fun q =>
    G.adj q.1 q.2.1 ∧ G.adj q.2.1 q.2.2.2 ∧
    G.adj q.1 q.2.2.1 ∧ G.adj q.2.2.1 q.2.2.2 ∧
    q.2.1 ≠ q.2.2.1 ∧ ¬ G.adj q.1 q.2.2.2

/-- Non-chorded square boundary generators of `B(G)`. -/
noncomputable def sqGens (G : Digraph V) : Finset (Chain1 V) :=
  G.sqTuples.image fun q => sqBoundary q.1 q.2.1 q.2.2.1 q.2.2.2

/-- Full generating set `D(G) = triGens(G) ∪ sqGens(G)` of the diamond filled space `B(G)`. -/
noncomputable def diamondGens (G : Digraph V) : Finset (Chain1 V) :=
  G.triGens ∪ G.sqGens

theorem mem_triGens {G : Digraph V} {g : Chain1 V} :
    g ∈ G.triGens ↔
      ∃ a b c : V, G.adj a b ∧ G.adj b c ∧ G.adj a c ∧ triBoundary a b c = g := by
  simp only [triGens, triTuples, Finset.mem_image, Finset.mem_filter, Finset.mem_univ,
    true_and, Prod.exists, and_assoc]

theorem mem_sqGens {G : Digraph V} {g : Chain1 V} :
    g ∈ G.sqGens ↔
      ∃ a b b' c : V,
        G.adj a b ∧ G.adj b c ∧ G.adj a b' ∧ G.adj b' c ∧
        b ≠ b' ∧ ¬ G.adj a c ∧ sqBoundary a b b' c = g := by
  simp only [sqGens, sqTuples, Finset.mem_image, Finset.mem_filter, Finset.mem_univ,
    true_and, Prod.exists, and_assoc]

theorem mem_diamondGens {G : Digraph V} {g : Chain1 V} :
    g ∈ G.diamondGens ↔ g ∈ G.triGens ∨ g ∈ G.sqGens :=
  Finset.mem_union

theorem triBoundary_mem_Z1 {G : Digraph V} {a b c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hac : G.adj a c) :
    triBoundary a b c ∈ G.Z1 := by
  refine ⟨?_, d1_triBoundary a b c⟩
  unfold triBoundary
  exact G.A1.add_mem (G.A1.add_mem (e1_mem_A1 hab) (e1_mem_A1 hbc)) (e1_mem_A1 hac)

theorem sqBoundary_mem_Z1 {G : Digraph V} {a b b' c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hab' : G.adj a b') (hb'c : G.adj b' c) :
    sqBoundary a b b' c ∈ G.Z1 := by
  refine ⟨?_, d1_sqBoundary a b b' c⟩
  unfold sqBoundary
  exact G.A1.add_mem
    (G.A1.add_mem (G.A1.add_mem (e1_mem_A1 hab) (e1_mem_A1 hbc)) (e1_mem_A1 hab'))
    (e1_mem_A1 hb'c)

theorem diamondGens_subset_Z1 (G : Digraph V) :
    (G.diamondGens : Set (Chain1 V)) ⊆ G.Z1 := by
  intro g hg
  rw [Finset.mem_coe, mem_diamondGens] at hg
  rcases hg with htri | hsq
  · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
    exact triBoundary_mem_Z1 hab hbc hac
  · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, _, _, rfl⟩
    exact sqBoundary_mem_Z1 hab hbc hab' hb'c

/-- Diamond filled space `B(G) = span_{GF(2)}(diamondGens G) ≤ Chain1 V`,
matching `experiments/cloud50/wkg-29-law/preregistration.md`. -/
noncomputable def B (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) :=
  Submodule.span (ZMod 2) (G.diamondGens : Set (Chain1 V))

theorem triBoundary_mem_B {G : Digraph V} {a b c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hac : G.adj a c) :
    triBoundary a b c ∈ G.B :=
  Submodule.subset_span <| Finset.mem_coe.mpr <|
    mem_diamondGens.mpr <| Or.inl <| mem_triGens.mpr ⟨a, b, c, hab, hbc, hac, rfl⟩

theorem sqBoundary_mem_B_of_not_adj {G : Digraph V} {a b b' c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hab' : G.adj a b') (hb'c : G.adj b' c)
    (hbb' : b ≠ b') (hac : ¬ G.adj a c) :
    sqBoundary a b b' c ∈ G.B :=
  Submodule.subset_span <| Finset.mem_coe.mpr <|
    mem_diamondGens.mpr <| Or.inr <| mem_sqGens.mpr ⟨a, b, b', c, hab, hbc, hab', hb'c, hbb', hac, rfl⟩

/-- Any pair of 2-paths `a → b → c` and `a → b' → c` in `G` has `sqBoundary a b b' c ∈ B(G)`
regardless of whether `b = b'` or `a → c` is an edge. -/
theorem sqBoundary_mem_B {G : Digraph V} {a b b' c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hab' : G.adj a b') (hb'c : G.adj b' c) :
    sqBoundary a b b' c ∈ G.B := by
  by_cases hbb' : b = b'
  · subst hbb'
    rw [sqBoundary_self]
    exact G.B.zero_mem
  · by_cases hac : G.adj a c
    · rw [← triBoundary_add_triBoundary]
      exact G.B.add_mem (triBoundary_mem_B hab hbc hac) (triBoundary_mem_B hab' hb'c hac)
    · exact sqBoundary_mem_B_of_not_adj hab hbc hab' hb'c hbb' hac

theorem B_le_Z1 (G : Digraph V) : G.B ≤ G.Z1 :=
  Submodule.span_le.mpr G.diamondGens_subset_Z1

theorem B_le_A1 (G : Digraph V) : G.B ≤ G.A1 :=
  G.B_le_Z1.trans inf_le_left

/-- Every element of `B(G)` vanishes on any non-edge `(u, v)` of `G`. -/
theorem eval_eq_zero_of_mem_B {G : Digraph V} {f : Chain1 V} (hf : f ∈ G.B)
    {u v : V} (hnot : ¬ G.adj u v) : f (u, v) = 0 :=
  (G.B_le_A1 hf) u v hnot

/-- `B(G)` viewed as a submodule of `Z₁(G)`. -/
noncomputable def BInZ1 (G : Digraph V) : Submodule (ZMod 2) G.Z1 :=
  G.B.comap G.Z1.subtype

/-- The diamond cycle quotient module `Z₁(G) / B(G)` over `ZMod 2`. -/
noncomputable abbrev DiamondQuotient (G : Digraph V) :=
  G.Z1 ⧸ G.BInZ1

/-- Natural-number diamond cycle quotient dimension `q(G) = dim_{GF(2)} (Z₁(G) / B(G))`. -/
noncomputable def qNat (G : Digraph V) : ℕ :=
  Module.finrank (ZMod 2) G.DiamondQuotient

/-- Integer-valued diamond cycle quotient `q(G)` for signed shortcut differences `Δq`. -/
noncomputable def q (G : Digraph V) : ℤ :=
  (G.qNat : ℤ)

theorem finrank_BInZ1 (G : Digraph V) :
    Module.finrank (ZMod 2) G.BInZ1 = Module.finrank (ZMod 2) G.B := by
  have hrange : G.B ≤ LinearMap.range G.Z1.subtype := by
    rw [Submodule.range_subtype]
    exact G.B_le_Z1
  have heq : G.BInZ1.map G.Z1.subtype = G.B :=
    Submodule.map_comap_eq_self hrange
  rw [← heq, Submodule.finrank_map_subtype_eq]

theorem qNat_add_finrank_B (G : Digraph V) :
    G.qNat + Module.finrank (ZMod 2) G.B = Module.finrank (ZMod 2) G.Z1 := by
  unfold qNat
  rw [← G.finrank_BInZ1]
  exact Submodule.finrank_quotient_add_finrank G.BInZ1

/-- Rank-difference formula `q(G) = dim_{GF(2)} Z₁(G) - dim_{GF(2)} B(G)`. -/
theorem q_eq_finrank_Z1_sub_finrank_B (G : Digraph V) :
    G.q =
      (Module.finrank (ZMod 2) G.Z1 : ℤ) - (Module.finrank (ZMod 2) G.B : ℤ) := by
  have h := G.qNat_add_finrank_B
  unfold q
  omega

/-! ### Agreement with the GLMY Directed-Path Homology `β₁` Oracle -/

/-- GLMY `∂₂`-invariant 2-chains `Ω₂(G) = {z ∈ 𝒜₂(G) : ∂₂ z ∈ 𝒜₁(G)}`. -/
noncomputable def Omega2 (G : Digraph V) : Submodule (ZMod 2) (Chain2 V) :=
  G.A2 ⊓ G.A1.comap d2

/-- GLMY 1-boundary space `B_GLMY(G) = ∂₂(Ω₂(G))`. -/
noncomputable def glmyB (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) :=
  G.Omega2.map d2

/-- GLMY first Betti number `β₁(G)` over `ZMod 2`. -/
noncomputable def glmyBeta1 (G : Digraph V) : ℤ :=
  (Module.finrank (ZMod 2) (G.Z1 ⧸ G.glmyB.comap G.Z1.subtype) : ℤ)

private theorem d2_apply_of_not_adj {G : Digraph V} {z : Chain2 V} (hz : z ∈ G.A2)
    {p q : V} (hpq : ¬ G.adj p q) :
    d2 z (p, q) = ∑ b : V, z (p, b, q) := by
  rw [d2_apply]
  have hleft : (∑ a : V, z (a, p, q)) = 0 :=
    Finset.sum_eq_zero fun a _ => hz a p q (fun h => hpq h.2)
  have hright : (∑ c : V, z (p, q, c)) = 0 :=
    Finset.sum_eq_zero fun c _ => hz p q c (fun h => hpq h.1)
  rw [hleft, hright, zero_add, add_zero]

private noncomputable def slice2 (a c : V) (z : Chain2 V) : Chain2 V :=
  fun t => if t.1 = a ∧ t.2.2 = c then z t else 0

/-- Grigor'yan–Lin–Muranov–Yau diamond generation theorem: the diamond filled space
`B(G)` equals the GLMY 1-boundary space `∂₂(Ω₂(G))`. -/
theorem B_eq_glmyB (G : Digraph V) : G.B = G.glmyB := by
  apply le_antisymm
  · rw [B, Submodule.span_le]
    intro g hg
    rw [Finset.mem_coe, mem_diamondGens] at hg
    rcases hg with htri | hsq
    · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
      refine ⟨e2 a b c, ⟨e2_mem_A2 hab hbc, ?_⟩, d2_e2_eq_triBoundary a b c⟩
      change d2 (e2 a b c) ∈ G.A1
      rw [d2_e2_eq_triBoundary]
      exact (triBoundary_mem_Z1 hab hbc hac).1
    · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, _, _, rfl⟩
      refine ⟨e2 a b c + e2 a b' c,
        ⟨G.A2.add_mem (e2_mem_A2 hab hbc) (e2_mem_A2 hab' hb'c), ?_⟩,
        d2_e2_add_e2_eq_sqBoundary a b b' c⟩
      change d2 (e2 a b c + e2 a b' c) ∈ G.A1
      rw [d2_e2_add_e2_eq_sqBoundary]
      exact (sqBoundary_mem_Z1 hab hbc hab' hb'c).1
  · rintro _ ⟨z, ⟨hz2, hz1⟩, rfl⟩
    have hz_sum : z = ∑ p : V × V, slice2 p.1 p.2 z := by
      ext ⟨a, b, c⟩
      have h : (∑ p : V × V, slice2 p.1 p.2 z) (a, b, c) =
          ∑ p : V × V, if (a, c) = p then z (a, b, c) else 0 := by
        simp only [Finset.sum_apply, slice2]
        refine Finset.sum_congr rfl fun ⟨x, y⟩ _ => ?_
        by_cases hxy : a = x ∧ c = y <;> simp [Prod.ext_iff, hxy]
      rw [h, Finset.sum_ite_eq]
      simp
    rw [hz_sum, map_sum]
    refine Submodule.sum_mem G.B fun ⟨a, c⟩ _ => ?_
    have hslice_eq : slice2 a c z = ∑ b : V, z (a, b, c) • e2 a b c := by
      ext ⟨p, q, r⟩
      simp only [slice2, Finset.sum_apply, Pi.smul_apply, smul_eq_mul, e2_apply]
      by_cases hpr : p = a ∧ r = c
      · rcases hpr with ⟨rfl, rfl⟩
        simp only [true_and, and_true]
        have h' : (∑ b : V, z (p, b, r) * if q = b then (1 : ZMod 2) else 0) =
            ∑ b : V, if q = b then z (p, b, r) else 0 := by
          refine Finset.sum_congr rfl fun b _ => ?_
          by_cases hqb : q = b <;> simp [hqb]
        rw [h', Finset.sum_ite_eq]
        simp
      · simp only [hpr, ↓reduceIte]
        symm
        refine Finset.sum_eq_zero fun b _ => ?_
        have : ¬ (p = a ∧ q = b ∧ r = c) := fun ⟨hp, _, hr⟩ => hpr ⟨hp, hr⟩
        simp [this]
    by_cases hac : G.adj a c
    · rw [hslice_eq, map_sum]
      refine Submodule.sum_mem G.B fun b _ => ?_
      by_cases hz0 : z (a, b, c) = 0
      · simp [hz0]
      · have habc : G.adj a b ∧ G.adj b c := by
          by_contra hnot
          exact hz0 (hz2 a b c hnot)
        rw [map_smul, d2_e2_eq_triBoundary]
        exact G.B.smul_mem _ (triBoundary_mem_B habc.1 habc.2 hac)
    · by_cases hsome : ∃ b₀ : V, z (a, b₀, c) ≠ 0
      · rcases hsome with ⟨b₀, hb₀_ne⟩
        have hb₀ : G.adj a b₀ ∧ G.adj b₀ c := by
          by_contra hnot
          exact hb₀_ne (hz2 a b₀ c hnot)
        have hsum0 : (∑ b : V, z (a, b, c)) = 0 := by
          rw [← d2_apply_of_not_adj hz2 hac]
          exact hz1 a c hac
        have hpair : slice2 a c z = ∑ b : V, z (a, b, c) • (e2 a b c + e2 a b₀ c) := by
          calc
            slice2 a c z
                = (∑ b : V, z (a, b, c) • e2 a b c) + (∑ b : V, z (a, b, c)) • e2 a b₀ c := by
                  rw [hslice_eq, hsum0, zero_smul, add_zero]
            _ = (∑ b : V, z (a, b, c) • e2 a b c) + (∑ b : V, z (a, b, c) • e2 a b₀ c) := by
                  rw [Finset.sum_smul]
            _ = ∑ b : V, z (a, b, c) • (e2 a b c + e2 a b₀ c) := by
                  rw [← Finset.sum_add_distrib]
                  refine Finset.sum_congr rfl fun b _ => (smul_add _ _ _).symm
        rw [hpair, map_sum]
        refine Submodule.sum_mem G.B fun b _ => ?_
        by_cases hz0 : z (a, b, c) = 0
        · simp [hz0]
        · have habc : G.adj a b ∧ G.adj b c := by
            by_contra hnot
            exact hz0 (hz2 a b c hnot)
          rw [map_smul, d2_e2_add_e2_eq_sqBoundary]
          exact G.B.smul_mem _ (sqBoundary_mem_B habc.1 habc.2 hb₀.1 hb₀.2)
      · push Not at hsome
        have hzero : slice2 a c z = 0 := by
          rw [hslice_eq]
          refine Finset.sum_eq_zero fun b _ => ?_
          simp [hsome b]
        simp [hzero]

/-- The diamond cycle quotient `q(G)` equals the GLMY directed-path first Betti number `β₁(G)`. -/
theorem q_eq_glmyBeta1 (G : Digraph V) : G.q = G.glmyBeta1 := by
  unfold q qNat DiamondQuotient BInZ1 glmyBeta1
  rw [G.B_eq_glmyB]

end DiamondQuotient

end Digraph

end Wkg29Law
