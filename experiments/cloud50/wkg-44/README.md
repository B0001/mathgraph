# Does dependency-layer entropy predict reachability loss?

**Empirical verdict — KILL.** In all six frozen blueprints, neighborhoods
with higher layer entropy tended to lose more reachable pairs after edge
deletion, even after adjustment for size and degree. When each project was
held out in turn, adding entropy reduced mean absolute error from 0.024879
to 0.023975. The 3.63% reduction fell short of the preregistered 10%.

Each project contributed 20 distinct induced neighborhoods of 12 statements.
For each neighborhood and its matched rewire, the target was the mean fraction
of initially reachable ordered pairs lost when deleting 5%, 10% and 20% of
the arcs across 20 paired seeds. The 120 neighborhoods and their controls
yielded 14,400 mask evaluations. Four candidate roots had too few reachable
vertices in the undirected neighborhood and 14 repeated an earlier vertex set.
All six projects were eligible. Neighborhoods within a project can overlap.

| Held-out project | Authored partial r | Rewired partial r | Size/degree MAE | With entropy MAE |
| --- | ---: | ---: | ---: | ---: |
| PFR | 0.257 | 0.013 | 0.02106 | 0.02028 |
| Carleson | 0.303 | 0.453 | 0.02660 | 0.02243 |
| FLT | 0.247 | 0.692 | 0.02927 | 0.03136 |
| con-nf | 0.547 | 0.132 | 0.02570 | 0.02365 |
| LeanAPAP | 0.534 | 0.377 | 0.02023 | 0.02132 |
| equational_theories | 0.563 | 0.586 | 0.02641 | 0.02482 |

The sign also held in all six sets of degree-preserving rewires. In 15 of
120 controls the terminal edge set equaled the original. The controls
conditioned on weak connectivity and a compatible topological order. The
table describes these finite rewires; there was no null significance test.

A six-vertex PFR example shows how the ordering can reverse on an individual
pair with identical directed degrees. The authored graph has layer sizes
(1, 2, 2, 1) and entropy 0.742. Its rewire has sizes (1, 1, 3, 1) and entropy
0.693. Uniformly deleting one arc loses 5/27 of reachable pairs in expectation
in the authored graph and 7/30 in the rewire. The JSON gives both edge lists.
This illustration uses exact one-edge expectations; the empirical verdict
uses the six held-out errors. [Full measurements and witness](result.json)

## Reproduction

The protocol was committed before scoring at `57b7a0b`. The recorded run used
`0c8e0496818d710cc465213fdf92f53b66d99966`. An earlier run at `ded306c`
gave the same decision. Sorting vertices before floating-point degree
reductions stabilized the exported files across Python hash seeds. The
recorded run took 0.6644 seconds and peaked at 53,182,464 bytes RSS. macOS
declined the address-space limit and the runner checked peak RSS. The input
checksum, six TeX digests, package versions and artifact checksums are in
the result. [Frozen protocol](preregistration.md)

Run from the repository root with the frozen blueprint export staged locally.

```bash
uv run python -m pytest -q experiments/cloud50/wkg-44/test_oracle.py
MATHGRAPH_DATA="$PWD/mathgraph-data" MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.44/local" uv run python experiments/cloud50/wkg-44/run.py
uv run python experiments/cloud50/wkg-44/verify_result.py
```

The runner writes the full unit and per-mask records to `units.jsonl`, held-out
predictions to `predictions.json`, and the run record to `run.log` in the artifact
directory. The verifier reconstructs the induced graphs, checks the directed
degrees of every rewire, recomputes all 14,400 reachability counts with bitsets,
and checks the correlations, held-out predictions and verdict.
