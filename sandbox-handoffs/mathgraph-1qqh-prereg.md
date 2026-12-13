# Cascade equivalence and sign blindness of qDRIFT selection (mathgraph-1qqh)

Registered 2026-12-13 from `d001c63` before any scored run. The study code
(`mathgraph/discovery/cascade_study.py`) does not exist yet at registration.
Its only pre-registration contact with the inputs was a timing probe: support
sizes and milliseconds for 30 naphthalene circuits, with no endpoint computed.
The known results are the [path-mask theorem](mathgraph-ks6i-theorem.md)
(T1-T5 confirmed; T6 corrected), the [9bx0 protocol pin](mathgraph-9bx0-novelty.md),
and the qins, 13ph, zn2s and n1oc selection results. The bead also discloses
exploratory in-memory naphthalene probes with other seeds. Those probes gave
E1 = 0.0004 to 0.036 and E2 = 0.009 to 0.033. I therefore expect
"cascade-equivalent" and "sign-blind" at hardware depth. This study gives
empirical evidence for fixed seeds and a finite circuit ensemble. It is not a proof.

## Statement

* **H1.** At the naphthalene SqDRIFT hardware depths, the exact qDRIFT
  ensemble P and the classical cascade C of mathgraph-ks6i select equivalent
  subspaces.
* **H2.** P is sign-blind. Sampling with a sign-scrambled Hamiltonian H'
  gives the same subspaces, while exact time evolution exp(-iHt) is sign-aware.
* **Descriptive.** The regime map of E1 and E2 against N/n (S1) and r (S2) on
  the six small exports, the onset N_pm of sign awareness on the D1 grid, the
  NO and IBM secondary arms, and the Fig. 7 importance-ordering arm.

## Inputs, read-only (SHA-256)

System index i follows this order.

| i | system | spin-orbitals n | SHA-256 |
|---|---|---:|---|
| 0 | naphthalene_cas1010 | 20 | ead68ac98c510ccdbea856ec58ff9a8feda0f18a6d5f749f44f60afa9e80646b |
| 1 | h2o | 14 | 1f994d0ca2ef7b23c2ae15b82388adfe9fef825364e126ac2f2fd2bf7237fdd2 |
| 2 | beh2 | 14 | edff82430de069ce5c9243e5bc2c7ac411bab18fe7a8a4068171e0f693f20e71 |
| 3 | h6_chain_r2.0 | 12 | 9115a13eacbbc1a3ec6e685616f55d6ffbdb41512e2083f7463b030705cf43ef |
| 4 | n2_cas66_r1.6 | 12 | a11cf222b3f939922d0ee5ac4dba802959b0443a7aa227568c88504d0f56a6b2 |
| 5 | h2o_cas44 | 8 | bc5c5808ff518436a92e5f9454927f68a4d03ca6ffb6bdc233421f6be8ef830b |
| 6 | h4_chain_r1.5 | 8 | 5b3b9acd05261c02ddae1df7d31fbba3df0cb10d9c7a38bc778f9cfeddbf8cf5 |
| - | naphthalene_cas1010_ibm_groups | 20 | 9cc4e3e758fe5dafae9527676ac738abe390d808520e785390d7b0bc98f1658f |

All files live under `$MATHGRAPH_DATA/qchem/`. A hash mismatch kills E0.

## Partitions and gates

F is the HF determinant (`hf_index`). Every circuit gate is exp(-iθ σ_j g_j),
where σ_j = sign(c_j). The angle is θ = kλt/N with t = 1, and λ is the 1-norm
of the partition in use. Rejection does not change θ.

* **V (primary).** For naphthalene, use `naphthalene_floor.coefficients`
  (1,904 terms, λ_V = 123.726). For the small systems, use
  `fermionic_floor.recover`. The scalar is excluded. Here
  g_j = `cascade.fermion(I, J, 1)`: an excitation pair plus its adjoint, or
  a number projector when I = J.
* **NO (secondary).** Apply `fermionic_floor.normal_order(V terms, hf_index)`.
  Each term is (I, J, d, n, h), and g_j = `cascade.fermion(I, J, 1, n, h)`.
  The partition uses its own λ_NO.
