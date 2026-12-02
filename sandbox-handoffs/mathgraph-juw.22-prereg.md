# mathgraph-juw.22 Preregistration

Preregistered evaluation of Cross-domain Similarity Local Scaling (CSLS)
hubness correction on dense statement embeddings (`BAAI/bge-small-en-v1.5`)
for full-candidate 1–180 day horizon review queues.

## Mathematical Statement

- **Corpus and Graph Family:** Same frozen blueprint snapshot cohort and
  evaluation origins selected by `temporal_horizon.evaluation_projects` and
  `temporal_horizon.replay_index` across the 7 blueprint projects with at
  least 15 unmentioned horizon positives (`juw.15` cohort).
- **Training Data:** Frozen 4,041 balanced rows in
  `results/mathgraph-juw.14-rows.jsonl` (4 primary projects), fitted via
  leave-one-project-out L2 logistic regression (`lambda = 1.0`, standardized
  features using each fold's training mean/sd). Out-of-cohort projects are
  scored with the full model fitted on all 4 `juw.14` primary projects.
- **Definition of `text_csls`:** For a commit snapshot with sorted statement
  labels $V$ ($n = |V|$) and unit-normalized embeddings $e(u)$ from
  `mathgraph-data/emb/bge-small-statements.npz`, let
  $$\bar{r}_K(u) = \begin{cases} 0 & \text{if } n \le 1, \\ \frac{1}{K} \sum_{x \in \text{TopK}(u)} \cos(u, x) & \text{with } K = \min(10, n - 1), \end{cases}$$
  where $\text{TopK}(u)$ are the $K$ nodes $x \in V \setminus \{u\}$ maximizing
  $\cos(u, x)$. For any distinct pair $\{u, v\}$,
  $$\text{text\_csls}(u, v) = 2 \cos(u, v) - \bar{r}_K(u) - \bar{r}_K(v).$$
- **Candidate Set & Target:** All mention-free unordered node pairs $\{u, v\}$
  in each origin snapshot not linked at origin commit $c$, labeled positive
  iff a directed authored link appears between $u$ and $v$ within $(0, 180]$
  days (`horizon_lag`).
- **Models Compared:**
  - `MT`: `S + text_cos` (exact `juw.15` baseline, 12 features)
  - `MC`: `S + text_csls` (replaces `text_cos` with `text_csls`, 12 features)
  - `MTC`: `S + text_cos + text_csls` (adds `text_csls` alongside `MT`, 13 features)

## Decision Rule

- **Primary Metric:** Project-level mean of origin-averaged full-candidate
  `Recall@50` across the 7 evaluation projects, with 95% project-cluster
  bootstrap confidence intervals (`cluster_ci(..., n=10000, seed=20261124)`).
- **Primary Test:** $\Delta = \text{Recall@50}(\text{MTC}) - \text{Recall@50}(\text{MT})$.
- **SURVIVE:** $\Delta \ge 0.03$ AND lower bound of the 95% project-cluster
  bootstrap CI for $\Delta$ is strictly $> 0$.
- **KILL:** Otherwise, provided all validity gates pass.
- **INCONCLUSIVE:** Fewer than 7 evaluation projects, fewer than 5 projects
  with $\ge 15$ horizon positives, any input digest (`HORIZON_ROWS`,
  `CACHE`, `DIGESTS`) or feature audit failure ($> 10^{-6}$ discrepancy on
  sampled pairs), or budget/memory exhaustion (`3600s` wall clock or `4 GiB`
  RSS guard).

## Secondary Diagnostics (Reported Without Changing Verdict)

- `MC - MT` and `MC - M0` on `Recall@50`, `Recall@20`, `Recall@100`, `MRR`.
- `MTC` vs `MT` on `Recall@20`, `Recall@100`, `Precision@50`, `MRR`, and
  `reviews_per_true_edge` at `k = 50`.
- Stratified subgroup `Recall@50` comparing targets whose average endpoint hub
  score $(\bar{r}_K(u) + \bar{r}_K(v))/2$ is above vs below snapshot median
  (testing whether CSLS penalizes foundational hub theorems).

## Search Bounds and Reproduction

- Seed: `20261124`; Wall budget: `3600s`; Virtual memory cap: `4 GiB`.
- Reproduction command:
  `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run --offline python -m mathgraph.discovery.temporal_csls_queue --data "$MATHGRAPH_DATA" --out results/mathgraph-juw.22.json`
