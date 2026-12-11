# Lean: Mantel bound for GLMY β₁ of DAGs over ZMod 2 (mathgraph-753b)

**Verdict: PASS (kernel-checked proof).** `lake build` succeeds with no `sorry`,
no `admit` and no new axioms. Theorem A of mathgraph-xdt1, DAG case over GF(2):

```
theorem GlmyTuran.mantel_dag {V : Type*} [Fintype V] (G : Wkg29Law.Digraph V)
    (hG : G.IsDAG) : G.glmyBeta1 ≤ ↑((Fintype.card V - 2) ^ 2 / 4)

theorem GlmyTuran.mantel_dag_maxDeg ... (v : V) (hmax : ∀ x, G.deg x ≤ G.deg v) :
    G.glmyBeta1 ≤ ↑((Fintype.card V - 1 - G.deg v) * (G.deg v - 1))
```

`#print axioms` (also enforced on every build by `GlmyTuran/AxiomCheck.lean`):

```
'GlmyTuran.mantel_dag' depends on axioms: [propext, Classical.choice, Quot.sound]
'GlmyTuran.mantel_dag_maxDeg' depends on axioms: [propext, Classical.choice, Quot.sound]
```

- Sources: `experiments/cloud50/glmy-turan/lean/` (`GlmyTuran/Mantel.lean`, 436 lines).
- Reuses `Wkg29Law.DiamondQuotient`: `Chain0/1/2`, `d1`, `triBoundary`, `Z1`, `B`,
  `qNat_add_finrank_B`, `q_eq_glmyBeta1`, `mem_of_add_mem`.
- Toolchain `leanprover/lean4:v4.36.0-rc2`, offline Mathlib mirror
  `mathgraph-data/mathlib4-v4.36.0-rc2` @ `8fe7ce47`, repo base `2047527`.
- Clean build (`rm -rf .lake && lake build` in `glmy-turan/lean`; Wkg29Law and
  Mathlib already built): 5.3 s wall, 1.06 GB peak RSS, no network
  (`lake-manifest.json` uses path dependencies only).

## Proof route (differs from the paper in one place)

Induced subdigraphs keep the vertex type `V`; vertices outside the set become
isolated, which changes neither `Z₁` nor `B`.

1. **Vertex lemma, weak form** (`qNat_le_deleteVertex`):
   β₁(G) ≤ β₁(G − u) + (deg u − 1), with ℕ subtraction giving max(deg u − 1, 0).
   The paper bounds the drop by c_u − j_u via the ≈ relation and component counts.
   The proof only uses c_u − j_u ≤ deg u − 1, and that follows directly:
   with ψ f (x) = f(u,x) + f(x,u), in a DAG `Z₁(G) ∩ ker ψ = Z₁(G − u)`, so
   dim Z₁(G) − dim Z₁(G − u) = dim ψ(Z₁(G)). Every ψ f vanishes off N(u) and sums to
   (∂₁ f)(u) = 0, so dim ψ(Z₁(G)) ≤ deg u − 1. B(G − u) ≤ B(G) finishes it. No
   generators through u, no Lemma 2.2, no component counting.
2. **Cone lemma** (`Z1_le_B_of_cone`): for each arc x → y off v, a transitive
   triangle on {v, x, y} (`coneTri`) is in B. Subtracting these leaves a cycle on the
   arcs at v, which is 0 because the arcs between v and x are not a digon.
3. **Peeling** (`qNat_induce_le`): Finset induction over T ⊆ V \ N[v].
4. **AM-GM** (`mul_le_sq_add_div_four`): m·k ≤ ⌊(m + k)²/4⌋ with m + k = n − 2.

Not covered: other fields, C⃗₃-free digraphs with digons, the equality case
(Theorem 1.2), and the strong c_u − j_u form of the vertex lemma.

## Reproduce

```sh
cd experiments/cloud50/glmy-turan/lean && PATH=$HOME/.elan/bin:$PATH lake build
```
