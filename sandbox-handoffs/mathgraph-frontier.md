# mathgraph-2xr handoff: formalization-frontier forecaster

- **Files.** Code: `mathgraph/frontier.py`, which imports `replay.py` and
  `latex.py` read-only; no shared module was edited. Test:
  `tests/test_frontier.py`. Numbers: `results/frontier.json`.
- **Pre-registration.** `sandbox-handoffs/mathgraph-frontier-prereg.md`,
  sha256 `035537f5b9aa799f843ddcf37ec453efd798018ec7d54bb980a418b950be90ec`.
- **Status.** The count phase is done and the gate passes. **Scoring has not
  run, so there is no verdict yet.**

## Status in one paragraph

The pre-registration was written first, before any outcome was counted. The
risk set was then built and counted on the six r2 clones.

- **The gate passes, narrowly.** 254 genuine not-yet events, against the
  registered minimum of 250.
- **Scoring is blocked in this sandbox.**
  - The local HF cache has bge-small's (and bge-base's) config and tokenizer,
    but `model.safetensors` is a dangling symlink.
  - huggingface.co, hf-mirror, GCS and ModelScope are all 403 or unreachable
    through the proxy.
  - f_cos therefore cannot be computed here, and the kill test has not been
    evaluated. `results/frontier.json` carries `"verdict": "PENDING"`.
- **The scoring path itself has run.** A random stand-in encoder ran it end
  to end on the real risk set, writing to `build/` only and printing no
  metric:
  - features for 7,873 rows in about 60 s, f_lex included;
  - 65,895 distinct texts for bge to embed;
  - LOPO plus 20 bootstrap replicates in 2 s.

## Process notes

- **The pre-registration is not committed.** The session instruction said
  not to commit, so it sits in the working tree. Its sha256 was recorded at
  02:31 UTC on 2026-11-30, before the first `frontier count` run, and the
  file is unchanged since.
- **Commit before scoring.** Whoever runs scoring should commit the
  pre-registration first, as the acceptance criteria require.

## Counts (registered count phase; no feature looked at)

At-risk totals:

| | value |
|---|---|
| at-risk rows | 7,873 |
| positive rows | 487 |
| distinct nodes | 912 |
| project-snapshots | 181 |
| genuine events (distinct nodes with y = 1) | **254** |
| gate (≥ 250) | pass |
| median days from snapshot to entry, over positive rows | 28.1 |

Rows outside the risk set:

| | value |
|---|---|
| `tagged` (out of scope) | 20,266 |
| `already_formalized` (tag-lag stratum) | 78 rows, 38 nodes; 49 rows tagged within 90 days |
| `mathlib` | 46 |
| `rename` | 11 |

By project:

| project | snapshots | nodes | at-risk rows | pos rows | events | tagged | tag-lag | mathlib | rename |
|---|---|---|---|---|---|---|---|---|---|
| FLT | 33 | 140 | 2405 | 9 | 5 | 3600 | 0 | 32 | 2 |
| LeanAPAP | 41 | 37 | 460 | 34 | 15 | 1318 | 4 | 0 | 3 |
| carleson | 14 | 422 | 849 | 347 | 155 | 4190 | 29 | 14 | 1 |
| con-nf | 38 | 177 | 2406 | 38 | 38 | 1924 | 21 | 0 | 5 |
| equational_theories | 23 | 99 | 1552 | 37 | 19 | 2907 | 5 | 0 | 0 |
| pfr | 32 | 37 | 201 | 22 | 22 | 6327 | 19 | 0 | 0 |

By year, as events / positive rows / rows:

| 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| 3 / 3 / 162 | 15 / 32 / 276 | 221 / 386 / 2094 | 38 / 66 / 3396 | 0 / 0 / 1945 |

## What the counts already show (descriptive; read before trusting any score)

1. **The repaired label removes almost all tag-lag.** Only 38 nodes are in
   the "already formalized" stratum. In these blueprints, a node is usually
   created already carrying its planned `\lean` name, so it never shows up
   untagged at a monthly snapshot. That is why 20,266 node-months are
   `tagged`. The 43% tag-lag of the old label was an artefact of tag events.
   With node-months it barely exists.

2. **The negatives are mostly nodes that are never tagged.**
   - Ever-tagged nodes give 729 at-risk rows, 487 of them positive.
   - The other 7,144 at-risk rows are roadmap nodes that are still untagged
     at HEAD, and every one of them has y = 0.
   - So the pooled AUROC will largely measure "will this node ever be
     formalized in-project" rather than "when".
   - The registered `ever_tagged` sensitivity isolates the "when" question.
     It has 729 rows in 48 project-snapshots, and its intervals will be wide.

3. **Events are concentrated.**
   - carleson has 155 of the 254 events (61%), in 14 snapshots.
   - FLT has only 5, not the bead's estimate of about 12-15. FLT names nodes
     up front, giving 3,600 tagged node-months.
   - With carleson held out, LOPO trains on 99 events. The pooled AUROC will
     be dominated by the carleson fold.
   - The project-clustered bootstrap, over six clusters, will be wide. It
     may make the "CI excludes 0" criterion hard to pass even with a real
     effect.

