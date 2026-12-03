# Preregistration for mathgraph-wkg.50: Cross-project path motifs under leakage-safe ranking

## Provenance and pre-outcome freeze

- **Bead:** `mathgraph-wkg.50`
- **Base checkout SHA:** `eca2294edef26853629c82def8ca8aba77c78a3f`
- **Frozen input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json`, verified against SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`.
- **Pre-outcome state:** Written and committed before running any cross-project path-motif learner or computing any holdout blueprint AP for this protocol. Only the frozen JSON schema, pinned project node/edge counts, and committed repository benchmarks (`ablation_bench.py`, `juw.2`, `wkg.41`) existed beforehand.
- **Enforcement:** `experiments/cloud50/wkg-50/run.py` pins the SHA-256 of this file and aborts before scoring if this file is missing or altered.

## Hypothesis and scope

**Hypothesis:** An isomorphism-invariant, depth-indexed directed path-sequence feature representation learned across five blueprint projects improves missing-edge ranking in the held-out sixth project over both a cross-project `degree_distance` learner and undirected `adamic_adar` when same-graph tuning is forbidden.

**Scope of verdict:** Empirical evidence on the six frozen statement-collapsed blueprint `\uses` DAGs over the 20 fixed 10% edge masks per project (`mathgraph.discovery.ablation_bench`), evaluated over the full acyclic candidate set $A(G_{\text{res}})$ under leave-one-project-out cross-fitting. No claim is made about semantic proof validity.

## Input graphs, candidate sets, and leakage-safe cross-project split

Load the six blueprint DAGs from `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json` in the exact order and pinned sizes of `mathgraph.discovery.ablation_bench.PROJECTS`:
`pfr` (217, 497), `carleson` (178, 220), `FLT` (256, 320), `con-nf` (145, 293), `LeanAPAP` (49, 74), and `equational_theories` (150, 195). Verify each graph is a simple DAG (`prerequisite -> dependent`) matching its pinned `(nodes, edges)` counts.

For each project $p$ and seed $s \in \{0, 1, \dots, 19\}$ (20 masks/project), generate the exact frozen split of `ablation_bench.run_seed`:
1. `edges = sorted(G.edges())`, `N = (len(edges) + 5) // 10`.
2. `rng = random.Random(s)`, `masked = rng.sample(edges, N)`, `order = sorted(G.nodes())`, `rng.shuffle(order)`.
3. Residual DAG $G_{\text{res}}^{(p,s)} = (V_p,\; E_p \setminus \text{set}(\text{masked}))$, keeping all vertices $V_p$.
4. Acyclic candidate universe $A(G_{\text{res}}^{(p,s)}) = \{(u, v) \in V_p \times V_p : u \ne v,\; (u, v) \notin E_{\text{res}}^{(p,s)},\; v \not\to^+_{\text{res}} u\}$, enumerated in `(for u in order: for v in order)` with shared tie-break draw `key[(u, v)] = rng.random()`.

**Leakage-free leave-one-project-out protocol:**
- For each holdout project $p_{\text{test}} \in \{1, \dots, 6\}$, training uses **only** the $5 \times 20 = 100$ masked splits of the five projects $p \ne p_{\text{test}}$. Same-graph tuning, target-project feature scaling, and hyperparameter selection on $p_{\text{test}}$ are strictly forbidden.
- For every split $(p, s)$, feature extraction `extract_features(n, res_edges)` receives **only** $G_{\text{res}}^{(p,s)}$ (`n` and `res_edges`), with zero access to `masked` or candidate labels, and zero state shared across splits.
- Three executable leakage audits verify: (L1) modifying the target label set on a fixed $G_{\text{res}}$ leaves features and scores bit-for-bit identical; (L2) replacing $p_{\text{test}}$'s graph leaves the fitted parameters $(\hat{\mu}^{(-p_{\text{test}})}, \hat{\sigma}^{(-p_{\text{test}})}, \hat{\theta}^{(-p_{\text{test}})})$ bit-for-bit identical; and (L3) scoring seed 0 of $p_{\text{test}}$ in isolation produces bit-for-bit identical scores and AP to scoring all 20 seeds.

## Feature definitions on $G_{\text{res}}$

