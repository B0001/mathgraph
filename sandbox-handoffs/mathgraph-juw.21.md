# mathgraph-juw.21 document locality on full-candidate horizon queues

**KILL (`MTD` vs `MT`); `MT` beats `MD` (`S + D`) and preserves cross-file recall.**
On full mention-free candidate sets across the seven `juw.14` evaluation
projects (`80` origins, `392` positives, `median = 6,306.5`, `max = 141,546`
candidates), adding snapshot document-locality features
`D = [same_file, same_section, log_doc_gap, norm_doc_gap]` to `MT = S + text_cos`
(`MTD = S + T + D`) changed mean per-project `Recall@50` by **+0.0160** over `MT`,
with a 95% project-cluster bootstrap interval of **[−0.0562, +0.0856]**. This
fails both the `>= 0.05` threshold and the positive lower-bound requirement.

All `3,921` frozen and `3,921` vectorized audits passed with zero failures
(`elapsed_seconds = 308.29`).

| Project | Origins | Positives | MT R@50 | MD R@50 | MTD R@50 | MTD−MT | MTD−MD | MD−MT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | 16 | 113 | 0.0940 | 0.1962 | 0.2066 | +0.1126 | +0.0104 | +0.1022 |
| `carleson` | 8 | 32 | 0.2542 | 0.1250 | 0.3125 | +0.0583 | +0.1875 | -0.1292 |
| `FLT` | 12 | 54 | 0.1812 | 0.1347 | 0.3243 | +0.1431 | +0.1895 | -0.0464 |
| `con-nf` | 8 | 23 | 0.4531 | 0.2500 | 0.3281 | -0.1250 | +0.0781 | -0.2031 |
| `leanprover-community/sphere-eversion` | 8 | 21 | 0.1917 | 0.1500 | 0.2583 | +0.0667 | +0.1083 | -0.0417 |
| `RemyDegenne/brownian-motion` | 24 | 113 | 0.0833 | 0.0246 | 0.0312 | -0.0521 | +0.0066 | -0.0587 |
| `emilyriehl/infinity-cosmos` | 4 | 36 | 0.4812 | 0.3624 | 0.3898 | -0.0914 | +0.0274 | -0.1188 |

## Pooled and secondary metrics

| Metric | MT (S+T) | MD (S+D) | MTD (S+T+D) |
|---|---:|---:|---:|
| `Recall@10` | 0.0486 | 0.0710 | 0.1000 |
| `Recall@50` | 0.1849 | 0.1375 | 0.2087 |
| `Recall@200` | 0.3026 | 0.3412 | 0.3319 |
| `Precision@10` | 0.0247 | 0.0258 | 0.0312 |
| `Precision@50` | 0.0141 | 0.0131 | 0.0169 |
| `Precision@200` | 0.0074 | 0.0090 | 0.0087 |
| `AP*` | 0.0349 | 0.0440 | 0.0527 |
| `reviews_per_true_edge@50` | 72.3 | 78.2 | 60.3 |

Secondary contrasts (`dR@50` with 95% project-cluster CI):
- **`MTD - MD`** (adding `text_cos` on top of `S + D`): **`+0.0868`** (`[+0.0354, +0.1402]`).
- **`MD - MT`** (`S + D` vs `S + T`): **`-0.0708`** (`[-0.1333, -0.0037]`).

Subset splits (descriptive, without changing verdict):
- **0–30 days**: `MTD - MT = -0.0207`, `MTD - MD = +0.0499` (pooled `MT = 0.1757`, `MD = 0.1483`, `MTD = 0.1912`).
- **30–180 days**: `MTD - MT = +0.0163`, `MTD - MD = +0.1813` (pooled `MT = 0.2040`, `MD = 0.1424`, `MTD = 0.2141`).
- **Same-file pairs** (`291` positives): pooled `MT = 0.2451`, `MD = 0.1774`, `MTD = 0.2511` (`MTD - MT = -0.0040`).
- **Cross-file pairs** (`101` positives): pooled `MT = 0.0489`, `MD = 0.0083`, `MTD = 0.0165` (`MTD - MT = -0.0212`).

## Interpretation and caveats

- Adding `D` lifted `Recall@50` in `FLT` (`+0.1431`), `pfr` (`+0.1126`),
  `sphere-eversion` (`+0.0667`), and `carleson` (`+0.0583`), and doubled pooled
  `Recall@10` (`0.0486` to `0.1000`), but hurt `con-nf` (`-0.1250`),
  `infinity-cosmos` (`-0.0914`), and `brownian-motion` (`-0.0521`), and
  suppressed **cross-file** `Recall@50` (`0.0489` down to `0.0165`).
- Crucially, `MT` reliably outperformed `MD` (`+0.0708`, CI excluding 0), and
  `MTD` beat `MD` by `+0.0868` (`[+0.0354, +0.1402]`), confirming that
  `bge-small` semantic similarity is not an artifact of document proximity.
- `MT = S + text_cos` (`juw.15`) remains the preferred general review-queue
  model, especially when cross-file dependencies matter.

## Reproduction and verification

Run from checkout `899005b` (plus working-tree files) with staged `$MATHGRAPH_DATA`:

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --offline python -m mathgraph.discovery.temporal_doc_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.21.json
```

- Harness: [temporal_doc_queue.py](../mathgraph/discovery/temporal_doc_queue.py)
  (SHA-256 `e962be7b26cb4a57da28c8e32719823adfbe90f0883afc19e100b04b9ad0bdd8`)
- Preregistration: [mathgraph-juw.21-prereg.md](mathgraph-juw.21-prereg.md)
  (SHA-256 `f94177559e6e5bd22b6e677ffdbc3fbf239ee474852bfc7fa73a81cf1409f701`)
- Full output JSON: [mathgraph-juw.21.json](../results/mathgraph-juw.21.json)
- `uv run --offline --with pytest python -m pytest -q tests/test_temporal_doc_queue.py`: `2 passed in 0.23s`.
