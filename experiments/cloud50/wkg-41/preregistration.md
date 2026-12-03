# Preregistration for mathgraph-wkg.41: Spectral edge ablation with strict reachability-matched controls

## Provenance and pre-outcome freeze

- **Bead:** `mathgraph-wkg.41`
- **Base checkout SHA:** `403d6e0623cdd241caba6ed1746a1d77c76459c4`
- **Frozen input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json`, verified against SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`.
- **What was inspected before writing this protocol:** Only the frozen input JSON schema, project node and edge counts, and the existing committed code/notes in `mathgraph/discovery/ablation_bench.py`, `mathgraph/discovery/gap_detector.py`, and `sandbox-handoffs/mathgraph-juw.2-prereg.md`. No diffusion operator, reachability-matched control set, or blueprint AP score had been computed.
- **Enforcement:** `experiments/cloud50/wkg-41/run.py` pins the SHA-256 digest of this file and refuses to score if this file is missing or modified.

## Mathematical hypothesis and scope

**Hypothesis:** On statement-collapsed mathematical blueprint dependency DAGs (`prerequisite -> dependent`), a standardized stratum-conditioned **directed diffusion residual** computed strictly on the unmasked residual DAG $G_{\text{res}}$ improves masked dependency retrieval over undirected Adamic-Adar (`adamic_adar`) when candidate pairs are matched on residual reachability and endpoint degrees.

**Scope of verdict:** Empirical evidence over the six frozen blueprint snapshots under the 20-seed 10% edge-masking protocol and 1:5 strict reachability-and-degree-matched case-control design specified below. No claim is made about semantic proof validity or unauthored dependencies.

## Input graphs and frozen edge splits

Load the six projects from `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json` in the exact order and pinned sizes of `mathgraph.discovery.ablation_bench.PROJECTS`:

| Project | Nodes $\|V\|$ | Edges $\|E\|$ | Masked per seed $N = (\|E\| + 5) // 10$ |
|---|---:|---:|---:|
| `pfr` | 217 | 497 | 50 |
| `carleson` | 178 | 220 | 22 |
| `FLT` | 256 | 320 | 32 |
| `con-nf` | 145 | 293 | 29 |
| `LeanAPAP` | 49 | 74 | 7 |
| `equational_theories` | 150 | 195 | 20 |

Each project graph $G = (V, E)$ is verified to match $(\|V\|, \|E\|)$, contain no self-loops or duplicate edges, and be a directed acyclic graph (DAG). Each project is scored separately.

For each project $p$ and each seed $s \in \{0, 1, \dots, 19\}$ (20 seeds), freeze the edge split and candidate enumeration identically to `mathgraph.discovery.ablation_bench.run_seed`:

1. Let `edges = sorted(G.edges())` and `N = (len(edges) + 5) // 10`.
2. Initialize `rng = random.Random(s)`, draw `masked = rng.sample(edges, N)`, set `order = sorted(G.nodes())`, and call `rng.shuffle(order)`.
3. Form $G_{\text{res}} = (V, E_{\text{res}})$ with vertex set $V$ and residual edge set $E_{\text{res}} = E \setminus \text{set}(\text{masked})$. Isolated vertices remain in $V$.
4. Define the acyclic candidate universe
   $$A = \{(u, v) \in V \times V : u \ne v,\; (u, v) \notin E_{\text{res}},\; v \not\to^+_{\text{res}} u\},$$
   enumerated in nested `order` (`for u in order: for v in order`), drawing one tie-break key `key[(u, v)] = rng.random()` per candidate in $A$.

All scoring functions receive **only** $G_{\text{res}}$ and have zero access to `masked` or candidate labels.

## Strict reachability-and-degree-matched controls

