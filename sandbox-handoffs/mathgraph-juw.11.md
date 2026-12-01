# Beyond-next-commit horizon test

**INCONCLUSIVE under the registered coverage gates.** The replay produced 91
matched positives. The protocol required 100 in total and at least 10 in
each of four projects. Sphere Eversion had 9. The model comparison was
therefore left unscored.

| Project | Eligible positives | Matched positives | Matched controls |
|---|---:|---:|---:|
| pfr | 38 | 37 | 346 |
| FLT | 20 | 19 | 178 |
| brownian-motion | 26 | 26 | 260 |
| sphere-eversion | 9 | 9 | 81 |
| Total | 93 | 91 | 865 |

Each positive represents a first authored edge after the origin's next
commit and within the registered 180-day window. The early stop leaves the
predictive effect undetermined. Read the [preregistration](mathgraph-juw.11-prereg.md)
and [result JSON](../results/mathgraph-juw.11.json) for the frozen tips,
input digests, censoring counts and row digest.

The cloud checkout used source revision
`046909f8692190d43da27ce92724ea1b0b180392`. The controller interrupted the
worker after it had produced the harness, tests, scoreable rows and verdict.
The host recovered those files with checksums and wrote this handoff.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0 \
  .venv/bin/python -m mathgraph.discovery.temporal_horizon \
  --data "$PWD/mathgraph-data" --out /tmp/mathgraph-juw.11.json \
  --rows-out /tmp/mathgraph-juw.11.jsonl
.venv/bin/python -m pytest -q tests/test_temporal_horizon.py
```

The host rerun reproduced the verdict, per-project counts and all 956 rows.
Numeric features differed by at most `1.79e-7` across the two environments,
so their row-file digests differ. All nonnumeric fields matched exactly.
The horizon and replication tests passed together.
