# Naphthalene coherent-floor selection (mathgraph-qins)

Frozen 2026-12-12 from 00ccfcae8de0ee62b422ef3cf4dd41636fd421b7 before
generating any naphthalene integrals or running any molecular calculations.
The [f0ri](mathgraph-f0ri-coherent-floor-prereg.md) and
[zn2s](mathgraph-zn2s-prereg.md) results are known. I predict a harmful
shallow selection penalty. This is a single-molecule empirical replication.

## System and oracle

Use the singlet naphthalene geometry in Å on p. S-11 of
[Ghosh et al.](https://www.rsc.org/suppdata/c6/sc/c6sc05036k/c6sc05036k1.pdf#page=11)
and the canonical HF setup in [SqDRIFT v3, IV and Appendix E](https://arxiv.org/html/2508.02578v3).
Run PySCF 2.13.1 (the local chem environment, paper used 2.4.0), RHF/cc-pVDZ,
AVAS C 2pz with canonicalization and threshold 0.2. Freeze the other occupied
orbitals. Export the active one- and two-electron spatial integrals and core
constant once, record SHA-256, then read only. Require 10 active electrons in
10 spatial orbitals, HF occupying the first five in each spin. Compute sector
FCI with PySCF Davidson. Report the squared HF overlap against the published
0.81 (diagnostic, no fitting or orbital changes).

Use the [zn2s partition](mathgraph-zn2s-prereg.md#frozen-inputs-and-partition)
directly from the real integrals. For sorted pairs i<j, k<l take
(ik|jl) − (il|jk) with spin deltas on each density, and for singles take
the effective one-body matrix with equal spins. Drop absolute coefficients
at most 1e-12 Ha, omit the scalar and retain all other terms including
projectors. Order by rank, creators, annihilators. With λ the sum of
absolute coefficients, draw independently with p_j = |c_j|/λ. Apply
exp(−iθ sign(c_j) h_j). The mean step is
U(θ) = I − (1−cos θ) diag(K) − i sin(θ) H/λ with K the probability of
an active draw per determinant. Use exact statevectors in the 20-bit
basis, alpha low, storing only the (5,5) sector (63,504 entries) or its
reachable component. Every excitation preserves both counts. Check against
the full sector before reducing. Use sparse actions and exponential action
for exact evolution, and lowest eigenvalues of selected principal submatrices.

## Two fixed schedules

D1 and the paper count rotations differently. Measure both at
N = 10, 25, 50, 100, 200 in order. Never vote across depths or schedules.

* Primary D1 (f0ri with zn2s walks). N replaces the per-step length L.
  Start at HF, pool k = 0..4, continue each walk with N draws per increment
  at θ = λ dt/N, giving kN draws at k dt. Use dt = π / full Fock spectral
  width. Obtain both extremes across particle counts 0..20 with minimal
  absolute spin projection for each (spin-independent Hamiltonian, each
  spin multiplet contains that projection).
* Paper timing (secondary). Use k = 1,2,3 at dt = 1. Start each circuit
  at HF with N draws and θ = λ k/N. Use independent sequences across k.
  Only this schedule has N rotations per circuit for all k. Neither schedule
  reproduces finite shots, spin-string recombination or SQD postprocessing.

In each cell use R = 4000 independent walks (triples for paper timing),
NumPy default_rng([20261212, 6, schedule, grid_index]) in walk, time,
draw order with zero-based indices. Average determinant probabilities
equally over times and walks to get P_mc. Pool exact exp(−i k dt H) and
mean-step powers applied to HF similarly to obtain P_ex and the coherent
floor. Use the f0ri empirical Bernstein bound on walk-level pooled
probabilities (sample variance, one-sided delta 0.001/63504 per determinant).
Report weights by time, support and leakage (identically zero by construction).

## Gates and decisions

* E0 requires the existing four-mode oracle and small dense comparisons
  for the new implementation. Require convergence, matching HF and FCI
  energies to 1e-8 Ha, sparse H action vs PySCF on a seeded normalized
  sector vector to 1e-9 in norm, sector and selected eigenpair residuals
  below 1e-8, state norm-squared errors at most 1e-9 for exact and sampled
  evolution, and no floor violation outside the band in any cell. Carry
  forward the already passed f0ri and zn2s small-system controls. Failed
  gates kill the measurement and suppress decisions.
* Use the D1 thresholds per molecule at the shallowest N = 10. The
  three-of-four aggregation is inapplicable here. Other depths are descriptive.
  H2 is the ratio of coherent to sampled probabilities weighted by sector
  ground-state probabilities and averaged over k > 0. Below 0.2 means
  incoherence-dominated, above 0.5 coherence-dominated, otherwise mixed.
  Estimate SE as the ratio times relative SE of the sampled denominator.
  If shallow SE exceeds 0.05 repeat that schedule once at R = 8000 with
  the same seeds. If still above 0.05 H2 is inconclusive.
* H3 ranks by decreasing probability with low bit index first on ties.
  Exclude probabilities ≤ 1e-20. Use up to M eligible determinants.
  M* is the first exact-evolution prefix with ground energy error ≤ 1.6 mHa.
  Check the preceding prefix. At M*, the sampled minus exact selection
  energy is neutral-or-helpful at ≤ 0.5 mHa, harmful at ≥ 1.6 mHa and
  mixed otherwise. Report actual selected counts if support runs out.
  Report coherent and ground-state rankings descriptively.
* Stop at 12 h or 16 GB on the laptop. Incomplete execution or undefined
  M* is inconclusive. No tuning, other seeds or repeats. Record failures
  and link a new bead before a revised search.

## Reproduction

Use the sibling chem Python 3.13 environment (NumPy 2.4.6, SciPy 1.15.3,
PySCF 2.13.1) and a C compiler. Run export only for an absent input.

    export OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    ../chem/.venv/bin/python -m mathgraph.discovery.naphthalene_export
    ../chem/.venv/bin/python -m pytest tests/test_{coherent_floor,fermionic_floor,naphthalene_floor}.py
    ../chem/.venv/bin/python -m mathgraph.discovery.naphthalene_floor --out results/mathgraph-qins.json

Input path is `mathgraph-data/qchem/naphthalene_cas1010.json`. The output
will include source revision, input and protocol digests, parameters, gates,
measurements and verdicts.
