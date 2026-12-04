# Reachability cuts in frozen blueprint dependency graphs

**Empirical verdict: FAIL.** Three of six eligible blueprints met the preregistered 10% relative reduction in held-out cut leakage. The rule required four. All six had lower leakage than their conditioned baselines. Equational theories came closest among the projects that missed the margin. All 96 project-seed fits were scored with no skips. The input has no chapter metadata and the experiment makes no chapter claim.

In each split, the experiment held out 20% of authored dependency edges and removed the top 10% of nodes by training degree. It fitted communities to the remaining training reachability graph. Leakage is the fraction of surviving held-out edges that cross communities. The baseline permutes community labels among nodes with the same training depth and the same in-degree and out-degree bins.

| Blueprint | Held-out edges after hub deletion, counting repeats across seeds | Model leakage | Matched leakage | Relative reduction |
|---|---:|---:|---:|---:|
| pfr | 1076 | 58.46% | 80.54% | 27.41% |
| carleson | 474 | 91.14% | 98.30% | 7.28% |
| FLT | 729 | 81.07% | 98.10% | 17.36% |
| con-nf | 687 | 54.73% | 80.22% | 31.78% |
| LeanAPAP | 178 | 84.83% | 91.19% | 6.97% |
| equational_theories | 335 | 88.66% | 98.16% | 9.68% |

The table rounds fields from [result.json](result.json). The exact threshold comparison uses rational expected cut counts. The permutation preserves the size and degree–depth profile of each community.

The JSON records the checkout revision `7ca55b5f40927739f7a57a238f1f5a91c20af4b1`, frozen input checksum, each source revision and TeX digest, package versions, and per-seed counts. Each project that missed the margin has a one-edge adverse contribution under `adverse_edge`. The full masks, community assignments, matching strata, and per-edge probabilities are in `$MATHGRAPH_ARTIFACT_DIR/wkg-48-details.json`. The original cloud scoring process reported 1.380 seconds.

## Reproduction and host review

The cloud worker recorded the protocol SHA-256 `300cbd5aaa96055b84ced0c89cf450ebcabea5f009344959f75d71b8bad25587` before scoring. Its export was marked partial, but all five recovered files matched the Git blob IDs in the patch. The committed result is the original cloud JSON.

The host replay used checkout `d1657b669b6eb6fa323a8bd88e500c3562305b35`, Linux, Python 3.12.13, NetworkX 3.7 and NumPy 2.5.1. The scorer reported 1.084 seconds. Every result field matched the cloud run except the checkout and Python version (3.12.16 in the cloud).

From the repository root, run the original scorer in a local Linux container with the frozen corpus staged. The commands below use this project's local `mathgraph-elab` image and Python volume. The writable result mount keeps the cloud JSON available for comparison. Both the container and the scoring process enforce the 4 GiB limit.

```bash
set -o pipefail
export MATHGRAPH_DATA="$PWD/mathgraph-data"
mkdir -p "$PWD/.gc/artifacts/mathgraph-wkg.48"
MATHGRAPH_ARTIFACT_DIR=$(mktemp -d "$PWD/.gc/artifacts/mathgraph-wkg.48/host-XXXXXXXX")
export MATHGRAPH_ARTIFACT_DIR
touch "$MATHGRAPH_ARTIFACT_DIR/result.json"
docker run --rm --memory=4g --memory-swap=4g --cpus=1 -w /repo \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/out" \
  -v "$MATHGRAPH_ARTIFACT_DIR/result.json:/repo/experiments/cloud50/wkg-48/result.json" \
  -v claude-uv-python:/home/node/.local/share/uv/python:ro \
  -e UV_PYTHON_INSTALL_DIR=/home/node/.local/share/uv/python -e UV_PROJECT_ENVIRONMENT=/venv \
  -e MATHGRAPH_DATA=/repo/mathgraph-data -e MATHGRAPH_ARTIFACT_DIR=/out \
  -e OPENBLAS_NUM_THREADS=1 -e GIT_CONFIG_COUNT=1 \
  -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  mathgraph-elab sh -ec '
    uv sync --locked --no-dev
    /venv/bin/python -B -m unittest discover -s experiments/cloud50/wkg-48 -v
    /venv/bin/python -B experiments/cloud50/wkg-48/run.py
  ' 2>&1 | tee "$MATHGRAPH_ARTIFACT_DIR/replay.log"
uv run python experiments/cloud50/wkg-48/verify_replay.py "$MATHGRAPH_ARTIFACT_DIR"
```

All three experiment tests passed, including the tiny exhaustive permutation oracle and relabeling at fixed tie ranks. The verifier reconstructed the masks, training-only hub deletions and matching strata. Direct enumeration of possible donor pairs reproduced the exact cut probabilities for all 3,479 held-out edge occurrences and confirmed the three adverse witnesses. The 16 masks per project overlap, so the count includes repeated edges. [Protocol](prereg.md) · [Replay verifier](verify_replay.py)
