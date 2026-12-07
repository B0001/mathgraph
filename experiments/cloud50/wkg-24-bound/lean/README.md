# Lean 4 Formalization of the Tightened Local Δβ₁ Shortcut Lower Bound (`mathgraph-5c3`)

**Verdict: PASS (`kernel_checked_formal_proof`, zero `sorry`s, standard axioms only).** All three theorems of `mathgraph-5c3` (following up the empirical and exhaustive $n \le 6$ discovery in `mathgraph-oll`, [../README.md](../README.md)) are formally proved and kernel-checked in Lean 4 (`leanprover/lean4:v4.36.0-rc2`, pinned by [mathgraph-juw.31](../../../../sandbox-handoffs/mathgraph-juw.31.md)) over $\mathrm{GF}(2) = \text{ZMod } 2$ using Mathlib linear algebra (`Submodule`, `Module.finrank`) against the local offline Mathlib mirror `mathgraph-data/mathlib4-v4.36.0-rc2` (`8fe7ce475b056f0b266d7107893f2c4d772c712f`).

## Formalized Statements and Module Map

| Module | Contents and Key Declarations |
|---|---|
| `Wkg24Bound/DAG.lean` | `Digraph V`, strict/reflexive reachability (`ReachPlus`, `Reach`), acyclicity (`IsDAG`), transitive shortcuts (`IsShortcut`, `insertEdge`), single-edge reachability update (`reach_insertEdge_iff`, `IsDAG.insert_shortcut`), local neighborhood finsets (`predSet`, `succSet`, `mediators`, `PStar`, `SStar`, `PStarChord`, `PStarDiam`, `SStarChord`, `SStarDiam`), `mStar`, `mStar_le_degree_sum`, and disjointness bound `two_add_degree_sum_le_card`. |
| `Wkg24Bound/GLMY.lean` | GLMY directed-path chain spaces `Chain0 V`, `Chain1 V`, `Chain2 V` over `ZMod 2`; boundary maps `d1`, `d2` (`d1_comp_d2 : d1.comp d2 = 0`); allowed submodules `A1`, `A2`; cycle and filled subspaces `Z1`, `Omega2`, `B`; homology `H1` and Betti number `beta1`; exact rank formula `beta1_eq_finrank_Z1_sub_finrank_B`; subtype-function equivalence `beta1_eq_glmy`; and forbidden-chord cancellation characterization `mem_Omega2_iff`. |
| `Wkg24Bound/Shortcut.lean` | Shortcut 1-cycle rank jump `finrank_Z1_insertEdge` ($\dim Z_1(G+e) = \dim Z_1(G) + 1$); endpoint slice decomposition `B_insertEdge_eq_sup_span_genSet` ($B(G+e) = B(G) \sqcup \operatorname{span}(\text{genSet})$ with $|\text{genSet}| \le m^*$ via inactive-neighbor filtering, tetrahedral equivalence, and cross-chord collapse); `delta_beta1_tightened_local_bound`; and `delta_beta1_eq_one_iff_mStar_eq_zero`. |
| `Wkg24Bound/Attainment.lean` | `delta_beta1_coarse_degree_bound`; `delta_beta1_universal_order_bound` ($3 - |V| \le \Delta\beta_1$); infinite sharp attainment family `attainmentDAG m` on `Fin (m + 3)` ($n = m + 3 \ge 3$) with explicit `LinearEquiv` `attainmentDAG_Z1_equiv : Z₁(G_m) ≃ₗ[ZMod 2] (Fin m → ZMod 2)`, proving $\beta_1(G_m) = m$, $\beta_1(G_m + (0 \to 2)) = 0$, $m^* = m + 1$, and $\Delta\beta_1 = -m = 3 - n$; plus $+1$ witness `path3DAG` ($0 \to 1 \to 2 \to 3$ + $(0 \to 3)$). |
| `Wkg24Bound/Main.lean` | Top-level summary theorems `theorem_1_tightened_and_coarse_local_bounds`, `theorem_2_exact_plus_one_characterization`, `theorem_3_universal_order_bound`, and `theorem_3_sharp_attainment_family`. |
| `Wkg24Bound/AxiomCheck.lean` | Compile-time `#guard_msgs in #print axioms` gates enforced on every `lake build`. |

### Top-Level Theorems (`Wkg24Bound/Main.lean`)

