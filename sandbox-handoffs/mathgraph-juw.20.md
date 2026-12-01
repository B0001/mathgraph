# mathgraph-juw.20 lexical vs semantic full-candidate horizon review queue

**KILL (lexical `MX` vs `M0`); `MT` (bge-small) beats `MX` (TF-IDF).** On full
mention-free candidate sets across the seven `juw.14` evaluation projects (`80`
origins, `392` positives, `median = 6,306.5`, `max = 141,546` candidates), the
zero-dependency lexical model `MX = S + tfidf_cos` shifted mean per-project
`Recall@50` by **+0.0340** over `M0 = S`, with a 95% project-cluster interval of
**[−0.0442, +0.1142]**. This fails both the `>= 0.05` SURVIVE bar and the
positive lower-bound requirement.

On the secondary contrast, `MT = S + text_cos` (`bge-small`) beat `MX = S + tfidf_cos`
by **+0.0467** `Recall@50` (95% CI **[+0.0020, +0.0940]**), clearing `>= 0.03`
with a positive lower bound (`semantic_beats_lexical_03 = true`). All `3,921`
frozen and `3,921` vectorized audits passed with zero failures
(`elapsed_seconds = 415.91`).

| Project | Origins | Positives | M0 R@50 | MX R@50 | MT R@50 | MX−M0 dR@50 | MT−MX dR@50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | 16 | 113 | 0.0698 | 0.0875 | 0.0940 | +0.0177 | +0.0065 |
| `carleson` | 8 | 32 | 0.2125 | 0.2542 | 0.2542 | +0.0417 | +0.0000 |
| `FLT` | 12 | 54 | 0.0718 | 0.2264 | 0.1812 | +0.1546 | -0.0453 |
| `con-nf` | 8 | 23 | 0.4219 | 0.2969 | 0.4531 | -0.1250 | +0.1562 |
| `leanprover-community/sphere-eversion` | 8 | 21 | 0.2125 | 0.1292 | 0.1917 | -0.0833 | +0.0625 |
| `RemyDegenne/brownian-motion` | 24 | 113 | 0.0104 | 0.0441 | 0.0833 | +0.0337 | +0.0392 |
| `emilyriehl/infinity-cosmos` | 4 | 36 | 0.1752 | 0.3737 | 0.4812 | +0.1984 | +0.1075 |

## Pooled and secondary metrics

| Metric | M0 (S) | MX (S+tfidf_cos) | MT (S+text_cos) |
|---|---:|---:|---:|
| `Recall@10` | 0.0167 | 0.0614 | 0.0486 |
| `Recall@50` | 0.1213 | 0.1514 | 0.1849 |
| `Recall@200` | 0.2428 | 0.2342 | 0.3026 |
| `Precision@10` | 0.0094 | 0.0203 | 0.0247 |
| `Precision@50` | 0.0063 | 0.0121 | 0.0141 |
| `Precision@200` | 0.0059 | 0.0070 | 0.0074 |
| `AP*` | 0.0159 | 0.0284 | 0.0349 |
| `reviews_per_true_edge@50` | 167.8 | 84.6 | 72.3 |

Lag splits:
- **0–30 days**: `MX - M0 = +0.0157`, `MT - MX = +0.0872` (pooled `M0 = 0.0990`, `MX = 0.1252`, `MT = 0.1757`).
- **30–180 days**: `MX - M0 = +0.0667`, `MT - MX = +0.0298` (pooled `M0 = 0.1232`, `MX = 0.1737`, `MT = 0.2040`).

## Interpretation and caveats

- Unlike the matched `1:10` next-commit rows in `juw.16` (where `MX` and `MT` were
  `EQUIVALENT`), dense `bge-small` embeddings are load-bearing on full `6k–141k`
  candidate sets over the 1–180 day horizon (`+0.0467 R@50`, CI `[+0.0020, +0.0940]`),
  particularly because `MX` degrades on `con-nf` (`-0.1250`) and `sphere-eversion`
  (`-0.0833`).
- A pure zero-dependency `S + tfidf_cos` ranker cannot match `MT`'s full-candidate
  review-queue performance.
- Evidence is empirical over the named historical snapshots and is not a proof.

## Reproduction and verification

Run from checkout `10891bc` (plus working-tree files) with staged `$MATHGRAPH_DATA`:

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --offline python -m mathgraph.discovery.temporal_lexical_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.20.json
```

- Harness: [temporal_lexical_queue.py](../mathgraph/discovery/temporal_lexical_queue.py)
  (SHA-256 `47a80de87ea3cb45079a0d229c89a8a9293c557024f84c0d8493911c3ba4307e`)
- Preregistration: [mathgraph-juw.20-prereg.md](mathgraph-juw.20-prereg.md)
  (SHA-256 `c5092a9896df2529a1544db07e493e4250f9ba6d4bafd4ef953bd5278e0415f8`)
- Full output JSON: [mathgraph-juw.20.json](../results/mathgraph-juw.20.json)
- `uv run --offline --with pytest python -m pytest -q tests/test_temporal_lexical_queue.py`: `2 passed in 0.33s`.
