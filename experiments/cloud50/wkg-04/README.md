# Antichain separators and peak live prerequisites

**Empirical verdict — REJECT.** On 64 large layered DAGs, the separator
schedule reduced the peak number of live prerequisites by a median of
1/11 (9.09%) against the better baseline on each graph. The preregistered
threshold was 10%. A prerequisite stays live from its evaluation until its
last direct dependent has been evaluated. [Preregistration](PREREGISTRATION.md)

| Generated family | Graphs evaluated | Separator | Reverse longest chain | Min-degree tie-break |
| --- | ---: | ---: | ---: | ---: |
| Small series-parallel, median excess over optimum | 128/128 | 0 | 0 | 0 |
| Small layered, median excess over optimum | 64/64 | 0 | 0 | 0 |
| Large layered, median peak live count | 64/64 | 9 | 11 | 11 |

The decision rule computes a savings fraction for each large graph before
taking the median. All schedules were valid and all 256 relabeling checks
passed with the generator tie order transported. The small-graph optima
come from exact dynamic programming over topological prefixes. On large
layered seed 65, the separator peaked at 11, reverse longest chain at 13,
and min-degree at 11. The saved witness includes the original graph and a
vertex-deletion reduction to the single edge 39 → 47, where all schedules
peak at one. The reduced graph illustrates the tie outside the large
generator's size range. [Results and witness](results.json)

## Reproduction

From the repository root, use CPython and GNU `timeout`. The experiment uses
only the standard library. Set `MATHGRAPH_ARTIFACT_DIR` to store the logs,
per-graph rows and replay report.

```sh
export MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.4/host-review}"
mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
d=experiments/cloud50/wkg-04
uv run python -B -m unittest discover -s "$d" -v
timeout -k 1s 1499s uv run python -B "$d/run.py" \
  --output "$MATHGRAPH_ARTIFACT_DIR/result.json" \
  --cases "$MATHGRAPH_ARTIFACT_DIR/wkg04-cases.jsonl" \
  > "$MATHGRAPH_ARTIFACT_DIR/run.log"
shasum -a 256 "$MATHGRAPH_ARTIFACT_DIR/wkg04-cases.jsonl"
```

The four experiment tests compare the exact peak with permutation
enumeration, check weighted width and separators against subset enumeration,
cover disconnected graphs, and replay the saved witness. The per-graph
JSONL SHA-256 is `98ddac7b9e09dbcb71954acd150c36aa51f640b8aff93194fa75a7c78bd0cf40`.

The checked-in report was produced in the Linux worker on base
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1` with CPython 3.14.10 and
generator `wkg04-v1`, under the 4 GiB address-space cap. The report pins
the worker script digest. The worker log records the final preregistration
before the first scored run. Its archive is
`.gc/artifacts/mathgraph-wkg.4/cloud-FQcUfnkQ/results.tar.gz`.

Host review used CPython 3.12.13 on base
`56a836240454286b5e873502f729683c298a1ab0` with a portability change
to record peak RSS when macOS rejects the address-space limit. The replay
matched every archived case byte for byte, plus the verdict, metrics and
witness. On macOS, prefix the timed command with `/usr/bin/time -l` to
measure peak RSS independently. During review this reported 25,280,512
bytes using the project interpreter directly (`.venv/bin/python`).

## Repository verification

| Command from the repository root | Host result |
| --- | --- |
| `uv run python -m unittest discover -s tests` | 268 run, 3 expected failures, 0 skips |
| `uv run python -m pytest tests` | 354 passed, 3 expected failures, 0 skips |
| `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests` | 268 run, 3 expected failures, 0 skips |