Partition $A$ on $G_{\text{res}}$ by binary residual reachability $r_{\text{res}}(x, y) = \mathbf{1}[x \to^+_{\text{res}} y] \in \{0, 1\}$ into $A_0$ (incomparable acyclic pairs) and $A_1$ (transitively reachable nonedges of path length $\ge 2$ in $G_{\text{res}}$). Every masked edge $e \in E_{\text{masked}}$ belongs to $A_{r_{\text{res}}(e)}$. Define the true-nonedge control pool in stratum $r \in \{0, 1\}$ as $\text{Neg}_r = A_r \setminus E_{\text{masked}}$.

For any ordered pair $(a, b) \in A$, define its four-component residual degree vector
$$\mathbf{d}_{\text{res}}(a, b) = \big(d_{\text{out}}^{\text{res}}(a),\; d_{\text{in}}^{\text{res}}(a),\; d_{\text{in}}^{\text{res}}(b),\; d_{\text{out}}^{\text{res}}(b)\big)$$
and log-L1 degree distance
$$\delta\big((u, v), (x, y)\big) = \sum_{i=1}^{4} \big|\ln(1 + d_i(u, v)) - \ln(1 + d_i(x, y))\big|.$$

Fix the control ratio at $M = 5$ distinct nonedges per positive, sampled **without replacement** within the exact same reachability stratum $r$:

