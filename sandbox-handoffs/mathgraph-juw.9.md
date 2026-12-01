# juw.9 held-out blueprint replication

**SURVIVE.** Adding parent-snapshot text similarity increased commit-weighted AP* by
**0.161684**, with a 95% commit-bootstrap interval of **[0.065043, 0.259484]**. The
result cleared the preregistered gain and interval thresholds with 75 mention-free
positives and 27 scored commits. All 93 frozen events replayed at the census heads.
Four events had no drawn control. The mention rule removed 14 positives and 9
controls, leaving 75 positives and 800 controls. All 249 distinct test texts
from matched rows were present in the frozen cache.

| Held-out project | Scored positives | Scored commits | Mean Δ AP* |
|---|---:|---:|---:|
| infinity-cosmos | 50 | 11 | 0.188291 |
| GibbsMeasure | 13 | 9 | 0.146400 |
| unit-fractions | 8 | 5 | 0.140123 |
| BonnAnalysis | 4 | 2 | 0.138031 |

Excluding infinity-cosmos, the commit-weighted gain was 0.143392. Across all
scored commits, M0 averaged 0.282354 AP*, MT averaged 0.444038, and the
random-order expectation averaged 0.306885. M0 fell below that expectation.
With both fitted models held fixed, the 1,000 within-commit test-label permutations
gave a Δ AP* median of −0.000949 and 2.5th and 97.5th percentiles of −0.089230
and 0.105051. None reached the observed gain.

These measurements come from the command below and are recorded at full precision,
with the per-commit scores, in [the result JSON](../results/mathgraph-juw.9.json).
This is empirical evidence about authored-edge ranking among matched pairs in
these four histories. The interval resamples commits and does not account for
project-level variability or dependence among commits in a history. The small
per-project counts limit interpretation, especially for BonnAnalysis.

## Reproduction

Use source revision `046909f8692190d43da27ce92724ea1b0b180392` with this
working-tree harness and [verbatim preregistration](mathgraph-juw.9-prereg.md).
Stage the Git histories, census and embedding cache at the paths in the
preregistration. The JSON records the four Git head IDs and the SHA-256 digests
of the census, cache, preregistration and frozen repo inputs. The cache came
from revision `62b8ce0` per the bead's host staging note. Its producing command
was `HF_HUB_OFFLINE=1 uv run --with sentence-transformers==6.3.0 python -m
mathgraph.discovery.temporal_score --embed-cache --out mathgraph-data/emb/bge-small-statements.npz`.

In the two-CPU worker, using Python 3.12.16 and NumPy 2.5.1, run:

```sh
(
  ulimit -v 3906250
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0 uv run python -m mathgraph.discovery.temporal_replication --data "${MATHGRAPH_DATA:-$PWD/mathgraph-data}" --out results/mathgraph-juw.9.json
)
```

The command exited 0. A repeat writing to `$MATHGRAPH_ARTIFACT_DIR/replication-repeat.json`
matched the checked-in-path result field for field except for elapsed time.
The first run recorded 7.300 seconds and the repeat recorded 14.323 seconds.
The memory cap is 4 GB of virtual address space and the harness stops scoring at
the registered 30-minute wall limit.

Matching uses frozen event order with an independent seeded RNG. The origin
called “parent” is the previous changed blueprint snapshot, as in juw.6 replay.
The 60-positive gate counts mention-free positives in commits that retain
at least one control, in line with the juw.7 gate. Each model uses only the
mention-free rows of the five frozen training projects to estimate means,
standard deviations and weights. The random-order comparator uses exact AP*
with all scores tied. The permutation test shuffles test labels within commit
while preserving positive counts, and the bootstrap gives each scored commit
equal weight.

## Verification

| Command | Exact result |
|---|---|
| `uv run python -m pytest -q tests` with runner-set `MATHGRAPH_DATA` | Exit 1. 4 failed, 279 passed, 3 xfailed, 24 errors in 6.38s. |
| `uv run python -m pytest -q tests --ignore=tests/test_temporal_replication.py` with runner-set `MATHGRAPH_DATA` | Exit 1. 4 failed, 278 passed, 3 xfailed, 24 errors in 14.29s. The same corpus cases failed. |
| `env -u MATHGRAPH_DATA uv run python -m pytest -q tests` | Exit 0. 279 passed, 28 skipped, 3 xfailed in 7.37s. |
| `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` | Exit 0. Ran 243 tests in 12.125s. OK (skipped=11, expected failures=3). |
| Explicit-data unittest corpus gate (`uv run python -m unittest discover -s tests` with the runner's `MATHGRAPH_DATA` and the zero-skip output filter) | Exit 1. Ran 243 tests in 12.121s. FAILED (failures=4, errors=7, expected failures=3). |

The runner staged the discovery inputs and the blueprint-pairs file. The
`idx_blueprint`, `idx_elaborated` and `idx_full` alignment indices were absent,
so the zero-skip corpus verification remains pending with those inputs. For
example, the exact failure begins `AssertionError: corpus idx_elaborated not
built under /home/agent/mathgraph-run/repo/mathgraph-data/artifacts`.
Full logs, the JSON and this note are in `$MATHGRAPH_ARTIFACT_DIR`. Any follow-up
Beads tracking for the missing corpus verification belongs to the host.

## Host verification

The host reproduced both reported lifts to absolute tolerance `1e-12` using
the staged histories and cache. With the full local corpus,
`MATHGRAPH_DATA="$PWD/mathgraph-data" .venv/bin/python -m pytest -q tests`
reported 307 passed and 3 expected failures.