Let $F \in \{0, 1\}^{|V| \times |V|}$ be the residual adjacency matrix ($F_{ab} = 1 \iff (a \to b) \in E_{\text{res}}$), $d_{\text{out}}(a) = \sum_b F_{ab}$, and $d_{\text{in}}(b) = \sum_a F_{ab}$. Define canonical DAG longest-path coordinates on $G_{\text{res}}$:
- Upstream depth $\ell_+(x) = \max_{(p \to x) \in E_{\text{res}}} (1 + \ell_+(p))$ ($\ell_+(x) = 0$ for sources),
- Downstream height $\ell_-(x) = \max_{(x \to c) \in E_{\text{res}}} (1 + \ell_-(c))$ ($\ell_-(x) = 0$ for sinks),
- $L_{\text{max}} = \max(1,\; \max_{x \in V} \ell_+(x))$, and signed depth gap $\Delta \ell_+(u, v) = \ell_+(v) - \ell_+(u)$.
Let $d_{\text{undir}}(u, v) \in \{1, 2, \dots, \infty\}$ be shortest-path hop distance in the undirected version of $G_{\text{res}}$ (note $d_{\text{undir}}(u, v) \ge 2$ for all $(u, v) \in A(G_{\text{res}})$).

### Baseline feature set: `DEGREE_DISTANCE_FEATURES` (12 features)

For each $(u, v) \in A(G_{\text{res}})$:
1–4. $\ln(1 + d_{\text{out}}(u))$, $\ln(1 + d_{\text{in}}(u))$, $\ln(1 + d_{\text{in}}(v))$, $\ln(1 + d_{\text{out}}(v))$.
5–8. $\ell_+(u)/L_{\text{max}}$, $\ell_+(v)/L_{\text{max}}$, $\ell_-(u)/L_{\text{max}}$, $\ell_-(v)/L_{\text{max}}$.
9. Residual reachability $\mathbf{1}[u \to^+_{\text{res}} v]$.
10–12. Undirected hop-distance indicators $\mathbf{1}[d_{\text{undir}}(u, v) = 2]$, $\mathbf{1}[d_{\text{undir}}(u, v) = 3]$, $\mathbf{1}[d_{\text{undir}}(u, v) = 4]$.

### Depth-indexed path-sequence grammar: `PATH_MOTIF_FEATURES` (12 baseline + 22 motif = 34 features)

Every simple (vertex-distinct) oriented walk of length $k \in \{2, 3\}$ from $u$ to $v$ ($u \ne v$) in $G_{\text{res}}$ follows a word $w \in \{F, B\}^k$ ($F$: forward edge, $B$: backward edge). On $A(G_{\text{res}})$, `BB` and `BBB` vanish by acyclicity, leaving **10 active path-sequence words**:
- Length 2: $C_{\text{FF}} = F^2$, $C_{\text{BF}} = F^\top F - \operatorname{diag}(d_{\text{in}})$, $C_{\text{FB}} = F F^\top - \operatorname{diag}(d_{\text{out}})$ (with zeroed diagonals).
- Length 3 (exact 4-distinct-vertex counts on any DAG):
  - $C_{\text{FFF}} = F^3$,
  - $\widetilde{C}_{\text{FBF}} = F F^\top F - \operatorname{diag}(d_{\text{out}}) F - F \operatorname{diag}(d_{\text{in}}) + F$, $\quad C_{\text{FBF}} = \widetilde{C}_{\text{FBF}} - \operatorname{diag}(\operatorname{diag}(\widetilde{C}_{\text{FBF}}))$, $\quad C_{\text{BFB}} = C_{\text{FBF}}^\top$,
  - $\widetilde{C}_{\text{BFF}} = F^\top F^2 - \operatorname{diag}(d_{\text{in}}) F$, $\quad C_{\text{BFF}} = \widetilde{C}_{\text{BFF}} - \operatorname{diag}(\operatorname{diag}(\widetilde{C}_{\text{BFF}}))$, $\quad C_{\text{BBF}} = C_{\text{BFF}}^\top$,
  - $\widetilde{C}_{\text{FFB}} = F^2 F^\top - F \operatorname{diag}(d_{\text{out}})$, $\quad C_{\text{FFB}} = \widetilde{C}_{\text{FFB}} - \operatorname{diag}(\operatorname{diag}(\widetilde{C}_{\text{FFB}}))$, $\quad C_{\text{FBB}} = C_{\text{FFB}}^\top$.