* **IBM (secondary, naphthalene only).** Draw each of the 4,785 groups with
  weight w_g = mean |c| (λ = 108.985). The group generator is the sum of its
  member strings, each with coefficient sign(c_t). A string's ordered ladder
  actions [[dagger, mode], ...] act right to left. The annihilator a_m needs
  bit m set and the creator needs it clear. Each action contributes the JW
  sign (-1)^popcount(bits below m), as in `cascade.ladder`, and then flips
  bit m. E0 requires every group to be single-mask and Hermitian on the full
  (5,5) sector. With true coefficients c_t, the sum over all groups must also
  reproduce the V sector Hamiltonian on a seeded unit vector to 1e-9 in norm.

**Drawing rules.**

* *Plain.* N i.i.d. draws with p_j = |c_j|/λ (`cascade.draw` without a predicate).
* *Effective.* Use `cascade.draw` with a predicate. The sets start at
  creatable = ~F and annihilable = F, and an accepted term adds all of its
  modes, including spectators, to both sets. V and NO use `cascade.rails`.
  A term with no rails (I = J = (), an NO projector) is accepted only if
  one of its spectator modes has been touched, that is, if it lies in both
  sets. IBM uses the public rule: accept when the group's mode support meets
  both the creatable and the annihilable set.

**Sign scramble.** For each partition and s in {1, 2, 3}, draw
u = default_rng([20261213, i, 0, 10·q + s]).integers(0, 2, size = #terms),
where q = 0 for V, 1 for NO and 2 for IBM. Set ε_j = 1 − 2u_j for
off-diagonal terms (mask ≠ 0) and ε_j = 1 for diagonal terms. H'_s replaces
c_j by ε_j c_j, so in the circuits g_j becomes ε_j g_j. Each P'_s
reuses the draws of P.

## Schedules and arms

The seed for every stream is numpy default_rng([20261213, i, j, s]). The
stream index s is 0 for the primary draws of P, C and P'_s, 4 for the
noise-floor draws and 5 for shots. Index j = 0 is reserved for the scramble
signs above.

**S1, paper timing.** Use t = 1, k ∈ {1, 2, 3} pooled equally, and
N ∈ {5, 10, 15, 20, 25}. Use R = 2000 circuits per (system, N, k, drawing).
Cells are enumerated by partition (V, NO, then IBM for naphthalene only),
then drawing (plain, effective), then N in increasing order. The cell index
is j = 1 + position. For each cell, loop r = 0..R−1 and k = 1, 2, 3, with
one `cascade.draw(part, N, rng, F, predicate)` call per (r, k). Every
circuit is simulated exactly over int bitstrings by `cascade.evolve`.

* P is the mean over the 3R circuits of |<b|W|F>|².
* C is the mean of the per-circuit cascade laws, `evolve(law=True)`.
* P'_s is P on the same draws with the gates ε_j g_j.
* The noise floor P₂ is P on fresh draws (s = 4) under the same rule.
* Pr(ν > 0) is the fraction of primary circuits with ν(W) > 0, from
  `cascade.structure`.

**S2, D1.** These cells have index j = 101 + grid index. Use 5 times
k = 0..4 at k·dt, with dt = π / (full Fock width). Each walk starts at F and
continues with L draws per increment at θ = λdt/L. The probabilities of the
5 states are pooled, and there are 4000 walks. For the small systems, use
r ∈ {1/16, 1/4, 1, 4} and L = `fermionic_floor.step_length` (the zn2s grid).
For naphthalene, use the qins D1 lengths L ∈ {10, 25, 50, 100, 200}. Draws
come from `rng.choice(#terms, size=(rows, 4, L), p)` over consecutive row
blocks in walk, step, draw order. The walks run with the `fermionic_walk.c`
kernel on the full (N_alpha, N_beta) sector, using V only.

* P'_s uses the same draws with the edge signs of the off-diagonal terms
  multiplied by ε_j.
* P₂ uses fresh draws (s = 4).
* C is the exact Markov chain, C = mean_k K^{kL} e_F. Here K = I − diag(colsum T) + T,
  and T[b, a] = sin²θ Σ_j p_j [a ≠ b is an edge of term j].
* Pr(ν > 0) is not computed in S2.

**Controls.** X(H) is the exact pooled probability vector under
exp(−iHt)F. It pools k = 1, 2, 3 at t = k for S1 and k = 0..4 at k·dt for
S2. X(H'_s) is the same vector with the V Hamiltonian scrambled as above.
Naphthalene uses sparse `expm_multiply`, and the small systems use dense
`eigh`.

**Fig. 7 arm (descriptive, naphthalene).** Use plain drawing, V,
N ∈ {5, 20, 50} with j = 201, 202, 203, 500 circuits per k, k = 1, 2, 3 and
t = 1. Run the arms P, C and P'_s on the same draws (s = 0). Each circuit
and arm, in the order P, C, P'_1, P'_2, P'_3, receives 512 shots from
`rng.multinomial` on its exact per-circuit law (shot stream s = 5). Pool the
counts over circuits, giving frequency f = count / 768000. Rank determinants
by exact FCI |c_I| (descending, ties by lower sector index), over the
15,912-determinant V-reachable component. For each arm and N, report:

* Spearman ρ(f, |c_I|) over the component and over the top 1000 FCI ranks;
* the OLS slope of log10(f + 1/768000) against log10(rank) over ranks 1..1000;
* the same quantities for the exact (infinite-shot) pooled P, C and P'_s.

C (or P') "reproduces the re-weighting" if, at N = 50, its top-1000 ρ and
its slope are within 0.05 and 10% (relative) of the corresponding values
for P.

## Endpoints

All arms are probability vectors on the full sector. TV is half the L1
distance between them.

* **E1** = TV(P, C).
* **E2** = max_s TV(P, P'_s).
* **Noise-floor TV** = TV(P, P₂).
* **E3** is the singles mass: the probability on determinants with
  excitation level 1 relative to F. It is reported for every arm.
* **E4, determinant level.** M* comes from the exact ranking X(H) of each
  schedule, as in qins and n1oc. It is the first prefix of the decreasing
  X(H) ranking with ground-energy error ≤ 1.6 mHa, with ties broken by
  lower sector index. Probabilities ≤ 1e-20 are excluded, and the preceding
  prefix is checked. For an arm A, e_M*(A) is the lowest eigenvalue of H on
  the top-M* determinants of A (fewer if the support runs out, with the
  actual count reported) minus sector FCI. dE(P vs C) = e_M*(C) − e_M*(P),
  and dE(P vs P'_s) = e_M*(P'_s) − e_M*(P).
* **E4, string level (naphthalene only).** Cartesian string selection
  follows 13ph exactly (`naphthalene_floor.CartesianSelection`). m* comes
  from X(H). The error at m* is defined in the same way, and the string-level
  dE is formed in the same way.
* **E5, controls.** TV(X(H), X(H'_s)) and
  e_M*(X(H'_s)) − e_M*(X(H)) for each s.

## Decisions

The primary cells are naphthalene S1, partition V, N ∈ {10, 15, 25}, under
both the plain and rails drawings (six cells). Thresholds are in Ha:
0.5 mHa = 5e-4 and 1.6 mHa = 1.6e-3.

* **H1.**
  * "Cascade-equivalent at hardware depth" if every primary cell has
    E1 ≤ 0.05 and |dE(P vs C)| ≤ 0.5 mHa at both the determinant and string levels.
  * Otherwise, "not equivalent" if any primary cell has E1 ≥ 0.2 or
    |dE(P vs C)| ≥ 1.6 mHa at either level.
  * Otherwise, "mixed".
* **H2.** Apply these rules in order.
  1. "Not sign-blind" if any primary cell has E2 ≥ 0.2, or
     |dE(P vs P'_s)| ≥ 1.6 mHa for some s at either level.
  2. Otherwise, "uninformative" if the control fails. The control is
     naphthalene S1 X(H) against X(H'_s). It passes only if, for every s,
     TV ≥ 0.2 or |e_M*(X(H'_s)) − e_M*(X(H))| ≥ 1.6 mHa at the determinant level.
  3. Otherwise, "sign-blind" if every primary cell has
     E2 ≤ max(0.05, 2 × noise-floor TV) and |dE(P vs P'_s)| ≤ 0.5 mHa for
     every s at both levels.
  4. Otherwise, "mixed".

  Applying the energy conditions at both levels is my reading of the bead,
  which states the levels only for H1.
* **N_pm (descriptive).** For each system, N_pm is the first S2 grid point,
  in grid order, with E2 ≥ 0.2 or max_s |dE(P vs P'_s)| ≥ 1.6 mHa at the
  determinant level. If no grid point qualifies, report "not reached".
* Everything else is descriptive and enters no vote. This covers small
  systems, NO, IBM, S2 and Fig. 7. The small exports have 8-14
  spin-orbitals, so N = 25 exceeds the mask rank there. The ν_e column is
  omitted because mathgraph-z8kj is open.

## E0 gates (all required before scoring)

A failed gate kills the study and suppresses the decisions.

1. **qins replay.** cascade.py reproduces the qins V paper-timing cell
   N = 10. Draws come from default_rng([20261212, 6, 1, 0]) with size
   (4000, 3, 10). The per-circuit probabilities from `cascade.evolve` must
   match the `fermionic_walk.c` kernel within 1e-12 on all 12,000 circuits.
   The recomputed cell dE is compared with `results/mathgraph-qins.json`,
   descriptively.
2. **Norms.** The per-circuit norm error is ≤ 1e-12 for every S1 and
   Fig. 7 circuit in P, P'_s and P₂, and every cascade law sums to 1 within
   1e-12. S2 kernel walks keep the inherited qins/zn2s bound of 1e-9.
3. **Tests.** The ks6i tests pass: `python -m pytest -q tests/test_cascade.py`.
4. **Inputs and reconstruction.**
   * Input hashes match.
   * The qins setup checks pass: PySCF action, HF/FCI energies and the
     Fock spectrum.
   * `coherent_floor.check_system` passes for the small systems.
   * The partition H plus its scalar reproduces the sector H to 1e-9.
   * The IBM group checks above pass.
   * Naphthalene M* and m* equal the qins/13ph values: paper 2324/131 and
     D1 2625/131. Small-system D1 M* equals n1oc V M*.
5. **Theorem bound.** In every S1 cell, E1 and every TV(P, P'_s) are at most
   Pr(ν > 0) + 1e-12. This follows from T3 under the same-draw coupling.

## Bounds and outcomes

* **Budget.** At most 8 h of cumulative wall time on the laptop and at
  most 8 GB peak RSS. The scorer checkpoints each scored cell under
  `$MATHGRAPH_ARTIFACT_DIR/1qqh-cells/` and may be invoked repeatedly. It
  sums the wall time across invocations.
* **Inconclusive.**
  * A breach of either budget gives "inconclusive (budget)".
  * An undefined M* or m* gives "inconclusive".
* **No changes after registration.** No tuning, re-seeding or repeats.
  Errors in this text get a separate hash-pinned erratum before scoring.
  Falsified or inconclusive outcomes are recorded and get a linked bead.

## Outputs and reproduction

* `results/mathgraph-1qqh.json`: every cell, endpoint, gate and decision,
  with the input hashes, the source revision and this file's SHA-256.
* `sandbox-handoffs/mathgraph-1qqh-results.md`.
* `mathgraph/discovery/verify_cascade.py`: recomputes every decision from the JSON.

The run uses the qins isolated environment
(numpy 2.4.6, scipy 1.15.3, pyscf 2.13.1, networkx 3.7):

    export OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    py=(uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3
        --with pyscf==2.13.1 --with networkx==3.7 --with pytest python)
    "${py[@]}" -m mathgraph.discovery.cascade study --out results/mathgraph-1qqh.json   # repeat until complete
    "${py[@]}" -m mathgraph.discovery.verify_cascade
