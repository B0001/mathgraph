# mathgraph-juw.13 pre-registration

This is juw.10's full-candidate review-queue test, re-registered with one
change: the parent commit p is the frozen blueprint snapshot.

**Hypothesis.** On the full candidate set, M1 = S+T+L surfaces the next
commit's authored `\uses` edges better than structure alone (M0 = S).

**Why it is re-registered.** juw.10 read "parent p" as the Git first parent
`c^1`. The frozen juw.6 rows define `parent` as the origin snapshot from
`temporal_score.replay`, which is the previous distinct blueprint snapshot.
At every event commit, the blueprint `.tex` blobs are identical at the two
commits, but the Lean files can differ. Six of the 1,879 frozen primary rows
fail the frozen-feature check at the Git first parent:
- five pfr rows, because of `PFR/entropy_basic.lean`;
- one brownian-motion row, which loses Lean resolution.

All 1,879 rows reproduce at the frozen snapshot. That check failure made
juw.10 INCONCLUSIVE.

**What had been seen when this was written.** Everything in
`results/mathgraph-juw.10.json` and `sandbox-handoffs/mathgraph-juw.10.md`.
That includes juw.10's provisional numbers, which were scored with Lean
features at the Git first parent:
- 152 positives in 68 commits;
- ΔR@50 = +0.180, 95% interval [0.149, 0.211];
- M0 R@50 = 0.103 and M1 R@50 = 0.292.

The eligible positive sets were identical at the two parent choices. To keep
this a fixed-parameter rerun after those numbers were seen, nothing except
the parent definition changes. The domain, candidate rule, models, training
rows, metric, k, thresholds, seed and budget are all juw.10's.

## Definition change

For an event commit c, **p is the frozen snapshot**. It is the `origin`
yielded by `temporal_score.replay` for c, which equals the `parent` field of
c's events in `results/juw6-events.jsonl`. The harness asserts that equality.

Everything evaluated "at p" uses this commit and nothing else:
- the blueprint graph G_p;
- `Repo.decls(p)` and the Lean signatures;
- Lean resolution;
- the mention flags from `temporal_audit.parse_mentions`;
- the candidate set and all features.

The Git first parent is not read, except in the reported comparison below.

## Unchanged from juw.10

- **Domain.** juw.7's primary cohort: pfr, FLT, brownian-motion and
  sphere-eversion. Use their Lean-resolved, mention-free events from
  `juw6-events` and `juw7-mentions`. Histories come from r2/bare for pfr and
  FLT, and from r3/fresh-clones otherwise.
- **Candidates.** At each event commit c, the candidates are all unordered
  pairs {a, b} that meet every condition below:
  - both are uniquely labeled statements of G_p;
  - both are Lean-resolved at p;
  - they are non-adjacent in G_p and were never adjacent earlier;
  - the pair is not mention-flagged at p.

  c's eligible events are the positives, and every other candidate is a
  negative. There is no subsampling.
- **Models.** M0 = S and M1 = S+T+L, with juw.6's features at p.
  - Fit leave-one-project-out on the frozen, mention-free juw.6 primary rows,
    which is juw.7's V1 training set.
  - Standardize with training-fold statistics.
  - Settings: λ = 1, RATIO = 10, SEED = 20261130.
  - Assert that features recomputed at p for every frozen matched row
    reproduce the frozen values. Every one of the 1,879 rows must pass.
- **Metric and decision.**
  - For each commit, R@50 is the fraction of its positives ranked in the top
    50 of all its candidates. Ties are broken by expected value, as in AP\*.
  - Δ = mean over the four held-out projects of R@50(M1) − R@50(M0), with
    commits weighted equally within a project.
  - The interval comes from 10,000 project-cluster bootstrap draws with
    `Random(SEED)`.
  - **SURVIVE** if Δ ≥ 0.05 and the lower bound is above 0. **KILL**
    otherwise.
  - **INCONCLUSIVE** if any of these holds:
    - fewer than 100 positives are scored;
    - any check or digest fails;
    - the embedding cache misses;
    - the budget runs out.
- **Text features.** `Encoder(cache=mathgraph-data/emb/bge-small-statements.npz)`,
  with sha256 `5eb466b4…82476a1`. A cache miss is an error. The model is
  never called.
- **Frozen inputs, with digests asserted:**
  - `results/juw6-events.jsonl` (`be245482…901f43`);
  - `results/juw6-rows.jsonl` (`2bc1c455…095bcc`);
  - `results/juw7-mentions.jsonl` (`a4733173…73b0a5`).
- **Budget.** 60 minutes of wall time, 8 GB of virtual memory and 2 CPUs,
  on the laptop.

## Reported without changing the verdict

- P@k and R@k for k in {10, 50, 200}.
- Full-set AP\*.
- The random baselines `k/|candidates|` and `min(k, |candidates|)/|candidates|`.
- The median and maximum candidate counts.
- Reviews per true edge at k = 50.
- Per-project ΔR@50.
- **Parent sensitivity.** ΔR@50 recomputed with Lean features at the Git
  first parent, as juw.10 scored it, alongside the number of commits whose
  Lean files differ between the two parents.

## Outputs

- **Harness.** `mathgraph/discovery/temporal_queue.py`, with a
  `--parent {snapshot,git}` option. `snapshot` is the registered run.
  - The harness pins this file's sha256 and refuses to run if it differs.
  - The juw.10 pins stay in place for `--parent git`.
- **Test.** One test in `tests/test_temporal_queue.py`. It checks that
  snapshot mode reads Lean signatures and mention flags at the origin
  commit.
- `results/mathgraph-juw.13.json`.
- The note `sandbox-handoffs/mathgraph-juw.13.md`.

The verdict is empirical evidence about authored-edge prediction on the
named histories. It is not a proof.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_queue \
  --parent snapshot --data "$PWD/mathgraph-data" --out results/mathgraph-juw.13.json
```
