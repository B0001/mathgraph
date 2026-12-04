# Does transitive reduction improve theorem-role prediction?

**Empirical verdict — KILL.** LeanAPAP was the only held-out blueprint where
transitive reduction improved four-class macro-F1 by at least 0.05 over
both raw directed Weisfeiler–Leman (WL) features and total degree. The
preregistration required four qualifying projects. All six projects had
all four roles on both sides of the split, so all 995 vertices were scored.

| Held-out project | Vertices | Degree | Raw WL | Reduced WL | Reduced − raw | Reduced − degree |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PFR | 217 | 0.2639 | 0.4069 | 0.4174 | +0.0104 | +0.1535 |
| Carleson | 178 | 0.1368 | 0.4387 | 0.4536 | +0.0149 | +0.3168 |
| FLT | 256 | 0.2653 | 0.4664 | 0.4947 | +0.0282 | +0.2293 |
| con-nf | 145 | 0.3538 | 0.4455 | 0.4107 | −0.0349 | +0.0568 |
| LeanAPAP | 49 | 0.3668 | 0.4488 | 0.5334 | +0.0846 | +0.1666 |
| equational_theories | 150 | 0.2546 | 0.3354 | 0.3788 | +0.0434 | +0.1243 |

Only 248 of 995 vertices retained identical two-round WL histograms after
reduction. Held-out macro-F1 still improved over raw WL in five projects.
Four of those gains fell below 0.05, and con-nf lost 0.0349. Carleson's
sink F1 depends on a single held-out sink. The table rounds the scores
after applying the decision rule to exact fractions. [Scores, supports and exact deltas](result.json)

All three arms use the reduced DAG to define the reference labels. An interior
vertex is a bottleneck if deleting it breaks every path between at least
one originally reachable source–sink pair. The remaining classes are
source, sink and background. Each WL arm removes the focal vertex and
summarizes its former neighbors. This hides the focal edges' directions.
The reduction itself precedes masking and can preserve indirect cues to
the label. [Frozen feature definitions and decision rule](prereg.md)

The path-enumeration oracle agreed with the separator labels on all 64
forward-edge subsets on four ordered vertices. Relabeling preserved the
features, and all 912 acyclic focal reorientations tested across both arms
left their features unchanged. Reversing the sole edge on two vertices
changes the focal label from source to sink with identical features.
A separate check used dominator trees to verify all 995 corpus labels and
cut-pair counts, then reconstructed the 18 confusion matrices and exact
macro-F1 scores from the exported predictions. [Exact checks](test_roles.py)
and [corpus result verifier](verify_result.py)

## Reproduction

The original worker at `7ca55b5f40927739f7a57a238f1f5a91c20af4b1`
recorded the protocol hash before scoring. Its partial log preserves all
six project rows. The local reproduction at
`3f9d12765028a05674708d019a135b320ebc3da9` matched every one of the 12
exact score differences. It used the same frozen input and protocol, took
2.994 seconds in the experiment runner, and enforced the 4 GiB address-space
limit on Linux. The result JSON records both hashes, the six source
revisions and TeX digests, package versions, and the predictions file hash.

The Linux commands below use the repository root and the frozen export at
`mathgraph-data/cloud50-wkg/blueprints.json`.

```bash
export MATHGRAPH_DATA="$PWD/mathgraph-data"
export MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.46/local"
mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
d=experiments/cloud50/wkg-46
set -o pipefail
uv run --locked python -B -m unittest discover -s "$d" -v 2>&1 |
  tee "$MATHGRAPH_ARTIFACT_DIR/exact.log"
uv run --locked python -B "$d/run.py" --out "$MATHGRAPH_ARTIFACT_DIR/result.json" \
  --evidence "$MATHGRAPH_ARTIFACT_DIR/predictions.json" 2>&1 |
  tee "$MATHGRAPH_ARTIFACT_DIR/run.log"
uv run --locked python "$d/verify_result.py"
uv run --locked python "$d/verify_result.py" "$MATHGRAPH_ARTIFACT_DIR/result.json"
```

On the review laptop the following command ran the exact checks and
experiment inside the existing local Linux image. With the artifact
directory exported and created as above, the verifier runs natively
against the recorded result and the regenerated predictions.

```bash
set -o pipefail
docker run --rm --memory=4g --memory-swap=4g --cpus=1 \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/out" \
  -v claude-uv-python:/home/node/.local/share/uv/python:ro \
  -e UV_PYTHON_INSTALL_DIR=/home/node/.local/share/uv/python \
  -e UV_PROJECT_ENVIRONMENT=/venv -e MATHGRAPH_DATA=/repo/mathgraph-data \
  -e MATHGRAPH_ARTIFACT_DIR=/out -e GIT_CONFIG_COUNT=1 \
  -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  mathgraph-elab sh -ec '
    uv sync --locked --no-dev
    /venv/bin/python -B -m unittest discover -s experiments/cloud50/wkg-46 -v
    /venv/bin/python -B experiments/cloud50/wkg-46/run.py \
      --out /out/result.json --evidence /out/predictions.json
  ' 2>&1 | tee "$MATHGRAPH_ARTIFACT_DIR/reproduction.log"
```
