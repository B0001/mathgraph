# mathgraph-juw.19 proof-text horizon review queue on full candidate sets

**KILL.** On full mention-free candidate sets across the seven `juw.14` evaluation
projects (`80` origins, `392` positives, `median = 6,306.5`, `max = 141,546`
candidates), adding `juw.17`'s proof-to-statement TF-IDF similarity and proof
count (`MTP = S + text_cos + proof_x + has_proof`) changed mean per-project
`Recall@50` by **+0.0074** over `MT = S + text_cos`, with a 95% project-cluster
bootstrap interval of **[−0.0327, +0.0536]**. This fails both the `>= 0.03`
gain threshold and the positive lower-bound requirement.

All `392` positives had `77.6%` (`304/392`) proof coverage (`>= 40%` gate), all
`7` projects had `>= 21` positives (`>= 5` projects / `>= 150` positives gates),
and all `3,921` frozen and `3,921` vectorized feature audits passed with zero
failures (`elapsed_seconds = 384.46`).

| Project | Origins | Positives | Positive proof cov | MT R@50 | MTP R@50 | MTP-has_proof R@50 | MTP−MT dR@50 | (MTP−has_proof)−MT dR@50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | 16 | 113 | 93.8% | 0.0940 | 0.0836 | 0.0774 | -0.0104 | -0.0167 |
| `carleson` | 8 | 32 | 78.1% | 0.2542 | 0.3792 | 0.2542 | +0.1250 | +0.0000 |
| `FLT` | 12 | 54 | 90.7% | 0.1812 | 0.2228 | 0.1431 | +0.0417 | -0.0380 |
| `con-nf` | 8 | 23 | 39.1% | 0.4531 | 0.4531 | 0.4531 | +0.0000 | +0.0000 |
| `leanprover-community/sphere-eversion` | 8 | 21 | 81.0% | 0.1917 | 0.1917 | 0.1292 | +0.0000 | -0.0625 |
| `RemyDegenne/brownian-motion` | 24 | 113 | 69.9% | 0.0833 | 0.0625 | 0.0417 | -0.0208 | -0.0417 |
| `emilyriehl/infinity-cosmos` | 4 | 36 | 52.8% | 0.4812 | 0.3978 | 0.4892 | -0.0833 | +0.0081 |

## Pooled and secondary metrics

| Metric | MT (S+T) | MTP (S+T+proof_x+has_proof) | MTP-has_proof (S+T+proof_x) |
|---|---:|---:|---:|
| `Recall@10` | 0.0486 | 0.0648 | 0.0643 |
| `Recall@50` | 0.1849 | 0.1912 | 0.1576 |
| `Recall@200` | 0.3026 | 0.2937 | 0.3037 |
| `Precision@10` | 0.0247 | 0.0263 | 0.0275 |
| `Precision@50` | 0.0141 | 0.0139 | 0.0131 |
| `Precision@200` | 0.0074 | 0.0078 | 0.0074 |
| `AP*` | 0.0349 | 0.0289 | 0.0346 |
| `reviews_per_true_edge@50` | 72.3 | 73.7 | 78.0 |

Without `has_proof`, `MTP-has_proof` vs `MT` scored **`dR@50 = -0.0215`** (95% CI
**`[-0.0400, -0.0043]`**). Lag splits for `MTP - MT`:
- **0–30 days**: `dR@50 = -0.0169` (pooled `MT = 0.1757`, `MTP = 0.1690`).
- **30–180 days**: `dR@50 = +0.0000` (pooled `MT = 0.2040`, `MTP = 0.2040`).

## Interpretation and caveats

- While `juw.17` showed `+0.0817 AP*` on matched `1:10` next-commit rows across 4
  projects, that gain did not transfer to `Recall@50` over full `6k–141k`
  candidate sets 1–180 days ahead across 7 projects. Only `Recall@10` ticked up
  slightly (`0.0486` to `0.0648`), while `AP*`, `reviews_per_true_edge@50`, and
  `MTP-has_proof` all declined.
- `MT = S + text_cos` (`juw.15`) remains the preferred full-candidate horizon
  review-queue model.
- Evidence is empirical over the named historical snapshots and is not a proof.

## Reproduction and verification

Run from checkout `b5df156` (plus working-tree files) with staged `$MATHGRAPH_DATA`:

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --offline python -m mathgraph.discovery.temporal_proof_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.19.json
```

- Harness: [temporal_proof_queue.py](../mathgraph/discovery/temporal_proof_queue.py)
  (SHA-256 `eb11bab2ad11fd1cee440a87b691a965b6fc74f7b3784a2ae26503ff6a65e671`)
- Preregistration: [mathgraph-juw.19-prereg.md](mathgraph-juw.19-prereg.md)
  (SHA-256 `05a05b40a8b6b4578a6375839f9a4c0319a0b41050e9bc39a051838ab0767105`)
- Full output JSON: [mathgraph-juw.19.json](../results/mathgraph-juw.19.json)
- `uv run --offline --with pytest python -m pytest -q tests/test_temporal_proof_queue.py`: `2 passed in 0.22s`.