4. **Many events are statement stubs.** The largest entry commits are
   chapter-stating commits:
   - carleson "State lemmas in chapter 7": 27 events;
   - a carleson merge: 26;
   - pfr "Add more stubs and spellings": 10;
   - carleson "State remaining results in chapter 11": 7.

   These fit the registered outcome, the first appearance of the
   declaration, usually with `sorry`. But they are planning events, not
   proofs. 92 distinct commits carry the 254 events.

5. **The strict rename filter is far from conservative.** 305 of 487
   positive rows enter through a commit that also removes some declaration.
   The chapter-stating commits also tidy up. As registered, this
   sensitivity would drop most of carleson.

## Running the scoring phase (on the Mac)

Steps:

1. Commit `sandbox-handoffs/mathgraph-frontier-prereg.md`, if not done yet.
2. Run:

   ```bash
   cd <main checkout>
   HF_HUB_OFFLINE=1 MATHGRAPH_DATA=$PWD/mathgraph-data nice -n 19 \
     uv run --with sentence-transformers python -m mathgraph.frontier score
   ```

Notes on the run:

- **Inputs.** It reads `mathgraph-data/r2/clones` and
  `mathgraph-data/artifacts/idx_mathlib` read-only.
- **Outputs.** It writes `results/frontier.json` (counts, models, gain with
  project and node bootstraps, sensitivities, `kill_test.verdict`) and
  `build/frontier/{emb_cache.npz,rows.pkl}`.
- **Encoder.** `replay.Encoder` uses MPS if available. For strict
  "CPU at nice 19", run with `PYTORCH_ENABLE_MPS_FALLBACK=0` and an MPS-less
  torch, or accept MPS. The pre-registration says CPU.
- **Expected time.** About 25 s for the history walk (measured here with a warm git cache), about 1 min for features
  (CPU here), plus embedding 65,895 texts, plus about 2 minutes of
  bootstraps. Well under the 1-2 h budget.
- **After it finishes.** Fill the Results section below. The verdict is
  `kill_test.verdict` (KILL / SURVIVE). It would read INCONCLUSIVE only if
  the count fell below 250.

## Results

**Verdict: KILL.** All three registered kill criteria fire
(`results/frontier.json`, `kill_test`).

Scored on the Mac on 2026-11-30, after the prereg was committed unchanged
(`0b1a9f5`, sha256 `035537f5…90ec`). Encoder bge-small, forced to CPU as
registered: `torch.backends.mps.is_available` was patched to False at launch,
and `replay.py` is unedited. Risk set: 7,873 at-risk rows, 487 positive rows,
254 genuine events (gate: 250).

| Model (pooled LOPO AUROC) | point | project-boot 95% CI | node-boot 95% CI |
|---|---|---|---|
| base (no f_cos) | 0.736 | [0.609, 0.911] | [0.708, 0.764] |
| full (base + f_cos) | 0.710 | [0.578, 0.920] | [0.680, 0.739] |
| cos_only | 0.164 | [0.090, 0.613] | [0.135, 0.197] |

- **Retrieval geometry adds nothing.** Adding f_cos *lowers* pooled AUROC by
  0.026, and the project-clustered interval includes 0.
- **cos_only is below 0.5.** On this risk set, a high top-1 cosine marks nodes
  that are *less* likely to get their declaration within 90 days. This fits the
  count-phase warning: most negatives are nodes that are never tagged.
- **Sensitivity analyses agree.** The f_cos gain is negative in all three:
  ever-tagged nodes only −0.030, strict renames −0.023, first row per node −0.011.
  Every project-clustered interval includes 0.

## Deviations after registration

- **The count-only run writes a PENDING verdict.** In `results/frontier.json`
  it records `kill_test.verdict = "PENDING"`. This is reporting only; no rule
  changed.
- **The pre-registration is in the working tree, not on main.** The reason
  is the session's no-commit instruction (see "Process notes").

## Validation

- `uv run --with pytest python -m pytest -q tests` gives 147 passed, 24
  skipped, including 12 new tests in `tests/test_frontier.py`.
- **What the new tests cover**, on a synthetic dated history:
  - entries and exits, with a file move that is neither;
  - every stratum (tagged, mathlib, tag-lag, rename, at risk);
  - the 90-day label boundary and right-censoring;
  - f_dag through proof `\uses` and `\mathlibok`;
  - exclusion of gold and name matches from the pool;
  - AUROC against `replay.auroc`;
  - the logistic/LOPO fit;
  - every kill rule.
- **Running pytest from the repo root.** In this sandbox, a bare
  `python -m pytest -q` from the repo root also collects 13 test files under
  `mathgraph-data/r2/corpora/EconCSLib/`, which fail to import. That is
  unrelated to this bead. On the Mac, `mathgraph-data` sits outside the tree.

## Open questions

1. **Gate the "when" question?** Should the `ever_tagged` stratum get its own
   pre-registered gate? The pooled test is mostly "ever vs never".
2. **Report stub vs proof outcomes?** That means `sorry` at entry versus
   `\leanok` proof. Carleson's chapter-stating commits make the declaration
   appear long before the mathematics is formalized.
