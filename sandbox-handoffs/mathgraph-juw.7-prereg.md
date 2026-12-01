# mathgraph-juw.7 pre-registration

Does juw.6's semantic gain survive once the obvious bookkeeping routes are
removed and ties are scored fairly?

**What had been seen when this was written.** All of juw.6's registered
outputs (`results/juw6-score.json`, `sandbox-handoffs/mathgraph-juw.6.md`):
- per-project AP for M0, MT, ML and M1;
- Δ = 0.250 [0.204, 0.328];
- a permutation-null median of 0.059;
- the post-hoc observation that a median of 55% of rows per commit have
  distinct S-vectors;
- a random-order expected AP of 0.21–0.30.

Nobody has computed any feature-level attribution, mention flag or
tie-robust metric on these rows.

**Known parser fact.** `_clean` replaces `\ref`-family macros with the token
`REF`, so `text_cos` never sees the other statement's label string. A
mention can still mean that the authors had already related the pair.

## Frozen inputs

Rows: `results/juw6-rows.jsonl`, with sha256
`2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc`. The
harness asserts the digest. Labels, controls, strata and features are used
as frozen; no control is redrawn. Models, standardization, λ, the Newton fit,
leave-one-project-out folds and the primary projects are as in
`mathgraph-juw.6-scoring-prereg.md`. Only the row filter, the feature sets
and the metric below differ. Mention flags are the one re-derived field.
They come from a replay of each row's parent commit p with the juw.6
reader. The harness asserts that the replay reproduces every frozen row's
pair as two labeled statements of G_p.

## Definitions

**Mention.** A row is mention-flagged if, at p, either of these holds:

- either endpoint's statement block, title and body, has the other
  endpoint's label in `Block.refs`;
- any proof block whose `proof_of` is one endpoint has the other endpoint's
  label in `Block.refs`.

The harness also reports flags for statements only and for proofs only.

**Tie-robust AP (AP\*).** AP\* is the exact expected AP under uniformly
random ordering within each group of tied scores. For a tie group of n
rows holding k positives, the harness counts the P positives and N rows
ranked above the group. The r-th positive's position is the r-th order
statistic X_r of k positions drawn without replacement from 1..n, with
P(X_r = x) = C(x−1, r−1)·C(n−x, k−r)/C(n, k). That positive contributes
E[(P + r)/(N + X_r)]/K, where K is the commit's total number of
positives. Ties are exact float equality of scores. For a pure-noise
model, AP\* equals the random-order expectation.

**Models.** M0 = S and M1 = S + T + L, as in juw.6. M1−x drops the
single feature x from M1.

## Registered verdicts (primary cohort, mention-free rows, AP\*)

Both verdicts refit every model in each leave-one-project-out fold on
mention-free rows only. Each per-commit metric is AP\*, averaged with equal
weight per commit inside a project, then averaged over the four held-out
projects. The interval resamples the four projects 10,000 times with
`random.Random(20261130)` and takes the 2.5th and 97.5th percentiles.

- **V1, the bead's claim.** Δ₁ = AP\*(M1) − AP\*(M0).
- **V2, beyond the Lean cross-reference.** Δ₂ = AP\*(M1−sig_xref) −
  AP\*(M0). When a signature already names the other declaration, that is a
  second bookkeeping route, so V2 removes it.

The rule is the same for each verdict:

- SURVIVE if Δ ≥ 0.05 and the lower bound is above 0. KILL otherwise.
- INCONCLUSIVE if the mention-free primary rows have fewer than 100
  positives, or fewer than four projects with at least 10 positives that
  still have at least one control in their commit, or on any input error or
  replay mismatch, or if the budget is exhausted.

**Interpretation, fixed in advance.**

| V1 | V2 | Reading |
|---|---|---|
| SURVIVE | SURVIVE | The gain exceeds both bookkeeping routes. |
| SURVIVE | KILL | The surviving gain rests on Lean signatures that already reference each other. |
| KILL | — | juw.6's gain is explained by existing `\ref` mentions or tie-breaking. |

## Reported without changing the verdicts

- **Attribution** on mention-free rows under AP\*:
  - Δ for M1−x and for S+x against M0, for each x in {text_cos, sig_jaccard,
    sig_xref, same_module};
  - MT against M0 and ML against M0.
- **Mention counts.** Mention-flag rates for positives and controls in
  each project, for all three flag variants.
- **V1 under AP\* on all rows**, isolating the tie correction from the
  mention filter.
- **Metric check.** A within-commit label-permutation null for V1 under
  AP\* on mention-free rows, with 1,000 draws and `random.Random(20261130)`.
  The metric is called tie-robust only if the null median lies within
  ±0.02. A failed check is reported as a defect of the metric and leaves
  the verdicts in place.
- **Secondary cohort.** MT against M0 under AP\* on mention-free
  secondary rows, using the same rule.

## Budget and outputs

The budget is 30 wall-clock minutes locally. Outputs:
`results/juw7-audit.json` (digests, flag counts, both verdicts, the
attribution table, the null and the secondary arm),
`results/juw7-mentions.jsonl` (one row per frozen row: cohort, commit,
pair, the three flags), and the note `sandbox-handoffs/mathgraph-juw.7.md`.
The harness refuses to run if this file's sha256 differs from the digest
pinned in the code.

```bash
uv run python -m mathgraph.discovery.temporal_audit --out results/juw7-audit.json
```
