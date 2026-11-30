# mathgraph-2xr pre-registration: does retrieval geometry forecast the formalization frontier?

Written before any outcome count or score was computed. When this text was
written, the only numbers known were the bead's estimates ("about 43% of
positives already had their declaration" under the old label; "LeanAPAP and
FLT have about 12-15 genuine events") and the published mathgraph-8c3
results (`results/replay.json`), which use a different unit (tag-addition
events). Code: `mathgraph/frontier.py`. Test: `tests/test_frontier.py`.
Numbers: `results/frontier.json`. Handoff: `sandbox-handoffs/mathgraph-frontier.md`.
Any later change is listed in the handoff under "Deviations after
registration". This file stays as written.

## Hypothesis

When a blueprint node is not formalized yet, the bge top-1 cosine between its
statement and the project's existing Lean declarations (f_cos) predicts
whether its eventual declaration appears within the next 90 days. This holds
beyond the leanblueprint "ready to formalize" signal (f_dag) and the Archon
effort heuristic (character count plus unproven dependencies). The idea: a
close neighbour means the infrastructure already exists.

## Data (read-only)

- **Clones.** The six r2 clones in `mathgraph-data/r2/clones/`, read through
  git objects only. No checkout and no write. HEADs:
  - FLT 0198058
  - LeanAPAP fb5cb9c
  - carleson f7487cc
  - con-nf edbce7e
  - equational_theories dbc9a2b
  - pfr 1ef23c3
- **Mathlib names.** The rows of `mathgraph-data/artifacts/idx_mathlib`. Its
  PMI table is used for the lexical ranker, as in 8c3.
- **Encoder.** `BAAI/bge-small-en-v1.5`, CPU, `HF_HUB_OFFLINE=1`.
  - Embeddings are cached by text hash in `build/frontier/` (`replay.Encoder`).
  - The query is the bge prefix plus `title. text`, as in 8c3.
  - A declaration is `name. head`, as in 8c3.

## History and the declaration set F

- **The walk.** Each project's first-parent history, oldest first, with
  `--diff-merges=first-parent --no-renames --root --raw`. A commit's time is
  its committer timestamp.
- **Scanning.** Every `.lean` blob that enters the tree, outside `.lake/` and
  `lake-packages/`, is scanned with leanscan as in 8c3. The prefix up to
  `_root_.` is cut.
- **F(c)** is the set of names declared in some `.lean` blob of the tree at
  commit c.
- **Entries.** A name *enters* at commit c if it is in F(c) and not in F at
  c's first parent. Its entry times are those commits' timestamps.
- **Exits.** A commit's exits are the names in F(parent) \ F(c).

## Snapshots

- **Grid.** One snapshot per project at 00:00 UTC on the first of every
  month, from 2022-01-01 through 2026-11-01.
- **Snapshot commit.** The last first-parent commit with timestamp ≤ t.
  Months before the project's first commit are skipped. So are months whose
  snapshot has no labelled statement node.
- **Right-censoring.** A snapshot is used only if t + 90 days ≤ the
  timestamp of the project's HEAD commit. The last 90 days are censored.

## Nodes

- **What a node is.** A blueprint node at snapshot t is a theorem/definition
  block, parsed by `latex.parse` per `.tex` file under `blueprint/`, as in 8c3.
  It must have a `\label`. Unlabelled blocks are skipped, because they cannot
  be followed through history. If a label occurs twice, its first block wins,
  in path order.
- **Tags.** The node's tags at t are its `\lean{...}` names.
- **Eventual tags G(node, t).** The union of the node's tags at every grid
  snapshot after t, and at HEAD. Names that do not fully match leanscan's
  identifier pattern are dropped from G. Taking the union lets a later rename
  of the tag still resolve to the declaration's earlier name.

## Risk set and strata (each untagged node at each used snapshot)

Each row is (project, label, t). It is classified by the first rule that
applies:

1. `tagged`: the node has a `\lean` tag at t. Out of scope, not counted as
   a row.
2. `mathlib`: the node carries `\mathlibok` at t, or G contains a mathlib
   name. Excluded.
3. `already_formalized` (the tag-lag stratum): some g ∈ G is in F(t).
   Excluded from the risk set. Its counts, and how many of these nodes are
   tagged within 90 days, are reported separately.
4. `rename`: some g ∈ G enters in (t, t+90d], and the commit of the earliest
   such entry also exits a name with the same last component as g. This is a
   likely rename or namespace move, not a new formalization. Excluded and
   counted.
5. **At risk.** Every other row. Label y = 1 if some g ∈ G enters in
   (t, t+90d], and y = 0 otherwise. Never-tagged nodes (G empty) are at-risk
   rows with y = 0.

