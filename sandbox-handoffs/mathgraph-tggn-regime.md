# mathgraph-tggn: regime and guarantee-gap table for published SqDRIFT hardware runs

## Decision rule (fixed before the first run)

The p7qx and 1qqh measurements were already public when this rule was
written. N_guar and N_cl had not been computed.

- **Claim.** For each row, "N_hw < N_cl << N_guar" is true iff N_hw < N_cl and
  N_guar ≥ 10 N_cl. It is evaluated separately for N_guar under Theorem 1′ and
  under SqDRIFT Theorem 1, and for both N_cl variants below. The headline uses
  the support-based N_cl. A row without N_guar gets no verdict.
- **N_guar.** This is the smallest integer N with a strictly positive coverage
  floor. It uses d = 3 Krylov states at t = 1, 2, 3, so T = 3, together with
  a = |γ₀|√β/d and δ = 0.01.
  - Theorem 1′ (`mathgraph-l04h`): N > (λT)²/a.
  - SqDRIFT Theorem 1 (Eqs. 16–18 and 52–58, with the bias and fluctuation
    terms of ε): ε = (λT)²/N + λT√(11 ln(2^{n+1}/δ)/N) < a.
  - The fluctuation term alone, 11 ln(2^{n+1}/δ)(λT/a)², is recorded for
    comparison with f5t6 Table 3.
  - λ is the 1-norm of the V partition. n is the number of spin orbitals.
- **β and |γ₀| (optimistic, as in f5t6 Table 3).** β is the M\*-th largest
  ground-state weight and |γ₀| is the HF overlap.
  - Small exports and naphthalene use the exact sector ground state, with
    M\* = `S1.M_star` of mathgraph-1qqh (exact-evolution ranking at the paper's
    times).
  - Coronene uses mathgraph-gfml's top 10⁶ |c|² of the D = 10⁷ arm-P SQD state.
    Its M\* is the first Fig. 5a grid D whose read-off energy, taken from the
    same solution, is within 1.6 mHa of DMRG (−916.29043 Ha). If M\* lies in
    (D_prev, D], the weight at rank D_prev + 1 is an upper bound on β. For
    M\* > 10⁶ that is the 10⁶-th weight. |γ₀| is bounded above by the square
    root of the largest weight.
  - Both bounds favour SqDRIFT's guarantee, so the gap claim stays
    conservative. While the weights are missing, β and N_guar are null with
    status "pending mathgraph-gfml".
- **N_cl (descriptive).** Replay cost per circuit is N × S(N). S(N) is
  min(fitted mean support, 2^N, cap). The fit is a least-squares fit of
  ln(mean support) on N over the p7qx grid N = 5, …, 25, made for the row's
  drawing rule and pooled over k.
  - The cap is the system's (N_α, N_β) sector dimension, or 2^qubits for rows
    without a staged Hamiltonian.
  - N_cl is the first N at which this cost reaches 10¹² operations.
  - Secondary variant: the same log-linear fit applied to p7qx CPU seconds
    per circuit, converted at 10⁹ operations per CPU second.
- **N_hw.** This is the largest published depth, cited by line in
  `results/mathgraph-9bx0.json`. The six small exports have no hardware run.
  They take SqDRIFT's largest hardware depth, N = 25, and use 1qqh's plain V
  cells at that depth.

## Reproduce

```bash
uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 \
  --with networkx==3.7 python -m mathgraph.discovery.cascade regime --out results/mathgraph-tggn.json
uv run python -m pytest tests/test_cascade_regime.py
```

- **Environment.** Naphthalene's ground state needs SciPy and PySCF, so the
  run uses the qins isolated environment. The project environment has
  neither.
- **Coronene inputs.** `--coronene-weights` defaults to
  `mathgraph-data/gfml/weights-P-N20.npy` and `--coronene-sqd` to
  `mathgraph-data/gfml/sqd.jsonl`. Coronene's M\* comes from the read-off
  energies of the same arm-P N = 20 solve.
- **Idempotent.** Two runs in the same tree gave byte-identical output.
- **Run.** Worker run at 6a156ff with a dirty tree (this diff). Coronene
  weights were absent, so the coronene rows are pending.

## Results (worker run)

Every entry is a field of `results/mathgraph-tggn.json`.

**Systems** (`systems.*`). β and |γ₀| come from the exact sector ground state.
M\* is 1qqh `S1.M_star`. N_pm is 1qqh `decisions.N_pm`, given as L, the
rotations per Krylov step on the D1 grid, with the grid r in brackets.