Include:
13–22. Log simple-walk counts $\ln(1 + C_w(u, v))$ for $w \in \{\text{FF}, \text{BF}, \text{FB}, \text{FFF}, \text{FBF}, \text{BFB}, \text{BFF}, \text{FFB}, \text{BBF}, \text{FBB}\}$.
23–28. Hub-discounted path couplings:
  - $R_{\text{BF}}(u, v) = \sum_{x: x \to u, x \to v} d_{\text{out}}(x)^{-1}$ ($u \ne v$),
  - $R_{\text{FB}}(u, v) = \sum_{x: u \to x, v \to x} d_{\text{in}}(x)^{-1}$ ($u \ne v$),
  - $R_{\text{FF}}(u, v) = \sum_{x: u \to x \to v} (d_{\text{in}}(x) d_{\text{out}}(x))^{-1}$,
  - Using normalized step matrix $T_{ab} = F_{ab} / \sqrt{d_{\text{out}}(a) d_{\text{in}}(b)}$ and exact 4-vertex analogs $T_{\text{FBF}}, T_{\text{BFB}}, T_{\text{BFF}}, T_{\text{FFB}}, T_{\text{BBF}}, T_{\text{FBB}}$ (replacing $F$ by $T$, $d_{\text{out}}$ by $\operatorname{diag}(T T^\top)$, $d_{\text{in}}$ by $\operatorname{diag}(T^\top T)$, and $+F$ in FBF by $+T^{\circ 3}$): $\ln(1 + R_{\text{BF}})$, $\ln(1 + R_{\text{FB}})$, $\ln(1 + R_{\text{FF}})$, $\ln(1 + T_{\text{FBF}})$, $\ln(1 + T_{\text{BFF}} + T_{\text{FFB}})$, and $\ln(1 + T_{\text{BFB}} + T_{\text{BBF}} + T_{\text{FBB}})$.
29–34. Depth-indexed path-count interactions: let $S_{\text{peer}} = \ln(1 + R_{\text{BF}} + R_{\text{FB}} + T_{\text{FBF}} + T_{\text{BFF}} + T_{\text{FFB}})$ and $S_{\text{chain}} = \ln(1 + C_{\text{FF}} + C_{\text{FFF}})$. Include:
  - $\mathbf{1}[\Delta \ell_+(u, v) \in \{0, 1\}] \cdot S_{\text{peer}}(u, v)$,
  - $\mathbf{1}[\Delta \ell_+(u, v) \ge 2] \cdot S_{\text{peer}}(u, v)$,
  - $\mathbf{1}[\ell_+(v) = 0 \wedge \ell_+(u) \ge 1] \cdot S_{\text{peer}}(u, v)$,
  - $\mathbf{1}[\Delta \ell_+(u, v) = 2] \cdot S_{\text{chain}}(u, v)$,
  - $\mathbf{1}[\Delta \ell_+(u, v) \ge 3] \cdot S_{\text{chain}}(u, v)$,
  - Multi-path diamond indicator $\mathbf{1}[C_{\text{FF}}(u, v) + C_{\text{FFF}}(u, v) \ge 2]$.

## Fixed cross-project learner and baselines

Both learned models (`cross_project_path_motif` on all 34 features, and `cross_project_degree_distance` on the first 12 features) use the exact same deterministic learner with zero hyperparameter search:
1. Over the $B = 100$ training splits of the 5 non-target projects, assign every positive candidate in split $b$ weight $w_i = \frac{1}{2 B N_{+,b}}$ and every negative candidate weight $w_i = \frac{1}{2 B N_{-,b}}$, giving exact equal project weight ($1/5$ per training project) and class balance ($1/2$ positive, $1/2$ negative).
2. Standardize each feature $j \in \{1, \dots, D\}$ using the weighted training mean $\mu_j = \sum w_i X_{ij}$ and weighted standard deviation $\sigma_j = \sqrt{\sum w_i (X_{ij} - \mu_j)^2}$ ($\tilde{X}_{ij} = (X_{ij} - \mu_j)/\sigma_j$ if $\sigma_j > 10^{-12}$ else $0$), and prepend an unpenalized intercept column of ones.
3. Minimize $\mathcal{L}(\theta) = \sum_i w_i [\ln(1 + e^{\eta_i}) - y_i \eta_i] + \frac{\lambda}{2}\sum_{j=1}^D \theta_j^2$ with fixed ridge penalty $\lambda = 10^{-2}$ from $\theta^{(0)} = \mathbf{0}$ using damped Newton-Raphson (at most 35 Newton steps, at most 25 Armijo step-halving trials per step, stopping when $\|\nabla \mathcal{L}(\theta)\|_\infty < 10^{-8}$; require final $\|\nabla \mathcal{L}(\theta)\|_\infty < 10^{-6}$). Score held-out candidates by linear log-odds $\eta = \tilde{X}_{\text{aug}} \hat{\theta}$.

