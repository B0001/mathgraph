module

public import Wkg24Bound.DAG
public import Mathlib.Data.ZMod.Basic
public import Mathlib.Algebra.Field.ZMod
public import Mathlib.LinearAlgebra.Dimension.DivisionRing
public import Mathlib.LinearAlgebra.Dimension.RankNullity
public import Mathlib.LinearAlgebra.Dimension.Constructions
public import Mathlib.LinearAlgebra.FiniteDimensional.Lemmas

/-!
# GLMY Directed-Path Homology $H_1$ over $\mathrm{GF}(2)$ (`ZMod 2`)

For a finite directed graph `G` on `V`, we formalize GLMY directed-path chains
and first homology over `ZMod 2`:
- Ambient chain spaces `Chain0 V`, `Chain1 V`, `Chain2 V` over `ZMod 2` and
  basis vectors `e0`, `e1`, `e2`.
- Allowed 1-path and 2-path submodules `A1 G ≤ Chain1 V` and `A2 G ≤ Chain2 V`,
  together with canonical `LinearEquiv`s to `(G.Edge → ZMod 2)` and
  `(G.Wedge → ZMod 2)`.
- Boundary operators `d1 : Chain1 V →ₗ[ZMod 2] Chain0 V` and
  `d2 : Chain2 V →ₗ[ZMod 2] Chain1 V` satisfying `d1 ∘ₗ d2 = 0`.
- `Z1 G = A1 G ⊓ ker d1`, `Omega2 G = {z ∈ A2 G : d2 z ∈ A1 G}`,
  `B G = d2(Omega2 G) ≤ Z1 G`, `H1 G = Z1 G ⧸ (B G | Z1 G)`, and
  `beta1 G : ℤ` (`= finrank H1 G = finrank (Z1 G) - finrank (B G)`),
  along with the exact equivalence `beta1_eq_glmy` to the subtype-function
  formulation `dim ker(∂₁^G : F₂^E → F₂^V) - dim ∂₂(Ω₂(G))`.
-/

@[expose] public section

namespace Wkg24Bound

open Classical BigOperators

instance : Fact (Nat.Prime 2) := ⟨Nat.prime_two⟩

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

/-- GLMY 1-boundary `∂₁ : Chain1 V →ₗ[ZMod 2] Chain0 V` sending `e_{ab} ↦ e_b + e_a`. -/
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

/-- Chain complex property `∂₁ ∘ ∂₂ = 0` over `ZMod 2`. -/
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

@[simp]
theorem d1_comp_d2 : (d1 (V := V)).comp d2 = 0 :=
  LinearMap.ext fun z => d1_d2_eq_zero z

end BoundaryMaps

namespace Digraph

section AllowedSubmodules

variable {V : Type*}