| system | n | λ_V | M\* | β | \|γ₀\| | N_pm | N_guar Thm 1′ | N_guar Thm 1 | Thm 1 fluctuation only |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| h2o_cas44 | 8 | 36.59 | 3 | 1.81e-3 | 0.998 | 348 (1/4) | 8.52e5 | 7.18e9 | 7.18e9 |
| h4_chain_r1.5 | 8 | 24.43 | 16 | 2.53e-4 | 0.866 | 119 (1/16) | 1.17e6 | 3.04e10 | 3.04e10 |
| h2o | 14 | 244.57 | 21 | 1.54e-4 | 0.987 | 84 (1/4) | 1.32e8 | 5.34e12 | 5.34e12 |
| beh2 | 14 | 94.14 | 11 | 7.56e-4 | 0.986 | 3883 (4) | 8.83e6 | 1.61e11 | 1.61e11 |
| h6_chain_r2.0 | 12 | 46.93 | 180 | 5.49e-6 | 0.565 | 205 (1/16) | 4.49e7 | 1.52e13 | 1.52e13 |
| n2_cas66_r1.6 | 12 | 77.04 | 137 | 5.38e-5 | 0.468 | 615 (1/4) | 4.67e7 | 6.12e12 | 6.12e12 |
| naphthalene | 20 | 123.73 | 2324 | 6.69e-7 | 0.910 | not reached (L ≤ 200) | 5.55e8 | 4.71e14 | 4.71e14 |
| coronene | 48 | 749.48 | pending | pending | pending | not run | pending | pending | pending |

**Rows** (`rows[*]`). N_hw citations are in `rows[*].citations`. The measured
columns are taken at N_hw.
- Coronene's measured columns come from p7qx: the mean and max are pooled
  over k = 1, 2, 3, and TV(P, C) is the maximum over k.
- The other systems' measured columns come from 1qqh's S1 plain V cells. That
  run recorded neither per-circuit supports nor ν histograms, so those columns
  are null; Pr(ν > 0) is given instead.
- N_cl is the support-based variant, with the sector cap in brackets.

| row | N_hw | 2^N_hw | mean / max support | E[2^ν] | Pr(ν>0) | TV(P,C) | N_cl | N_guar/N_hw (1′ / 1) | claim (1′ / 1) |
|---|---:|---:|---|---:|---:|---:|---:|---|---|
| h2o_cas44 (protocol) | 25 | 3.4e7 | n/r | n/r | 0.183 | 7.2e-4 | 2.78e10 (cap 36) | 3.4e4 / 2.9e8 | false / false |
| h4_chain_r1.5 (protocol) | 25 | 3.4e7 | n/r | n/r | 0.310 | 2.4e-3 | 2.78e10 (cap 36) | 4.7e4 / 1.2e9 | false / false |
| h2o (protocol) | 25 | 3.4e7 | n/r | n/r | 0.210 | 4.7e-3 | 2.27e9 (cap 441) | 5.3e6 / 2.1e11 | false / true |
| beh2 (protocol) | 25 | 3.4e7 | n/r | n/r | 0.056 | 9.8e-4 | 8.16e8 (cap 1225) | 3.5e5 / 6.4e9 | false / true |
| h6_chain_r2.0 (protocol) | 25 | 3.4e7 | n/r | n/r | 0.192 | 3.5e-3 | 2.50e9 (cap 400) | 1.8e6 / 6.1e11 | false / true |
| n2_cas66_r1.6 (protocol) | 25 | 3.4e7 | n/r | n/r | 0.082 | 2.8e-4 | 2.50e9 (cap 400) | 1.9e6 / 2.4e11 | false / true |
| naphthalene hardware | 25 | 3.4e7 | n/r | n/r | 0.019 | 1.5e-3 | 1.57e7 (cap 63504) | 2.2e7 / 1.9e13 | **true / true** |
| coronene r3 (ibm_boston, eff) | 20 | 1.0e6 | 23.4 / 576 | 1.016 | 0.016 | 3.6e-3 | 197 | pending | pending |
| coronene r2 (ibm_aachen, plain) | 25 | 3.4e7 | 4.04 / 108 | 1.002 | 0.002 | 4.8e-4 | 380 | pending | pending |
| Mn-salen (2611.18071) | 15 | 3.3e4 | – | – | – | – | 197 | no Hamiltonian | – |
| NSM (2611.35955) | 20 | 1.0e6 | – | – | – | – | 197 | no Hamiltonian | – |
| Zundel 40q (2611.11084) | 2 | 4 | – | – | – | – | 380 | no Hamiltonian | – |
| Zundel 52q (2611.11084) | 3 | 8 | – | – | – | – | 380 | no Hamiltonian | – |

In this table, n/r means not recorded by 1qqh.

**N_cl fits** (`cost_fits`). Fit of ln(mean support) on N:
- eff: 0.947 + 0.1088 N;
- plain: −0.017 + 0.0573 N.

