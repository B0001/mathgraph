# Lean 4 Formalization of the Diamond-Quotient Shortcut Laws (`mathgraph-xhj`)

**Verdict: PASS (`kernel_checked_formal_proof`, zero `sorry`s, standard axioms only).** All three statements of `mathgraph-xhj` (formalizing the proved shortcut laws and unbounded-decrease family from `mathgraph-lgb`, [../README.md](../README.md)) are formally proved and kernel-checked in Lean 4 (`leanprover/lean4:v4.36.0-rc2`, pinned by [mathgraph-juw.31](../../../../sandbox-handoffs/mathgraph-juw.31.md)) over $\mathrm{GF}(2) = \text{ZMod } 2$ using Mathlib linear algebra (`Submodule`, `Module.finrank`) against the local offline Mathlib mirror `mathgraph-data/mathlib4-v4.36.0-rc2` (`8fe7ce475b056f0b266d7107893f2c4d772c712f`).

## Formalized Statements and Module Map

| Module | Contents and Key Declarations |
|---|---|
| `Wkg29Law/DAG.lean` | `Digraph V`, strict/reflexive reachability (`ReachPlus`, `Reach`), directed acyclicity (`IsDAG`), transitive shortcuts (`IsShortcut`, `insertEdge`), single-edge reachability updates (`reach_insertEdge_iff`, `reachPlus_insertEdge_iff`, `IsDAG.insert_shortcut`), transitive closures (`transitiveClosure`, `IsDAG.transitiveClosure`, `transitiveClosure_insert_shortcut`), and the reachability poset `ReachPoset G hDAG` with its Mathlib `PartialOrder` structure. |
| `Wkg29Law/DiamondQuotient.lean` | Chain spaces `Chain0 V`, `Chain1 V`, `Chain2 V` over `ZMod 2`; incidence operator `d1` and allowed edge submodule `A1 G`; cycle space `Z1 G = A1 G ⊓ ker d1` (`kerD1EdgeEquivZ1`); transitive triangle and non-chorded distinct-mediator square generators (`triGens`, `sqGens`, `diamondGens`); diamond filled space `B G = span(diamondGens G) ≤ Z1 G`; quotient module `DiamondQuotient G = Z1 G ⧸ (B G | Z1 G)` and dimensions `qNat G : ℕ`, `q G : ℤ` (`q_eq_finrank_Z1_sub_finrank_B`); plus exact GLMY oracle equivalence (`B_eq_glmyB`, `q_eq_glmyBeta1`). |
| `Wkg29Law/ShortcutLaw.lean` | New generators `newGens G u v` containing `e = (u, v)` and exact equivalence `newGens_eq_localNewGens` with the 5-family local 2-path enumeration from `preregistration.md`; filled-space decomposition `B_insertEdge_eq_sup_span_newGens` ($B(G + e) = B(G) \sqcup \operatorname{span} N$); cycle jump `finrank_Z1_insertEdge` ($\dim Z_1(G + e) = \dim Z_1(G) + 1$); quotient `NewFilledQuotient G u v` ($(B + \operatorname{span} N)/B$); **Law (b)** rank identity `delta_q_eq_one_sub_finrank_quotient`; pairwise-sum invariance criterion `q_insertEdge_eq_iff` / `delta_q_eq_zero_iff`; single-anchor equivalence `delta_q_eq_zero_iff_anchor`; and $+1$ characterization `delta_q_eq_one_iff_newGens_empty`. |
| `Wkg29Law/OrderComplex.lean` | General simplicial order complex `OrderSimplex P k = {σ : Fin (k + 1) → P // StrictMono σ}`, `OrderChain P k`, face maps `face`, alternating boundary `orderBoundary P k` (`orderBoundary_comp_eq_zero`), first homology `OrderH1 P = OrderZ1 P ⧸ OrderB1InZ1 P`, Betti numbers `orderComplexBeta1Nat P` and `orderComplexBeta1 P` (`orderComplexBeta1_eq_card_sub_ranks`), explicit `ZMod 2`-linear isomorphism `transitiveClosureQuotientEquivOrderH1 : TC(G).DiamondQuotient ≃ₗ[ZMod 2] OrderH1 (ReachPoset G hDAG)`, and **Law (c)** (`qNat_transitiveClosure_eq_orderComplexBeta1Nat`, `q_transitiveClosure_eq_orderComplexBeta1`). |
| `Wkg29Law/DecreaseFamily.lean` | Unbounded-decrease family `decreaseDAG m` on `Fin (m + 3)` (path `0 → 1 → 2` plus `m` distinct sinks fed by `0` and `2`) with shortcut `0 → 2`: `decreaseDAG_diamondGens_eq_empty`, `decreaseDAG_Z1_equiv : Z₁(G_m) ≃ₗ[ZMod 2] (Fin m → ZMod 2)`, `decreaseDAG_qNat` / `decreaseDAG_q` ($q = m$ before), `decreaseDAG_insertEdge_qNat` / `decreaseDAG_insertEdge_q` ($q = 0$ after), `decreaseDAG_delta_q` ($\Delta q = -m$), `decreaseDAG_finrank_newFilledQuotient` ($\dim((B + \operatorname{span} N)/B) = m + 1$), and `statement_a_unbounded_decrease`. |
| `Wkg29Law/Main.lean` | Top-level summary theorems `law_b_shortcut_rank_and_invariance`, `law_c_transitive_closure_order_complex`, and `family_a_unbounded_decrease`. |
| `Wkg29Law/AxiomCheck.lean` | Compile-time `#guard_msgs in #print axioms` gates enforced on every `lake build`. |

