# Local lower bound on Δβ₁ of directed-path homology under shortcut insertion (mathgraph-oll)

**Verdict: PASS (exhaustive over all 33,868 fixed-topological-order DAGs through $n = 6$ and all 74,320 transitive shortcuts; empirical over 1,024 seeded insertions across 128 order-25 DAGs).** Across all **75,344** evaluated transitive shortcut insertions (`74,320` exhaustive for $0 \le n \le 6$ plus `1,024` order-25 insertions, with `1,730` additional relabeling checks and `0` skips), both the tightened primary local lower bound $L_{\text{primary}}(G; u, v)$ and the baseline degree lower bound $L_{\text{secondary}}(G; u, v)$ held with **zero violations** ($L_{\text{secondary}} \le L_{\text{primary}} \le \Delta\beta_1 \le 1$), and $L_{\text{primary}}$ attained **exact equality ($L_{\text{primary}} = \Delta\beta_1$) at every observed value $\Delta\beta_1 \in \{-4, -3, -2, -1, 0, +1\}$**. Linked follow-up proof/formalization bead: `mathgraph-5c3`.

## Frozen local formulas and algebraic mechanism

For any finite simple DAG $G = (V, E)$ and transitive shortcut $e = (u, v) \notin E$ ($u \to^+_G v$), GLMY directed-path homology over $\mathbb{F}_2 = \mathrm{GF}(2)$ satisfies $\Delta\beta_1(G, e) = \beta_1(G + e) - \beta_1(G) = 1 - \dim(B'/B)$, where $B = \partial_2\Omega_2(G)$ and $B' = \partial_2\Omega_2(G + e)$. Let $W = W_G(u, v) = \{w \in V : (u, w) \in E \land (w, v) \in E\}$. Defining the active, non-tetrahedral neighbor sets
$$P^* \;=\; \big\{x \in \operatorname{pred}_G(u) : ((x, v) \in E \lor W_G(x, v) \ne \emptyset) \land \forall w \in W,\; (x, w) \notin E\big\} \;=\; P^*_{\text{chord}} \sqcup P^*_{\text{diam}},$$
$$S^* \;=\; \big\{y \in \operatorname{succ}_G(v) : ((u, y) \in E \lor W_G(u, y) \ne \emptyset) \land \forall w \in W,\; (w, y) \notin E\big\} \;=\; S^*_{\text{chord}} \sqcup S^*_{\text{diam}}$$
(with $P^*_{\text{chord}} = \{x \in P^* : (x, v) \in E\}$ and $S^*_{\text{chord}} = \{y \in S^* : (u, y) \in E\}$), the frozen [preregistration](preregistration.md) scores:

1. **Primary bound:** $L_{\text{primary}}(G; u, v) = 1 - m^*(G; u, v)$, where
   $$m^*(G; u, v) \;=\; \mathbf{1}[W \ne \emptyset] + |P^*_{\text{diam}}| + |S^*_{\text{diam}}| + \begin{cases} 1 & \text{if } P^*_{\text{chord}} \ne \emptyset \text{ and } S^*_{\text{chord}} \ne \emptyset, \\ |P^*_{\text{chord}}| + |S^*_{\text{chord}}| & \text{otherwise.} \end{cases}$$
2. **Secondary bound:** $L_{\text{secondary}}(G; u, v) = 1 - \mathbf{1}[W \ne \emptyset] - |\operatorname{pred}_G(u)| - |\operatorname{succ}_G(v)|$.

Three local $\mathbb{F}_2$ quotient identities tighten $L_{\text{secondary}}$ to $L_{\text{primary}}$ without global matrix reduction:
- **Inactive neighbor filtering:** If $(x, v) \notin E$ and $W_G(x, v) = \emptyset$, the new 2-path $x \to u \to v$ is the sole wedge on non-edge $(x, v)$ in $G + e$ and contributes $0$ to $\Omega_2(G + e)$ (dually for $y \in \operatorname{succ}_G(v)$).
- **Tetrahedral equivalence:** If $x \in \operatorname{pred}_G(u)$ has $(x, w) \in E$ for some $w \in W$, its new generator $g_x$ satisfies $g_x + g_{uv} \in \operatorname{span}\{\partial_2(x \to u \to w), \partial_2(x \to w \to v)\} \subseteq B$, so $[g_x] = [g_{uv}]$ in $B'/B$ (dually when $(w, y) \in E$).
- **Cross-chord collapse:** For every $x \in P^*_{\text{chord}}$ and $y \in S^*_{\text{chord}}$, $(x \to u \to y) + (x \to v \to y) \in \Omega_2(G)$ has boundary $e_{xu} + e_{uy} + e_{xv} + e_{vy} = g_x + h_y \in B$, so $[g_x] = [h_y]$ in $B'/B$; when both $P^*_{\text{chord}}$ and $S^*_{\text{chord}}$ are nonempty, all $|P^*_{\text{chord}}| + |S^*_{\text{chord}}|$ chord triangles collapse to a single 1D coset modulo $B$.

Because every active local generator carries coefficient $1$ on $e_{uv}$ whereas $B \subseteq \mathbb{F}_2^E$ carries coefficient $0$ on $e_{uv}$, $m^*(G; u, v) = 0 \iff \Delta\beta_1(G, u \to v) = +1$ is an exact characterization. Furthermore, $\operatorname{pred}_G(u)$, $W_G(u, v)$, and $\operatorname{succ}_G(v)$ are pairwise disjoint in $V \setminus \{u, v\}$, implying the universal order bound $\Delta\beta_1 \ge 3 - n$ ($n \ge 3$).

## Census, tightness, and attainment results

| Domain | Planned DAGs | DAGs without shortcuts | Shortcuts checked | Violations ($L_{\text{prim}}$ / $L_{\text{sec}}$) | Exact $L_{\text{primary}} = \Delta\beta_1$ | Exact $L_{\text{secondary}} = \Delta\beta_1$ | Strict lift ($L_{\text{prim}} > L_{\text{sec}}$) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed order $n = 0..2$ | 4 | 4 | 0 | 0 / 0 | — | — | 0 |
| Fixed order $n = 3$ | 8 | 7 | 1 | 0 / 0 | 1 (`100.00%`) | 1 (`100.00%`) | 0 |
| Fixed order $n = 4$ | 64 | 40 | 31 | 0 / 0 | 31 (`100.00%`) | 25 (`80.65%`) | 6 (`19.35%`) |
| Fixed order $n = 5$ | 1,024 | 357 | 1,193 | 0 / 0 | 1,169 (`97.99%`) | 783 (`65.63%`) | 398 (`33.36%`) |
| Fixed order $n = 6$ | 32,768 | 4,824 | 73,095 | 0 / 0 | 68,789 (`94.11%`) | 39,119 (`53.52%`) | 32,204 (`44.06%`) |
| **Exhaustive $n \le 6$ total** | **33,868** | **5,232** | **74,320** | **0 / 0** | **69,990 (`94.17%`)** | **39,928 (`53.72%`)** | **32,608 (`43.88%`)** |
| Order-25 ($p = 0.12$, even seeds) | 64 | 0 | 512 | 0 / 0 | 440 (`85.94%`) | 24 (`4.69%`) | 482 (`94.14%`) |
| Order-25 ($p = 0.55$, odd seeds) | 64 | 0 | 512 | 0 / 0 | 199 (`38.87%`) | 2 (`0.39%`) | 507 (`99.02%`) |
| **Order-25 empirical total** | **128** | **0** | **1,024** | **0 / 0** | **639 (`62.40%`)** | **26 (`2.54%`)** | **989 (`96.58%`)** |

Attainment across all observed values of $\Delta\beta_1$ (`75,344` shortcuts combined):

| Observed $\Delta\beta_1$ | Total cases | $L_{\text{primary}} = \Delta\beta_1$ | $L_{\text{secondary}} = \Delta\beta_1$ | Minimal attainment witness ($n$, $\|E\|$, base edges, shortcut) |
|---:|---:|---:|---:|---|
| `+1` | 3,418 | **3,418 (`100.00%`)** | 2,908 (`85.08%`) | $n=4, \|E\|=3$: `[(0,1),(1,2),(2,3)]` + `(0,3)` ($\beta_1: 0 \to 1$) |
| `0` | 60,791 | **56,792 (`93.42%`)** | 30,185 (`49.65%`) | $n=3, \|E\|=2$: `[(0,1),(1,2)]` + `(0,2)` ($\beta_1: 0 \to 0$) |
| `-1` | 10,762 | **10,068 (`93.55%`)** | 6,581 (`61.15%`) | $n=4, \|E\|=4$: `[(0,1),(0,3),(1,2),(2,3)]` + `(0,2)` ($\beta_1: 1 \to 0$) |
| `-2` | 367 | **347 (`94.55%`)** | 277 (`75.48%`) | $n=5, \|E\|=6$: `[(0,1),(0,3),(0,4),(1,2),(2,3),(2,4)]` + `(0,2)` ($\beta_1: 2 \to 0$) |
| `-3` | 4 | **3 (`75.00%`)** | 2 (`50.00%`) | $n=6, \|E\|=8$: `[(0,1),(0,3),(0,4),(0,5),(1,2),(2,3),(2,4),(2,5)]` + `(0,2)` ($\beta_1: 3 \to 0$) |
| `-4` | 2 | **1 (`50.00%`)** | 1 (`50.00%`) | $n=25, \|E\|=63$ (`seed=104`, $p=0.12$, edge list in `result.json`) + `(10,15)` ($\beta_1: 16 \to 12$) |

Minimal strict-refinement witnesses ($L_{\text{secondary}} < L_{\text{primary}} = \Delta\beta_1$, verified in `result.json` -> `witnesses.minimal_refinement_mechanism_witnesses`):
- **Inactive neighbor ($n = 4, \|E\| = 3$):** `[(0,1),(1,2),(2,3)]` + `(0,2)` ($L_{\text{secondary}} = -1 < L_{\text{primary}} = 0 = \Delta\beta_1$).
- **Tetrahedral wedge-neighbor ($n = 4, \|E\| = 4$):** `[(0,1),(0,2),(1,2),(2,3)]` + `(1,3)` ($0 \in \operatorname{pred}(1)$ has $2 \in W(0,3)$ and $(0,2) \in E$, so $g_0 + g_{13} = \partial_2(0 \to 1 \to 2) \in B$; $L_{\text{secondary}} = -1 < L_{\text{primary}} = 0 = \Delta\beta_1$).
- **Cross-chord collapse ($n = 5, \|E\| = 6$):** `[(0,1),(0,3),(1,2),(1,4),(2,3),(3,4)]` + `(1,3)` ($0 \in P^*_{\text{chord}}$ and $4 \in S^*_{\text{chord}}$ satisfy $g_0 + h_4 = \partial_2((0 \to 1 \to 4) + (0 \to 3 \to 4)) \in B$; $L_{\text{secondary}} = -2 < L_{\text{primary}} = -1 = \Delta\beta_1$).

Every table entry above is read directly from [result.json](result.json):

```sh
uv run python -c "
import json; r = json.load(open('experiments/cloud50/wkg-24-bound/result.json'))
for n, d in r['fixed_order_domain'].items():
    sc = d['shortcuts_checked']; peq = sum(d['primary_equality_hist'].values()); seq = sum(d['secondary_equality_hist'].values())
    print(f'n={n}: dags={d[\"graphs_checked\"]} no_sc={d[\"graphs_without_shortcuts\"]} sc={sc} p_eq={peq} s_eq={seq} lift={d[\"strict_refinements_over_secondary\"]}')
for p, d in r['order25_domain'].items():
    sc = d['shortcuts_checked']; peq = sum(d['primary_equality_hist'].values()); seq = sum(d['secondary_equality_hist'].values())
    print(f'order25 p={p}: dags={d[\"graphs_checked\"]} sc={sc} p_eq={peq} s_eq={seq} lift={d[\"strict_refinements_over_secondary\"]}')
for k, v in r['attainment_by_observed_delta_beta1'].items():
    print(f'delta={k}: cases={v[\"observed_cases\"]} p_eq={v[\"primary_equality_cases\"]} s_eq={v[\"secondary_equality_cases\"]}')"
```

## Reproduction, provenance, and verification gates

- **Pre-outcome commit:** `bf949731ff495544b730017ab386ad2e216f0fe3` ([preregistration.md](preregistration.md) SHA-256 `5c9968d35f9225ceda0d21734dbda799bf5fb18d0e2f8e8c5787b2106385f2a5`, committed with `run.py` and `test_bound.py` before running `run.py`).
- **Environment & budget:** CPython `3.12.13` (stdlib only) on `macOS-27.2.1-arm64`; `3.27 s` wall time (of `7,200 s` cap), `26.7 MiB` (`28,016,640` bytes) peak RSS (of `4 GiB` cap; macOS `RLIMIT_AS` rejection recorded in `memory_guard.error`).
- **Oracle & relabeling parity:** `75,344 / 75,344` post-insertion agreements between `wkg-24`'s chain-matrix `oracle` ($\operatorname{rank}(D) - \operatorname{rank}(F)$) and triangle/diamond `rebuild`+`update`; `706 / 706` random permutation checks on $n \le 6$ and `1,024 / 1,024` reversal relabelings ($i \mapsto 24 - i$) on order-25; all `9` recorded witnesses verified by an independent from-scratch $\Omega_2$ boundary solver. Archived outputs (`cases.jsonl.gz`, `witnesses.json`, `result.json`, test logs) are stored under `.gc/artifacts/mathgraph-oll/host-run/`.

Reproduce from the repository root:

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-24-bound/run.py
uv run python -m unittest discover -s experiments/cloud50/wkg-24-bound -p 'test_*.py' -v
```

Verification gates executed on this branch:
- `python -B -m unittest discover -s experiments/cloud50/wkg-24-bound -p 'test_*.py' -v`: `Ran 5 tests in 0.016s`, `OK`.
- `env -u MATHGRAPH_DATA python -m unittest discover -s tests`: `Ran 247 tests in 7.024s`, `OK (skipped=11, expected failures=3)`.
- `MATHGRAPH_DATA="$PWD/mathgraph-data" python -m pytest -q tests experiments/cloud50/wkg-24-bound/test_bound.py experiments/cloud50/wkg-24/test_homology.py experiments/cloud50/wkg-24/test_shortcut.py`: `372 passed, 3 xfailed in 223.75s` (0 skips).
- Strict zero-skip corpus verification gate (`MATHGRAPH_DATA="$PWD/mathgraph-data" python -m unittest discover -s tests | grep -xE 'OK( \(expected failures=[0-9]+\))?'`): `Ran 274 tests in 216.891s`, `OK (expected failures=3)` (exit 0, 0 skips).