/-- Subtype of directed edges `E(G)`. -/
abbrev Edge (G : Digraph V) := {p : V × V // G.adj p.1 p.2}

/-- Subtype of allowed 2-paths (wedges) `A₂(G)`. -/
abbrev Wedge (G : Digraph V) := {t : V × V × V // G.adj t.1 t.2.1 ∧ G.adj t.2.1 t.2.2}

/-- Allowed 1-path submodule `𝒜₁(G) ≤ Chain1 V`, consisting of 1-chains supported on `E(G)`. -/
noncomputable def A1 (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) where
  carrier := {f | ∀ a b : V, ¬ G.adj a b → f (a, b) = 0}
  add_mem' {f g} hf hg a b h := by simp [hf a b h, hg a b h]
  zero_mem' _ _ _ := rfl
  smul_mem' c {f} hf a b h := by simp [hf a b h]

/-- Allowed 2-path submodule `𝒜₂(G) ≤ Chain2 V`, consisting of 2-chains supported on wedges of `G`. -/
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

theorem A2_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) : G.A2 ≤ H.A2 :=
  fun _ hz a b c hnot => hz a b c (fun ⟨h1, h2⟩ => hnot ⟨h h1, h h2⟩)

end AllowedSubmodules

section Homology

variable {V : Type*} [Fintype V]

/-- 1-cycle submodule `Z₁(G) = ker(∂₁^G) ≤ Chain1 V`. -/
noncomputable def Z1 (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) :=
  G.A1 ⊓ LinearMap.ker d1

theorem mem_Z1 {G : Digraph V} {f : Chain1 V} :
    f ∈ G.Z1 ↔ f ∈ G.A1 ∧ d1 f = 0 := Iff.rfl

/-- `∂₂`-invariant allowed 2-chains `Ω₂(G) = {z ∈ 𝒜₂(G) : ∂₂ z ∈ 𝒜₁(G)} ≤ Chain2 V`. -/
noncomputable def Omega2 (G : Digraph V) : Submodule (ZMod 2) (Chain2 V) :=
  G.A2 ⊓ G.A1.comap d2

theorem mem_Omega2 {G : Digraph V} {z : Chain2 V} :
    z ∈ G.Omega2 ↔ z ∈ G.A2 ∧ d2 z ∈ G.A1 := Iff.rfl

/-- Filled 1-boundary submodule `B(G) = ∂₂(Ω₂(G)) ≤ Chain1 V`. -/
noncomputable def B (G : Digraph V) : Submodule (ZMod 2) (Chain1 V) :=
  G.Omega2.map d2

theorem mem_B {G : Digraph V} {f : Chain1 V} :
    f ∈ G.B ↔ ∃ z ∈ G.Omega2, d2 z = f := Submodule.mem_map

theorem B_le_A1 (G : Digraph V) : G.B ≤ G.A1 := by
  rintro _ ⟨z, ⟨_, hz1⟩, rfl⟩
  exact hz1

theorem B_le_Z1 (G : Digraph V) : G.B ≤ G.Z1 := by
  rintro _ ⟨z, ⟨_, hz1⟩, rfl⟩
  exact ⟨hz1, d1_d2_eq_zero z⟩

theorem Omega2_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) :
    G.Omega2 ≤ H.Omega2 :=
  fun _ ⟨hz2, hz1⟩ => ⟨A2_mono h hz2, A1_mono h hz1⟩

theorem B_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) :
    G.B ≤ H.B :=
  Submodule.map_mono (Omega2_mono h)

/-- `B(G)` viewed as a submodule of `Z₁(G)`. -/
noncomputable def BInZ1 (G : Digraph V) : Submodule (ZMod 2) G.Z1 :=
  G.B.comap G.Z1.subtype

/-- First GLMY directed-path homology space `H₁(G; F₂) = Z₁(G) / B(G)`. -/
noncomputable abbrev H1 (G : Digraph V) :=
  G.Z1 ⧸ G.BInZ1

/-- Natural-number first GLMY Betti number `dim_{F₂} H₁(G; F₂)`. -/
noncomputable def beta1Nat (G : Digraph V) : ℕ :=
  Module.finrank (ZMod 2) G.H1

/-- Integer-valued first GLMY Betti number `β₁(G)` (for clean `Δβ₁` arithmetic). -/
noncomputable def beta1 (G : Digraph V) : ℤ :=
  (G.beta1Nat : ℤ)

theorem finrank_BInZ1 (G : Digraph V) :
    Module.finrank (ZMod 2) G.BInZ1 = Module.finrank (ZMod 2) G.B := by
  have hrange : G.B ≤ LinearMap.range G.Z1.subtype := by
    rw [Submodule.range_subtype]
    exact G.B_le_Z1
  have heq : G.BInZ1.map G.Z1.subtype = G.B :=
    Submodule.map_comap_eq_self hrange
  rw [← heq, Submodule.finrank_map_subtype_eq]

theorem finrank_H1_add_finrank_B (G : Digraph V) :
    G.beta1Nat + Module.finrank (ZMod 2) G.B = Module.finrank (ZMod 2) G.Z1 := by
  unfold beta1Nat
  rw [← G.finrank_BInZ1]
  exact Submodule.finrank_quotient_add_finrank G.BInZ1

/-- Exact rank-difference formula `β₁(G) = dim_{F₂} Z₁(G) - dim_{F₂} B(G)`. -/
theorem beta1_eq_finrank_Z1_sub_finrank_B (G : Digraph V) :
    G.beta1 =
      (Module.finrank (ZMod 2) G.Z1 : ℤ) - (Module.finrank (ZMod 2) G.B : ℤ) := by
  have h := G.finrank_H1_add_finrank_B
  unfold beta1
  omega

