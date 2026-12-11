module

public import Wkg29Law.DiamondQuotient

/-!
# Mantel bound for GLMY `β₁` of DAGs over `ZMod 2` (`mathgraph-753b`)

Theorem A of `experiments/cloud50/glmy-turan/paper/main.tex`, DAG case, over `GF(2)`:
for every finite simple DAG `G` on `n` vertices with maximum degree `Δ`,
`β₁(G) ≤ (n - 1 - Δ)(Δ - 1) ≤ ⌊(n - 2)² / 4⌋`.

Induced subdigraphs keep the vertex type `V` and drop arcs, so the vertices
outside an induced set become isolated. Isolated vertices do not change `Z₁`
or `B`, so `qNat` of `G.induce S` is `β₁` of the induced subdigraph on `S`.

* `qNat_le_deleteVertex`: vertex lemma, `β₁(G) ≤ β₁(G - u) + (deg u - 1)`. In a DAG
  arcs at `u` are in bijection with neighbours, and the cycle condition at `u`
  leaves at most `deg u - 1` free coordinates. This is the weak form
  `max(deg u - 1, 0)` of Lemma 3.2; it needs no `B`-generators through `u`.
* `qNat_eq_zero_of_cone`: cone lemma (Lemma 3.3).
* `qNat_le_mantel`, `mantel_dag`, `glmyBeta1_le_mantel`: Theorem 1.1 for DAGs.
-/

@[expose] public section

namespace Wkg29Law.Digraph

open Classical BigOperators

variable {V : Type*}

/-- Induced subdigraph on `S`, on the same vertex type (vertices outside `S` become isolated). -/
def induce (G : Digraph V) (S : Finset V) : Digraph V where
  adj a b := a ∈ S ∧ b ∈ S ∧ G.adj a b

/-- `G - u`: delete every arc at `u` (the vertex stays, isolated). -/
def deleteVertex (G : Digraph V) (u : V) : Digraph V where
  adj a b := G.adj a b ∧ a ≠ u ∧ b ≠ u

/-- Neighbours of `u` in the underlying undirected graph. -/
noncomputable def nbrs [Fintype V] (G : Digraph V) (u : V) : Finset V :=
  Finset.univ.filter fun x => G.adj u x ∨ G.adj x u

/-- Degree of `u` in the underlying undirected graph. -/
noncomputable def deg [Fintype V] (G : Digraph V) (u : V) : ℕ :=
  (G.nbrs u).card

theorem mem_nbrs [Fintype V] {G : Digraph V} {u x : V} :
    x ∈ G.nbrs u ↔ G.adj u x ∨ G.adj x u := by
  simp [nbrs]

theorem IsDAG.of_le {G H : Digraph V} (hH : H.IsDAG)
    (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) : G.IsDAG :=
  fun v hv => hH v (ReachPlus.mono h hv)

theorem IsDAG.induce {G : Digraph V} (hG : G.IsDAG) (S : Finset V) :
    (induce G S).IsDAG :=
  IsDAG.of_le hG fun _ _ h => h.2.2

theorem IsDAG.deleteVertex {G : Digraph V} (hG : G.IsDAG) (u : V) :
    (deleteVertex G u).IsDAG :=
  IsDAG.of_le hG fun _ _ h => h.1

variable [Fintype V]

/-- `B` is monotone in the arc set. -/
theorem B_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) :
    G.B ≤ H.B := by
  rw [B, Submodule.span_le]
  intro g hg
  rw [Finset.mem_coe, mem_diamondGens] at hg
  rcases hg with htri | hsq
  · rcases mem_triGens.mp htri with ⟨a, b, c, hab, hbc, hac, rfl⟩
    exact triBoundary_mem_B (h hab) (h hbc) (h hac)
  · rcases mem_sqGens.mp hsq with ⟨a, b, b', c, hab, hbc, hab', hb'c, _, _, rfl⟩
    exact sqBoundary_mem_B (h hab) (h hbc) (h hab') (h hb'c)

theorem Z1_mono {G H : Digraph V} (h : ∀ ⦃a b⦄, G.adj a b → H.adj a b) :
    G.Z1 ≤ H.Z1 :=
  inf_le_inf_right _ (A1_mono h)

