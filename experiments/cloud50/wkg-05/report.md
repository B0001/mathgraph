# mathgraph-wkg.5 report

**FAIL on the preregistered empirical domain.** Adding normalized rank-interval
occupancy entropy to ridge cleared the required 10% error reduction in one of
three rotations. The bead requires two. Each fold had 256 training DAGs and
128 held-out DAGs. The search completed all 384 cases with zero skips.

| Held-out family | Baseline median absolute log error | Augmented median absolute log error | Relative reduction |
| --- | ---: | ---: | ---: |
| Layered | 1.013857 | 1.007798 | 0.60% |
| Interval order | 0.591886 | 0.931583 | −57.39% |
| Precedence tree | 1.771251 | 1.564828 | 11.65% |

The worst augmented residual was −13.094576 log units on interval-order seed 3,
an 11-vertex antichain with empty edge list and exactly 39,916,800 extensions
(11 factorial). The baseline residual was +0.575454. The decision rule acts
on fold medians, so this DAG illustrates the largest error while the fold
results establish the verdict.

The source revision, generator version, script digest, feature settings, fit
coefficients, denominators, exact metrics and witness are in
[verdict.json](verdict.json). The following exact command generated the JSON
and residuals on Python 3.14.10 using only the standard library.

```sh
d=experiments/cloud50/wkg-05
export PYTHONDONTWRITEBYTECODE=1
timeout -s KILL 1500 sh -ec '
  prlimit --as=4294967296 python3 -m unittest discover -s "$1" -vf
  prlimit --as=4294967296 python3 "$1/experiment.py" --output "$1/verdict.json" --residuals "$MATHGRAPH_ARTIFACT_DIR/wkg-05-residuals.jsonl"
' sh "$d"
```

The first preflight stopped before generation because the chain entropy
assertion used exact float equality. After correcting it to use a tolerance,
the command above exited 0. All three oracle tests and all three family
relabeling checks passed. An additional audit using NumPy 2.5.1 solved the
same ridge problem as least squares with appended penalty rows. It reproduced
all 768 held-out predictions and six median errors within absolute tolerance
1e-10, and verified the worst witness via the factorial formula.

The original cloud worker ran the repository checks with CPython 3.12.16
through uv.

- `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` exited 0.
  It ran 241 tests with 11 skips and 3 expected failures.
- `env -u MATHGRAPH_DATA uv run python -m pytest tests` exited 0.
  It reported 265 passed, 28 skipped and 3 xfailed.
- The skip-intolerant gate below exited 1. It ran 241 tests and reported
  `FAILED (failures=4, errors=7, expected failures=3)`. Every failure or
  error cited a missing `idx_full`, `idx_mathlib`, `idx_blueprint` or
  `idx_elaborated` in the staged corpus artifacts. The experiment generates
  its own DAGs and requires no corpus inputs.

```bash
set -o pipefail
MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" uv run python -m unittest discover -s tests 2>&1 |
  tee "$MATHGRAPH_ARTIFACT_DIR/wkg-05-corpus-suite.log" |
  grep -xE 'OK( \(expected failures=[0-9]+\))?'
```

The artifact directory holds `wkg-05-residuals.jsonl`, `wkg-05-search.log`,
`wkg-05-preflight.log`, `wkg-05-audit.log`, `wkg-05-unittest.log`,
`wkg-05-pytest.log` and `wkg-05-corpus-suite.log`. The worker read the
staged bead because `bd prime` could not run (`bd` was unavailable).

## Host reproduction

At checkout `3af46180cd02285cec02b04cc929d29d671657a8` with the worker
patch applied, CPython 3.12.13 passed all three oracle tests. The 384
held-out records matched the archived Linux run byte for byte. The verdict
JSON differed only in the checkout SHA and Python version. To reproduce
the comparison from the repository root with the local worker archive:

```sh
d=experiments/cloud50/wkg-05
r=.gc/artifacts/mathgraph-wkg.5
out="$r/host-review"
mkdir -p "$out"
timeout -s KILL 1500 sh -ec '
  .venv/bin/python -m unittest discover -s "$1" -vf
  .venv/bin/python "$1/experiment.py" --output "$2/verdict.json" --residuals "$2/residuals.jsonl"
' sh "$d" "$out"
tar -xOzf "$r/cloud-bWxmvDJz/results.tar.gz" results/wkg-05-residuals.jsonl | cmp - "$out/residuals.jsonl"
diff -u "$d/verdict.json" "$out/verdict.json"
```

The host had all required corpus inputs. These checks used
`UV_CACHE_DIR=/private/tmp/mathgraph-uv-cache` and recorded zero skips.

- `uv run python -m unittest discover -s tests` ran 268 tests with three expected failures.
- `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests`
  ran 268 tests and passed the zero-skip gate shown above.
- `uv run python -m pytest tests` reported 354 passed and three expected failures.
