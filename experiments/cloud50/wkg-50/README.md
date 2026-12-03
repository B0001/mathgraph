# Cross-project path motifs under leakage-safe ranking (mathgraph-wkg.50)

**Empirical verdict: FAIL.** Across the six leave-one-project-out holdout evaluations (20 frozen 10% edge masks per project, 120 splits total, zero skipped cases), the preregistered depth-indexed directed path-sequence learner (`cross_project_path_motif`) achieved **positive median paired AP lift over both `adamic_adar` and `cross_project_degree_distance` in all six holdout blueprints**, multiplying pooled mean AP by $2.8\times$ over Adamic-Adar (`0.0295` vs `0.0105`) and $3.4\times$ over the degree/distance learner (`0.0295` vs `0.0087`). However, over the full $O(|V|^2)$ acyclic candidate universe $A(G_{\text{res}})$ (base prevalence `0.05%`–`0.35%`), absolute median AP lifts ranged from `+0.0004` to `+0.0514` against Adamic-Adar and `+0.0009` to `+0.0488` against `degree_distance`. Only `con-nf` cleared `+0.05` against Adamic-Adar (`+0.0514`, with `+0.0488` against `degree_distance`), so **0 of 6 holdouts** cleared the preregistered `> +0.05` median AP lift bar against both baselines (at least 4 required).

| Holdout project | $\|V\|$ / $\|E\|$ | Masked $N$ | Mean AP: motif | Mean AP: deg/dist | Mean AP: AA | Median $\Delta\text{AP}$ vs AA | Median $\Delta\text{AP}$ vs deg/dist | Splits $>0$ vs both | Mean Recall@$2N$: motif / deg / AA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | 217 / 497 | 50 | 0.0100 | 0.0060 | 0.0032 | +0.0063 | +0.0033 | 20 / 20 | 0.041 / 0.030 / 0.011 |
| `carleson` | 178 / 220 | 22 | 0.0031 | 0.0018 | 0.0057 | +0.0004 | +0.0009 | 13 / 20 | 0.009 / 0.002 / 0.011 |
| `FLT` | 256 / 320 | 32 | 0.0349 | 0.0078 | 0.0089 | +0.0189 | +0.0241 | 19 / 20 | 0.095 / 0.036 / 0.050 |
| `con-nf` | 145 / 293 | 29 | 0.0600 | 0.0108 | 0.0131 | **+0.0514** | +0.0488 | 19 / 20 | 0.150 / 0.016 / 0.053 |
| `LeanAPAP` | 49 / 74 | 7 | 0.0549 | 0.0247 | 0.0295 | +0.0074 | +0.0014 | 12 / 20 | 0.086 / 0.036 / 0.079 |
| `equational_theories` | 150 / 195 | 20 | 0.0138 | 0.0012 | 0.0026 | +0.0094 | +0.0102 | 19 / 20 | 0.055 / 0.003 / 0.008 |
| **Pooled (6 holdouts)** | — | — | **0.0295** | **0.0087** | **0.0105** | **+0.0084** *(med)* | **+0.0067** *(med)* | **102 / 120** | **0.073 / 0.020 / 0.035** |

Every figure above is read directly from [result.json](result.json):

```sh
uv run --locked python -c "
import json; r = json.load(open('experiments/cloud50/wkg-50/result.json'))
for p, h in r['holdouts'].items():
    ap, rec = h['mean_ap'], h['mean_recall_at_2n']
    print(f\"{p:20s} AP={ap['cross_project_path_motif']:.4f}/{ap['cross_project_degree_distance']:.4f}/{ap['adamic_adar']:.4f} \"
          f\"med_dAA={h['median_paired_ap_lift_vs_adamic_adar']:+.4f} med_dDeg={h['median_paired_ap_lift_vs_degree_distance']:+.4f} \"
          f\"pos={h['positive_lift_seeds_vs_both']}/20 R@2N={rec['cross_project_path_motif']:.3f}/{rec['cross_project_degree_distance']:.3f}/{rec['adamic_adar']:.3f}\")"
```

## Scientific interpretation

1. **Transferable directed path-sequence structure is real across blueprints.** Without any target-graph tuning, all six leave-one-project-out logistic models converged in 5–6 Newton steps (`grad_inf <= 8.3e-9`) to the same structural motif signature: strong positive weights on 4-vertex forward directed bi-fans `log_C_FBF` (`+0.35` to `+0.45`, $u \to x \leftarrow y \to v$), forward-skewed colliders `log_C_FFB` (`+0.29` to `+0.35`, $u \to x \to y \leftarrow v$), forward-skewed forks `log_C_BFF` (`+0.20` to `+0.31`, $u \leftarrow x \to y \to v$), and hub-discounted shared prerequisites `log_R_BF` (`+0.29` to `+0.44`), paired with negative weights on raw unweighted `log_C_BF` (`-0.22` to `-0.28`, suppressing broad background hubs) and upstream source height `rel_height_u` (`-0.37` to `-0.52`).
2. **Full-graph candidate scale caps absolute AP lift.** Unlike matched case-control designs (such as `mathgraph-wkg.41`), `wkg.50` ranks the entire acyclic nonedge universe $A(G_{\text{res}})$ (`2,050` to `61,700` ordered pairs per split). Even doubling or quintupling Recall@$2N$ (`0.035 -> 0.073` pooled; `0.053 -> 0.150` on `con-nf`; `0.050 -> 0.095` on `FLT`; `0.008 -> 0.055` on `equational_theories`) yields `+0.001` to `+0.051` in absolute AP because `~30%`–`40%` of masked authored `\uses` edges sit across sparse tree-like bridges with weak or zero local path multiplicity. Graph topology alone cannot recover missing blueprint citations at high precision without statement or Lean-type semantics (`mathgraph-juw.2`, `juw.28`).

