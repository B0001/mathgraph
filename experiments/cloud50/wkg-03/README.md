# Width sensitivity from relaxed detours

**Empirical verdict: FAIL.** The preregistered AP lift had to reach +0.05.
The negative detour count achieved AP 0.386211 and the negative endpoint
degree product achieved AP 0.734671, for a lift of −0.348460. The run
covered all 80 seed DAGs, including one empty graph, and scored 1,052
covers with 369 width increases. None of the seven high-detour covers
changed width, so the sampled and minimized witness fields are empty.
That subgroup is small, and the AP result measures ranking performance
across all covers. These measurements come from the command below and
are recorded at full precision in [result.json](result.json).

[The preregistration](prereg.md) defines the generator, endpoint
relaxation, and threshold. This experiment deletes an edge from a
synthetic cover graph and measures a change in the width of the
reachability poset. Its labels come from exact matching on the
recomputed strict reachability relation. The earlier masking, temporal
replay, degree-null and void studies concern dependency-link prediction.

Run from the checkout root at source revision
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1` with this experiment in its
working tree. The recorded run used CPython 3.14.10 and the standard library.

```sh
python3 -B -m unittest discover -s experiments/cloud50/wkg-03 -v
timeout 1500s python3 -B experiments/cloud50/wkg-03/run.py
```

The unit command returned `Ran 3 tests` and `OK`. The exhaustive oracle
checked 256 base widths, 1,024 post-removal widths and 1,024 detour scores.
The search exited 0 and checked score and width invariance under relabeling
on all 80 DAGs. With `MATHGRAPH_ARTIFACT_DIR` set, the runner exports
`wkg-03-edges.json` there. The artifact directory also holds
`wkg-03-search.log` and `wkg-03-oracle.log`.

The first attempt stopped after 17 complete graphs and 243 scored covers
with `AssertionError: ('width increment', 17, (5, 9))`. The implementation
had incorrectly asserted that deleting a single cover can increase width
by at most one. A four-layer regression demonstrates width 2 increasing
to 4 when the middle cover is removed. The corrected runner checks that
width cannot decrease. The rerun used the same preregistered definitions,
seeds and decision rule. The initial report, partial edge data and
stdout are in `wkg-03-initial-*` and `wkg-03-initial.log` in the artifact
directory.

## Repository checks

- `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests`
  returned `Ran 241 tests` and `OK (skipped=11, expected failures=3)`.
- `env -u MATHGRAPH_DATA uv run python -m pytest tests` returned
  `265 passed, 28 skipped, 3 xfailed`.
- The explicit corpus command below exited 1. The unittest result was
  `Ran 241 tests` and `FAILED (failures=4, errors=7, expected failures=3)`.
  The staged data lacked `idx_blueprint`, `idx_elaborated`, `idx_full`
  and the `idx_mathlib` fallback for `idx_full`. The experiment itself
  uses generated inputs. Logs are in `wkg-03-unittest.log`,
  `wkg-03-pytest.log` and `wkg-03-corpus-full.log` in the artifact directory.

```bash
(
  set -o pipefail
  MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" uv run python -m unittest discover -s tests 2>&1 |
    grep -xE 'OK( \(expected failures=[0-9]+\))?'
)
```

## Host review

Integrated on `main` from cloud run `cloud-qmEPipbx` on 2026-12-02.
`result.json` is still the cloud record described above.

- The worker log shows `prereg.md` written and hashed (`936cddf0…`) before
  `run.py` existed. The interrupted first run carries the same hash and
  stopped before computing any AP.
- macOS rejects `RLIMIT_AS`, so the reproduction command reported
  INCONCLUSIVE on the host. `run.py` now records `address_space_limit_error`
  and continues. Linux runs are unaffected. With that change, the
  reproduction command on macOS with CPython 3.15.2, from `403d6e0` with
  this directory in the working tree, gave the same denominators, metrics,
  verdict and oracle counts as `result.json`. Its `wkg-03-edges.json`
  matched all 1,052 cloud rows. `/usr/bin/time -l` reported a 24 MB peak RSS.
- `test_oracle.py` compares `assess` with brute-force antichains and path
  fans on all 1,024 adjacent-layer DAGs with layer sizes 2-2-2, 1-3-2 and
  1-2-2-1, in original and reversed labels. It also checks AP on every
  four-item ranking. The unit command now runs 6 tests and returns `OK`.
- A high detour count does not guarantee width invariance. Generator v1
  can produce layers (0, 1, 2), (3, 4, 5), (6, 7) with edges 0→3, 0→4, 0→5,
  1→4, 2→5, 3→6, 3→7, 4→6 and 5→7. Cover 0→3 has detour count 2, yet
  removing it raises width from 3 to 4, as
  `test_high_detour_cover_can_change_width` checks. The graph was
  constructed, not sampled, so the preregistered verdict stands.
- Host gates at `403d6e0` with this directory added:
  `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` ran
  268 tests and returned `OK (expected failures=3)`.
  `env -u MATHGRAPH_DATA uv run python -m pytest tests -q` returned
  `354 passed, 3 xfailed`. The corpus command above exited 0 with no skips.
