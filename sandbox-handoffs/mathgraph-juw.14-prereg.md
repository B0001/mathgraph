# mathgraph-juw.14 pre-registration

This is juw.11's horizon test, widened to every replayed project.

**Hypothesis.** Semantic text similarity at an origin snapshot predicts
authored `\uses` edges that appear later than the very next commit, but
within 180 days. Such edges are less likely to be bookkeeping. Pairs whose
first edge arrives in that window should rank above matched pairs that stay
unlinked through it.

**Why it is re-registered.** juw.11 was INCONCLUSIVE. It found 91 matched
positives against a required 100, and sphere-eversion had 9 against a
required 10. One cause was that juw.11 required both endpoints to be
Lean-resolved, which confined it to four projects. This revision drops the
Lean requirement and adds projects. The window is not widened and the gates
are not relaxed. With Lean features absent from most of the new projects,
the primary comparison is text against structure: MT = S+T against M0 = S.
Lean features are reported on the four Lean projects only.

**What had been seen when this was written.**
- All registered outputs of juw.5 through juw.13, including:
  - juw.11's per-project counts of Lean-restricted horizon positives:
    pfr 37, FLT 19, brownian-motion 26 and sphere-eversion 9 (matched);
  - the per-project counts of juw.6 next-commit events;
  - juw.9's held-out next-commit text gains on infinity-cosmos,
    GibbsMeasure, unit-fractions and BonnAnalysis;
  - juw.6's and juw.7's secondary-cohort MT results.
- No horizon positive, control or score has been computed without the Lean
  requirement, for any project.

## Domain

The domain is every project in `results/juw6-events.jsonl` (1,156 events,
digest asserted), using `temporal_cohort.histories` with its pinned tips.
That is 12 projects:
- pfr, carleson, FLT, con-nf, equational_theories and LeanAPAP, from
  r2/clones, or r2/bare as a fallback;
- brownian-motion, sphere-eversion, infinity-cosmos, GibbsMeasure,
  unit-fractions and BonnAnalysis, from r3/fresh-clones.

Projects with no juw.6 events contribute no origins.

## Origins

The origins are the frozen snapshots p of the juw.6 event commits c. p is
the `parent` field of those events, which is `temporal_score.replay`'s
origin, the previous distinct blueprint snapshot. It is not the Git first
parent; juw.13 settled that convention. The harness asserts that the replay
yields this same origin for every event commit. Origins are taken in replay
order. An origin whose 180-day horizon, measured from c's commit time,
passes the pinned tip's commit time is excluded and counted.

Everything "at p" is read at this one commit:
- G_p;
- the statement texts;
- the mention flags, from `temporal_audit.parse_mentions`;
- `Repo.decls(p)`.

## Rows

**Positives.** A pair {a, b} is a positive at origin p if all of these hold:
- both endpoints are uniquely labeled statements of G_p;
- the pair is non-adjacent in G_p and was never adjacent at any earlier
  replayed snapshot;
- the pair is not mention-flagged at p;
- its first authored edge appears in a replayed commit strictly after c, no
  more than 180 days after c's commit time.

Pairs first linked at c itself are excluded, since they were juw.6's
target. Each pair contributes one positive, at the earliest origin where it
qualifies.

**Controls.** For each positive, draw 10 controls at the same origin.
- They are matched in juw.6's strata: distance bin, sorted degree bins and
  comparability.
- They meet the same endpoint, adjacency and mention conditions.
- They have no authored edge at c, nor at any replayed commit up to c's time
  plus 180 days.
- The draw uses `random.Random(20261130)`, with positives in replay order
  and projects in `histories` order.
- A control is used at most once per origin. If a stratum has fewer than 10
  unused controls, all of them are taken. A positive with no control is
  dropped and counted.

**Features.** At p, using juw.6's code unchanged:
- S, from `Origin.features`;
- T = `text_cos`, the cosine of bge-small vectors of title+text, read from
  `mathgraph-data/emb/bge-small-statements.npz` (sha256 `5eb466b4…82476a1`).
  A cache miss is an error. The model is never called.
- L, from `lean_index`, `signature` and `lean_features` over
  `Repo.decls(p)`. A row is **Lean-resolved** if both endpoints resolve.

## Models and evaluation

The models are M0 = S, MT = S+T, ML = S+L and M1 = S+T+L, all with juw.6's
fit settings: L2 logistic regression, λ = 1, training-fold standardization
and Newton's method.

**Evaluation projects** are those with at least 10 matched positives at
origins that still hold at least one control. They are fixed from label
counts alone, before any model is fit.

**Primary test (decides the verdict).**
- Fit leave-one-project-out over the evaluation projects. Each fold trains
  on every row of every other project, including projects outside the
  evaluation set.
- Score each origin by AP\*, the tie-robust expected AP from
  `temporal_audit.expected_ap`.
- Average with origins weighted equally within a project, then projects
  weighted equally.
- Δ = AP\*(MT) − AP\*(M0).
- The interval comes from a 10,000-draw project-cluster bootstrap with
  `random.Random(20261130)`.
- **SURVIVE** if Δ ≥ 0.05 and the lower bound is above 0. **KILL**
  otherwise.
- **INCONCLUSIVE** if any of these holds:
  - fewer than 150 matched positives in the evaluation projects;
  - fewer than 5 evaluation projects;
  - any digest, replay or origin assertion fails;
  - an embedding cache miss;
  - the budget is exhausted.

The 0.05 bar is juw.11's. It is stricter than the 0.03 written in the
bead description.

## Reported without changing the verdict

- Per-project Δ for MT against M0, and the mean Δ with the largest
  evaluation project (by positives) removed.
- **Lean arm.** Restrict to Lean-resolved rows of pfr, FLT,
  brownian-motion and sphere-eversion, refit leave-one-project-out on that
  subset, and report AP\* for M1 and ML, each against M0. Do this only if
  at least 3 of those projects have 10 or more Lean-resolved positives.
- Δ for MT against M0 split by lag: positives first linked within 30 days of
  c, against those linked 30 to 180 days after it, each scored against all
  of its origin's controls.
- A within-origin label-permutation null for MT against M0, with 1,000
  draws and `random.Random(20261130)`.
- Counts per project: origins, excluded origins, positives, dropped
  positives, controls and Lean-resolved positives.

The verdict is empirical evidence about authored-edge prediction on these
12 histories. It is not a proof. Four evaluation projects were already used
in juw.9's next-commit replication, so this is not their first look at text
features. It is their first look at a horizon beyond the next commit.

## Budget and outputs

The budget is 90 minutes of wall time, 8 GB of virtual memory and 2 CPUs,
on the laptop only.

- **Harness.** `mathgraph/discovery/temporal_horizon.py` gains a
  `--cohort text` mode. The juw.11 behaviour stays as `--cohort lean`. The
  harness pins this file's sha256 and refuses to run on a mismatch.
- **Test.** One test, in `tests/test_temporal_horizon.py`, covering the
  evaluation-project rule.
- `results/mathgraph-juw.14.json`: digests, counts, the verdict and every
  reported metric.
- `results/mathgraph-juw.14-rows.jsonl`: every row, written before scoring,
  with its sha256 recorded in the JSON.
- The note `sandbox-handoffs/mathgraph-juw.14.md`.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_horizon \
  --cohort text --data "$PWD/mathgraph-data" --out results/mathgraph-juw.14.json
```
