# mathgraph-juw.16 | bge-small versus TF-IDF on frozen matched rows

## Verdict

**EQUIVALENT on the registered primary set.** Bge-small gained 0.111 AP*
over structure alone, reproducing juw.7's reported gain. TF-IDF gained
0.120, and the bge-minus-TF-IDF interval spans zero. **SEMANTIC on the
horizon replication.** Bge-small cleared the registered 0.03 margin there.
The horizon set includes 375 evaluation positives and 16 training-only
positives. Its bge gain over structure reproduces juw.14's reported 0.153.

| Frozen rows | Rows | Positives | MT − MX ΔAP* [95% CI] | MX − M0 ΔAP* [95% CI] | MTX − MT ΔAP* [95% CI] | Spearman ρ |
|---|---:|---:|---:|---:|---:|---:|
| Next commit, 4 evaluation projects | 1,841 | 144 | −0.009 [−0.109, +0.061] | +0.120 [+0.057, +0.186] | −0.001 [−0.005, +0.004] | 0.609 |
| 180-day horizon, 7 evaluation and 5 training-only projects | 4,041 | 391 | +0.072 [+0.015, +0.117] | +0.081 [+0.015, +0.140] | −0.009 [−0.019, −0.001] | 0.645 |

| Project | Next-commit MT − MX | Horizon MT − MX |
|---|---:|---:|
| pfr | +0.072 | −0.076 |
| FLT | +0.049 | +0.071 |
| brownian-motion | +0.006 | +0.044 |
| sphere-eversion | −0.162 | +0.095 |
| carleson | | +0.154 |
| con-nf | | +0.090 |
| infinity-cosmos | | +0.126 |

The within-commit null's 2.5th, 50th and 97.5th percentiles were
[−0.061, −0.001, +0.057] for the primary set and [−0.050, −0.001, +0.049]
for the horizon. The fractions of null draws at or above the observed
difference were 0.606 and 0.003, respectively.

The EQUIVALENT decision covers all primary outcomes that satisfy neither
directional rule. With four primary project clusters, the interval still
allows sizable differences in either direction. The horizon comparison
changes both the prediction window and project mix, so the contrast between
cohorts cannot isolate the effect of the window. The evidence concerns
authored-edge prediction on matched rows. The SEMANTIC verdict measures
an advantage over the specified TF-IDF baseline, without identifying which
properties of the embeddings produced it.

All measurements above come from the reproduction command and are recorded
in [mathgraph-juw.16.json](../results/mathgraph-juw.16.json). The run completed
in 167.05 seconds on Linux aarch64 with Python 3.12.16 and NumPy 2.5.1.
The maximum absolute cached-versus-frozen cosine difference was
`1.1920928955078125e-7`. All pinned digests and replay checks passed.

## Reproduction

Use the harness in this patch on base revision
`566c0367836616fa9c4064d14f1336225320886e` with the staged r2 and r3 Git
histories and bge-small cache. The [preregistration](mathgraph-juw.16-prereg.md)
is the exact assigned bead description. The harness pins its SHA-256, the frozen
events, rows and mention flags, the census and the embedding cache. The JSON
records observed digests, the replayed Git tips, and scoring parameters.

```bash
(
  ulimit -v 4194304
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m mathgraph.discovery.temporal_lexical \
    --data "$MATHGRAPH_DATA" --out results/mathgraph-juw.16.json
)
```

The harness uses juw.6 replay and statement cleaning. It checks event pairs
and their preceding blueprint snapshots against the frozen events. For every
row it reconstructs both endpoint SHA-1 keys, checks their presence in the
pinned cache, and verifies the cached dot product against frozen `text_cos`
with an absolute tolerance of `2e-6` for cross-platform floating-point
differences. The rows store the cosine and omit endpoint hashes. Fits use the
frozen cosines. TF-IDF uses every uniquely labeled statement at the origin
and drops uppercase `REF`, the placeholder emitted by the reader. A statement
with no retained tokens contributes a zero vector.

Within each held-out project, the harness averages AP* across origins with
both classes, using juw.6's evaluation implementation with juw.7's tie
metric. It averages projects equally and uses a 10,000-draw percentile
project-cluster bootstrap. For the 1,000-draw null it permutes labels within
commit and refits both models in every draw. Spearman uses average ranks for
ties and includes the five training-only projects in the horizon set.

## Verification

| Command | Observed result |
|---|---|
| `uv run python -m pytest -q tests` with the staged `MATHGRAPH_DATA` | Exit 1. 4 failed, 285 passed, 3 xfailed, 24 errors in 6.92s. |
| `env -u MATHGRAPH_DATA uv run python -m pytest -q tests` | Exit 0. 285 passed, 28 skipped, 3 xfailed in 6.96s. |
| `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` | Exit 0. Ran 243 tests in 5.249s, `OK (skipped=11, expected failures=3)`. |
| Staged corpus unittest gate from `AGENTS.md` | Exit 1. Ran 243 tests in 5.222s, `FAILED (failures=4, errors=7, expected failures=3)`. |

The staged corpus gate fails in the existing `tests/test_corpus.py` with
`AssertionError: corpus … not built` under `mathgraph-data/artifacts`.
The named missing index requirements are `idx_full`, `idx_full/idx_mathlib`,
`idx_elaborated` and `idx_blueprint`. A host follow-up can stage these inputs
and rerun the gate. The full logs are in the artifact directory.

The focused test passed with `uv run python -m pytest -q tests/test_temporal_lexical.py` (1 passed in 0.17s). A run with `--data /nonexistent --out /dev/stdout` returned INCONCLUSIVE and identified the missing cache and census.