/-- Key non-edge coordinate identity: for any allowed 2-chain `z ∈ 𝒜₂(G)` and any
non-edge `(p, q)` (`¬ G.adj p q`), `(∂₂ z)(p, q) = ∑ b, z(p, b, q)`. -/
theorem d2_apply_of_not_adj {G : Digraph V} {z : Chain2 V} (hz : z ∈ G.A2)
    {p q : V} (hpq : ¬ G.adj p q) :
    d2 z (p, q) = ∑ b : V, z (p, b, q) := by
  rw [d2_apply]
  have hleft : (∑ a : V, z (a, p, q)) = 0 :=
    Finset.sum_eq_zero fun a _ => hz a p q (fun h => hpq h.2)
  have hright : (∑ c : V, z (p, q, c)) = 0 :=
    Finset.sum_eq_zero fun c _ => hz p q c (fun h => hpq h.1)
  rw [hleft, hright, zero_add, add_zero]

/-- Characterization of `Ω₂(G)` via pairwise forbidden-chord cancellation. -/
theorem mem_Omega2_iff {G : Digraph V} {z : Chain2 V} :
    z ∈ G.Omega2 ↔
      z ∈ G.A2 ∧ ∀ p q : V, ¬ G.adj p q → (∑ b : V, z (p, b, q)) = 0 := by
  constructor
  · rintro ⟨hz2, hz1⟩
    refine ⟨hz2, fun p q hpq => ?_⟩
    rw [← d2_apply_of_not_adj hz2 hpq]
    exact hz1 p q hpq
  · rintro ⟨hz2, hcancel⟩
    refine ⟨hz2, fun p q hpq => ?_⟩
    rw [d2_apply_of_not_adj hz2 hpq]
    exact hcancel p q hpq

/-- Any triangle `a → b → c` with chord `a → c` in `G` has `e_{abc} ∈ Ω₂(G)` and
boundary `e_{bc} + e_{ac} + e_{ab} ∈ B(G)`. -/
theorem triangle_mem_B {G : Digraph V} {a b c : V}
    (hab : G.adj a b) (hbc : G.adj b c) (hac : G.adj a c) :
    e1 b c + e1 a c + e1 a b ∈ G.B := by
  refine ⟨e2 a b c, ⟨e2_mem_A2 hab hbc, ?_⟩, d2_e2 a b c⟩
  change d2 (e2 a b c) ∈ G.A1
  rw [d2_e2]
  exact G.A1.add_mem (G.A1.add_mem (e1_mem_A1 hbc) (e1_mem_A1 hac)) (e1_mem_A1 hab)

/-- Any diamond (pair of wedges `a → b₁ → c` and `a → b₂ → c` sharing endpoints) in `G`
has `e_{ab₁c} + e_{ab₂c} ∈ Ω₂(G)` (whether or not `a → c` is an edge!) and boundary
`e_{ab₁} + e_{b₁c} + e_{ab₂} + e_{b₂c} ∈ B(G)`. -/
theorem diamond_mem_B {G : Digraph V} {a b₁ b₂ c : V}
    (hab₁ : G.adj a b₁) (hb₁c : G.adj b₁ c)
    (hab₂ : G.adj a b₂) (hb₂c : G.adj b₂ c) :
    e1 a b₁ + e1 b₁ c + e1 a b₂ + e1 b₂ c ∈ G.B := by
  have hd2 : d2 (e2 a b₁ c + e2 a b₂ c) = e1 a b₁ + e1 b₁ c + e1 a b₂ + e1 b₂ c := by
    rw [map_add, d2_e2, d2_e2]
    have hcancel : (e1 a c : Chain1 V) + e1 a c = 0 := ZModModule.add_self _
    calc
      (e1 b₁ c + e1 a c + e1 a b₁ : Chain1 V) + (e1 b₂ c + e1 a c + e1 a b₂)
          = e1 a b₁ + e1 b₁ c + e1 a b₂ + e1 b₂ c + (e1 a c + e1 a c) := by abel
      _ = e1 a b₁ + e1 b₁ c + e1 a b₂ + e1 b₂ c := by rw [hcancel, add_zero]
  refine ⟨e2 a b₁ c + e2 a b₂ c, ⟨G.A2.add_mem (e2_mem_A2 hab₁ hb₁c) (e2_mem_A2 hab₂ hb₂c), ?_⟩, hd2⟩
  change d2 (e2 a b₁ c + e2 a b₂ c) ∈ G.A1
  rw [hd2]
  exact G.A1.add_mem
    (G.A1.add_mem (G.A1.add_mem (e1_mem_A1 hab₁) (e1_mem_A1 hb₁c)) (e1_mem_A1 hab₂))
    (e1_mem_A1 hb₂c)

end Homology

section TextbookEquiv

