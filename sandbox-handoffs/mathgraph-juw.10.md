# mathgraph-juw.10 full-candidate review queue

**INCONCLUSIVE.** The registered frozen-feature check fails at the Git first parent. The replay attempts every frozen primary matched row at both the frozen origin and the Git first parent. All 1,879 rows reproduce at their frozen origins. At the Git first parents, five pfr rows have different Lean-signature Jaccard values and one brownian-motion matched row no longer has both endpoints Lean-resolved. The eligible positive sets are identical between those two parent choices. The vectorized feature comparison against scalar features passes on the eligible matched pairs. The pinned digests all match and all required text embeddings are cached. The scorer exited 0 after writing the research verdict, with `ValueError: frozen replay or vectorized feature audit failed` recorded in the JSON.

The frozen `parent` field refers to the previous distinct blueprint snapshot in `temporal_score.replay`. I interpreted “parent p” for queue scoring and its registered feature check as the Git first parent, and checked the frozen snapshot separately to locate the discrepancy. The harness verifies that the blueprint blobs are identical between the two for every event commit. The Lean snapshots can differ. For example, at pfr event `9391b1b636ee20a828ee90221251b82293d41e9a`, the frozen origin is `61fbca1a5afcf0aede80c8e0f215fe0488b6c455` and the Git first parent is `5e6d29b323f643b7d1991202f4fe5ee57e8db94c`. Running `git -C "$MATHGRAPH_DATA/r2/bare/pfr.git" diff --stat 61fbca1a5afcf0aede80c8e0f215fe0488b6c455 5e6d29b323f643b7d1991202f4fe5ee57e8db94c -- '*.lean'` identifies a change to `PFR/entropy_basic.lean`. The results JSON contains the matched label pairs and both values for each discrepancy.

## Provisional measurements

The command below scored 152 positives in 68 commits, with a median of 2,841.5 eligible candidates and a maximum of 40,806 in brownian-motion. Training used the 1,841 frozen mention-free primary rows in juw.7 V1, with 144 positives and training-fold standardization. The project-weighted ΔR@50 was +0.17976, with a project-cluster 95% interval of [0.14896, 0.21056]. The failed frozen-feature check governs the verdict. The four-project interval describes empirical authored-edge prediction on these histories.

The table reports commit-weighted means. Precision uses the number of available review slots, `min(k, candidates)`. The capped random recall has the same denominator convention. The JSON also gives the requested literal `k / candidates` per commit and in aggregate. Commits enter the metric when they have at least one eligible positive. Reviews per true edge uses total reviewed slots divided by total expected hits across those queues, with a missing value for zero expected hits.

| Metric | M0 | M1 | Uniform random recall |
| --- | ---: | ---: | ---: |
| P@10 | 0.00987 | 0.05245 | |
| R@10 | 0.01535 | 0.19102 | 0.02935 |
| P@50 | 0.01369 | 0.02531 | |
| R@50 | 0.10343 | 0.29232 | 0.07542 |
| P@200 | 0.01421 | 0.01595 | |
| R@200 | 0.27295 | 0.38886 | 0.14398 |
| AP* | 0.02041 | 0.10350 | |
| Reviews per true edge at 50 | 246.67 | 62.83 | |

## Reproduction

Source revision `046909f8692190d43da27ce92724ea1b0b180392` plus the working-tree harness `mathgraph/discovery/temporal_queue.py` (SHA-256 `a83fbff730f7698e115a551dcedc9e3297cb051099a80824e962468b705cac0f`). The harness pins the verbatim [preregistration](mathgraph-juw.10-prereg.md), frozen event, matched-row and mention data, and the staged BGE cache. The repository and history revisions, input digests, audit witnesses, counts, exact metrics, elapsed time, and Linux peak RSS are in the [results JSON](../results/mathgraph-juw.10.json). Replay uses the pinned history tips and the existing juw.6 blueprint replay, using the staged bare repos and fresh clones. The cache was supplied by the host and attributed in the bead to its `62b8ce0` offline `temporal_score --embed-cache` run.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 bash -c 'ulimit -v 7812500; uv run python -m mathgraph.discovery.temporal_queue --data "${MATHGRAPH_DATA:-$PWD/mathgraph-data}" --out results/mathgraph-juw.10.json'
```

The run took 56.69 seconds with a peak RSS of 156,444 KiB, as recorded by the harness. The worker exposed two CPUs. The scorer checks the 3,600-second deadline and the command limits virtual memory to 8 GB. Frozen text cosine checks use a 2e-6 absolute tolerance for float32 variation across NumPy and BLAS builds. Other comparisons use 1e-12 absolute and relative tolerances.

## Verification

- `uv run python -m pytest -q tests` with the runner's `MATHGRAPH_DATA` set exited 1 with `4 failed, 279 passed, 3 xfailed, 24 errors in 10.82s`. Every failure or error was in `tests/test_corpus.py` and reported missing corpus indexes. Omitting the new test with `--ignore=tests/test_temporal_queue.py` reproduced the same 4 failures and 24 errors, with 278 passed and 3 xfailed. The run requires unstaged indexes under `mathgraph-data/artifacts` (`idx_full`, `idx_mathlib`, `idx_elaborated`, `idx_blueprint`).
- `env -u MATHGRAPH_DATA uv run python -m pytest -q tests` exited 0 with `279 passed, 28 skipped, 3 xfailed in 5.77s`.
- `uv run python -m pytest -q tests/test_temporal_queue.py tests/test_temporal_audit.py tests/test_temporal_score.py` exited 0 with `7 passed in 0.59s`.
- `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` exited 0 with `Ran 243 tests in 7.928s` and `OK (skipped=11, expected failures=3)`.
- The zero-skip corpus unittest gate ran with staged data and Bash `pipefail` and exited 1 with `FAILED (failures=4, errors=7, expected failures=3)` over 243 tests. The missing indexes prevent corpus verification.
- `bd prime` could not run because `bd` was absent. The supplied bead served as the source of scope, inputs, and acceptance rules.

The results JSON, this note, and the replay and test logs are copied to `$MATHGRAPH_ARTIFACT_DIR`.

## Host verification

The host rerun exactly matched the frozen-feature audit, all six witnesses,
the registered verdict, each project's recall@50 lift, the pooled lift, and
its bootstrap interval. Some secondary metrics differed slightly across
environments. For example, pooled M0 recall@200 was 0.272950 in the cloud
and 0.273178 on the host. The provisional metrics remain separate from the
registered decision. The full corpus-enabled host test suite reported
309 passed and 3 expected failures.
