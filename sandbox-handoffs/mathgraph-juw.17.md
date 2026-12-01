# mathgraph-juw.17 proof-to-statement similarity

**SURVIVE.** Adding proof-to-statement cosine and the number of endpoints with
proofs raised held-out AP* by **0.0817**, with a 95% project-bootstrap interval
of **[0.0403, 0.1220]**. This cleared the registered 0.03 gain and positive
lower-bound thresholds. The replay verified 1,841 mention-free rows,
including 144 positives and 1,697 controls. Proof coverage on positives was
125/144 (86.8%), above the 40% gate. The run completed in 65.74 seconds.

| Project | Commits scored | Positive proof coverage | Control proof coverage | Full ΔAP* | Proof cosine alone ΔAP* |
|---|---:|---:|---:|---:|---:|
| pfr | 27 | 48/53 | 723/742 | +0.0213 | +0.0010 |
| FLT | 14 | 38/43 | 431/450 | +0.0686 | +0.0471 |
| brownian-motion | 16 | 28/34 | 311/370 | +0.0972 | +0.0990 |
| sphere-eversion | 10 | 11/14 | 94/135 | +0.1398 | +0.0109 |

The proof cosine alone added 0.0395 AP*, with a bootstrap interval of
[0.0059, 0.0770]. Its gain was near zero in pfr and small in sphere-eversion.
The full-model improvement in sphere-eversion was much larger with the
proof-count feature included. The full-model gain in pfr fell below 0.03
when considered on its own.

Across 1,000 within-commit label permutations, the null median was −0.0020
and the central 95% range was [−0.0562, 0.0673]. Eight draws reached or
exceeded the observed gain. The table and intervals come from the run below.

## Reproduction

Run from the checkout with the staged inputs under `MATHGRAPH_DATA`.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_proof \
  --data "$MATHGRAPH_DATA" --out results/mathgraph-juw.17.json
```

Base revision `566c0367836616fa9c4064d14f1336225320886e`, plus this working-tree
patch. The scoring harness SHA-256 is
`fcf055b14b419dfd8e357d26171b18fd32e09a3a5de0a5db9dabc86fe5b3a4e3`.
The [preregistration](mathgraph-juw.17-prereg.md), frozen inputs, cache digest,
seed, settings and history tips are recorded in the
[result JSON](../results/mathgraph-juw.17.json). The staged fresh census has
SHA-256 `8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34`.
The embedding cache was checked by digest. Statement cosine came directly from
the frozen rows, so the run needed no encoding.

The harness includes each uniquely labeled statement and each nonempty
concatenated proof as one document in the origin's IDF corpus. Empty cleaned
proofs contribute zero similarity. Coverage measures nonempty cleaned proof
text before the token filter. The snapshot reader uses the same association
rules as juw.7, so coverage depends on which proof blocks that reader attaches
to a label. Commit AP* is averaged over commits containing both classes within
each project, then averaged equally across projects. The within-commit null
shuffles labels and refits each LOPO model. The project bootstrap resamples the
four held-out project differences.

The experiment concerns prediction of first authored edges on these four
histories within the matched, mention-free primary cohort. The verdict is
empirical evidence for this cohort.

## Verification

- `env -u MATHGRAPH_DATA uv run python -m pytest -q tests` returned exit 0
  with 285 passed, 28 skipped and 3 xfailed in 7.00 seconds.
- `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` ran
  243 tests and returned `OK (skipped=11, expected failures=3)`.
- With the staged `MATHGRAPH_DATA` inherited, `uv run python -m pytest -q tests`
  returned exit 1 with 4 failed, 285 passed, 3 xfailed and 24 errors.
  The zero-skip corpus unittest gate also returned exit 1 after 243 tests,
  with 4 failures, 7 errors and 3 expected failures. The failure messages
  identify missing corpus artifacts `idx_full`, `idx_elaborated`,
  `idx_blueprint` and `idx_mathlib` under `mathgraph-data/artifacts`.
  The bead staged histories, a census and an embedding cache.
- `git diff --check` passed.

The result JSON, this note and the verification logs are exported in
`$MATHGRAPH_ARTIFACT_DIR`.
