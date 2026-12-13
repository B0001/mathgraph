# Cascade equivalence and sign blindness of qDRIFT selection: results (mathgraph-1qqh)

At the naphthalene SqDRIFT hardware depths, the exact qDRIFT ensemble P selects
the same subspaces as the classical cascade C. It also selects the same subspaces
as qDRIFT run on three sign-scrambled Hamiltonians. Exact time evolution
distinguishes those same scrambles. Both preregistered primary verdicts therefore
came out as predicted:

* **H1: cascade-equivalent at hardware depth.**
* **H2: sign-blind.** The control passes.

The evidence is empirical, for fixed seeds and finite circuit ensembles. It is
not a proof. On the D1 Krylov grid, sign awareness appears in five of the six
small systems at moderate depth, but not in naphthalene up to L = 200.

All numbers below come from `results/mathgraph-1qqh.json`. The preregistration is
[mathgraph-1qqh-prereg.md](mathgraph-1qqh-prereg.md), committed at `aad1e0f`
with SHA-256 `b8d807bb60e3cc32729a0f5f7b26bddf921d6e83918985f79cc7e3e461d69689`.
The scorer re-read and re-hashed it at start. `verify_cascade` recomputes every
decision from the JSON and reports `verified`.

## Primary cells (naphthalene, V partition, paper timing)

Each cell pools t = k = 1, 2, 3, with 2000 circuits per k.

