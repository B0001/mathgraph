# mathgraph-juw.23 Preregistration

Preregistered evaluation of whether scaling the frozen off-the-shelf sentence
encoder from `BAAI/bge-small-en-v1.5` (33M params, 384-d) to
`BAAI/bge-base-en-v1.5` (109M params, 768-d) improves full-candidate 1–180 day
horizon review queues over `MT`.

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
- **Definition of `base_cos`:** For each statement node $u$ with formatted
  text `f"{title} {text}"`, compute the unit-normalized `BAAI/bge-base-en-v1.5`
  embedding $e_{\text{base}}(u) \in \mathbb{R}^{768}$ (`float32`, cached by
  SHA-1 key in `mathgraph-data/emb/bge-base-statements.npz`, encoded offline
  with `local_files_only=True`). Define `base_cos(u, v) = e_base(u) @ e_base(v)`.
- **Candidate Set & Target:** All mention-free unordered node pairs $\{u, v\}$
  in each origin snapshot not linked at origin commit $c$, labeled positive
  iff a directed authored link appears between $u$ and $v$ within $(0, 180]$
  days (`horizon_lag`).
- **Models Compared:**
  - `M0`: `S` (structural baseline, 11 features)
  - `MT`: `S + text_cos` (`bge-small-en-v1.5`, 12 features)
  - `MB`: `S + base_cos` (`bge-base-en-v1.5`, 12 features)
  - `MTB`: `S + text_cos + base_cos` (13 features)

## Decision Rule

- **Primary Metric:** Project-level mean of origin-averaged full-candidate
  `Recall@50` across the 7 evaluation projects, with 95% project-cluster
  bootstrap confidence intervals (`cluster_ci(..., n=10000, seed=20261124)`).
- **Primary Test:** $\Delta = \text{Recall@50}(\text{MB}) - \text{Recall@50}(\text{MT})$
  (equal-capacity comparison of `bge-base` vs `bge-small`).
- **SURVIVE:** $\Delta \ge 0.03$ AND lower bound of the 95% project-cluster
  bootstrap CI for $\Delta$ is strictly $> 0$.
- **KILL:** Otherwise, provided all validity gates pass.
- **INCONCLUSIVE:** Fewer than 7 evaluation projects, fewer than 5 projects
  with $\ge 15$ horizon positives, any input digest (`HORIZON_ROWS`,
  `CACHE`, `DIGESTS`) or feature audit failure ($> 2 \times 10^{-6}$ discrepancy
  on float32 cosine or $> 10^{-12}$ on structural features), or budget/memory
  exhaustion (`3600s` wall clock).

## Secondary Diagnostics (Reported Without Changing Verdict)

- `MTB - MT` (whether combining `bge-small` and `bge-base` helps over `MT`),
  `MB - M0`, and `MT - M0` on `Recall@50` with 95% project-cluster CIs.
- Pooled `Recall@10`, `Recall@50`, `Recall@200`, `Precision@50`, `AP*`, and
  `reviews_per_true_edge@50` across all arms.
- Per-project `Recall@50` for all 7 projects.

## Search Bounds and Reproduction

- Seed: `20261124`; Wall budget: `3600s`.
- Reproduction command:
  `HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --offline --with sentence-transformers python -m mathgraph.discovery.temporal_bge_base_queue --data "$MATHGRAPH_DATA" --out results/mathgraph-juw.23.json`
