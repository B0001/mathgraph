# juw.6: snapshot text and Lean-signature features predict the next authored dependency

**Registered verdict: SURVIVE.** On held-out projects, M1 (structure + text + Lean signatures) beats
M0 (structure only) by **Δ = 0.250** in mean per-commit AP. The project-cluster 95% interval is
**[0.204, 0.328]**. The registered rule needed Δ ≥ 0.05 with a lower bound above 0.
The [protocol](mathgraph-juw.6-scoring-prereg.md) was committed (62884c7) and its digest recorded
in the bead before any feature was computed. The run took 132 s with 0.89 GB peak RSS and no errors.
Every frozen event was replayed and matched, and the Lean-resolved counts matched the cohort audit.

| Held-out project | Commits | Positives / controls | M0 | MT | ML | M1 | Random order* |
|---|---:|---:|---:|---:|---:|---:|---:|
| pfr | 36 | 77 / 743 | 0.230 | 0.407 | 0.420 | 0.451 | 0.255 |
| FLT | 14 | 46 / 453 | 0.180 | 0.416 | 0.452 | 0.545 | 0.209 |
| brownian-motion | 17 | 38 / 372 | 0.174 | 0.312 | 0.371 | 0.372 | 0.257 |
| sphere-eversion | 11 | 15 / 135 | 0.284 | 0.396 | 0.468 | 0.499 | 0.295 |

M1 beats M0 in every held-out project. Within-project intervals that resample commits exclude
zero for pfr, FLT and brownian-motion. sphere-eversion has 11 scored commits, and its interval is
[−0.080, 0.494]. Each signal also helps alone: the mean gain over M0 is +0.166 for MT and +0.211
for ML. On the secondary text cohort (869 events, five projects, no Lean requirement), MT beats
M0 by Δ = 0.197 with interval [0.113, 0.286]. That gain is positive in all five projects.

## Tie artifact (post hoc; does not change the verdict)

The label-permutation null was registered. Labels were shuffled within commits 1,000 times. The
null Δ has median **0.059** and 97.5th percentile 0.117, not 0. The observed 0.250 exceeds all
1,000 draws. The reason was diagnosed after scoring. Matching makes structural features identical
within a commit: the median ratio of distinct S-vectors to rows is 0.55. Tied scores score AP at
the positive rate. Any tie-breaking feature, even pure noise, raises expected AP toward the
random-order value*. *Random order is the expected AP of a uniformly random tie-free ranking of
each commit's rows. It was computed post hoc from `results/juw6-rows.jsonl` with 500 shuffles per
commit. The registered `random_baseline_ap` in the JSON is the positive rate, about 0.10, which
understates the chance level of AP. **The conservative reading:** subtract the null median from
Δ (0.250 − 0.059 ≈ 0.19). Alternatively, compare M1 with random order, which gives a mean gain of
about 0.21. Either reading clears the registered 0.05 margin by a wide factor. M0 sits at or below
random order, so the structural controls add nothing once matching has used them. That is the
design.

## What this does and does not show

- This is empirical evidence on four projects (184 positives) under a frozen protocol. It is not
  a proof. With four clusters the interval is coarse.
- "Lean" means line-scanned declaration heads at the parent commit, not elaborated types.
  `sig_xref` asks whether one signature already names the other's declaration. When it fires,
  blueprint `\uses` is lagging the Lean side, which is a real but partly mechanical signal. The
  scoring run did not attribute the ML gain feature by feature.
- Text features use statement title and body. Those can contain `\ref`s to the other statement.
  That counts as snapshot information, but a mention that later turns into a `\uses` is closer to
  bookkeeping than to discovering a dependency. The size of this effect was not measured.
- The four primary projects were chosen by Lean coverage, not at random.

Follow-up: see the linked bead for a preregistered attribution, a mention audit and a tie-robust
metric.

Outputs: `results/juw6-score.json` (all registered metrics, digests, drops), and
`results/juw6-rows.jsonl` (10,885 rows; sha256 `2bc1c455…`, recorded in the score JSON).

```bash
HF_HUB_OFFLINE=1 uv run --with sentence-transformers==6.3.0 \
  python -m mathgraph.discovery.temporal_score --out results/juw6-score.json
uv run python -m pytest -q tests/test_temporal_score.py tests/test_temporal_cohort.py
```
