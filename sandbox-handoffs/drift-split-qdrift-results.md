# Drift-split qDRIFT witnesses, mathgraph-1l5p

The [preregistered grid](drift-split-qdrift-prereg.md) passed with zero
excesses above 1e-9 across 216 operator cases and 36 averaged channels.
This is finite numerical evidence for the
[Lean bounds](../sqdrift/SqDriftFormal/Hybrid/DriftSplit.lean).

The largest Strang error divided by its Peano bound was 0.99993 with A
dominant and 0.99995 with B dominant. Both absolute errors were below
1e-9. At the larger step 0.4, the peak ratios were still 0.99637 and
0.99752, with errors of 2.30e-6 and 5.51e-7. All 216 one-sided operator
errors exceeded the Strang budget but satisfied their own commutator bound.

For the averaged channels, 30 of 36 state-dependent bounds were below one.
The symmetric channel was closer to exact evolution in 33 cases. The
one-sided channel was closer in these three Hubbard cases, all at time 0.5.
The entries are half trace distances.

| Sites | U/hopping | Steps | Symmetric | One-sided |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 16 | 1 | 0.866549 | 0.751088 |
| 4 | 8 | 1 | 0.508349 | 0.457132 |
| 4 | 8 | 32 | 0.189720 | 0.189603 |

Full-space dimer leakage and unsupported block norms were zero at every
checked depth. Four-site runs verified generator invariance before projection.
Only the dimers measured leakage. The asymmetric cubic bound in Lean
applies to the **symmetric** channel. It treats the residual norm and
sampling mass separately.

## Reproduce

From the repository root, regenerate the [sealed rows](../results/drift_split_qdrift.json),
replay them and extract the comparisons above.

```sh
uv run python experiments/falsify_drift_split_qdrift.py
uv run python -m pytest tests/test_drift_split_qdrift.py
uv run python - <<'PY'
import json
from pathlib import Path
data = json.loads(Path("results/drift_split_qdrift.json").read_text())
for scales in [(1, 0.001), (0.001, 1)]:
    for step in [0.04, 0.4]:
        rows = (r for r in data["operators"] if (r["a"], r["b"]) == scales and r["s"] == step)
        print(max(rows, key=lambda r: r["ratio"]))
for r in data["channels"]:
    if r["lie_distance"] < r["distance"]:
        print(r)
for key in ["max_leakage", "max_unsupported"]:
    print(key, max(r[key] for r in data["channels"] if "sites" in r and r["sites"] == 2))
PY
```
