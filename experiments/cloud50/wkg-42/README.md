# Width change and downstream dependency load

**Verdict: KILL.** Across six frozen blueprint DAGs, no project reached the
preregistered median load ratio of 1.25. Support required four projects and
20 matched width-changing edges. The census yielded 290 matches.

| Project | Edges tested | Original width | Deletions increasing width | Matched | Median load ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| PFR | 497 | 61 | 68 | 67 | 1.000 |
| Carleson | 220 | 73 | 62 | 57 | 1.067 |
| FLT | 320 | 104 | 86 | 84 | 1.000 |
| con-nf | 293 | 37 | 47 | 38 | 1.000 |
| LeanAPAP | 74 | 17 | 16 | 15 | 1.000 |
| equational_theories | 195 | 84 | 29 | 29 | 1.000 |

Each deletion retained all statements. Width counts the largest set of
pairwise incomparable statements. Downstream load counts the dependent
statement and all its reachable descendants in the intact graph. For each
width-increasing edge we took controls with the same two endpoint depths and
the closest endpoint degree and betweenness ranks. The paired ratio divides
its load by the median load of all tied controls. Controls could be reused.
Of 1,599 tested edges, 308 increased width. Eighteen had no depth-matched
control. Match distances and reuse counts are in [result.json](result.json).

In FLT, deleting the edge from `ContinuousMulEquiv.piUnits` to
`ContinuousMulEquiv.restrictedProductUnits` raised width from 104 to 105.
Two controls had identical endpoint depths and covariate ranks. Deleting
either left width at 104. The treated dependent and each control dependent
had one further descendant, giving all three a load of two. The comparison
measures reachability within these snapshots. It does not measure future
proof failures or changes to Lean elaboration.

## Reproduction

The [preregistration](preregistration.md) was committed at `db69f2f` before
scoring. Run from the repository root with the frozen local corpus. The
recorded implementation revision is `9be79ae33d513760001a1efeb2478ceffc282c4e`.

```bash
uv run python -m pytest -q experiments/cloud50/wkg-42/test_oracle.py
MATHGRAPH_DATA="$PWD/mathgraph-data" \
  MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.42/local" \
  uv run python experiments/cloud50/wkg-42/run.py
```

The runner verifies the frozen input and protocol hashes, then checks exact
antichain widths on 64 four-vertex DAGs and 192 individual deletions.
It also checks matching, relabeling and the decision thresholds. The
recorded census took 3.69 seconds with a process peak RSS of 54,788,096
bytes. macOS declined the address-space limit, so the runner monitored peak
RSS. The JSON records package versions, source revisions, TeX digests,
denominators and example matches. The artifact directory contains the
per-edge census and all matched control sets in `edges.jsonl` and the
execution summary in `run.log`.
