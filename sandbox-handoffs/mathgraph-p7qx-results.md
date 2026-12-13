# mathgraph-p7qx results: exact classical replay of SqDRIFT's coronene circuits

Verdict (primary `eff` = V + rails, scored against
[the preregistration](mathgraph-p7qx-prereg.md)): **P1, P2 and P3 are all
confirmed.** The run stayed within budget, using 0.99 CPU-h and 1.34 GB peak
worker RSS. The control (`plain`) and the secondary (`ibm`) give the same
verdicts. These are exact per-circuit laws over the drawn circuits, which is
an exhaustive result for those 45,000 circuits. Statements about the infinite
qDRIFT ensemble are empirical evidence from 1000 circuits per cell.

Source: [results/mathgraph-p7qx.json](../results/mathgraph-p7qx.json), produced by

```bash
uv run python -m mathgraph.discovery.cascade coronene \
  --data /Users/benjaminhess/Downloads/mathgraph/mathgraph-data \
  --out results/mathgraph-p7qx.json \
  --npz-dir .gc/artifacts/mathgraph-p7qx/local-sCJBYE/results/coronene-replay --workers 2
```

- Revision: d001c63 with the uncommitted cascade.py diff of this bead
  (script sha256 ec7651f0…, recorded in the JSON).
- Inputs: coronene_cas2424.json sha256 b74ca321…; coronene_cas2424_ibm_groups.json
  sha256 379e470b….
- numpy 2.x as recorded. Wall 4066 s with 2 spawn workers. CPU 3567 s,
  including children. Peak RSS was 1.34 GB per worker and 0.09 GB for the
  parent.
- lambda_V = 749.479 (106,058 terms) and lambda_IBM = 590.829 (145,800 groups).
  theta = k lambda / N with t = 1.
- 45 cells: 3 rules × N in {5, 10, 15, 20, 25} × k in {1, 2, 3}. Each cell has
  1000 circuits and 1024 shots each from P, C and P'.

## Predictions (eff, 15 cells)

| N | max support (k=1/2/3) | median support | Pr(nu=0) (k=1/2/3) | max TV(P,C) | max TV(P,P') |
|---|---|---|---|---|---|
| 5 | 20 / 20 / 32 | 3–4 | 0.999 / 0.998 / 0.997 | 0.00047 | 0.00000 |
| 10 | 104 / 58 / 56 | 6 | 0.994 / 0.994 / 0.998 | 0.00164 | 0.00095 |
| 15 | 184 / 186 / 234 | 9–10 | 0.993 / 0.986 / 0.990 | 0.00296 | 0.00095 |
| 20 | 225 / 576 / 284 | 14–15 | 0.985 / 0.987 / 0.981 | 0.00360 | 0.00219 |
| 25 | 1048 / 588 / 666 | 18–19.5 | 0.983 / 0.984 / 0.979 | 0.00363 | 0.00176 |

- P1 confirmed. Max support is at most 1048, against 2^N (32 to 3.4e7). The
  median is at most 2^(N/2) in every cell. The tightest case is N = 5: a
  median of 4 against a threshold of 5.66.
- P2 confirmed by a wide margin. The lowest Wilson 95% lower bound at
  N <= 15 is 0.977. nu is 1 in almost all nu > 0 circuits; one circuit has
  nu = 2 (N = 20, k = 3).
- P3 confirmed. Every TV is at most 0.0037, more than 13 times below 0.05.
  The same holds at N = 25, which was not scored.
- Mechanism (descriptive). The rails rule accepts many excitations that are
  inactive on the current support. Mean |K| (gates that hop on some path) is
  2.0 at N = 5 and 6.8 at N = 25. Plain drawing gives 0.3 to 1.7. Most drawn
  rotations act as identity on the reachable strings, so supports and
  nullities stay small.

## Control and secondary (descriptive)

- `plain` (V, i.i.d. draws): max support 120, median 1 to 2.5, Pr(nu=0) at
  least 0.996, and every TV at most 0.0013. P1 to P3 are confirmed.
- `ibm` (qiskit-fermions groups, sign-reduced members, intersects-both): max
  support 252, median 1 to 6, Pr(nu=0) at least 0.989, and every TV at most
  0.0013. P1 to P3 are confirmed.

## Checks

- Theorem consistency held in all 45 cells: TV(P, C) <= Pr(nu > 0) and
  TV(P, P') <= Pr(nu > 0). This is the same-draw coupling bound.
- Dense closure re-simulation passed on 450 circuits (10 per cell, 0 skipped).
  Each ran over F XOR span(drawn masks), up to 2^22 strings, using
  per-block `eigh`. Max |P_dense - P_sparse| = 5.3e-14 and max
  |C_dense - C_sparse| = 5.3e-14, both <= 1e-12.
- Mass conservation: |sum P - 1|, |sum C - 1| and |sum P' - 1| are at most
  2.2e-13.
- Kill criterion: never reached. The support bound is 2^rank <= 2^25 < 5e7,
  and the observed max was 1048. The rejection-sampler switch was not needed.
- IBM group conversion: `ibm_generator` matches dense Jordan–Wigner operator
  strings, including unsorted adjoints and scrambled pairs
  (`tests/test_cascade.py`).

## Deviations and limits

- The NPZ files (`{P,C,Pscr}-{eff,plain,ibm}-N{N}.npz`, 3.8 MB total) are in
  the run artifact directory, `coronene-replay/`, not
  `mathgraph-data/coronene-replay/`. The worker cannot write shared data; the
  host should copy them. Columns: k (uint8), circuit (uint16), det (uint64)
  and count (uint16), one row per unique determinant per circuit.
- Before the scored run, a 20-circuit smoke run (N in {5, 25}, all rules) was
  inspected to check correctness and cost (artifact `smoke.json`). The
  preregistered rules were already written and did not change.
- TVs are between exact mixtures over the 1000 drawn circuits per cell. They
  do not cover the infinite ensemble.
- Pr(nu_e = 0) was not reported: mathgraph-z8kj was open.
- The secondary IBM rule keeps diagonal groups in the draw, as in the pinned
  lambda of 590.83. The tutorial's Python path filters them out.

## Host verification (2026-12-13)

The replay was rerun on main at b5dc791. That revision merges this bead with
the parity refinement: the permutation-sign helper is renamed `perm_sign`,
and the data root reuses `DATA`.

```bash
MATHGRAPH_DATA=$PWD/mathgraph-data uv run python -m mathgraph.discovery.cascade coronene \
  --out results/mathgraph-p7qx.json --npz-dir <dir> --workers 2
```

- **Record.** All 1,552 JSON fields match the worker's record, apart from
  timings, revision, command and script hash. The comparison uses a relative
  tolerance of 1e-12; no field needed it.
- **Samples.** All 45 NPZ files have identical contents up to row order. The
  pool returns cells in completion order, so rows are not ordered alike.
- **Committed record.** `results/mathgraph-p7qx.json` is the host rerun:
  2,974 CPU-s and 1,646 s wall, within budget. Its `dirty_worktree` flag is
  set by uncommitted files that belong to other beads.
- **Sample location.** The NPZ files are installed in
  `mathgraph-data/coronene-replay/` for mathgraph-gfml.