## Minimized negative-lift witness and worst split

- **Worst holdout split:** `LeanAPAP` seed `1` (`AP_motif = 0.0178`, `AP_deg_dist = 0.0567`, `AP_AA = 0.0108`, lift vs `degree_distance` `-0.0389`).
- **Minimized counterexample witness (`result.json` -> `witnesses.minimized_negative_lift_witness`):** Across all 120 splits, 18 had `AP_motif < max(AP_AA, AP_deg_dist)`. Starting from the smallest (`LeanAPAP` seed `0`, 49 nodes, 74 edges), single-pass greedy vertex deletion reduced it in 49 trials to **3 nodes** (`prop-it`, `sift`, `sift_cor`) and **2 edges** (`sift -> prop-it` retained, `sift -> sift_cor` masked). In the 1-edge residual DAG `sift -> prop-it`, $A(G_{\text{res}})$ has 4 pairs: `(sift, sift_cor)` (positive), `(sift_cor, sift)`, `(prop-it, sift_cor)`, and `(sift_cor, prop-it)`. Because `sift_cor` is isolated in $G_{\text{res}}$, every path-motif count vanishes (`0`), so Adamic-Adar ties all 4 candidates at `0.0` (`tie_aware_ap = 25/48 = 0.5208`), whereas the frozen cross-project models penalize `sift`'s nonzero downstream height (`rel_height_u(sift) = 1.0`), ranking `(sift, sift_cor)` 4th of 4 (`AP = 0.2500`, lift `-0.2708`). `test_saved_minimized_witness_verifies` independently verifies this witness from the saved model vectors.

## Provenance, leakage audits, and reproduction

- **Pre-outcome commit:** `d1b5a31e8f48d6f69aa4502fb6622bab3514e527` ([preregistration.md](preregistration.md) SHA-256 `cb2a6c726dec06d47c5ebad1d8bf1945a16ccbba1162ed893f2c42a6cf364c42`, committed with `run.py` and `test_oracle.py` before any holdout blueprint run).
- **Frozen input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json` (SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`).
- **Runtime & memory:** `135.74 s` of the `1,500 s` wall cap; `tracemalloc` peak `1.46 GB`, max RSS `2.01 GB` (within the `4 GiB` limit; macOS `RLIMIT_AS` rejection recorded as `address_space_limit_error`).
- **Automated audits (6/6 holdouts PASS):** L1 (zero target-edge features), L2 (no holdout split in training), L3 (single-seed evaluation matches multi-seed bit-for-bit), vertex-relabeling equivariance on seed 0 (`max_abs_score_diff <= 8.9e-16`), and `120/120` split/Recall@$2N$ parity with `results/discovery-ablation.json` (`mathgraph-juw.2`).

Reproduce from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 uv run --locked python -m unittest discover -s experiments/cloud50/wkg-50 -v
MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" \
  MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.50/host-run}" \
  PYTHONDONTWRITEBYTECODE=1 uv run --locked python experiments/cloud50/wkg-50/run.py \
  --output experiments/cloud50/wkg-50/result.json
```

## Verification gates

- `uv run --locked python -m unittest discover -s experiments/cloud50/wkg-50 -v`: `Ran 6 tests in 0.603s`, `OK` (exhaustively checks all 543 four-vertex DAGs across all 10 walk words, 120 $S_5$ relabelings, 7,533 tie-aware AP rankings, `ablation_bench` parity, L1–L3 leakage isolation, and the saved 3-node counterexample witness).
- `uv run --locked python -m unittest discover -s tests`: `Ran 268 tests in 195.853s`, `OK (expected failures=3)` (0 skips).
- `uv run --locked python -m pytest -q tests experiments/cloud50/wkg-50`: `360 passed, 3 xfailed in 204.40s` (0 skips).
- Strict zero-skip corpus verification gate (`MATHGRAPH_DATA="$PWD/mathgraph-data"`): `OK (expected failures=3)` (exit 0, 0 skips). Logs and per-seed rankings (`wkg-50-seeds.jsonl.gz`) are stored under `.gc/artifacts/mathgraph-wkg.50/host-run/`.