theorem qNat_le_finrank_Z1 (G : Digraph V) :
    G.qNat ≤ Module.finrank (ZMod 2) G.Z1 := by
  have := G.qNat_add_finrank_B
  omega

/-! ### Vertex lemma -/

/-- `ψ f x = f(u, x) + f(x, u)`: the coefficient of the arc between `u` and `x`. -/
noncomputable def atVertex (u : V) : Chain1 V →ₗ[ZMod 2] Chain0 V where
  toFun f x := f (u, x) + f (x, u)
  map_add' f g := by
    ext x
    simp only [Pi.add_apply]
    abel
  map_smul' c f := by
    ext x
    simp [mul_add]

omit [Fintype V] in
@[simp]
theorem atVertex_apply (u : V) (f : Chain1 V) (x : V) :
    atVertex u f x = f (u, x) + f (x, u) := rfl

/-- In a DAG, a cycle with no weight on arcs at `u` is a cycle of `G - u`. -/
theorem Z1_inf_ker_atVertex {G : Digraph V} (hG : G.IsDAG) (u : V) :
    G.Z1 ⊓ LinearMap.ker (atVertex u) = (deleteVertex G u).Z1 := by
  apply le_antisymm
  · intro f hf
    rw [Submodule.mem_inf, LinearMap.mem_ker] at hf
    obtain ⟨⟨hA, hd⟩, hk⟩ := hf
    refine ⟨?_, hd⟩
    intro a b hab
    by_cases h : G.adj a b
    · have hu : a = u ∨ b = u := by
        by_contra hne
        push Not at hne
        exact hab ⟨h, hne⟩
      rcases hu with rfl | rfl
      · have := congrFun hk b
        simp only [atVertex_apply, Pi.zero_apply] at this
        rwa [hA b a (hG.asym h), add_zero] at this
      · have := congrFun hk a
        simp only [atVertex_apply, Pi.zero_apply] at this
        rwa [hA b a (hG.asym h), zero_add] at this
    · exact hA a b h
  · intro f hf
    rw [Submodule.mem_inf, LinearMap.mem_ker]
    refine ⟨Z1_mono (fun _ _ (h : (deleteVertex G u).adj _ _) => h.1) hf, ?_⟩
    ext x
    have h1 := hf.1 u x (fun h => h.2.1 rfl)
    have h2 := hf.1 x u (fun h => h.2.2 rfl)
    simp [h1, h2]

