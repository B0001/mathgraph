# mathgraph-juw.22: CSLS Local-Scaling Similarity vs Raw Cosine (`MT`)

**Verdict: KILL** (`MTC - MT` project-mean $\Delta\text{Recall@50} = -0.0353$, 95% project-cluster CI $[-0.0734, +0.0028]$).

Evaluated across the 7 frozen blueprint evaluation projects (`80` origins, `392` horizon positives, `6,306.5` median candidates per origin, `328.8s` runtime, `7c29b49` parent revision). All `3,921` frozen `juw.14` row audits and `3,921` vectorized replay audits passed with zero failures.

## Summary Results

| Arm | Features | Pooled `R@10` | Pooled `R@50` | Pooled `P@50` | Reviews / True Edge (`@50`) | Pooled `R@200` | Pooled `AP*` |
|---|---|---:|---:|---:|---:|---:|---:|
| `M0` | `S` | `0.0167` | `0.1213` | `0.0063` | `167.8` | `0.2428` | `0.0159` |
| `MT` | `S + text_cos` | `0.0486` | `0.1849` | `0.0141` | `72.3` | `0.3026` | `0.0349` |
| `MC` | `S + text_csls` | `0.0625` | `0.1671` | `0.0149` | `68.6` | `0.3218` | `0.0442` |
| `MTC` | `S + text_cos + text_csls` | `0.0565` | `0.1601` | `0.0144` | `71.0` | `0.3223` | `0.0436` |

Project-level contrasts (`7` projects, unweighted macro mean and 10,000-draw cluster bootstrap CI):
- **`MTC - MT` (primary):** `-0.0353` (`[-0.0734, +0.0028]`) -> **KILL**
- **`MC - MT`:** `-0.0300` (`[-0.0718, +0.0130]`)
- **`MC - M0`:** `+0.0507` (`[-0.0152, +0.1257]`)
- **`MT - M0`:** `+0.0806` (`[+0.0208, +0.1651]`)

## Per-Project `Recall@50`

| Project | Origins | Positives | `M0` | `MT` | `MC` | `MTC` |
|---|---:|---:|---:|---:|---:|---:|
| `pfr` | `16` | `113` | `0.0698` | `0.0940` | `0.1045` | `0.1045` |
| `carleson` | `8` | `32` | `0.2125` | `0.2542` | `0.1917` | `0.1292` |
| `FLT` | `12` | `54` | `0.0718` | `0.1812` | `0.1467` | `0.1467` |
| `con-nf` | `8` | `23` | `0.4219` | `0.4531` | `0.3281` | `0.3906` |
| `leanprover-community/sphere-eversion` | `8` | `21` | `0.2125` | `0.1917` | `0.2583` | `0.2375` |
| `RemyDegenne/brownian-motion` | `24` | `113` | `0.0104` | `0.0833` | `0.0854` | `0.0691` |
| `emilyriehl/infinity-cosmos` | `4` | `36` | `0.1752` | `0.4812` | `0.4140` | `0.4140` |

## Mechanism Diagnostic (`high_hub` vs `low_hub`)

When partitioning each origin's candidate pairs at the snapshot median of endpoint mean top-10 neighbor cosine $(\bar{r}_{10}(u) + \bar{r}_{10}(v))/2$:
- **`high_hub` candidates (foundational/topic-central statements):** `MT` pooled `R@50 = 0.2723` drops to `0.2408` under both `MC` and `MTC` (project-mean `MTC - MT = -0.0515`, negative in 5 of 7 projects: `-0.1429` on `con-nf`, `-0.0915` on `infinity-cosmos`, `-0.0714` on `carleson` and `sphere-eversion`, `-0.0227` on `pfr`).
- **`low_hub` candidates:** `MC` (`0.2322`) and `MTC` (`0.2291`) slightly exceed `MT` (`0.2186`) in pooled `R@50` (`+0.0168` project-mean for `MTC - MT`).

In balanced `juw.14` L2 regression (`MTC`), `text_csls` takes weight `+0.792` while raw `text_cos` shifts slightly negative (`-0.081`), effectively replacing raw cosine. Subtracting top-$10$ neighbor similarity removes embedding hubness on peripheral statements (`R@10` rises `0.0486 -> 0.0625`), but disproportionately penalizes topic-central foundational theorems that attract genuine dependencies (`high_hub` `R@50` loss). Consequently, `MT = S + text_cos` remains unbeaten on the primary `Recall@50` criterion.

## Reproduction

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.temporal_csls_queue \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.22.json
```

Outputs:
- [results/mathgraph-juw.22.json](results/mathgraph-juw.22.json)
- [mathgraph/discovery/temporal_csls_queue.py](mathgraph/discovery/temporal_csls_queue.py)
- [tests/test_temporal_csls_queue.py](tests/test_temporal_csls_queue.py)