1. **Tightened local bound and coarse degree bound (`Wkg24Bound.theorem_1_tightened_and_coarse_local_bounds`):**
   For every finite simple DAG $G = (V, E)$ and every transitive shortcut $e = (u, v) \notin E$ with $u \to^+_G v$,
   $$1 - \mathbf{1}[W_G(u,v) \ne \emptyset] - |\operatorname{pred}_G(u)| - |\operatorname{succ}_G(v)| \;\le\; 1 - m^*(G; u, v) \;\le\; \beta_1(G + e) - \beta_1(G) \;\le\; 1.$$
2. **Exact $+1$ characterization (`Wkg24Bound.theorem_2_exact_plus_one_characterization`):**
   $$\beta_1(G + e) - \beta_1(G) = 1 \;\Longleftrightarrow\; m^*(G; u, v) = 0.$$
3. **Universal order bound and sharp attainment family (`Wkg24Bound.theorem_3_universal_order_bound`, `Wkg24Bound.theorem_3_sharp_attainment_family`):**
   For all finite simple DAGs on $n = |V| \ge 3$ vertices and every transitive shortcut $e = (u, v)$,
   $$3 - n \;\le\; \beta_1(G + e) - \beta_1(G),$$
   sharply attained for every $m \in \mathbb{N}$ ($n = m + 3$) by `attainmentDAG m` ($\{0 \to 1, 1 \to 2\} \cup \{0 \to y_j, 2 \to y_j : 1 \le j \le m\}$ on `Fin (m + 3)`) under shortcut $(0 \to 2)$, where $\beta_1(G_m) = m$, $\beta_1(G_m + (0 \to 2)) = 0$, $m^*(G_m; 0, 2) = m + 1$, and $\Delta\beta_1 = -m = 3 - n$.

## Axiom Audit and Provenance

Programmatic audit across all `Wkg24Bound.*` modules via `Lean.collectAxioms` and `Expr.hasSorry` ([audit_axioms.py](audit_axioms.py) -> [result.json](result.json)):

- **Declarations audited:** `195` (`19` key theorems explicitly checked via `#print axioms`, `0` missing)
- **Admissions / `sorry`s:** `0` (`0` source occurrences, `0` declarations with `type_has_sorry`, `value_has_sorry`, or `sorryAx`)
- **Transitive axioms observed:** `["Classical.choice", "Quot.sound", "propext"]` (`reach_insertEdge_iff` uses `[]`; `IsDAG.insert_shortcut` uses `["propext"]`)
- **Clean `Wkg24Bound` rebuild (`rm -rf .lake && lake build`):** `13.777 s` wall time, `1.015 GiB` (`1,090,109,440` bytes) peak RSS on `arm64-apple-darwin24.6.0`, zero network access.

Inspect the recorded audit summary directly from [result.json](result.json):

```sh
uv run python -c "
import json
r = json.load(open('experiments/cloud50/wkg-24-bound/lean/result.json'))
print('verdict:', r['verdict'], 'toolchain:', r['toolchain'], 'mathlib:', r['mathlib_revision'])
print('clean_build_s:', r['clean_build_wall_seconds'], 'peak_rss_bytes:', r['clean_build_peak_rss_bytes'])
print('summary:', json.dumps(r['audit_summary'], indent=2))
for line in r['print_axioms_output']:
    print(' ', line)
"
```

## Reproduction

Prerequisite local Mathlib mirror (`mathgraph-data/mathlib4-v4.36.0-rc2` at commit `8fe7ce475b056f0b266d7107893f2c4d772c712f`, with precompiled `.ltar` cache decompressed offline via `MATHLIB_CACHE_DIR="$PWD/mathgraph-data/elab-build/axiom-audit/mathlib-cache" lake exe cache get`). Note: do not run bare `lake clean` inside `lean/`, as Lake cleans path dependencies' `.olean` caches; clean `Wkg24Bound` alone with `rm -rf experiments/cloud50/wkg-24-bound/lean/.lake`.

Build and verify from the repository root (with `~/.elan/bin` on `PATH`):

```sh
cd experiments/cloud50/wkg-24-bound/lean && lake build
```

Re-run the clean build + full declaration axiom audit and Python verification tests from the repository root:

```sh
uv run python experiments/cloud50/wkg-24-bound/lean/audit_axioms.py
uv run python -m unittest discover -s experiments/cloud50/wkg-24-bound/lean -p 'test_*.py' -v
```
