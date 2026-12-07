# Local lower bound on Δβ₁ of directed-path homology under shortcut insertion (mathgraph-oll)

Protocol for `mathgraph-oll` (`wkg.24` follow-up), frozen at base checkout `bae3bedeb05568e7769617c822b79e670ccaa104` before any `n = 6` or order-25 bound evaluation runs. `experiments/cloud50/wkg-24-bound/run.py` verifies the SHA-256 digest of this file before scoring and aborts if it differs.

## Definitions

All definitions follow `experiments/cloud50/wkg-24/preregistration.md` (`5bf83372...`, committed at `7b164f8` and `wkg-24`):

- Let $G = (V, E)$ be a finite simple directed acyclic graph on $n = |V|$ vertices, and work over $\mathbb{F}_2 = \mathrm{GF}(2)$.
- An allowed 1-path is a directed edge $a \to b \in E$, spanning $\mathcal{A}_1(G) = \mathbb{F}_2^E$, with boundary $\partial_1(a \to b) = b + a \in \mathbb{F}_2^V$.
- An allowed 2-path is a directed wedge $a \to b \to c$ with $(a, b), (b, c) \in E$ ($a, b, c$ pairwise distinct by acyclicity), spanning $\mathcal{A}_2(G)$, with boundary $\partial_2(a \to b \to c) = (b, c) + (a, c) + (a, b) \in \mathbb{F}_2^{V \times V}$.
- $\Omega_2(G) = \{z \in \mathcal{A}_2(G) : \partial_2 z \in \mathcal{A}_1(G)\}$, and the first GLMY directed-path Betti number over $\mathbb{F}_2$ is
  $$\beta_1(G) \;=\; \dim_{\mathbb{F}_2} \ker(\partial_1^G) - \dim_{\mathbb{F}_2} \partial_2\Omega_2(G).$$
- A **transitive shortcut** of $G$ is an ordered pair $e = (u, v) \notin E$ ($u \ne v$) such that $v$ is reachable from $u$ in $G$ ($u \to^+_G v$). By acyclicity of $G$, $G' = (V, E \cup \{e\})$ is also a simple DAG, and we write $\Delta\beta_1(G, e) = \beta_1(G') - \beta_1(G)$.
- For any $(a, c) \in V \times V$, let $W_G(a, c) = \{w \in V : (a, w) \in E \land (w, c) \in E\}$ be the set of 2-path mediators from $a$ to $c$ in $G$, $\operatorname{pred}_G(u) = \{x \in V : (x, u) \in E\}$, and $\operatorname{succ}_G(v) = \{y \in V : (v, y) \in E\}$.

## Frozen bound formulas (one primary, one secondary)

For a DAG $G = (V, E)$ and transitive shortcut $e = (u, v)$, let $W = W_G(u, v)$ and define the active, non-tetrahedral upstream and downstream sets:
$$P^*(G; u, v) \;=\; \Big\{x \in \operatorname{pred}_G(u) \;:\; \big((x, v) \in E \;\lor\; W_G(x, v) \ne \emptyset\big) \;\land\; \big(\forall w \in W,\; (x, w) \notin E\big)\Big\},$$
$$S^*(G; u, v) \;=\; \Big\{y \in \operatorname{succ}_G(v) \;:\; \big((u, y) \in E \;\lor\; W_G(u, y) \ne \emptyset\big) \;\land\; \big(\forall w \in W,\; (w, y) \notin E\big)\Big\}.$$
Partition $P^* = P^*_{\text{chord}} \sqcup P^*_{\text{diam}}$ and $S^* = S^*_{\text{chord}} \sqcup S^*_{\text{diam}}$ by
$$P^*_{\text{chord}} = \{x \in P^* : (x, v) \in E\}, \quad P^*_{\text{diam}} = P^* \setminus P^*_{\text{chord}}, \quad S^*_{\text{chord}} = \{y \in S^* : (u, y) \in E\}, \quad S^*_{\text{diam}} = S^* \setminus S^*_{\text{chord}},$$
and set
$$m^*(G; u, v) \;=\; \mathbf{1}[W \ne \emptyset] \;+\; |P^*_{\text{diam}}| \;+\; |S^*_{\text{diam}}| \;+\; \begin{cases} 1 & \text{if } P^*_{\text{chord}} \ne \emptyset \text{ and } S^*_{\text{chord}} \ne \emptyset, \\ |P^*_{\text{chord}}| + |S^*_{\text{chord}}| & \text{otherwise.} \end{cases}$$

