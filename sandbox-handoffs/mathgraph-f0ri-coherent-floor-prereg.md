# mathgraph-f0ri pre-registration: coherent versus incoherent sampling in Pauli-qDRIFT SKQD

Registered 2026-12-12, before any molecular run of the quantities scored below.
Plan: coherent-floor discovery (beads mathgraph-6f5t Lean, mathgraph-f0ri numerics,
mathgraph-l04h SqDRIFT Theorem 1').

## Theory being tested

One qDRIFT step draws Pauli term j with probability p_j = |c_j|/lam and applies
V_j = exp(-i theta sgn(c_j) P_j). With Ubar = sum_j p_j V_j = cos(theta) I - i sin(theta) H/lam and
Q(X) = sum_j p_j V_j X V_j^dag, for every N and every reference psi0:

    Q^N(rho0) = Ubar^N rho0 (Ubar^N)^dag + C_N,   C_N >= 0,   Tr C_N = 1 - ||Ubar^N psi0||^2.

Consequences: the sampling probability of every bitstring has the coherent floor
P_N(b) >= |<b| g(H)^N psi0>|^2 with g(E) = cos(theta) - i sin(theta) E/lam; the coherent part stays
in the (N_alpha, N_beta) sector of psi0, so the expected leakage is at most Tr C_N.

## What had been seen before registration

- A planning pilot on a toy model (random spinless fermions, 8 sites, 4 particles, seed 1) that is
  not part of this benchmark. It showed the identity to 1e-14, C_N >= 0, and leakage <= Tr C_N. It
  also showed incoherent dominance of single-excitation sampling at shallow depth (99%, 95%, 42%,
  12% and 3% incoherent at N = 4, 16, 64, 256 and 1024, with lam^2 t^2 = 67).
- The six exported Hamiltonians' input quantities only, listed in the table below.
- Code validation that computes no scored quantity:
  - The 3-qubit exhaustive oracle tests (`tests/test_coherent_floor.py`, 3 pass).
  - Replication of chem `SPEC_qdrift_krylov` G4: our walk's max leakage matches chem's
    `qdrift_krylov` to 2.8e-17, 3.5e-18 and 0 at L = 50, 400 and 2000 (seeds 0-2, R = 20, M = 6).
  - The numpy conversion reproduces chem's sector FCI energy, HF energy and Krylov dt on all six
    systems.
  - Single-walk timings.
- Nothing else was computed or inspected for any molecule: no coherent weights, coherent
  shares, mean leakages, floor slacks, M* or selection energies.

| system | qubits | Pauli terms (no I) | sector dim | lam (no I) | dt = pi/width | lam dt |
|---|---|---|---|---|---|---|
| h2o_cas44 (oracle) | 8 | 104 | 36 | 6.912 | 0.5097 | 3.523 |
| h4_chain_r1.5 (oracle) | 8 | 184 | 36 | 5.654 | 0.8913 | 5.039 |
| h2o | 14 | 1085 | 441 | 71.999 | 0.0373 | 2.686 |
| beh2 | 14 | 665 | 1225 | 21.517 | 0.1655 | 3.560 |
| h6_chain_r2.0 | 12 | 918 | 400 | 12.836 | 0.6101 | 7.832 |
| n2_cas66_r1.6 | 12 | 1310 | 400 | 15.033 | 0.3218 | 4.838 |

## Inputs (pinned)

`mathgraph-data/qchem/<name>.json`, written by
`PYTHONPATH=../chem ../chem/.venv/bin/python mathgraph/discovery/coherent_floor_export.py mathgraph-data/qchem`
at chem `4f990d82b63501a8b8833814db12d6361a38f73a` (qiskit 2.5.0, qiskit-nature 0.8.0, pyscf 2.13.1).
Geometries are in the export's `SYSTEMS`; all use STO-3G with chem's `build_molecular_hamiltonian`
defaults. SHA-256:

```
bc5c5808ff518436a92e5f9454927f68a4d03ca6ffb6bdc233421f6be8ef830b  h2o_cas44.json
5b3b9acd05261c02ddae1df7d31fbba3df0cb10d9c7a38bc778f9cfeddbf8cf5  h4_chain_r1.5.json
1f994d0ca2ef7b23c2ae15b82388adfe9fef825364e126ac2f2fd2bf7237fdd2  h2o.json
edff82430de069ce5c9243e5bc2c7ac411bab18fe7a8a4068171e0f693f20e71  beh2.json
9115a13eacbbc1a3ec6e685616f55d6ffbdb41512e2083f7463b030705cf43ef  h6_chain_r2.0.json
a11cf222b3f939922d0ee5ac4dba802959b0443a7aa227568c88504d0f56a6b2  n2_cas66_r1.6.json
```

## Exact definitions

- **Hamiltonian.** H = sum of the chem JW Pauli terms with the identity term dropped (it is a
  global phase). lam = sum |c_j|, p_j = |c_j|/lam. psi0 is the HF determinant. S is the set of
  bitstrings with the HF's (N_alpha, N_beta), with alpha on the low qubits.
- **Krylov.**
  - d = 5 states, k = 0..4, at times k dt.
  - dt = pi / (E_max - E_min) over the full Fock space (chem's default), and T = (d-1) dt.
  - Grid r in {1/16, 1/4, 1, 4}, where r = N_total / (lam T)^2.
  - L = ceil(r (d-1) lam^2 dt^2) rotations per Krylov step, theta = lam dt / L, N_k = k L.
  - The walk is chem `qdrift_krylov`'s: L i.i.d. draws per Krylov step, continued across k.
- **Monte Carlo.**
  - R = 4000 walks per (system, r) cell.
  - The generator is `numpy.random.default_rng([20261212, i, j])`. Here i is the index in
    (h2o_cas44, h4_chain_r1.5, h2o, beh2, h6_chain_r2.0, n2_cas66_r1.6) and j the grid index.
- **Pooled distributions** over k = 0..4, restricted to S:
  - P_mc(b) = mean_k mean_walks |<b|W psi0>|^2
  - P_ex(b) = mean_k |<b|exp(-i H k dt) psi0>|^2
  - P_coh(b) = mean_k |<b|g(H)^{N_k} psi0>|^2
- **Ground-state weights.** pi(b) = |<b|E_0>|^2, for the sector ground state E_0.
- **Coherent share.**
  - rho_coh = sum_b pi(b) mean_{k>=1} |<b|g(H)^{N_k} psi0>|^2 divided by
    sum_b pi(b) mean_{k>=1} P_mc,k(b).
  - k = 0 is excluded because it is psi0 for every method.
  - The standard error is rho_coh times the standard error of the per-walk denominator divided by its mean.
- **Top-M error.** e_M(P) = lowest eigenvalue of H on the M bitstrings of S with the largest P,
  minus E_0. Ties go by index, and bitstrings with P <= 1e-20 are never selected.
- **M\* and dE.** M\* = min{M : e_M(P_ex) <= 1.6 mHa}, and dE = e_{M\*}(P_mc) - e_{M\*}(P_ex).

## Decisions

**E0, gate.** All of the following must hold, or the verdict is KILL.

- G4 replication: the max leakages match chem's to 1e-10.
- On both oracle systems, in every cell and at every k >= 1, from exact density matrices:
  - min eig C_N >= -1e-10
  - |Tr C_N - (1 - ||Ubar^N psi0||^2)| <= 1e-10
  - leakage <= Tr C_N + 1e-10
  - the pooled P_mc lies within the two-sided Maurer-Pontil empirical-Bernstein band (delta = 1e-3,
    Bonferroni over S) of the exact pooled diagonal.
- In every cell of every system: P_coh(b) <= P_mc(b) + EB(b) for all b in S, with the one-sided
  bound at delta = 1e-3 / |S|. The familywise false-alarm rate is at most 1e-3 per cell, given the theorem.

KILL means no H2 or H3 verdict is reported. The definitions are fixed and a new registration is
filed.

**H2, consistency check.** The closed form largely fixes the outcome. On the four main systems
at r = 1/16:

- incoherence-dominated if rho_coh < 0.2 on at least 3
- coherence-dominated if rho_coh > 0.5 on at least 3
- otherwise mixed

If any standard error exceeds 0.05, the verdict is inconclusive and the run is repeated once with
`--walks 8000`, whose verdict is final.

**H3, primary.** Does randomization hurt determinant selection at the shallowest depth? On the
four main systems at r = 1/16:

- neutral-or-helpful if dE <= 0.5 mHa on at least 3
- harmful if dE >= 1.6 mHa on at least 3
- otherwise mixed

**Interpretation, fixed now.**

- neutral-or-helpful: shallow qDRIFT picks determinants as well as exact evolution at the
  matched subspace size, through the incoherent part that the floor theorem does not certify.
- harmful: the depth that coverage theory requires is the operative regime.
- mixed: the effect is system-dependent.

**H4, descriptive.** No decision rule. Reported quantities:

- mean and max leakage per k against Tr C_N
- coherent weight per k
- dE at r = 1/4, 1 and 4
- e_{M\*} for the coherent and ground-state-oracle rankings
- supports
- G4 mean leakage against the bound in chem's convention, with the identity kept and lam = 11.217

**Verdict types.**

- E0 on the oracle systems is an exact check on finite instances; elsewhere it is a test with
  controlled false alarms.
- H2 and H3 are empirical evidence on four molecules, with P_mc estimated from 4000 walks.

## Bounds and stopping

- At most 6 h wall time and 8 GB of memory on the laptop.
- One rerun, only for an inconclusive H2.
- No other reruns, parameter changes or system changes after the run starts.

## Outputs and reproduction

- `results/mathgraph-f0ri.json` records the git revision, this file's SHA-256, input SHA-256s,
  parameters, per-cell metrics and verdicts.
- `uv run python -m mathgraph.discovery.coherent_floor run --out results/mathgraph-f0ri.json`
- `uv run python -m pytest tests/test_coherent_floor.py`

## Limitations stated in advance

- This is Pauli-string qDRIFT, chem's scheme, not SqDRIFT's grouped fermionic excitations,
  which conserve particle number.
- P_mc estimates the infinite-shot circuit average. Top-M selection is a proxy for finite-shot
  sampling.
- Minimal basis and small active spaces, with exact statevector simulation and no device noise.
