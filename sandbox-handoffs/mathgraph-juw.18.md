# mathgraph-juw.18 authored edge direction

## Verdict

**KILL.** Across eight held-out projects, mean accuracy was 77.52% for the
model and 77.63% for document order. The difference was −0.10 percentage
points, with a 95% project-cluster interval of [−8.78, +11.79] points.
The registered rule required a gain of at least 5 points and a positive
lower bound. On the 700 mention-free held-out events, the model reached
72.28% and document order reached 71.76%, a gain of 0.53 points.

All 1,156 frozen events across 12 projects replayed as one-direction pairs.
Zero pairs were bidirectional. There were 419 mention-flagged events overall
and 415 among the 1,115 held-out events. Four projects contributed training
rows only, with 41 events between them. There were zero model score ties.

| Held-out project | Events | Baseline | Model | Mention-free events | Mention-free baseline | Mention-free model |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FLT | 124 | 96.77% | 80.65% | 102 | 97.06% | 81.37% |
| RemyDegenne/brownian-motion | 154 | 83.77% | 77.92% | 147 | 82.99% | 78.23% |
| carleson | 241 | 53.53% | 48.96% | 93 | 26.88% | 25.81% |
| con-nf | 127 | 88.98% | 81.10% | 87 | 85.06% | 87.36% |
| emilyriehl/infinity-cosmos | 61 | 100.00% | 91.80% | 50 | 100.00% | 94.00% |
| equational_theories | 75 | 38.67% | 76.00% | 34 | 32.35% | 50.00% |
| leanprover-community/sphere-eversion | 31 | 74.19% | 80.65% | 27 | 74.07% | 81.48% |
| pfr | 302 | 85.10% | 83.11% | 160 | 75.62% | 80.00% |

Document order ranged from 38.67% in equational_theories to 100% in
infinity-cosmos. The model gained 37.33 points in equational_theories
and 6.45 points in sphere-eversion. Accuracy fell in the other six projects.
The results are empirical evidence about direction prediction conditional
on first-authored edges in these histories.

All eight folds had positive coefficients on position and descendants,
and negative coefficients on in-degree, depth, definition kind and Lean
resolution. Out-degree was positive in seven folds and negative when
holding out carleson. Text length was positive in four folds and negative
in the other four. The results JSON contains coefficients and signs by fold.

The scored run took 124.77 seconds and recorded a peak Python RSS
of 436,148 KiB. The run log and copies of the JSON and this note are
under `$MATHGRAPH_ARTIFACT_DIR`.

## Method

The frozen juw.6 event list supplies first-authored unordered pairs. The harness
checks the registered digests, including the verbatim preregistration, and
matches the pairs and origins against first-parent blueprint history replay at
the pinned tips. It reads labels from the target commit, and both features and
mention flags from the frozen blueprint origin. The shared replay stores edges
from prerequisites to dependents. For this bead the harness reverses that
orientation to match authored `uses`, from the dependent to the prerequisite.

The position feature ranks uniquely labeled statements in source path and
block order. Text length counts Unicode word tokens in the parsed block text.
Lean resolution uses the snapshot's scanned declarations and accepts a full
name or a unique final component. Depth counts edges on a longest simple path
to a sink. In cyclic snapshots this requires simple-path enumeration for the
scored endpoints. An endpoint without a reachable sink makes the run
inconclusive.

Each held-out project has at least 20 one-direction events. As in juw.6, all
other projects can supply training rows. The fit uses juw.6's Newton solver
and L2 penalty of 1. It divides each feature by its training-fold standard
deviation and omits mean subtraction and the intercept so reversing endpoints
negates the score. A zero score earns half credit, the expected accuracy of a
fair tie-break. The mention-free results filter the same held-out predictions.
Accuracy gives each instance equal weight within its project and each eligible
project equal weight in the aggregate. The interval resamples project
differences 10,000 times with seed 20261130.

## Reproduction

Base source revision `566c0367836616fa9c4064d14f1336225320886e` plus the
worker patch. The results JSON records the harness digest, frozen digests and
history tips. The replay uses the staged bare histories and census under
`MATHGRAPH_DATA`. It requires no embedding cache or model calls.

```bash
(
  ulimit -v 3906250
  OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_direction \
    --data "$MATHGRAPH_DATA" --out results/mathgraph-juw.18.json
)
```

## Verification

| Command or check | Observed result |
| --- | --- |
| `uv run python -m pytest -q tests` with staged `MATHGRAPH_DATA` | 4 failed, 285 passed, 3 xfailed, 24 errors |
| `uv run python -m unittest discover -s tests` with staged `MATHGRAPH_DATA` | 243 tests, 4 failures, 7 errors, 3 expected failures |
| AGENTS.md zero-skip corpus gate | Exit 1, with the same unittest failure counts |
| `env -u MATHGRAPH_DATA uv run python -m pytest -q tests -rs` | 285 passed, 28 skipped, 3 xfailed |
| `python -m pytest -q tests/test_corpus.py` on archived base revision, with the same staged `MATHGRAPH_DATA` and Python environment | 4 failed, 6 passed, 24 errors |

The baseline reproduces the missing-index failures. The staged data omit
`idx_full`, `idx_full/idx_mathlib`, `idx_blueprint`, and `idx_elaborated`
under `mathgraph-data/artifacts`. For example, strict verification reports
`AssertionError: corpus idx_elaborated not built under /home/agent/mathgraph-run/repo/mathgraph-data/artifacts`.
The zero-skip gate remains pending for host review with those inputs.
Captured logs are in `$MATHGRAPH_ARTIFACT_DIR/mathgraph-juw.18-*.log`.