/-- The image of `Z₁(G)` under `ψ` has dimension at most `deg u - 1`. -/
theorem finrank_map_atVertex_le (G : Digraph V) (u : V) :
    Module.finrank (ZMod 2) (G.Z1.map (atVertex u)) ≤ deg G u - 1 := by
  -- Every `g = ψ f` vanishes off `N(u)` and sums to `(∂₁ f)(u) = 0`.
  have hsupp : ∀ g ∈ G.Z1.map (atVertex u), ∀ x, x ∉ G.nbrs u → g x = 0 := by
    rintro _ ⟨f, hf, rfl⟩ x hx
    rw [mem_nbrs, not_or] at hx
    simp [hf.1 u x hx.1, hf.1 x u hx.2]
  have hsum : ∀ g ∈ G.Z1.map (atVertex u), ∑ x, g x = 0 := by
    rintro _ ⟨f, hf, rfl⟩
    have hd := congrFun hf.2 u
    simp only [d1_apply, Pi.zero_apply] at hd
    simp only [atVertex_apply, Finset.sum_add_distrib]
    rw [← hd]
    abel
  rcases (G.nbrs u).eq_empty_or_nonempty with hN | ⟨x₀, hx₀⟩
  · -- No neighbours: the image is zero.
    have : G.Z1.map (atVertex u) = ⊥ := by
      rw [eq_bot_iff]
      intro g hg
      ext x
      exact hsupp g hg x (by simp [hN])
    rw [this, finrank_bot]
    exact Nat.zero_le _
  · -- Restriction to `N(u) \ {x₀}` is injective on the image.
    let r : (G.Z1.map (atVertex u)) →ₗ[ZMod 2] ((G.nbrs u).erase x₀ → ZMod 2) :=
      { toFun := fun g x => g.1 x.1
        map_add' := fun _ _ => rfl
        map_smul' := fun _ _ => rfl }
    have hr : Function.Injective r := by
      rw [← LinearMap.ker_eq_bot, eq_bot_iff]
      rintro ⟨g, hg⟩ hk
      have hk' : ∀ x ∈ (G.nbrs u).erase x₀, g x = 0 := fun x hx => congrFun hk ⟨x, hx⟩
      have hoff : ∀ x, x ≠ x₀ → g x = 0 := by
        intro x hx
        by_cases hxN : x ∈ G.nbrs u
        · exact hk' x (Finset.mem_erase.mpr ⟨hx, hxN⟩)
        · exact hsupp g hg x hxN
      have hx₀ : g x₀ = 0 := by
        have := hsum g hg
        rwa [Finset.sum_eq_single x₀ (fun x _ hx => hoff x hx) (by simp)] at this
      ext x
      by_cases hx : x = x₀
      · subst hx; simpa using hx₀
      · simpa using hoff x hx
    have := LinearMap.finrank_le_finrank_of_injective hr
    rwa [Module.finrank_fintype_fun_eq_card, Fintype.card_coe,
      Finset.card_erase_of_mem hx₀] at this

/-- **Vertex lemma** (weak form of Lemma 3.2): `β₁(G) ≤ β₁(G - u) + (deg u - 1)`. -/
theorem qNat_le_deleteVertex {G : Digraph V} (hG : G.IsDAG) (u : V) :
    G.qNat ≤ (deleteVertex G u).qNat + (deg G u - 1) := by
  have hZ : Module.finrank (ZMod 2) G.Z1 =
      Module.finrank (ZMod 2) (G.Z1.map (atVertex u)) +
        Module.finrank (ZMod 2) (deleteVertex G u).Z1 := by
    have := LinearMap.finrank_range_add_finrank_ker ((atVertex u).domRestrict G.Z1)
    rw [LinearMap.range_domRestrict] at this
    rw [← this, ← Z1_inf_ker_atVertex hG u, LinearMap.ker_domRestrict,
      ← Submodule.map_comap_subtype, Submodule.finrank_map_subtype_eq]
  have hB : Module.finrank (ZMod 2) (deleteVertex G u).B ≤ Module.finrank (ZMod 2) G.B :=
    Submodule.finrank_mono (B_mono fun _ _ (h : (deleteVertex G u).adj _ _) => h.1)
  have h1 := G.qNat_add_finrank_B
  have h2 := (deleteVertex G u).qNat_add_finrank_B
  have h3 := finrank_map_atVertex_le G u
  omega

/-! ### Cone lemma -/

/-- The transitive triangle on `{v, x, y}` used to replace the arc `x → y`. -/
noncomputable def coneTri (G : Digraph V) (v x y : V) : Chain1 V :=
  if G.adj v x then triBoundary v x y
  else if G.adj v y then triBoundary x v y
  else triBoundary x y v

omit [Fintype V] in
/-- Off the arcs at `v`, `coneTri v x y` is the single arc `x → y`. -/
theorem coneTri_apply (G : Digraph V) {v x y p q : V} (hp : p ≠ v) (hq : q ≠ v) :
    G.coneTri v x y (p, q) = if p = x ∧ q = y then 1 else 0 := by
  unfold coneTri
  split_ifs <;> simp [triBoundary, e1_apply, hp, hq] <;> tauto

theorem coneTri_mem_B {G : Digraph V} (hG : G.IsDAG) {v x y : V} (hxy : G.adj x y)
    (hx : G.adj v x ∨ G.adj x v) (hy : G.adj v y ∨ G.adj y v) :
    G.coneTri v x y ∈ G.B := by
  unfold coneTri
  by_cases hvx : G.adj v x
  · simp only [hvx, ↓reduceIte]
    have hvy : G.adj v y := by
      rcases hy with hvy | hyv
      · exact hvy
      · -- `v → x → y → v` is a directed cycle.
        exact absurd (Relation.TransGen.tail (Relation.TransGen.tail
          (Relation.TransGen.single hvx) hxy) hyv) (hG v)
    exact triBoundary_mem_B hvx hxy hvy
  · simp only [hvx, ↓reduceIte]
    have hxv : G.adj x v := hx.resolve_left hvx
    by_cases hvy : G.adj v y
    · simp only [hvy, ↓reduceIte]
      exact triBoundary_mem_B hxv hvy hxy
    · simp only [hvy, ↓reduceIte]
      exact triBoundary_mem_B hxy (hy.resolve_left hvy) hxv

/-- **Cone lemma** (Lemma 3.3, DAG case): if every arc not at `v` joins two neighbours
of `v`, then every cycle is filled. -/
theorem Z1_le_B_of_cone {G : Digraph V} (hG : G.IsDAG) (v : V)
    (hcone : ∀ a b, G.adj a b → a ≠ v → b ≠ v →
      (G.adj v a ∨ G.adj a v) ∧ (G.adj v b ∨ G.adj b v)) :
    G.Z1 ≤ G.B := by
  intro z hz
  let cond : V × V → Prop := fun r => G.adj r.1 r.2 ∧ r.1 ≠ v ∧ r.2 ≠ v
  let w : Chain1 V := ∑ r : V × V, if cond r then z r • G.coneTri v r.1 r.2 else 0
  have hw : w ∈ G.B := by
    refine Submodule.sum_mem _ fun r _ => ?_
    split_ifs with hr
    · obtain ⟨hab, ha, hb⟩ := hr
      exact G.B.smul_mem _ (coneTri_mem_B hG hab (hcone _ _ hab ha hb).1 (hcone _ _ hab ha hb).2)
    · exact G.B.zero_mem
  have hz' : z + w ∈ G.Z1 := G.Z1.add_mem hz (G.B_le_Z1 hw)
  -- `z + w` vanishes on arcs not at `v`.
  have hoff : ∀ p q, p ≠ v → q ≠ v → (z + w) (p, q) = 0 := by
    intro p q hp hq
    have hwpq : w (p, q) = z (p, q) := by
      simp only [w, Finset.sum_apply]
      rw [Finset.sum_eq_single (p, q)]
      · by_cases hpq : G.adj p q
        · simp [cond, hpq, hp, hq, coneTri_apply G hp hq]
        · simp [cond, hpq, hz.1 p q hpq]
      · rintro ⟨x, y⟩ _ hne
        split_ifs
        · have hne' : ¬ (p = x ∧ q = y) := by
            rintro ⟨rfl, rfl⟩
            exact hne rfl
          simp [coneTri_apply G hp hq, hne']
        · rfl
      · simp
    rw [Pi.add_apply, hwpq, ZModModule.add_self]
  -- The cycle condition at `x ≠ v` kills the two arcs between `v` and `x`.
  have hat : ∀ x, x ≠ v → (z + w) (v, x) = 0 ∧ (z + w) (x, v) = 0 := by
    intro x hx
    have hd := congrFun hz'.2 x
    simp only [d1_apply, Pi.zero_apply] at hd
    rw [Finset.sum_eq_single v (fun a _ ha => hoff a x ha hx) (by simp),
      Finset.sum_eq_single v (fun b _ hb => hoff x b hx hb) (by simp)] at hd
    by_cases hvx : G.adj v x
    · have h2 : (z + w) (x, v) = 0 := hz'.1 x v (hG.asym hvx)
      rw [h2, add_zero] at hd
      exact ⟨hd, h2⟩
    · have h1 : (z + w) (v, x) = 0 := hz'.1 v x hvx
      rw [h1, zero_add] at hd
      exact ⟨h1, hd⟩
  have hzero : z + w = 0 := by
    ext ⟨p, q⟩
    by_cases hp : p = v
    · subst hp
      by_cases hq : q = p
      · subst hq
        exact hz'.1 q q (hG.irrefl q)
      · exact (hat q hq).1
    · by_cases hq : q = v
      · subst hq
        exact (hat p hp).2
      · exact hoff p q hp hq
  exact mem_of_add_mem (hzero ▸ G.B.zero_mem) hw

theorem qNat_eq_zero_of_cone {G : Digraph V} (hG : G.IsDAG) (v : V)
    (hcone : ∀ a b, G.adj a b → a ≠ v → b ≠ v →
      (G.adj v a ∨ G.adj a v) ∧ (G.adj v b ∨ G.adj b v)) :
    G.qNat = 0 := by
  have h := G.qNat_add_finrank_B
  have hle : Module.finrank (ZMod 2) G.Z1 ≤ Module.finrank (ZMod 2) G.B :=
    Submodule.finrank_mono (Z1_le_B_of_cone hG v hcone)
  omega

/-! ### Peeling the non-neighbours of a maximum-degree vertex -/

theorem nbrs_induce_subset (G : Digraph V) (S : Finset V) (u : V) :
    (G.induce S).nbrs u ⊆ G.nbrs u := by
  intro x hx
  rw [mem_nbrs] at hx ⊢
  exact hx.imp (fun h => h.2.2) (fun h => h.2.2)

theorem deg_induce_le (G : Digraph V) (S : Finset V) (u : V) :
    (G.induce S).deg u ≤ G.deg u :=
  Finset.card_le_card (nbrs_induce_subset G S u)

theorem induce_univ (G : Digraph V) : G.induce Finset.univ = G := by
  ext a b
  simp [induce]

/-- Peeling: with `S = N[v]` and `T` outside `S`, `β₁(G[S ∪ T]) ≤ |T| (deg v - 1)`
when `v` has maximum degree. -/
theorem qNat_induce_le {G : Digraph V} (hG : G.IsDAG) {v : V}
    (hmax : ∀ x, G.deg x ≤ G.deg v) (T : Finset V)
    (hT : Disjoint T (insert v (G.nbrs v))) :
    (G.induce (insert v (G.nbrs v) ∪ T)).qNat ≤ T.card * (G.deg v - 1) := by
  set S := insert v (G.nbrs v) with hS
  induction T using Finset.induction_on with
  | empty =>
    simp only [Finset.union_empty, Finset.card_empty, zero_mul, Nat.le_zero]
    refine qNat_eq_zero_of_cone (hG.induce S) v fun a b hab ha hb => ?_
    have hvS : v ∈ S := Finset.mem_insert_self _ _
    have haN : a ∈ G.nbrs v := (Finset.mem_insert.mp hab.1).resolve_left ha
    have hbN : b ∈ G.nbrs v := (Finset.mem_insert.mp hab.2.1).resolve_left hb
    rw [mem_nbrs] at haN hbN
    exact ⟨haN.imp (fun h => ⟨hvS, hab.1, h⟩) (fun h => ⟨hab.1, hvS, h⟩),
      hbN.imp (fun h => ⟨hvS, hab.2.1, h⟩) (fun h => ⟨hab.2.1, hvS, h⟩)⟩
  | insert u T hu ih =>
    have huS : u ∉ S := Finset.disjoint_left.mp hT (Finset.mem_insert_self u T)
    have hTS : Disjoint T S := Finset.disjoint_of_subset_left (Finset.subset_insert u T) hT
    have hdel : deleteVertex (G.induce (S ∪ insert u T)) u = G.induce (S ∪ T) := by
      ext a b
      simp only [deleteVertex, induce, Finset.mem_union, Finset.mem_insert]
      constructor
      · rintro ⟨⟨ha, hb, hab⟩, hau, hbu⟩
        exact ⟨by tauto, by tauto, hab⟩
      · rintro ⟨ha, hb, hab⟩
        have hau : a ≠ u := by rintro rfl; tauto
        have hbu : b ≠ u := by rintro rfl; tauto
        exact ⟨⟨by tauto, by tauto, hab⟩, hau, hbu⟩
    have h := qNat_le_deleteVertex (hG.induce (S ∪ insert u T)) u
    rw [hdel] at h
    have hdeg := (deg_induce_le G (S ∪ insert u T) u).trans (hmax u)
    have := ih hTS
    rw [Finset.card_insert_of_notMem hu, add_mul, one_mul]
    omega

/-- **Theorem 1.1 (DAG case, `GF(2)`), sharp form**: if `v` has maximum degree `Δ`,
then `β₁(G) ≤ (n - 1 - Δ)(Δ - 1)`. -/
theorem qNat_le_of_maxDeg {G : Digraph V} (hG : G.IsDAG) {v : V}
    (hmax : ∀ x, G.deg x ≤ G.deg v) :
    G.qNat ≤ (Fintype.card V - 1 - G.deg v) * (G.deg v - 1) := by
  set S := insert v (G.nbrs v)
  have hvN : v ∉ G.nbrs v := by
    rw [mem_nbrs, or_self]
    exact hG.irrefl v
  have hcardS : S.card = G.deg v + 1 := Finset.card_insert_of_notMem hvN
  have h := qNat_induce_le hG hmax Sᶜ disjoint_compl_left
  rw [Finset.union_compl, induce_univ, Finset.card_compl, hcardS] at h
  have : Fintype.card V - (G.deg v + 1) = Fintype.card V - 1 - G.deg v := by omega
  rwa [this] at h

/-- `m k ≤ ⌊(m + k)² / 4⌋` (AM-GM). -/
theorem mul_le_sq_add_div_four (m k : ℕ) : m * k ≤ (m + k) ^ 2 / 4 := by
  rw [Nat.le_div_iff_mul_le (by norm_num)]
  have : (4 * ((m : ℤ) * k)) ≤ ((m : ℤ) + k) ^ 2 := by nlinarith [sq_nonneg ((m : ℤ) - k)]
  zify
  linarith

/-- **Mantel bound** (Theorem A, DAG case, `GF(2)`):
`β₁(G) ≤ ⌊(n - 2)² / 4⌋` for every finite simple DAG on `n` vertices. -/
theorem qNat_le_mantel {G : Digraph V} (hG : G.IsDAG) :
    G.qNat ≤ (Fintype.card V - 2) ^ 2 / 4 := by
  cases isEmpty_or_nonempty V with
  | inl hV =>
    have h1 := G.qNat_le_finrank_Z1
    have h2 : Module.finrank (ZMod 2) G.Z1 = 0 := by
      have := Submodule.finrank_le G.Z1
      simp only [Module.finrank_fintype_fun_eq_card, Fintype.card_eq_zero, Nat.le_zero] at this
      exact this
    omega
  | inr hV =>
    obtain ⟨v, hv⟩ := Finite.exists_max G.deg
    have h := qNat_le_of_maxDeg hG hv
    have hcard : G.deg v + 1 ≤ Fintype.card V := by
      have hvN : v ∉ G.nbrs v := by
        rw [mem_nbrs, or_self]
        exact hG.irrefl v
      rw [deg, ← Finset.card_insert_of_notMem hvN]
      exact Finset.card_le_univ _
    refine h.trans ?_
    rcases Nat.eq_zero_or_pos (G.deg v) with h0 | hpos
    · simp [h0]
    · have := mul_le_sq_add_div_four (Fintype.card V - 1 - G.deg v) (G.deg v - 1)
      have he : Fintype.card V - 1 - G.deg v + (G.deg v - 1) = Fintype.card V - 2 := by omega
      rwa [he] at this

/-- GLMY form: `β₁(G; ZMod 2) ≤ ⌊(n - 2)² / 4⌋` for every finite simple DAG. -/
theorem glmyBeta1_le_mantel {G : Digraph V} (hG : G.IsDAG) :
    G.glmyBeta1 ≤ (((Fintype.card V - 2) ^ 2 / 4 : ℕ) : ℤ) := by
  rw [← q_eq_glmyBeta1, q]
  exact_mod_cast qNat_le_mantel hG

end Wkg29Law.Digraph

namespace GlmyTuran

open Wkg29Law

/-- **Theorem A (DAG case, `GF(2)`)** of `mathgraph-xdt1`: for every finite simple DAG `G`
on `n` vertices, `β₁(G; ZMod 2) ≤ ⌊(n - 2)² / 4⌋`. -/
theorem mantel_dag {V : Type*} [Fintype V] (G : Digraph V) (hG : G.IsDAG) :
    G.glmyBeta1 ≤ (((Fintype.card V - 2) ^ 2 / 4 : ℕ) : ℤ) :=
  Digraph.glmyBeta1_le_mantel hG

/-- Sharp form: `β₁(G; ZMod 2) ≤ (n - 1 - Δ)(Δ - 1)` for a vertex `v` of maximum degree `Δ`. -/
theorem mantel_dag_maxDeg {V : Type*} [Fintype V] (G : Digraph V) (hG : G.IsDAG) (v : V)
    (hmax : ∀ x, G.deg x ≤ G.deg v) :
    G.glmyBeta1 ≤ (((Fintype.card V - 1 - G.deg v) * (G.deg v - 1) : ℕ) : ℤ) := by
  rw [← Digraph.q_eq_glmyBeta1, Digraph.q]
  exact_mod_cast Digraph.qNat_le_of_maxDeg hG hmax

end GlmyTuran
