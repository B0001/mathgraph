# mathgraph-wkg.12 — Nonbacktracking spectrum under leaf perturbations

**PASS on the preregistered finite domain.** The driver generated 63
instances and reduced them to 42 exact isomorphism classes. All 47 eligible
pairs shared the nonbacktracking spectrum within their strata. The
tree-size histogram separated 17/47 pairs, the core-distance marginal
separated 40/47, and the joint attachment profile separated 47/47.
The lift over tree size was 30/47 (63.83 percentage points), above the
preregistered 15-point threshold. The driver skipped no instances, found
no remaining candidate collisions and passed 63/63 relabel checks and
126/126 exact trace checks.

The smallest baseline collision consists of a square with unit paths at
adjacent vertices versus a square with unit paths at opposite vertices.
Both have characteristic polynomial `x^4 (x^4 - 1)^2`. The exact edge
lists are in [results.json](results.json). On this family, the joint profile
encodes all attachment data up to the dihedral action on the cycle.
The result covers the tested cycles with two pendant paths. Other core
families and branching attachments were outside the experiment.

## Reproduction and provenance

Source checkout `7ca55b5f40927739f7a57a238f1f5a91c20af4b1`.
[preregistration.md](preregistration.md) was written before running the
oracle or experiment. The reproduction command generates every measurement
above, including the per-stratum denominators and the witness.

```sh
python3 experiments/cloud50/wkg-12/run.py > experiments/cloud50/wkg-12/results.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s experiments/cloud50/wkg-12 -v
uv run python -m unittest discover -s tests
uv run python -m pytest tests
```

- The local oracle ran 2 tests and returned `OK`. It checks labels and
  feature invariance over every permutation in the six-vertex subdomain
  and confirms rejection of a wrong cycle length by the trace check.
- Repository unittest ran 241 tests and returned
  `OK (skipped=11, expected failures=3)`.
- Repository pytest returned `265 passed, 28 skipped, 3 xfailed`.
- The zero-skip corpus gate below exited 1 with
  `FAILED (failures=4, errors=7, expected failures=3)` after 241 tests.
  The corresponding missing-input skips became failures or class setup
  errors. Staged data contained `blueprint_pairs.jsonl` and lacked the
  `idx_blueprint`, `idx_elaborated`, `idx_full` and `idx_mathlib` indices.
  These inputs are independent of the graph experiment. A zero-skip
  verification requires a checkout with the indices staged.
- The cloud runner supplied the bead inline. `bd prime` returned
  `/bin/sh: 2: bd: not found`. Beads status and integration are host-owned.

```bash
set -o pipefail
MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests 2>&1 |
  grep -xE 'OK( \(expected failures=[0-9]+\))?'
```

Logs are in `MATHGRAPH_ARTIFACT_DIR` as `wkg-12-oracle.log`,
`wkg-12-unit.log`, `wkg-12-pytest.log`, `wkg-12-corpus.log` and
`wkg-12-run.stderr`.
