# Proof prerequisite twins

**The hypothesis was unsupported in all six frozen blueprints.** Two statements
count as twins when their induced two-hop prerequisite graphs are isomorphic
with the roots marked and all vertex depths preserved. For example,
equational_theories had 2,176 twin pairs among 2,657 eligible pairs. Its
rewired graphs had a 95th percentile of 2,181. LeanAPAP tied its threshold.
The preregistration required at least four projects to exceed theirs. [Protocol](prereg.md)

| Snapshot | Eligible pairs | Observed twins | Null 95th percentile |
| --- | ---: | ---: | ---: |
| pfr | 1,444 | 314 | 328 |
| carleson | 1,017 | 462 | 485 |
| FLT | 2,893 | 1,243 | 1,291 |
| con-nf | 450 | 85 | 93 |
| LeanAPAP | 81 | 32 | 32 |
| equational_theories | 2,657 | 2,176 | 2,181 |

Eligible pairs are unordered pairs of distinct, positive-indegree roots at
the same longest-path depth. Each snapshot supplied 32 distinct terminal graphs
from swaps preserving directed degrees and each vertex's multiset of prerequisite
depths. The threshold is the 31st smallest of those 32 scores. The verdict
applies to this finite-length rewire procedure on these snapshots. [Per-seed scores and witnesses](result.json)

## Reproduction

The cloud worker recorded the protocol before scoring at checkout
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. Host review recovered the
original protocol, runner, tests and result from its partial patch. The frozen
input matched SHA-256
`56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`.
At host checkout `e6534b9e9f3a8e6e3a4ef74f536b1a7326e6bf64`, the
Linux replay matched all 192 null scores, proposal counts and saved witnesses.
The exact oracle checked all 64 four-vertex forward DAGs and their relabelings.
A separate verifier reconstructed the 12 observed and null witness pairs from
the full graphs and recomputed the six thresholds. [Oracle](test_run.py) and
[result verifier](verify_result.py)

From the repository root on Linux, run the following in Bash. The runner sets a
4 GiB address-space limit and a 25-minute wall-clock limit. The replay writes
its JSON, logs and full null-witness edge sets to the artifact directory.

```bash
set -euo pipefail
export MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}"
export MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.47/host-review}"
mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
d=experiments/cloud50/wkg-47
uv run --locked python -B -m unittest discover -s "$d" -v 2>&1 |
  tee "$MATHGRAPH_ARTIFACT_DIR/oracle.log"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run --locked python -B "$d/run.py" \
  --output "$MATHGRAPH_ARTIFACT_DIR/result.json" --artifact-dir "$MATHGRAPH_ARTIFACT_DIR" 2>&1 |
  tee "$MATHGRAPH_ARTIFACT_DIR/search.log"
uv run --locked python "$d/verify_result.py" "$MATHGRAPH_DATA/cloud50-wkg/blueprints.json" \
  "$MATHGRAPH_ARTIFACT_DIR" | tee "$MATHGRAPH_ARTIFACT_DIR/verify.log"
```

On the review laptop, the following command ran the oracle and replay in the
local Linux image with a 4 GiB container cap. Use the artifact directory setup
above first, then run the verifier above against the exported files.

```bash
docker run --rm --memory=4g --memory-swap=4g --cpus=1 -w /repo \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/out" \
  -v claude-uv-python:/home/node/.local/share/uv/python:ro \
  -e UV_PYTHON_INSTALL_DIR=/home/node/.local/share/uv/python \
  -e UV_PROJECT_ENVIRONMENT=/venv -e MATHGRAPH_DATA=/repo/mathgraph-data \
  -e MATHGRAPH_ARTIFACT_DIR=/out -e GIT_CONFIG_COUNT=1 \
  -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 mathgraph-elab sh -ec '
    uv sync --locked --no-dev
    /venv/bin/python -B -m unittest discover -s experiments/cloud50/wkg-47 -v
    /venv/bin/python -B experiments/cloud50/wkg-47/run.py --output /out/result.json --artifact-dir /out
  ' 2>&1 | tee "$MATHGRAPH_ARTIFACT_DIR/reproduction.log"
```
