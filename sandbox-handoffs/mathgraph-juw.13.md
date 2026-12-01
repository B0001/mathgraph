# mathgraph-juw.13 full-candidate review queue at the frozen snapshot

**SURVIVE.** At the frozen blueprint snapshot, M1 = S+T+L raises held-out
recall@50 by **ΔR@50 = +0.180, with a 95% project-cluster interval of
[0.149, 0.211]**. This is the registered test from
[the preregistration](mathgraph-juw.13-prereg.md), and its bar was
Δ ≥ 0.05 with a lower bound above 0.

The result holds in every project:

| Project | ΔR@50 |
|---|---:|
| pfr | +0.218 |
| FLT | +0.204 |
| sphere-eversion | +0.142 |
| brownian-motion | +0.156 |

The frozen-feature check passes on all 1,879 frozen primary rows. That check
made juw.10 INCONCLUSIVE.

## Scale

- 152 positives were scored, across 68 commits.
- Every eligible pair was a candidate, with no subsampling. The median
  commit had 2,841.5 candidates.
- Training used juw.7's V1 rows: 1,841 rows, of which 144 are positives.

## Queue metrics

Commit-weighted, pooled over the held-out projects:

| Metric | M0 = S | M1 = S+T+L |
|---|---:|---:|
| R@10 | 0.015 | 0.191 |
| R@50 | 0.103 | 0.292 |
| R@200 | 0.273 | 0.389 |
| P@10 | 0.010 | 0.052 |
| P@50 | 0.014 | 0.025 |
| AP\* | 0.020 | 0.104 |
| Reviews per true edge at 50 | 246.7 | 62.8 |

The uniform-random R@50, `min(50, n)/n`, is 0.075. The full random
baselines are in the JSON.

## Parent sensitivity (reported, not used for the verdict)

The Lean files differ between the frozen snapshot and the Git first parent
in 52 event commits:

| Project | Commits |
|---|---:|
| pfr | 11 |
| FLT | 11 |
| sphere-eversion | 10 |
| brownian-motion | 20 |

Re-scoring with `--parent git` reproduces juw.10 exactly, including the
same 6 frozen-row check failures. It gives ΔR@50 = +0.180 [0.149, 0.211],
which matches this run to floating-point precision. Only AP\* and R@200
change, in the fourth decimal place. The parent choice decided the audit
outcome but not the measurement.

## Caveats

- juw.10's provisional numbers were seen before this preregistration. The
  rerun changed only the parent definition and fixed every other parameter,
  so the result was predictable once the check passed. What it establishes
  is that the provisional result survives a correct, passing frozen-feature
  check. It is not an independent replication.
- In absolute terms the queue is still expensive: P@50 is 2.5%. M1 needs
  about 63 reviews per true edge, against about 247 for structure alone.
- Candidates are restricted to Lean-resolved, mention-free statements in
  four projects.
- The verdict is empirical evidence about authored-edge prediction on these
  histories. It is not a proof.

## Reproduction

The source revision is `47ac55c` plus the `--parent` option in
`mathgraph/discovery/temporal_queue.py`. The harness pins the prereg sha256
`22ec2797…5cb9a`, along with juw.10's frozen inputs and the bge-small cache.
The run took 65.5 s on the laptop.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_queue \
  --parent snapshot --data "$PWD/mathgraph-data" --out results/mathgraph-juw.13.json
# sensitivity (reproduces juw.10):
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_queue \
  --parent git --data "$PWD/mathgraph-data" --out /tmp/juw13-gitparent.json
```