variable {V : Type*}

/-- Canonical `LinearEquiv` between `(G.Edge → ZMod 2)` (`F₂^E`) and `G.A1`. -/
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

/-- Canonical `LinearEquiv` between `(G.Wedge → ZMod 2)` (`F₂^{A₂(G)}`) and `G.A2`. -/
noncomputable def wedgeFunEquivA2 (G : Digraph V) :
    (G.Wedge → ZMod 2) ≃ₗ[ZMod 2] G.A2 where
  toFun z :=
    ⟨fun t => if h : G.adj t.1 t.2.1 ∧ G.adj t.2.1 t.2.2 then z ⟨t, h⟩ else 0,
     fun a b c hnot => dite_eq_right_iff.mpr fun h => absurd h hnot⟩
  invFun w t := w.1 t.1
  left_inv z := by
    ext ⟨⟨a, b, c⟩, h⟩
    simp [h]
  right_inv w := by
    ext ⟨a, b, c⟩
    by_cases h : G.adj a b ∧ G.adj b c
    · simp [h]
    · simp [h, w.2 a b c h]
  map_add' z₁ z₂ := by
    ext ⟨a, b, c⟩
    by_cases h : G.adj a b ∧ G.adj b c <;> simp [h]
  map_smul' r z := by
    ext ⟨a, b, c⟩
    by_cases h : G.adj a b ∧ G.adj b c <;> simp [h]

variable [Fintype V]

/-- Textbook GLMY `∂₁^G : F₂^E →ₗ[ZMod 2] F₂^V`. -/
noncomputable def d1Edge (G : Digraph V) : (G.Edge → ZMod 2) →ₗ[ZMod 2] Chain0 V :=
  (d1.domRestrict G.A1).comp G.edgeFunEquivA1.toLinearMap

/-- Textbook GLMY `∂₂^G : F₂^{A₂(G)} →ₗ[ZMod 2] F₂^{V × V}`. -/
noncomputable def d2Wedge (G : Digraph V) : (G.Wedge → ZMod 2) →ₗ[ZMod 2] Chain1 V :=
  (d2.domRestrict G.A2).comp G.wedgeFunEquivA2.toLinearMap

/-- Textbook GLMY `Ω₂(G) = {z ∈ F₂^{A₂(G)} : ∂₂^G z ∈ 𝒜₁(G)}`. -/
noncomputable def Omega2Wedge (G : Digraph V) : Submodule (ZMod 2) (G.Wedge → ZMod 2) :=
  G.A1.comap G.d2Wedge

theorem map_d2Wedge_Omega2Wedge (G : Digraph V) :
    G.Omega2Wedge.map G.d2Wedge = G.B := by
  ext f
  simp only [Omega2Wedge, Submodule.mem_map, Submodule.mem_comap, mem_B, mem_Omega2]
  constructor
  · rintro ⟨w, hw1, rfl⟩
    exact ⟨(G.wedgeFunEquivA2 w).1, ⟨(G.wedgeFunEquivA2 w).2, hw1⟩, rfl⟩
  · rintro ⟨z, ⟨hz2, hz1⟩, rfl⟩
    refine ⟨G.wedgeFunEquivA2.symm ⟨z, hz2⟩, ?_, ?_⟩
    · simpa [d2Wedge] using hz1
    · simp [d2Wedge]

theorem finrank_ker_d1Edge (G : Digraph V) :
    Module.finrank (ZMod 2) (LinearMap.ker G.d1Edge) = Module.finrank (ZMod 2) G.Z1 := by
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
  rw [← heq]
  exact (Submodule.equivMapOfInjective φ hinj (LinearMap.ker G.d1Edge)).finrank_eq

/-- Exact agreement with the textbook `preregistration.md` definition
`β₁(G) = dim_{F₂} ker(∂₁^G) - dim_{F₂} ∂₂(Ω₂(G))`. -/
theorem beta1_eq_glmy (G : Digraph V) :
    G.beta1 =
      (Module.finrank (ZMod 2) (LinearMap.ker G.d1Edge) : ℤ) -
        (Module.finrank (ZMod 2) (G.Omega2Wedge.map G.d2Wedge) : ℤ) := by
  rw [G.beta1_eq_finrank_Z1_sub_finrank_B, G.finrank_ker_d1Edge, G.map_d2Wedge_Omega2Wedge]

end TextbookEquiv

end Digraph

end Wkg24Bound
