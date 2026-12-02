# mathgraph-juw.23: Encoder Scale (`bge-base-en-v1.5` vs `bge-small-en-v1.5`)

**Verdict: KILL** (`MB - MT` project-mean $\Delta\text{Recall@50} = -0.0166$, 95% project-cluster CI $[-0.0533, +0.0143]$).

Evaluated across the 7 frozen blueprint evaluation projects (`80` origins, `392` horizon positives, `6,306.5` median candidates per origin, `545.1s` runtime, `97dd305` parent revision, `2,556` unique cached `bge-base` statements). All `3,921` frozen `juw.14` row audits and `3,921` vectorized replay audits passed with zero failures.

## Summary Results

| Arm | Features | Pooled `R@10` | Pooled `R@50` | Pooled `P@50` | Reviews / True Edge (`@50`) | Pooled `R@200` | Pooled `AP*` |
|---|---|---:|---:|---:|---:|---:|---:|
| `M0` | `S` | `0.0167` | `0.1213` | `0.0063` | `167.8` | `0.2428` | `0.0159` |
| `MT` | `S + text_cos` (`bge-small`) | `0.0486` | `0.1849` | `0.0141` | `72.3` | `0.3026` | `0.0349` |
| `MB` | `S + base_cos` (`bge-base`) | `0.0490` | `0.1785` | `0.0129` | `79.6` | `0.3075` | `0.0300` |
| `MTB` | `S + text_cos + base_cos` | `0.0502` | `0.1785` | `0.0129` | `79.6` | `0.3163` | `0.0296` |

Project-level contrasts (`7` projects, unweighted macro mean and 10,000-draw cluster bootstrap CI):
- **`MB - MT` (primary):** `-0.0166` (`[-0.0533, +0.0143]`) -> **KILL**
- **`MTB - MT`:** `-0.0166` (`[-0.0533, +0.0143]`)
- **`MB - M0`:** `+0.0641` (`[+0.0112, +0.1260]`)
- **`MT - M0`:** `+0.0806` (`[+0.0208, +0.1651]`)

## Per-Project `Recall@50`

| Project | Origins | Positives | `M0` | `MT` | `MB` | `MTB` |
|---|---:|---:|---:|---:|---:|---:|
| `pfr` | `16` | `113` | `0.0698` | `0.0940` | `0.0771` | `0.0771` |
| `carleson` | `8` | `32` | `0.2125` | `0.2542` | `0.1917` | `0.1917` |
| `FLT` | `12` | `54` | `0.0718` | `0.1812` | `0.2192` | `0.2192` |
| `con-nf` | `8` | `23` | `0.4219` | `0.4531` | `0.4531` | `0.4531` |
| `leanprover-community/sphere-eversion` | `8` | `21` | `0.2125` | `0.1917` | `0.2167` | `0.2167` |
| `RemyDegenne/brownian-motion` | `24` | `113` | `0.0104` | `0.0833` | `0.0833` | `0.0833` |
| `emilyriehl/infinity-cosmos` | `4` | `36` | `0.1752` | `0.4812` | `0.3817` | `0.3817` |

## Interpretation

Replacing `BAAI/bge-small-en-v1.5` (33M parameters, 384-d) with `BAAI/bge-base-en-v1.5` (109M parameters, 768-d) still beats structure-only `M0` (`+0.0641`, `[+0.0112, +0.1260]`), confirming dense semantic similarity helps, but does not beat `MT` (`-0.0166`, `[-0.0533, +0.0143]`). Ensembling both encoders (`MTB`) reproduces `MB`'s exact `Recall@50` across every evaluation project (`0.1785` pooled). Scaling general-purpose frozen encoder size 3x brings no top-50 review-queue gain over `bge-small`.

## Reproduction

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline --with sentence-transformers python -m mathgraph.discovery.temporal_bge_base_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.23.json
```

Outputs:
- [results/mathgraph-juw.23.json](results/mathgraph-juw.23.json)
- [mathgraph/discovery/temporal_bge_base_queue.py](mathgraph/discovery/temporal_bge_base_queue.py)
- [tests/test_temporal_bge_base_queue.py](tests/test_temporal_bge_base_queue.py)