1. **Primary formula (`L_primary`):**
   $$L_{\text{primary}}(G; u, v) \;=\; 1 - m^*(G; u, v) \;\le\; \Delta\beta_1(G, u \to v) \;\le\; 1.$$
2. **Secondary formula (`L_secondary`, the bead's unrefined degree bound):**
   $$L_{\text{secondary}}(G; u, v) \;=\; 1 - \mathbf{1}[W_G(u, v) \ne \emptyset] - |\operatorname{pred}_G(u)| - |\operatorname{succ}_G(v)| \;\le\; \Delta\beta_1(G, u \to v) \;\le\; 1.$$

Note that $|P^*_{\text{diam}}| + |P^*_{\text{chord}}| = |P^*| \le |\operatorname{pred}_G(u)|$ and $|S^*_{\text{diam}}| + |S^*_{\text{chord}}| = |S^*| \le |\operatorname{succ}_G(v)|$, so $L_{\text{secondary}}(G; u, v) \le L_{\text{primary}}(G; u, v)$ holds identically.

## Proof sketch (recorded prior to scoring)

1. **Exact reduction to quotient boundary dimension:** Because $u \to^+_G v$, adding $e = (u, v)$ preserves the number of weak connected components, so $\operatorname{rank}(\partial_1^{G'}) = \operatorname{rank}(\partial_1^G)$ and $\dim \ker(\partial_1^{G'}) = \dim \ker(\partial_1^G) + 1$. Thus $\Delta\beta_1 = 1 - \Delta\operatorname{rank}(\partial_2)$, where $\Delta\operatorname{rank}(\partial_2) = \dim(B' / B) \ge 0$ for $B = \partial_2\Omega_2(G) \subseteq \mathbb{F}_2^E \hookrightarrow \mathbb{F}_2^{E \cup \{e\}}$ and $B' = \partial_2\Omega_2(G')$ (yielding the upper bound $\Delta\beta_1 \le 1$).
2. **Localization of new $\Omega_2$ generators (`wkg.24`):** Grouping 2-paths by ordered endpoints $(a, c)$, forbidden-pair cancellation over $\mathbb{F}_2$ acts independently on each non-edge $(a, c)$. Hence $B$ is spanned by triangle boundaries $e_{ab} + e_{bc} + e_{ac}$ when $(a, c) \in E$ and pairwise wedge sums $e_{ab} + e_{bc} + e_{ab_0} + e_{b_0 c}$ ($b_0 \in W_G(a, c)$) when $(a, c) \notin E$. Inserting $e = (u, v)$ preserves $B \subseteq B'$ and modifies only the three pairwise-disjoint endpoint families $\{(u, v)\}$, $\{(x, v) : x \in \operatorname{pred}_G(u)\}$, and $\{(u, y) : y \in \operatorname{succ}_G(v)\}$:
   - At $(u, v)$: adds $0$ generators modulo $B$ if $W = \emptyset$, and $1$ generator $g_{uv} = e_{uw_0} + e_{w_0 v} + e_{uv}$ ($w_0 \in W$) if $W \ne \emptyset$.
   - At $(x, v)$ ($x \in \operatorname{pred}_G(u)$): adds $g_x = e_{xu} + e_{uv} + e_{xv}$ if $(x, v) \in E$; adds $g_x = e_{xu} + e_{uv} + e_{xw_x} + e_{w_x v}$ ($w_x \in W_G(x, v)$) if $(x, v) \notin E$ and $W_G(x, v) \ne \emptyset$; and adds **$0$ generators** if $(x, v) \notin E$ and $W_G(x, v) = \emptyset$ (since $W_{G'}(x, v) = \{u\}$ is a singleton with absent chord).
   - At $(u, y)$ ($y \in \operatorname{succ}_G(v)$): symmetrically adds $h_y = e_{uv} + e_{vy} + e_{uy}$ if $(u, y) \in E$; $h_y = e_{uv} + e_{vy} + e_{uw_y} + e_{w_y y}$ ($w_y \in W_G(u, y)$) if $(u, y) \notin E$ and $W_G(u, y) \ne \emptyset$; and $0$ otherwise.
3. **Tetrahedral equivalence modulo $B$:** Suppose $x \in \operatorname{pred}_G(u)$ satisfies $(x, w) \in E$ for some $w \in W$. Then $T_1 = \partial_2(x \to u \to w) = e_{xu} + e_{uw} + e_{xw} \in B$, and $g_{uv} \equiv e_{uw} + e_{wv} + e_{uv} \pmod B$. Also $w \in W_G(x, v)$ since $x \to w \to v$. If $(x, v) \in E$, $T_2 = \partial_2(x \to w \to v) = e_{xw} + e_{wv} + e_{xv} \in B$, so $g_x + (e_{uw} + e_{wv} + e_{uv}) = T_1 + T_2 \in B$. If $(x, v) \notin E$, choosing representative $w_x = w \in W_G(x, v)$ gives $g_x + (e_{uw} + e_{wv} + e_{uv}) = T_1 \in B$. In both cases $[g_x] = [g_{uv}]$ in $B'/B$. Dually, if $y \in \operatorname{succ}_G(v)$ satisfies $(w, y) \in E$ for some $w \in W$, then $[h_y] = [g_{uv}]$ in $B'/B$. Thus only $x \in P^*$ and $y \in S^*$ can contribute outside $B + \operatorname{span}\{g_{uv}\}$.
4. **Cross-chord collapse modulo $B$:** For any $x \in P^*_{\text{chord}}$ and $y \in S^*_{\text{chord}}$, acyclicity with $u \to^+_G v$ guarantees $x, u, v, y$ are pairwise distinct (if $x = y$, $v \to y = x \to u$ forms a cycle with $u \to^+_G v$). Hence $x \to u \to y$ and $x \to v \to y$ are two distinct 2-paths in $G$ with endpoints $(x, y)$, so $(x \to u \to y) + (x \to v \to y) \in \Omega_2(G)$ and $e_{xu} + e_{uy} + e_{xv} + e_{vy} \in B$. Since $g_x + h_y = (e_{xu} + e_{uv} + e_{xv}) + (e_{uv} + e_{vy} + e_{uy}) = e_{xu} + e_{uy} + e_{xv} + e_{vy} \in B$, we have $[g_x] = [h_y]$ in $B'/B$ for **all** $x \in P^*_{\text{chord}}$ and **all** $y \in S^*_{\text{chord}}$. When both $P^*_{\text{chord}}$ and $S^*_{\text{chord}}$ are nonempty, $\{[g_x] : x \in P^*_{\text{chord}}\} \cup \{[h_y] : y \in S^*_{\text{chord}}\}$ spans at most a 1-dimensional subspace of $B'/B$. Therefore $\Delta\operatorname{rank}(\partial_2) = \dim(B'/B) \le m^*(G; u, v)$, establishing $\Delta\beta_1 \ge 1 - m^*(G; u, v) = L_{\text{primary}}(G; u, v)$.
5. **Order bound and attainment family:** Because $\operatorname{pred}_G(u)$, $W_G(u, v)$, and $\operatorname{succ}_G(v)$ are pairwise disjoint subsets of $V \setminus \{u, v\}$ whenever $u \to^+_G v$ in a DAG, $\Delta\beta_1 \ge 3 - n$ for all $n \ge 3$. Equality $\Delta\beta_1 = L_{\text{primary}} = L_{\text{secondary}}$ is attained at $+1$ on the 3-path $\{0 \to 1 \to 2 \to 3\} + (0 \to 3)$, at $0$ on $\{0 \to 1 \to 2\} + (0 \to 2)$, and at $-m$ ($m \ge 1$, $n = m + 3$) on $\{0 \to 1 \to 2\} \cup \{0 \to y_j, 2 \to y_j : 1 \le j \le m\} + (0 \to 2)$.

## Verification domain, oracle checks, and decision rule

1. **Exhaustive fixed-topological-order scan for $0 \le n \le 6$:**
   Enumerate all $2^{\binom{n}{2}}$ simple DAGs on $\{0, \dots, n-1\}$ with edge set $E \subseteq \{(i, j) : 0 \le i < j < n\}$ ($1, 1, 2, 8, 64, 1024, 32768$ graphs; $33,868$ DAGs total) and test **every** transitive shortcut $e = (u, v)$ ($v$ reachable from $u$, $(u, v) \notin E$).
2. **Order-25 sampled insertions (`wkg.24` generator):**
   Reuse `experiments/cloud50/wkg-24/run.py`'s `larger_graph(seed)` across `seeds 0..127` ($128$ DAGs of order $25$, consecutive spine $i \to i+1$ plus forward edges in lexicographic order with $p = 0.12$ for even seeds and $p = 0.55$ for odd seeds, sampling $\min(8, |\text{missing}|) = 8$ shortcuts without replacement per DAG: $1,024$ insertions total). Also verify exact invariance of $\beta_1$, $\Delta\beta_1$, $L_{\text{primary}}$, and $L_{\text{secondary}}$ under order reversal $i \mapsto 24 - i$ on all $1,024$ sampled insertions and under random permutations on $1\%$ of $n \le 6$ insertions (`random.Random(20261207)`).
3. **Oracle cross-check:**
   Compute $\beta_1(G)$ and $\beta_1(G + e)$ via `wkg.24`'s chain-matrix `oracle(n, edges)` ($\operatorname{rank}(D) - \operatorname{rank}(F)$) and cross-check every single base and post-insertion value against `wkg.24`'s `rebuild` / `update`. Any oracle or relabeling disagreement renders the run `INCONCLUSIVE`.
4. **Decision rule:**
   - **FALSIFIED:** At least one verified case violates $L_{\text{primary}}(G; u, v) \le \Delta\beta_1(G, u \to v) \le 1$. Report the minimal counterexample ordered by $(n, |E|, \text{sorted}(E), (u, v))$, verified by `oracle`, `rebuild`, and an independent from-scratch $\mathbb{F}_2$ boundary-matrix reduction, plus greedy edge-deletion minimization.
   - **INCONCLUSIVE:** Any prerequisite hash check, census check, oracle cross-check, relabeling check, or budget cap (1 process, 4 GiB peak RSS, 7,200 s wall time) fails, or $n \le 6$ is not completed.
   - **PASS (exhaustive through $n = 6$, empirical on samples):** All $n \le 6$ and order-25 cases complete with zero violations of $L_{\text{primary}} \le \Delta\beta_1 \le 1$, AND equality $L_{\text{primary}}(G; u, v) = \Delta\beta_1(G, u \to v)$ is attained on at least one case at **every** observed value of $\Delta\beta_1$ across the combined domain (also reporting attainment separately on $n \le 6$ and order-25 samples, and reporting `L_secondary` satisfaction, tightness, and attainment alongside). Record minimal attainment witnesses for each observed $\Delta\beta_1$.

## Outputs and reproduction

- `experiments/cloud50/wkg-24-bound/`: `preregistration.md`, `run.py`, `test_bound.py`, `README.md`, `result.json`.
- `$MATHGRAPH_ARTIFACT_DIR`: `cases.jsonl.gz` (summary rows per graph and sampled insertion) and `witnesses.json` (minimal attainment and refinement witnesses, or counterexample if falsified).
- Reproduce from repository root:
  ```sh
  MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-24-bound/run.py
  ```