Compare against:
- `cross_project_degree_distance`: exact 12-feature cross-project model above,
- `adamic_adar`: exact undirected Adamic-Adar from `ablation_bench.neighbour_scores`,
- Secondary descriptive baselines: `common_neighbours`, `preferential_attachment`, and `random`.

## Metric, decision rule, witnesses, and bounds

- **Primary metric:** Exact tie-aware non-interpolated Average Precision (`tie_aware_ap`, McSherry & Najork 2008 expected AP over uniform tie permutations, grouping scores rounded to $10^{-12}$) over the full acyclic set $A(G_{\text{res}}^{(p,s)})$. Seeded tie-broken AP and `Recall@2N` (`ablation_bench`) are reported alongside as secondary metrics.
- **Holdout support rule:** For each holdout project $p \in \{1, \dots, 6\}$, compute the paired median AP lifts across its 20 masks:
  $$\Delta_{\text{AA}}(p) = \operatorname{median}_{s \in \{0,\dots,19\}}\big(\operatorname{AP}_{\text{path\_motif}}(p, s) - \operatorname{AP}_{\text{adamic\_adar}}(p, s)\big),$$
  $$\Delta_{\text{deg\_dist}}(p) = \operatorname{median}_{s \in \{0,\dots,19\}}\big(\operatorname{AP}_{\text{path\_motif}}(p, s) - \operatorname{AP}_{\text{degree\_distance}}(p, s)\big).$$
  Holdout $p$ supports the hypothesis iff **both** $\Delta_{\text{AA}}(p) > 0.05$ **and** $\Delta_{\text{deg\_dist}}(p) > 0.05$.
- **Verdict:**
  - `INCONCLUSIVE` if any input/preregistration digest check, DAG/count check, optimizer convergence requirement, relabeling check, leakage audit, or resource cap fails, or if any of the 120 `(project, seed)` evaluations is skipped.
  - `PASS` if all prerequisites and audits pass and at least **4** of the 6 holdout projects support the hypothesis.
  - `FAIL` if all prerequisites and audits pass and fewer than 4 holdout projects support the hypothesis.
- **Oracle, relabeling, and failing witness:**
  - `test_oracle.py` exhaustively checks all 543 labeled 4-vertex DAGs (verifying all 10 walk-word counts `FF..FBB`, weighted variants, and DAG depths against brute-force simple-walk enumeration), checks all 120 $S_5$ vertex relabelings on an asymmetric 5-vertex DAG, checks `tie_aware_ap` over 7,533 rankings, checks exact `ablation_bench` split/Recall@2N parity, and checks the three leakage-invariance properties (L1–L3).
  - `run.py` runs L1–L3 and a deterministic vertex-relabeling equivariance check on seed 0 of every holdout project.
  - Save the worst-lift `(project, seed)` split. If any `(project, seed)` has negative lift ($\operatorname{AP}_{\text{path\_motif}} < \max(\operatorname{AP}_{\text{adamic\_adar}}, \operatorname{AP}_{\text{degree\_distance}})$), select the smallest by $(\|V\|, \|E\|, s, p)$ and greedily delete vertices in one canonical pass (retaining a valid DAG with $\ge 1$ masked positive, $\ge 1$ negative in $A$, and strictly negative AP lift under the frozen holdout models) as a minimized counterexample witness.
- **Resource bounds:** Single process, 1,500-second wall-clock timer, best-effort 4 GiB `RLIMIT_AS` (recording `address_space_limit_error` on macOS without failing) plus hard 4 GiB checks on `tracemalloc` peak and RSS, zero retries.
