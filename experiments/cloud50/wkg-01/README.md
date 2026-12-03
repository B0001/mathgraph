# Reachability landmark sketch

**FALSIFIED** for the hybrid in [the preregistered protocol](preregistration.md). The run used checkout `7ca55b5f40927739f7a57a238f1f5a91c20af4b1` plus the experiment files in this directory. The generator, settings, Python version and exact evidence are recorded in [results.json](results.json).

| Family | Cases completed | Hybrid invalid / exact hits | Uniform invalid / exact hits | Median hybrid cover excess | Median uniform cover excess |
| --- | ---: | ---: | ---: | ---: | ---: |
| Layered | 128 | 128 / 0 | 128 / 0 | 63 | 49.5 |
| Preferential | 128 | 128 / 0 | 128 / 0 | 36.5 | 35.5 |

The table comes from the reproduction command below. Both methods had median valid recovery zero in both families, with zero skipped cases. Cover excess is the minimum chain cover size in the decoded relation minus the exact minimum chain cover size. Each decoded comparability is a true one, so every chain of the decoded cover is also a chain in the original graph. Dropped comparabilities can make a maximum antichain of the decoded relation invalid in the original graph.

The saved vertex-deletion witness has 11 vertices, one landmark (vertex 0), and edges `0→4, 0→7, 2→5, 2→6`. Its hybrid uses 26 of the exact table's 55 bits and returns vertices 1 through 10, including the comparable pair `2→5`. The exact width is 9. The reduction stopped at the preregistered size floor, which keeps at least one landmark. The JSON includes the original layered seed 0 graph and the reduced witness with their priority orders. The reduced graph gives an explicit counterexample for this decoder and selection rule. The family summaries describe the generated instances.

## Reproduction

From the checkout root, with `MATHGRAPH_ARTIFACT_DIR` set to an existing directory, run the original search command:

```sh
(cd experiments/cloud50/wkg-01 &&
  PYTHONDONTWRITEBYTECODE=1 python3 experiment.py > "$MATHGRAPH_ARTIFACT_DIR/mathgraph-wkg.1-search.log" 2>&1)
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experiments/cloud50/wkg-01 -v
```

The search writes the compact report to this directory and `mathgraph-wkg.1-cases.jsonl` to the artifact directory. The three targeted tests passed. They check the matching oracle against brute force on 1,099 small DAGs, run two relabeling cases, and independently validate reachability of the comparable pair in each saved witness.

## Host reproduction

On macOS with Python 3.15.2, the following run reproduced the cloud verdict and both witnesses. The 256 per-case JSONL records matched byte for byte. The host used checkout `99653c42f99d0ca1509b75ff83024f93a9a703ab` plus this directory. On hosts where macOS rejects the address-space limit, the runner records the error and checks peak resident memory against the budget. The timed run used 26,738,688 bytes peak RSS and took 1.70 seconds.

```sh
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
/usr/bin/time -l python3 experiments/cloud50/wkg-01/experiment.py \
  --output "$MATHGRAPH_ARTIFACT_DIR/results.json" > "$MATHGRAPH_ARTIFACT_DIR/search.log" 2>&1
shasum -a 256 "$MATHGRAPH_ARTIFACT_DIR/mathgraph-wkg.1-cases.jsonl"
# f95deff97411d463dbcfce31af7dcc3aa9ce45831982e4e159184bf22f3ea1b2
```

## Original cloud verification

- `uv run --locked python -m unittest discover -s tests` exited 0 with `Ran 241 tests` and `OK (skipped=11, expected failures=3)`.
- `uv run --locked python -m pytest tests -o cache_dir="$MATHGRAPH_ARTIFACT_DIR/pytest-cache"` exited 0 with `265 passed, 28 skipped, 3 xfailed`.
- The strict corpus gate below exited 1 with `Ran 241 tests` and `FAILED (failures=4, errors=7, expected failures=3)`. Its failures and errors identify absent `idx_full`, `idx_mathlib`, `idx_blueprint` and `idx_elaborated` artifacts. The generated-DAG experiment uses no corpus inputs.
- `bd prime` and `bd show mathgraph-wkg.1` returned `bd: not found`. The worker used the assignment payload supplied by the runner.

```sh
bash -o pipefail -c 'MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --locked python -m unittest discover -s tests 2>&1 | tee "$MATHGRAPH_ARTIFACT_DIR/mathgraph-wkg.1-corpus.log" | grep -xE "OK( \(expected failures=[0-9]+\))?"'
```