A **genuine event** is an at-risk node with at least one y = 1 row. The gate
counts these, distinct (project, label), not rows. A node contributes up to
three positive rows: the monthly snapshots in the 90 days before its entry.

## Features (at t, for at-risk rows)

- **f_cos.** The maximum over the pool of the cosine between the node query
  and the declaration embedding.
  - The pool is F(t) as `replay.Repo.decls`, minus every name in G, and minus
    every declaration whose last name component equals that of some g ∈ G
    (the name matches).
  - Tagged declarations stay in the pool.
  - An empty pool gives f_cos = 0.
- **f_lex.** The lexical ranker's coverage confidence of its top-1 over the
  same pool. This is `replay.lexical_aligner` plus the `replay.lex_answer`
  rule. An abstention is 0.
- **f_dag.** Among the node's resolvable `\uses` parents (the `\uses` of the
  statement block and of the proof blocks attached to it, resolved against
  the labels at t), the share whose statement block carries `\leanok` or
  `\mathlibok`. A node with no resolvable parent has f_dag = 1, the
  leanblueprint "ready" convention.
- **effort.** The Archon heuristic as two columns:
  - log(1 + characters of the cleaned statement text plus the attached proof
    texts);
  - the number of resolvable parents without `\leanok`/`\mathlibok`.
- **log n_cand.** log(1 + pool size).
- **age.** Months since the label's first grid snapshot. Projects that start
  before 2022 are left-truncated.
- **Fixed effects.** One-hot project×month indicators (the project-month FE).

## Models

- **Fitting.** L2-penalised logistic regression, fitted by Newton's method
  (numpy, `frontier.fit_logistic`).
  - λ = 1.0 on the sum of squared weights; the intercept is unpenalised.
  - Continuous columns are standardised on the training fold.
- **Named models.**
  - **base**: f_dag, effort (2 columns), log n_cand, age, plus FE.
  - **full**: base plus f_cos.
  - **cos-only**: f_cos alone, with no FE.
  - **Secondary (not gated)**: base + f_lex, and full + f_lex.
- **LOPO.** For each project, the model is fitted on the other five and
  predicts the held-out one. The held-out project's own FE columns do not
  exist in training, so they contribute 0. The FE absorb period hazard in
  training; they cannot transfer.
- **Pooled LOPO AUROC.** The Mann-Whitney AUROC, ties counted ½, of the
  concatenated out-of-fold predictions over all at-risk rows.

## Intervals

- **Fixed predictions.** Bootstraps resample the out-of-fold predictions.
  Models are not refitted inside replicates. B = 2000, seed 20261130,
  percentile 95% intervals.
- **Project-clustered (primary, gates the kill test).** Resample the six
  projects with replacement. A replicate lacking both classes is skipped and
  counted.
- **Node-cluster (secondary, reported).** Resample (project, label) clusters
  with replacement, stratified by project.

## Gate and kill test

Order of operations:

1. **Count first (`frontier count`).** Build the risk set, the labels and the
   strata, and print the counts only. No feature association is looked at.
   **INCONCLUSIVE** if fewer than 250 genuine events remain. Scoring is still
   run and reported, but the verdict is INCONCLUSIVE.
2. **Then score (`frontier score`).** Let gain = pooled LOPO AUROC(full) −
   AUROC(base). **KILL** if any of these holds:
   - gain < 0.03;
   - gain's project-clustered bootstrap 95% interval includes 0 (lower bound
     ≤ 0);
   - the cos-only model's pooled LOPO AUROC < 0.65.
3. **Otherwise SURVIVE.**

## Reported, not gated

- The node-cluster interval for gain and for each model's AUROC.
- Per-project AUROC of each model, descriptive only. LeanAPAP and FLT have
  few events.
- The raw f_cos AUROC.
- **Sensitivities:**
  - the risk set restricted to nodes with non-empty G (ever tagged);
  - the stricter rename filter (drop a positive if its entering commit exits
    any name);
  - only one row per node, its first at-risk snapshot.
- The stratum counts: tagged, mathlib, already formalized, rename, at risk,
  and positives in rows and in nodes, overall and by project and year.

## Known risks

- **Squash merges.** Many entries land on one first-parent commit. Clustering
  by node does not absorb this; clustering by project does.
- **Short-name renames.** Renames that change the last name component get
  past the rename filter and count as positives.
- **Never-tagged nodes.** Some of them were formalized without a tag. They
  appear as y = 0, which biases every AUROC toward 0.5.
- **Scanner misses.** Declarations leanscan cannot see (macro-made ones, some
  `mutual` blocks) never enter.
- **equational_theories.** Its generated files hold thousands of lemmas.
  That inflates n_cand and f_cos, and the project FE and LOPO carry it.
