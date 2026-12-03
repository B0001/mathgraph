# Certifiable transitive reduction with bitset batching

**Empirical FAIL.** The median of the paired baseline-to-candidate runtime
ratios was 1.403× across the 32 wide sparse DAGs, below the 2× threshold in
[preregistration.md](preregistration.md). The candidate met the peak Python
allocation criterion on all 32 cases.

| Vertices | Wide cases | Median speedup |
| ---: | ---: | ---: |
| 512 | 8 | 1.123× |
| 1024 | 8 | 1.260× |
| 2048 | 8 | 1.525× |
| 4096 | 8 | 2.273× |

The candidate's per-case peak traced Python allocation was 4.21% to 17.10%
of the baseline's. The experiment took 7.627 seconds and recorded process
peak RSS of 55,936 KiB. The command below produced
[verdict.json](verdict.json), which contains raw timing repetitions, traced
allocation peaks, environment versions and the run counters. The memory
comparison covers traced Python allocations including output. The process RSS
includes verification and timing and is shared across methods.

Both implementations agreed with NetworkX on 1,100 exhaustively enumerated
topologically numbered DAGs and all 64 generated DAGs (32 wide, 16 chain-like,
16 preferential). The edge certificate passed on every graph, and the 64
generated cases also agreed after relabeling and reindexing. No experiment
cases were skipped and no disagreement witness was found.

The candidate batches potential shortcuts from one source into a traversal
seeded two edges from that source. Longest-path layers strictly increase along
every edge. A direct child can therefore be redundant only if another child
lies on an earlier layer. The traversal can stop above the highest direct
child layer and can omit expansions from children on that layer. The
certificate uses independent bounded graph search to check reachability for
each removed edge and absence of an alternate path for each retained edge.
Each dropped edge can then be replaced by a path in the reduction.

The run used checkout `7ca55b5f40927739f7a57a238f1f5a91c20af4b1` and graph
generator version 1. From the checkout root, with an existing
`MATHGRAPH_ARTIFACT_DIR`, reproduce the run with

```sh
timeout --kill-after=10s 24m uv run --with networkx==3.4.2 python experiments/cloud50/wkg-31/experiment.py --output experiments/cloud50/wkg-31/verdict.json > "$MATHGRAPH_ARTIFACT_DIR/wkg-31-experiment.log" 2>&1
```

The macOS rerun also returned **FAIL**. Its median speedup was 1.414×
(1.174×, 1.372×, 1.617× and 2.608× in increasing vertex-count order).
All case counts and all 32 pairs of traced allocation peaks matched the
committed Linux record. The runner reported 5.398 seconds and recorded the
rejected address-space limit in `address_space_limit_error`. The command
below measured peak RSS at 75,563,008 bytes on macOS with Python 3.12.13.

```sh
timeout --kill-after=10s 24m uv run --with networkx==3.4.2 /usr/bin/time -l python experiments/cloud50/wkg-31/experiment.py --output "$MATHGRAPH_ARTIFACT_DIR/wkg-31-verdict.json"
```

| Verification command | Observed result | Log under `MATHGRAPH_ARTIFACT_DIR` |
| --- | --- | --- |
| `uv run --with networkx==3.4.2 python -m unittest discover -s experiments/cloud50/wkg-31` | 3 tests, OK | `wkg-31-property.log` |
| `uv run python -m unittest discover -s tests` | 241 tests, OK (skipped=11, expected failures=3) | `wkg-31-unittest.log` |
| `uv run --with pytest python -m pytest tests` | 265 passed, 28 skipped, 3 xfailed | `wkg-31-pytest.log` |
| `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests` with the zero-skips check | 241 tests, FAILED (failures=4, errors=7, expected failures=3), exit 1 | `wkg-31-corpus.log` |

The strict corpus check requires the unstaged `idx_full`, `idx_mathlib`,
`idx_blueprint`, and `idx_elaborated` indexes. This generated-graph
experiment uses no corpus inputs. The worker used the supplied bead because
`bd prime` returned `bd: not found`.