Fit of ln(CPU s per circuit) on N:
- eff: −3.443 + 0.0674 N;
- plain: −5.078 + 0.0511 N.

For the coronene rows, the timing variant gives N_cl = 154 (eff) and
235 (plain). Both claim variants are reported for those rows once N_guar
exists. Coronene's sector cap of 7.3e12 does not bind. The
follow-up rows use the coronene fit of the matching drawing rule and a
2^qubits cap. That makes their N_cl a coronene-calibrated proxy only.

## Verdicts

- **Naphthalene (hardware, N_hw = 25): the claim holds under both theorems.**
  - N_cl = 1.6e7. This is set by the 63,504-dimensional sector: the
    extrapolated support saturates near N ≈ 190, and beyond that exact
    replay is dense sector evolution.
  - Theorem 1′ needs N_guar = 5.6e8, 35 × N_cl, a ratio N_guar/N_hw of 2.2e7.
  - SqDRIFT Theorem 1 needs 4.7e14, a ratio of 1.9e13.
- **The six small STO-3G exports: the claim is false under Theorem 1′ (6 of
  6).**
  - Their sectors have only 36 to 1225 determinants, so exact replay costs at
    most N × dim per circuit. It reaches 1e12 operations only at
    N_cl = 8e8 to 3e10, beyond Theorem 1′'s N_guar of 9e5 to 1.3e8.
  - Under SqDRIFT Theorem 1 the claim holds for h2o, beh2, h6 and n2. It is
    false for the two 8-qubit controls: h2o_cas44 has N_guar 7.2e9 < 10 N_cl,
    and h4 has 3.0e10 ≈ 1.1 N_cl.
  - The failure says these systems are classically trivial at every depth.
    It is not a guarantee at hardware depth.
  - N_hw < N_cl holds everywhere, and N_guar/N_hw ≥ 3.4e4 everywhere.
- **Coronene: pending mathgraph-gfml.** N_hw < N_cl holds for both runs:
  20 < 197 (r3, eff) and 25 < 380 (r2, plain). The gap part needs β. The
  host should rerun the same command once
  `mathgraph-data/gfml/{weights-P-N20.npy,sqd.jsonl}` exist. The `case`
  field then records whether M\* > 10⁶, which makes the 10⁶-th weight an
  upper bound.
- **Follow-up papers (Mn-salen, nuclear shell model, Zundel).** N_hw and
  2^N_hw are complete. There is no Hamiltonian or ground state here, so
  N_guar and the claim are undetermined. Zundel's N_hw = 2 to 3 gives at
  most 8 strings per circuit.

The thresholds are exact closed forms, but they come from an optimistic,
explicitly stated premise. That premise ignores the Krylov degradation of β
and does not verify premise (E). The verdict is a computation over that
premise, not a proof that a guarantee fails. With d = 4, counting the
k = 0 vector as SqDRIFT's appendix does, N_guar rises by 4/3 under
Theorem 1′ and by about 16/9 under Theorem 1. That would only widen the gap.

## Caveats

- **N_hw for the small exports.** No hardware run exists. They use the
  SqDRIFT protocol's largest depth (9bx0 line 40) as a surrogate.
- **Naphthalene's qubit count** (20) comes from the export, not from 9bx0.
- **Small-system M\*** follows 1qqh's paper-timing ranking. For h6 that gives
  M\* = 180, against 171 in f0ri. As a result, β (5.5e-6) is smaller than in
  f5t6 Table 3 (8.5e-6).
- **Coronene M\*** uses the Fig. 5a read-off construction on a coarse D grid.
  The bound on β assumes that the truncated-vector energy decreases with D.

## Host verification (2026-12-13)

- **Rerun.** The worker's diff was applied to main at 552edd4, and the
  reproduce command above was rerun on the host.
- **Output.** `results/mathgraph-tggn.json` is the host output. Compared
  field by field with the worker's file, the only difference is
  `source_revision` (552edd4 vs 6a156ff). `dirty_worktree` is true on the
  host as well, because the tggn files were uncommitted at run time.
- **Gates.** All pass on the host.

  | Run | Tests | Result | Skips |
  |---|---|---|---|
  | `uv run python -m unittest discover -s tests` | 303 | OK (expected failures=3) | 0 |
  | Corpus run with `MATHGRAPH_DATA=$PWD/mathgraph-data` | 303 | OK (expected failures=3) | 0 |
  | `uv run python -m pytest tests` | 444 collected | 441 passed, 3 xfailed | — |

- **Coronene.** The rows stay pending until mathgraph-gfml's
  `weights-P-N20.npy` and its read-off energies are in `mathgraph-data/gfml/`.
  Then the same command is rerun.
