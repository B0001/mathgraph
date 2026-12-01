# mathgraph-juw.15 horizon review queue on full candidate sets

**SURVIVE.** On full mention-free candidate sets across the seven `juw.14`
evaluation projects, adding `text_cos` (`MT = S + T`) raised mean per-project
`Recall@50` by **+0.0806** over structure alone (`M0 = S`), with a 95%
project-cluster bootstrap interval of **[0.0208, 0.1651]**. This clears the
registered `>= 0.05` gain and positive lower-bound thresholds. All 7 evaluation
projects had at least 21 scored positives (`392` total positives across `80`
scored origins), clearing the `>= 150` positives and `>= 5` projects gates.

Every frozen `juw.14` row in the evaluation projects (`3,921` rows) passed
both scalar and vectorized feature audits with zero failures (`text_cos` within
`2e-6`, `S` features within `1e-12`). The run completed in `296.11` seconds on
macOS (`peak_rss_kib = 345800704` bytes on macOS `ru_maxrss`).

| Project | Origins | Positives | Median cands | Max cands | Random R@50 | M0 R@50 | MT R@50 | dR@50 | MT P@50 | MT reviews/edge@50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | 16 | 113 | 2,608.5 | 21,955 | 0.0859 | 0.0698 | 0.0940 | +0.0243 | 0.0157 | 70.7 |
| `carleson` | 8 | 32 | 14,018.5 | 16,197 | 0.0037 | 0.2125 | 0.2542 | +0.0417 | 0.0150 | 66.7 |
| `FLT` | 12 | 54 | 8,120.0 | 34,118 | 0.0818 | 0.0718 | 0.1812 | +0.1093 | 0.0133 | 75.0 |
| `con-nf` | 8 | 23 | 466.5 | 2,801 | 0.1357 | 0.4219 | 0.4531 | +0.0312 | 0.0225 | 44.4 |
| `leanprover-community/sphere-eversion` | 8 | 21 | 1,602.5 | 2,735 | 0.0312 | 0.2125 | 0.1917 | -0.0208 | 0.0125 | 80.0 |
| `RemyDegenne/brownian-motion` | 24 | 113 | 45,470.0 | 141,546 | 0.0056 | 0.0104 | 0.0833 | +0.0729 | 0.0042 | 240.0 |
| `emilyriehl/infinity-cosmos` | 4 | 36 | 1,777.0 | 2,424 | 0.0308 | 0.1752 | 0.4812 | +0.3059 | 0.0550 | 18.2 |

## Pooled and secondary metrics

| Metric | Random | M0 (S) | MT (S+T) |
|---|---:|---:|---:|
| `Recall@10` | 0.0119 | 0.0167 | 0.0486 |
| `Recall@50` | 0.0497 | 0.1213 | 0.1849 |
| `Recall@200` | 0.1179 | 0.2428 | 0.3026 |
| `Precision@10` | — | 0.0094 | 0.0247 |
| `Precision@50` | — | 0.0063 | 0.0141 |
| `Precision@200` | — | 0.0059 | 0.0074 |
| `AP*` | — | 0.0159 | 0.0349 |
| `reviews_per_true_edge@50` | — | 167.8 | 72.3 |

Pooled across all 80 origins (`median_candidates = 6,306.5`, `max_candidates = 141,546`).
By lag (removing other-lag positives from each origin's candidate pool):
- **0–30 days** (`62` origins, `297` positives): `dR@50 = +0.1028` (pooled `M0 = 0.0990`, `MT = 0.1757`).
- **30–180 days** (`33` origins, `95` positives): `dR@50 = +0.0964` (pooled `M0 = 0.1232`, `MT = 0.2040`).

## Caveats

- Gain is uneven across the 7 clusters: `emilyriehl/infinity-cosmos` (`+0.3059`
  over 4 origins) contributes heavily to the unweighted mean, while
  `leanprover-community/sphere-eversion` is `-0.0208` and `pfr` is `+0.0243`.
- Absolute precision at top-50 over full candidate sets remains low (`1.41%`
  pooled, ~72 candidate reviews per true edge vs ~168 for `M0`), so `MT` is
  a review queue rather than an automated assertion layer.
- Evidence is empirical over the named historical snapshots and does not
  constitute a proof.

## Reproduction and verification

Run from checkout `a8237f68459a3b0e03138a8dc7e6467443da172f` (plus working-tree
files) with staged `$MATHGRAPH_DATA`:

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --offline python -m mathgraph.discovery.temporal_horizon_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.15.json
```

- Harness: [temporal_horizon_queue.py](../mathgraph/discovery/temporal_horizon_queue.py)
  (SHA-256 `f2ffbc1126eff75bc2620cf0054b199eaca70ca5209d2f8a681dbc4b2d770826`)
- Preregistration: [mathgraph-juw.15-prereg.md](mathgraph-juw.15-prereg.md)
  (SHA-256 `b5218179792891bee65ceb229d1ce5e63b485a9722f9be683c3176efd4a711fb`)
- Full output JSON: [mathgraph-juw.15.json](../results/mathgraph-juw.15.json)
- `uv run --offline --with pytest python -m pytest -q tests/test_temporal_horizon_queue.py`: `3 passed in 0.11s`.
- `env -u MATHGRAPH_DATA uv run --offline --with pytest python -m pytest -q tests`: `319 passed, 3 xfailed in 246.69s`.
- `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --offline python -m unittest discover -s tests`: `Ran 267 tests in 237.682s — OK (expected failures=3)` (zero skips).