| drawing | N | E1 = TV(P,C) | E2 = max_s TV(P,P'_s) | noise TV(P,P₂) | Pr(ν>0) | max \|dE\| det, C / P' (µHa) | max \|dE\| str (µHa) |
|---|---:|---:|---:|---:|---:|---:|---:|
| plain | 10 | 0.00022 | 0.00028 | 0.0143 | 0.0015 | 0.00 / 0.00 | 0.00 |
| plain | 15 | 0.00090 | 0.00112 | 0.0683 | 0.0057 | 1.90 / 1.90 | 0.00 |
| plain | 25 | 0.00154 | 0.00148 | 0.1322 | 0.0192 | 3.33 / 5.50 | 0.00 |
| rails | 10 | 0.00162 | 0.00151 | 0.0313 | 0.0265 | 4.74 / 3.30 | 0.00 |
| rails | 15 | 0.00342 | 0.00178 | 0.1670 | 0.0465 | 4.30 / 11.72 | 0.00 |
| rails | 25 | 0.00496 | 0.00395 | 0.2353 | 0.1133 | 15.02 / 23.63 | 0.00 |

* **Thresholds.** Every primary cell is below E ≤ 0.05 and |dE| ≤ 0.5 mHa by
  at least a factor of 10. String-level differences are at roundoff (≤ 3e-14 Ha).
* **H2 control.** Exact evolution under H'_s differs strongly from exp(−iHt)F at
  t = 1, 2, 3. TV(X(H), X(H'_s)) is 0.307, 0.383 and 0.496. The determinant
  selection at M* = 2324 is worse by +3.65, +4.43 and +4.67 mHa. String
  selection at m* = 131 is worse by +0.66, +0.83 and +1.18 mHa. Every s
  meets the TV ≥ 0.2 condition.
* **Sampling noise.** The fresh-draw noise floor (0.014–0.235) is 10–100 times
  larger than E1 or E2. At this ensemble size, the choice of qDRIFT draws matters
  far more than coherence or coefficient signs.
* **Theorem bound.** Under the same-draw coupling, E1 and every TV(P, P'_s) stay
  below Pr(ν > 0). This holds in all 150 S1 cells (gate `theorem_bound`). The
  bound is loose: in the small systems Pr(ν > 0) reaches 0.76 while E1 stays
  ≤ 0.026.

## Secondary and descriptive arms

**S1 secondary partitions (naphthalene, all N).**

| arm | λ | max E1 | max E2 | max \|det dE\| (C or P') | max \|str dE\| |
|---|---:|---:|---:|---:|---:|
| NO (fermionic_floor.normal_order) | 85.43 | 0.0019 | 0.0004 | 0.074 mHa | 0.020 mHa |
| IBM groups (public rule) | 108.99 | 0.0032 | 0.0033 | 0.052 mHa | 0.020 mHa |

The IBM generators are sign-reduced, single-mask and Hermitian. Their true
coefficients rebuild the V sector Hamiltonian to 3.7e-14 in norm, which
confirms the JW right-to-left convention.

**S1 small exports (V and NO, N/n from 0.36 to 3.1).** E1 ≤ 0.026 and
E2 ≤ 0.024 throughout, even where N exceeds the mask rank. Determinant-level
dE values of 1–2 mHa occur in a few cells, for example h2o plain N = 5,
dE(P vs C) = +1.75 mHa. With M* between 3 and 180 they reflect single swaps at
near-ties. The fresh-draw P₂ gives larger swings, up to 22.5 mHa (h6) and
16.4 mHa (n2), so these are not evidence of interference. Naphthalene's
largest |dE(P₂ vs P)| in S1 was 1.02 mHa.

**S2, D1 Krylov grid (V).** P uses 4000 walks. C is the exact Markov chain
K^{kL}e_F, so E1 here also contains the Monte Carlo error of P. N_pm is the
first depth with E2 ≥ 0.2 or max_s |dE(P vs P'_s)| ≥ 1.6 mHa.

| system | n | N_pm | E2 at the largest r (or L) | noise TV there |
|---|---:|---|---:|---:|
| naphthalene | 20 | **not reached** (L ≤ 200) | 0.037 | 0.008 |
| h2o | 14 | r = 1/4 (L = 84) | 0.119 | 0.0001 |
| beh2 | 14 | r = 4 (L = 3883) | 0.101 | 0.0001 |
| h6_chain_r2.0 | 12 | r = 1/16 (L = 205) | 0.198 | 0.0007 |
| n2_cas66_r1.6 | 12 | r = 1/4 (L = 615) | 0.202 | 0.0003 |
| h2o_cas44 | 8 | r = 1/4 (L = 348) | 0.300 | 0.0002 |
| h4_chain_r1.5 | 8 | r = 1/16 (L = 119) | 0.268 | 0.0006 |

* **Sign awareness grows with depth.** In the small systems E2 increases
  monotonically with r, and the sign-scramble energy shifts reach 3–50 mHa,
  far above the P₂ energy noise.
* **The cascade gap opens too.** In h6 and h4, E1 also reaches 0.26–0.28 at
  r = 4. There the exact cascade over-weights singles relative to P, for
  example h6 at r = 1/16: 0.104 versus 0.087.
* **Naphthalene stays nearly sign-blind.** It remains well below N_pm. One
  exception: at L = 10 and 25, dE(P vs C) = −3.26 and −3.57 mHa at
  determinant level, so the exact chain ranks better than the 4000-walk P.
  At L = 25 the walk ensemble's own noise TV is 0.17, larger than E1 = 0.12.

**Fig. 7 arm (naphthalene, plain, V, 500 circuits per k, 512 shots).**

| N | ρ(f, \|c\|) over the component, P / C / P'_1 | top-1000 ρ, P / C / P'_1 | log-log slope, P / C / P'_1 | TV(P,C) exact |
|---:|---|---|---|---:|
| 5 | 0.164 / 0.164 / 0.164 | 0.503 / 0.503 / 0.503 | −1.360 / −1.361 / −1.360 | 0.0002 |
| 20 | 0.229 / 0.230 / 0.227 | 0.574 / 0.558 / 0.566 | −1.445 / −1.439 / −1.440 | 0.0005 |
| 50 | 0.405 / 0.408 / 0.403 | 0.490 / 0.490 / 0.488 | −1.550 / −1.540 / −1.541 | 0.0095 |

* **The paper's "concentration re-weighting" is classical.** With N, the
  component-wide correlation with the FCI amplitudes rises from 0.16 to 0.41
  (0.43 in the infinite-shot law). **The classical cascade C reproduces it, and
  so does qDRIFT with scrambled signs (all three P'_s).** Each matches P within
  the preregistered 0.05 in ρ and 10% in slope at N = 50. The re-weighting is
  therefore a property of the classical, sign-blind hop process. It is not
  quantum interference, and it does not use the Hamiltonian's signs.
* **The top-1000 ranks do not improve.** Their correlation does not increase
  monotonically: 0.50, 0.57, then 0.49.

## Gates (E0) and budget

* **qins replay.** cascade.py matched the `fermionic_walk.c` kernel on all 12,000
  circuits of the qins V paper-timing N = 10 cell. The largest difference was
  7.8e-16. The recomputed cell penalty, 10.0964 mHa, equals the qins record to
  5e-15 Ha.
* **Norms and tests.**
  * S1 and Fig. 7: per-circuit norm and cascade-law errors ≤ 3.1e-15.
  * S2 walks: ≤ 1.8e-12.
  * ks6i tests: 7 passed.
* **Inputs and reproduction checks.**
  * All eight input hashes match.
  * The qins setup checks pass. Every partition, including NO, reconstructs
    its sector H to 1e-9.
  * M* and m* reproduce qins/13ph (paper 2324/131, D1 2625/131) and n1oc.
* **Theorem bound.** It holds in all cells.
* **Budget.** One invocation, 5,697 s wall. The peak-RSS estimate, the main
  process plus 6 × the worker maximum, was 2.52 GB, within the 8 h and 8 GB limits.

## Interpretation and limits

* **Scope.** The verdict applies to hardware-depth (N ≤ 25), paper-timed qDRIFT
  ensembles on naphthalene CAS(10,10). For selection, the qDRIFT circuits act
  as a classical, coefficient-sign-blind cascade there. The same circuits'
  exact time evolution is strongly sign-dependent.
* **What the comparisons measure.** The equivalence was measured under the
  same-draw coupling. It compares ensembles conditioned on the same draws.
  Independent draws (the noise floor) differ much more.
* **What the study omits.** Exact circuit probabilities are used throughout,
  except in the Fig. 7 shot arm. The study does not reproduce SQD
  configuration recovery or hardware noise.
* **D1 grid.** The longer D1 schedule leaves this regime in the small systems.
  It does not leave it in naphthalene up to L = 200 rotations per Krylov step.
* **ν_e column.** Omitted, because mathgraph-z8kj is still open.

## Provenance and reproduction

* **Revision.** The scored run executed at `aad1e0f` with the study code
  uncommitted (`dirty_worktree: true`). Its files are committed unchanged in
  the follow-up commit. SHA-256 at run time:
  * `cascade_study.py`: ad2920ea0355927611a8ce5d5b3f6ce34bf4533feba0ec0a1d723865a334b77e
  * `verify_cascade.py`: f28967f185befcf9cb11904a57b2ec1fa5557445931320d1e628690e4c19e48c
  * `cascade.py`: 50291a7cedba2ddb866633da51137032cd60dfe15c51597bb81fe639cc6d2cdc
  * `coherent_floor.py`: ccb5ccc40f78e11dc2c6cf59b4a9cc69235bc8b1fbafaf4aae23e77e72f525c6
  * `results/mathgraph-1qqh.json`: dab35a150568762d6ca65973faffec3a723f4cdb227f798928a86c74f17aa38b
* **Code change.** `coherent_floor.DATA` now honours `MATHGRAPH_DATA`. The
  default path is unchanged.
* **Environment.** The run used the qins isolated environment (Python 3.13.14,
  numpy 2.4.6, scipy 1.15.3, pyscf 2.13.1, networkx 3.7). It was run without
  the thread-limit exports, which the worker's shell policy blocked.
* **Artifacts.** Per-cell arrays and scores (120 MB) and the run log are in the
  run's artifact directory (`1qqh-cells/`, `study-run1.log`), not in the patch.

```bash
py=(uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3
    --with pyscf==2.13.1 --with networkx==3.7 --with pytest python)
"${py[@]}" -m mathgraph.discovery.cascade study --out results/mathgraph-1qqh.json \
    --cache "$MATHGRAPH_ARTIFACT_DIR/1qqh-cells"     # repeat until it prints COMPLETE
uv run python -m mathgraph.discovery.verify_cascade
uv run python -m pytest tests/test_cascade.py tests/test_cascade_study.py
```

## Host verification (2026-12-13)

The study was rerun on main with a fresh cell cache. Main had merged this
bead with mathgraph-p7qx and mathgraph-z8kj, and the code under test was
unchanged from b5dc791.

```bash
MATHGRAPH_DATA=$PWD/mathgraph-data uv run --no-project --python 3.13 --with numpy==2.4.6 \
  --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7 --with pytest \
  python -m mathgraph.discovery.cascade study --out <file> --cache <dir>
```

- **Run.** It finished in one pass, 2,408 s on the laptop.
- **Decisions.** The same: "cascade-equivalent at hardware depth" and
  "sign-blind", with the control passing.
- **Record.** All 10,706 fields match the worker's record. The largest
  relative numeric gap is 0.
- **Differences.** Only three strings differ:
  - two invocation timestamps;
  - the preflight test tail, "11 passed" instead of "7 passed", because
    main's `tests/test_cascade.py` also carries the parity tests.
- **Verifier.** `python -m mathgraph.discovery.verify_cascade --json <file>`
  prints `verified`.
- **Committed record.** The host rerun is now `results/mathgraph-1qqh.json`.
