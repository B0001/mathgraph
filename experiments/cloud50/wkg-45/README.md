# wkg.45: reachability influence vs betweenness at a 5% review budget

**Verdict: FAIL** (empirical, on six frozen blueprint snapshots × 20 residual
DAGs). Zero of six projects met the preregistered margin, which required the
candidate's mean captured loss to be at least 1.10 times betweenness's. Four
were required. All six projects were eligible, with no skips or errors.

Protocol: `prereg.md`, SHA-256 `f226fef7…fac00`, committed as `e98ad9f`
before any score was computed. Scored at checkout `e98ad9f` in one run
(1.1 s, peak RSS 54 MB). macOS rejects `RLIMIT_AS`, so peak RSS was checked
instead.

## Result

Mean captured one-edge lost reachability over 20 seeds, budget ⌈5% of
residual edges⌉:

| project | candidate (16-source dominators) | betweenness | ratio | exact optimum | optimum / betweenness |
|---|---:|---:|---:|---:|---:|
| pfr | 2900.1 | 3424.6 | 0.847 | 3699.8 | 1.080 |
| carleson | 3905.4 | 4116.9 | 0.949 | 4120.6 | 1.001 |
| FLT | 384.7 | 666.0 | 0.578 | 677.4 | 1.017 |
| con-nf | 3311.3 | 3482.5 | 0.951 | 4024.6 | 1.156 |
| LeanAPAP | 210.3 | 230.2 | 0.913 | 231.3 | 1.005 |
| equational_theories | 132.3 | 257.0 | 0.515 | 261.6 | 1.018 |

Betweenness never trails the candidate. The candidate is close in carleson,
con-nf and LeanAPAP and far behind in FLT and equational_theories. The descriptive
depth-matched controls and distinct-pair union capture rank the two methods the
same way in every project. The one exception is con-nf, where the two depth
controls are within 1%. Exact values are in `result.json`.

**Reading.** Directed edge betweenness is an upper bound on one-edge lost
reachability: every pair whose paths all use e has all its shortest paths
through e. At a 5% budget, betweenness's top edges already capture 87–100% of
the oracle's optimum, and more than 92% outside con-nf. Even exact lost reachability (the `optimum` column),
which no estimator can beat, clears the 1.10 bar only in con-nf. Under this
design the hypothesis could not pass in four projects. That observation is
descriptive and is not a second test.

The verdict concerns reachability only. It makes no claim that any authored
edge is semantically required or that any proof is valid.

## Witnesses

For each project the seed with the lowest candidate/betweenness capture ratio
is in `result.json` under `witnesses`. Each witness has the full residual edge
list and both selections, with exact fractional tie weights and exact loss.
`verify_witness.py` re-derives each one from the frozen export: the ablation
mask, brute-force DFS loss for every selected edge, k, the betweenness
selection and the exact ratio. All six verified, with ratios 0.127 to 0.644.

## Checks

- `test_run.py`: bitset oracle and all-source dominator sum against brute-force
  deletion on all 64 forward-edge DAGs on four vertices; fractional tie
  inclusion against an all-permutation average; relabeling transport; chain and
  diamond values.
- Sanity gate: on seed 0 of every project, the all-source dominator sum equals
  the oracle on every edge (`all_source_matches_oracle` in the records).

## Reproduce

```sh
OPENBLAS_NUM_THREADS=1 MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" \
  MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.45/host}" \
  uv run --locked python experiments/cloud50/wkg-45/run.py
MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --locked python experiments/cloud50/wkg-45/verify_witness.py
uv run --locked python -m pytest -q experiments/cloud50/wkg-45/test_run.py
```

Per-seed records (`<project>.jsonl`, SHA-256 values in `result.json`), the run
log and the verifier log are in `.gc/artifacts/mathgraph-wkg.45/host/`.
Versions: CPython and networkx in `result.json`.
