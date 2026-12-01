# mathgraph-juw.6 scoring pre-registration

This file fixes the features, the controls, the model and the decision before
any feature value is computed on an event or a control.

**What had been seen when this was written.** The cohort audit
(`sandbox-handoffs/mathgraph-juw.6-cohort.md`, `results/juw6-cohort.json`,
`results/juw6-events.jsonl`): event counts per project, `\lean` coverage,
burstiness by commit and candidate-set sizes. No similarity, signature or
model output has been computed on any blueprint pair. On the PFR alignment
benchmarks, bge-small cosine has been measured to rank statement-to-
declaration alignment. That task is different from this one, and those
results say nothing about predicting dependencies.

## Hypothesis

H. Adding snapshot statement-text similarity and snapshot Lean-signature
features to structural controls improves held-out ranking of the pairs that
the next blueprint commit links for the first time.

The "Lean" features are line-scanned declaration heads (`Repo.decls`). They
are not elaborated types (see the cohort prereg's disclosure). The verdict
applies to that signal only.

## Rows

**Primary cohort.** The projects pfr, FLT, brownian-motion and
sphere-eversion. These are the projects with at least 10 Lean-resolved
events in the Lean-resolved stopped prefix of `results/juw6-cohort.json`.

**Positives.** Rows of `results/juw6-events.jsonl` from those projects with
`lean_resolved = true`. Each event has exactly one origin, its parent
commit p, so overlapping origins do not arise.

**Controls.** Controls are drawn for each event commit c, using the parent
graph G_p. A pair {a, b} is eligible if:

- both a and b are Lean-resolved at p, under the cohort rule;
- a and b are not adjacent in G_p and have never been adjacent earlier in
  the replay;
- {a, b} is not an event at c.

Matching follows juw.5's strata within the commit:

- undirected distance in G_p: 2, 3, or at least 4/disconnected;
- sorted endpoint total-degree bins: 0, 1, 2–3, 4–7, 8 or more;
- directed comparability in G_p.

For each positive, draw 10 controls without replacement from its stratum,
with `random.Random(20261130)`, iterating events in file order. If a stratum
has fewer than 10 unused controls, take all of them. Drop a positive with
no controls, and report how many were dropped. A control may serve as a
control only once per commit. Controls are labeled 0 even if they link at
a later commit, because the outcome is first linkage at c.

**Secondary cohort (reported only).** The text cohort's qualifying
projects: pfr, carleson, FLT, con-nf and equational_theories. It uses all
of their events, with the same matching and with no Lean-resolution
requirement on controls. Only models M0 and M0+T run on it.

Before scoring, the harness writes every row to
`results/juw6-rows.jsonl` with label, stratum and features, and records
that file's sha256 in the result. The label is not a feature.

## Features (fixed; all read from commit p only)

Each feature is computed for the unordered pair, symmetrically.

**S (structural controls)**
- min and max of log1p total degree;
- distance bin, one-hot over the three bins;
- directed comparability;
- log1p of common undirected neighbors;
- Adamic–Adar over undirected neighbors;
- log1p of the directed two-path count, a→x→b plus b→x→a;
- log1p of the shared-parent count, x→a and x→b;
- log1p of the shared-child count, a→x and b→x.

**T (text)**
- Cosine of the bge-small-en-v1.5 (snapshot `5c38ec7c`) normalized
  embeddings of each endpoint's `title + " " + text` at p. The encoder runs
  through `uv run --with sentence-transformers==6.3.0` with
  `HF_HUB_OFFLINE=1`.

**L (Lean signatures)** Let each endpoint's signature be the concatenated
heads of its `\lean` names that resolve in `Repo.decls(p)`.
- Jaccard of the identifier-token sets in the two signatures. Identifier
  tokens match `[A-Za-z_][A-Za-z0-9_.']*`, are split on `.`, and exclude
  binder names of length at most 2 as well as Lean keywords (`theorem`,
  `lemma`, `def`, `by`, `fun`, `Type`, `Prop`, `Sort`, `where`, `instance`,
  `structure`, `class`, `abbrev`).
- Cross-reference: 1 if either signature contains a resolved declaration
  name of the other endpoint (full name or last component), else 0.
- Same Lean module: 1 if the two endpoints share any resolved
  declaration's module, else 0.

## Models (the whole sweep; no tuning)

The four models are M0 = S, MT = S+T, ML = S+L and M1 = S+T+L. Each is an
L2-penalized logistic regression with λ = 1.0 on standardized features,
fit by Newton's method to tolerance 1e-8, in numpy. Standardization uses
training-fold statistics only. There is no other hyperparameter, no
feature selection and no rerun with changed settings.

## Evaluation

Leave-one-project-out: fit on three primary projects and score the fourth.
In the held-out project, compute average precision within each event commit
over that commit's positives and controls. Average the per-commit APs within
the project, so that each commit has equal weight. Bulk commits cannot
dominate this way. Commits whose rows contain only positives or only
controls are skipped and reported.

Δ = mean over the four held-out projects of
(AP(M1) − AP(M0)). The interval comes from 10,000 resamples of the four
projects with replacement, using `random.Random(20261130)`, taking the 2.5th
and 97.5th percentiles. With four clusters, this interval is coarse. A lower
bound above zero effectively requires a positive Δ in nearly every project.

## Decision

The result is INCONCLUSIVE if any of these holds:

- after matching, fewer than four primary projects each keep at least 10
  positives with at least one control;
- those projects together keep fewer than 100 positives;
- an input error occurs;
- the budget is exhausted.

Otherwise the result is SURVIVE if Δ ≥ 0.05 and the lower interval bound
is above 0, and KILL otherwise.

Reported without changing the verdict:
- per-project APs for all four models, and the ΔAP of MT and ML against M0;
- per-project bootstraps clustered by commit;
- the secondary-cohort result for MT versus M0 using the same rule;
- the matched-control baseline AP, which is about 1/11 under random
  ranking;
- a label-permutation null, which shuffles labels within each commit
  1,000 times for M1 versus M0 and reports the null Δ distribution.

## Leak audit (asserted by the harness)

1. Every feature is computed from blobs at p. The harness records each
   row's `parent` and asserts that no read uses c or a later commit.
2. No positive or control pair is adjacent in G_p.
3. The harness never reads `juw6-events.jsonl` fields other than project,
   commit, parent and pair.
4. The fitted model never sees the held-out project's rows. Its
   standardization statistics come from the training folds.

## Budget and outputs

The budget is 60 wall-clock minutes locally, including embedding. Each
project's results are independent. Outputs:

- `results/juw6-score.json`: pins, protocol digests, counts after matching,
  per-fold, per-project and per-commit APs, Δ and its interval, the
  secondary arm, the permutation null and the verdict;
- `results/juw6-rows.jsonl`;
- a research note at `sandbox-handoffs/mathgraph-juw.6.md`.

The harness refuses to run if this file's sha256 differs from the digest
pinned in the code.

```bash
HF_HUB_OFFLINE=1 uv run --with sentence-transformers==6.3.0 \
  python -m mathgraph.discovery.temporal_score --out results/juw6-score.json
```
