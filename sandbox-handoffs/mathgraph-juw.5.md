# Temporal void closure on authored blueprint graphs

**Registered verdict: KILL.** The static diamond enrichment did not translate
into a useful prediction of later authored edges in this replay.

| Project | Distinct at-risk events | Matched pairs per arm | Void closures | Control closures |
|---|---:|---:|---:|---:|
| pfr | 39 | 1,742 | 0 | 0 |
| carleson | 14 | 266 | 0 | 0 |
| FLT | 60 | 404 | 0 | 0 |
| con-nf | 4 | 1,413 | 0 | 1 |
| LeanAPAP | 1 | 302 | 0 | 0 |
| equational_theories | 10 | 1,159 | 0 | 0 |
| Total | 128 | 5,286 | 0 | 1 |

Out of 5,286 matched exposures per arm, none of the void pairs and one
control pair received an authored edge within 90 days. The pooled difference
was −0.019 percentage points, with a project-cluster percentile interval
of [−0.050, 0.000] percentage points. The protocol required at least a
one-percentage-point lift and a positive lower interval bound.

The 128-event sample gate counts distinct events across the full monthly
risk sets, including explicitly labeled isolates. The matched strata contain
only one observed event. This sparse outcome limits what the experiment can
say about small effects or other projects. It provides no evidence for using
these voids to prioritize missing dependencies on the six tested histories.
The small number of projects limits the bootstrap as well.

The [protocol](mathgraph-juw.5-prereg.md) was recorded by digest in
`mathgraph-juw.5` before scoring. The [results](../results/discovery-temporal.json)
pin each source tip and contain the monthly counts. Reproduce from repo root:

```bash
uv run python -m mathgraph.discovery.temporal_voids \
  --clones mathgraph-data/r2/clones --out results/discovery-temporal.json
uv run python -m pytest -q tests/test_temporal_voids.py
```