### Top-Level Theorems (`Wkg29Law/Main.lean`)

1. **Shortcut Law (b) — Rank Identity and Invariance Criterion (`Wkg29Law.law_b_shortcut_rank_and_invariance`):**
   For every finite simple DAG $G$ and every transitive shortcut $e = (u, v)$, with $B = B(G)$ the diamond filled space of $G$ and $N = N(G, u, v)$ the new generators containing $e$,
   $$q(G + e) - q(G) \;=\; 1 - \dim_{\mathrm{GF}(2)}\!\bigl((B + \operatorname{span} N) / B\bigr),$$
   and hence
   $$q(G + e) = q(G) \;\Longleftrightarrow\; N \ne \emptyset \;\land\; \forall g_1, g_2 \in N,\; g_1 + g_2 \in B.$$
2. **Shortcut Law (c) — Transitive Closure Order-Complex Identity (`Wkg29Law.law_c_transitive_closure_order_complex`):**
   For every finite simple DAG $G$ with reachability poset $P_G$,
   $$q(\operatorname{TC}(G)) \;=\; \beta_1\bigl(\Delta(P_G);\, \mathrm{GF}(2)\bigr),$$
   witnessed by an explicit $\mathrm{ZMod}\ 2$-linear isomorphism $\operatorname{DiamondQuotient}(\operatorname{TC}(G)) \simeq_{\mathrm{GF}(2)} H_1(\Delta(P_G); \mathrm{GF}(2))$.
3. **Unbounded-Decrease Family from (a) (`Wkg29Law.family_a_unbounded_decrease`):**
   For every $m \in \mathbb{N}$, on `decreaseDAG m` ($\{0 \to 1, 1 \to 2\} \cup \{0 \to w_j, 2 \to w_j : 1 \le j \le m\}$ on `Fin (m + 3)`), $(0 \to 2)$ is a transitive shortcut in a simple DAG with $q = m$ before and $q = 0$ after adding $0 \to 2$, giving $\Delta q = -m$.

## Axiom Audit and Provenance

Programmatic audit across all `Wkg29Law.*` modules via `Lean.collectAxioms` and `Expr.hasSorry` ([audit_axioms.py](audit_axioms.py) -> [result.json](result.json)):

- **Declarations audited:** `242` (`27` key theorems explicitly checked via `#print axioms`, `0` missing)
- **Admissions / `sorry`s:** `0` (`0` source occurrences, `0` declarations with `type_has_sorry`, `value_has_sorry`, or `sorryAx`)
- **Transitive axioms observed:** `["Classical.choice", "Quot.sound", "propext"]` (`reach_insertEdge_iff` uses `[]`; `IsDAG.insert_shortcut` uses `["propext"]`)
- **Clean `Wkg29Law` rebuild (`rm -rf .lake && lake build`):** `9.248 s` wall time, `0.997 GiB` (`1,070,530,560` bytes) peak RSS on `arm64-apple-darwin24.6.0`, zero network access.

Inspect the recorded audit summary directly from [result.json](result.json):

```sh
uv run python -c "
import json
r = json.load(open('experiments/cloud50/wkg-29-law/lean/result.json'))
print('verdict:', r['verdict'], 'toolchain:', r['toolchain'], 'mathlib:', r['mathlib_revision'])
print('clean_build_s:', r['clean_build_wall_seconds'], 'peak_rss_bytes:', r['clean_build_peak_rss_bytes'])
print('summary:', json.dumps(r['audit_summary'], indent=2))
for line in r['print_axioms_output']:
    print(' ', line)
"
```

## Reproduction

Prerequisite local Mathlib mirror (`mathgraph-data/mathlib4-v4.36.0-rc2` at commit `8fe7ce475b056f0b266d7107893f2c4d772c712f`). Note: do not run bare `lake clean` inside `lean/`, as Lake cleans path dependencies' `.olean` caches; clean `Wkg29Law` alone with `rm -rf experiments/cloud50/wkg-29-law/lean/.lake`.

Build and verify from the repository root (with `~/.elan/bin` on `PATH`):

```sh
cd experiments/cloud50/wkg-29-law/lean && lake build
```

Re-run the clean build + full declaration axiom audit and Python verification tests from the repository root:

```sh
uv run python experiments/cloud50/wkg-29-law/lean/audit_axioms.py
uv run python -m unittest discover -s experiments/cloud50/wkg-29-law/lean -p 'test_*.py' -v
```