1. Order positives deterministically via `pos_order = sorted(masked, key=lambda e: key[e])`.
2. In each stratum $r \in \{0, 1\}$, let $P_r = [e \in \text{pos\_order} : r_{\text{res}}(e) = r]$ and $K_r = \min(|P_r|,\; |\text{Neg}_r| // M)$. Keep the first $K_r$ positives in $P_r$ as evaluable in stratum $r$; any remaining $|P_r| - K_r$ positives are recorded under `unmatched_positives`.
3. Across rounds $m = 1, \dots, M$, iterate $e \in \text{evaluable\_positives}$ in `pos_order` and assign the unused control $(x, y) \in \text{Neg}_{r_{\text{res}}(e)}$ minimizing $(\text{round}(\delta(e, (x, y)), 12),\; \text{key}[(x, y)])$.
4. Pool all evaluable positives and their $M$ matched controls into $C_{\text{matched}}(p, s)$ of size $(1 + M) \cdot |\text{evaluable\_positives}(p, s)|$. By construction, $P(y = 1 \mid r = 0) = P(y = 1 \mid r = 1) = \frac{1}{6}$ whenever both strata are nonempty, removing binary reachability as a direct label predictor.

## Primary scorer: Directed Diffusion Residual (`directed_diffusion_residual`)

Fix parameters $\alpha = 0.5$, $\lambda_{\text{chain}} = 0.25$, and $\eta = 0.5$ before any run. On $G_{\text{res}} = (V, E_{\text{res}})$:

1. **Normalized directed transition operator** $T \in \mathbb{R}^{|V| \times |V|}$:
   $$T_{ab} = \begin{cases} \big(d_{\text{out}}^{\text{res}}(a)\, d_{\text{in}}^{\text{res}}(b)\big)^{-1/2} & \text{if } (a \to b) \in E_{\text{res}}, \\ 0 & \text{otherwise.} \end{cases}$$
   Because $G_{\text{res}}$ is a finite DAG, $T$ is nilpotent with $\|T\|_2 \le 1$. Compute the exact DAG resolvent $V_{\text{dn}} = (I - \alpha T)^{-1} = \sum_{k=0}^{|V|-1} \alpha^k T^k$ by reverse-topological dynamic programming, and set $H = V_{\text{dn}} - I$.
2. **Non-backtracking directed motif kernels**:
   - $D_{\text{in,sq}} = \operatorname{diag}(T^\top T)$, $\quad B_{\text{fork}} = T^\top T - D_{\text{in,sq}}$ (distinct-child shared prerequisites),
   - $D_{\text{out,sq}} = \operatorname{diag}(T T^\top)$, $\quad B_{\text{coll}} = T T^\top - D_{\text{out,sq}}$ (distinct-parent shared dependents),
   - $\widetilde{B}_{\text{bifan}} = T T^\top T - D_{\text{out,sq}} T - T D_{\text{in,sq}} + T^{\circ 3}$, $\quad B_{\text{bifan}} = \widetilde{B}_{\text{bifan}} - \operatorname{diag}(\widetilde{B}_{\text{bifan}})$ (exact 4-vertex non-backtracking directed bi-fans $a \to z \leftarrow w \to b$ with $a, b, w, z$ pairwise distinct).
3. **Multi-step directed diffusion couplings**:
   - Symmetric 2-hop peer kernel: $M_{\text{sym}} = B_{\text{fork}} + B_{\text{coll}}$.
   - Asymmetric $\ge 3$-hop role-aligned kernel: $M_{\text{asym}} = B_{\text{fork}} H + H B_{\text{coll}} + V_{\text{dn}} B_{\text{bifan}} V_{\text{dn}}$.
   - Self-dual multi-path diamond kernel (supported iff $\ge 2$ distinct directed paths connect $u$ to $v$ in $G_{\text{res}}$):
     $$\Delta_{\text{out}} = (T V_{\text{dn}})^{\circ 2} - (T^{\circ 2})(V_{\text{dn}}^{\circ 2}), \qquad \Delta_{\text{in}} = (V_{\text{dn}} T)^{\circ 2} - (V_{\text{dn}}^{\circ 2})(T^{\circ 2}), \qquad K_{\text{mult}} = \frac{1}{2}\big(V_{\text{dn}} \Delta_{\text{out}} + \Delta_{\text{in}} V_{\text{dn}}\big).$$
   - Attenuated forward path kernel: $K_{\text{chain}} = T H = \alpha^{-1}(H - \alpha T)$.
   - Nonnegative forward coupling: $W_+ = M_{\text{sym}} + M_{\text{asym}} + K_{\text{mult}} + \lambda_{\text{chain}} K_{\text{chain}} \ge 0$, and signed directed coupling $W = W_+ - \eta M_{\text{asym}}^\top$.
4. **Stratum-conditioned log-degree regression residual and RMS standardization** (computed over all pairs in $A_r$ on $G_{\text{res}}$ without label access, directly removing the exact reachability and four-degree covariates used in control matching):
   Fix ridge shrinkage $\tau_{\text{ridge}} = 10.0$. For each $r \in \{0, 1\}$ with $|A_r| > 0$, form over $(u, v) \in A_r$ the target vector $y = [W_{uv}]$ (mean $\bar{y}_r$, centered $y_c = y - \bar{y}_r$) and covariate matrix $X = [\ln(1 + d_{\text{out}}^{\text{res}}(u)),\; \ln(1 + d_{\text{in}}^{\text{res}}(u)),\; \ln(1 + d_{\text{in}}^{\text{res}}(v)),\; \ln(1 + d_{\text{out}}^{\text{res}}(v))] \in \mathbb{R}^{|A_r| \times 4}$ (column-centered $X_c = X - \bar{X}_r$). Solve
   $$\hat{\beta}_r = \big(X_c^\top X_c + \tau_{\text{ridge}} I_4\big)^{-1} X_c^\top y_c, \qquad R^{(r)} = y_c - X_c \hat{\beta}_r,$$
   so $\sum_{(u,v) \in A_r} R^{(r)}(u, v) = 0$ identically on every nonempty stratum. Standardize by stratum RMS $\sigma_r = \sqrt{\frac{1}{|A_r|} \sum_{(u,v) \in A_r} R^{(r)}(u, v)^2}$:
   $$Z_{\text{diff}}(u, v) = \begin{cases} R^{(r)}(u, v) / \sigma_r & \text{if } \sigma_r > 10^{-12}, \\ 0.0 & \text{otherwise.} \end{cases}$$

## Baseline and secondary reference methods

- **Primary baseline (`adamic_adar`):** Exact undirected Adamic-Adar on $G_{\text{res}}$ from `mathgraph.discovery.ablation_bench.neighbour_scores`:
  $$\operatorname{AA}(u, v) = \sum_{w \in N_{\text{undir}}(u) \cap N_{\text{undir}}(v)} \frac{1}{\ln |N_{\text{undir}}(w)|}, \qquad N_{\text{undir}}(x) = \operatorname{pred}_{\text{res}}(x) \cup \operatorname{succ}_{\text{res}}(x).$$
- **Secondary descriptive methods (not used in the decision rule):** `common_neighbours`, `preferential_attachment`, `raw_diffusion` ($W_{uv} = (W_+)_{uv} - \eta (M_{\text{asym}})_{vu}$ without marginal subtraction or stratum standardization), and `random` (constant score 0). Also report full-candidate-set $A$ metrics (`AP` and `Recall@2N` as in `ablation_bench.py`) alongside $C_{\text{matched}}$ to compare the matched control design with the unstratified setup.

## Metric, decision rule, witnesses, and bounds

- **Primary metric:** Exact tie-aware non-interpolated Average Precision (`tie_aware_ap`, McSherry & Najork 2008 expected AP over uniform tie permutations, grouping scores rounded to $10^{-12}$ to prevent floating-point representation artifacts) evaluated on $C_{\text{matched}}(p, s)$. Seeded tie-broken AP using `key[(u, v)]` is reported alongside as a secondary diagnostic.
- **Project evaluability gate:** Flag a project `status = "INCONCLUSIVE"` if $\min_{s \in \{0,\dots,19\}} |\text{evaluable\_positives}(p, s)| < 20$ (note `LeanAPAP` has $N = 7 < 20$ masked edges per seed by definition of the frozen 10% split). Otherwise mark `status = "EVALUABLE"`.
- **Project support criterion:** An `"EVALUABLE"` project $p$ supports the hypothesis iff its paired mean AP gain over the 20 seeds satisfies
  $$\Delta \operatorname{AP}_p = \frac{1}{20}\sum_{s=0}^{19} \Big(\operatorname{AP}_{\text{diffusion}}(p, s) - \operatorname{AP}_{\text{adamic\_adar}}(p, s)\Big) \ge 0.05.$$
- **Overall verdict:**
  - `INCONCLUSIVE` if any prerequisite check, SHA-256 verification, relabeling check, or resource budget fails, any seed is skipped, or fewer than 4 projects have `status == "EVALUABLE"`.
  - `PASS` if at least 4 `"EVALUABLE"` projects satisfy $\Delta \operatorname{AP}_p \ge 0.05$ with zero shortfall or errors.
  - `FAIL` if at least 4 projects are `"EVALUABLE"` with zero shortfall or errors, and fewer than 4 satisfy $\Delta \operatorname{AP}_p \ge 0.05$.
- **Oracle, relabeling, and witness requirements:**
  - `test_oracle.py` exhaustively checks all 543 labeled 4-vertex DAGs (resolvent identity, exact multi-path support of $K_{\text{mult}}$, non-backtracking motif formulas, zero-mean stratum residuals), tests chain-vs-diamond separation, verifies exact equivariance over all $5! = 120$ vertex permutations on a 5-vertex DAG, and verifies `tie_aware_ap` against brute-force permutation averages on all 5-item label/score vectors.
  - `run.py` additionally checks deterministic random vertex relabeling equivariance on seed 0 of all 6 blueprint graphs.
  - Save the worst paired-lift `(project, seed)` instance in `result.json`. If any seed across the 6 projects exhibits negative paired lift ($\operatorname{AP}_{\text{diffusion}} < \operatorname{AP}_{\text{adamic\_adar}}$), take the smallest such `(project, seed)` by $(\|V\|, \|E\|, s)$ and greedily minimize it by single-pass vertex deletion (trying vertices in canonical order, keeping a valid DAG with $\ge 1$ masked positive, $\ge M$ stratum-matched controls per positive, and strictly negative paired AP lift) as a compact failing witness.
- **Resource bounds:** Single serial process, hard wall-clock deadline of 1,500 seconds (`SIGALRM` timer), 4 GiB memory ceiling (`RLIMIT_AS` on Linux plus RSS and `tracemalloc` verification on all platforms), no retries or parameter tuning.
