# mathgraph-zn2s preregistration for fermionic qDRIFT selection

Registered 2026-12-12 against mathgraph b86a45434e395dd026ed0fdeb7a02ab009517e6d
before running the fermionic oracle or any molecular simulation for this bead.
The Pauli results and the cancellation hypothesis in
[the earlier analysis](mathgraph-l04h-sqdrift-theorem1prime.md#7-mechanism-post-hoc-not-preregistered)
are known. The prediction is a harmful H3 verdict even when every draw preserves spin populations.

## Frozen inputs and partition

Use the six read-only exports, geometries, chem revision, generator and SHA-256s in the
[f0ri registration](mathgraph-f0ri-coherent-floor-prereg.md)
(SHA-256 1c0b1b407ad8d0efc43cd4ebbe57b98841331dc940bc20ac5ceca6d88fe8ab7a).
Use its result `results/mathgraph-f0ri.json`
(SHA-256 71cad7093cbc19b3e013b20fd024a69f3b9a68a74ea7c43d1136412361e1ebcd)
to check the inputs and the exact selection baseline. Only the first two systems are density
matrix controls. The others are the four H3 systems, in this order.

    h2o_cas44, h4_chain_r1.5, h2o, beh2, h6_chain_r2.0, n2_cas66_r1.6

[SqDRIFT §III.1](https://arxiv.org/html/2508.02578v3#S3.SS1) motivates sampling in the
fermionic basis. Fix the bead's specific unit-norm partition as follows. Write A_I^dagger
for the product of creators in increasing spin-orbital order on I, and A_I for its adjoint.
For |I| = |J| in {1,2}, I <= J, take a single term A_I^dagger A_J plus its adjoint
(count once when I = J). Thus number and density-density terms are projectors, shared-index
terms are conditional hops, and swapped creation and annihilation pairs share one draw.
Keep distinct unordered pairs {I,J} separate even on the same union of orbitals.
This defines the excitation-level test. It does not benchmark circuit compilation, further
support-based optimizations, hardware noise, finite shots or subspace extension.

Recover real c_IJ from the existing JW operator by subtracting the vacuum scalar,
reading the one-particle block, then subtracting that one-body operator on the two-particle
block. Drop |c| <= 1e-12 Ha as roundoff. Order by rank then lexicographic I then J.
Every retained term preserves (N_alpha, N_beta). Each acts by signed disjoint swaps or
a diagonal projector, so h^3 = h and h^2 is the diagonal active-set projector.
Check the reconstructed sum H against the exported operator minus its vacuum value
on the full HF sector to 1e-9 Ha entrywise. Use the original f0ri Hamiltonian for
spectral width, exact evolution and all energy errors. The scalar cancels there.

## Protocol

* lambda = sum |c| over all retained terms, including ones inactive in the HF sector.
  Draw j with p_j = |c_j|/lambda. Apply exp(-i theta sign(c_j) h_j) in the HF sector.
  The mean is U = I - i sin(theta) H/lambda - (1-cos(theta)) K with
  K = sum p_j h_j^2. Iterate U directly since K need not commute with H.
* Match f0ri's executed H3 protocol, including R = 4000 independent walks per cell.
  D = 5, k = 0..4, dt = pi / full Fock spectral width, r = 1/16, 1/4, 1, 4 in order.
  L = ceil(r (D-1) (lambda dt)^2), theta = lambda dt/L. Start each walk at HF and
  continue for L iid draws per step. Use numpy default_rng([20261212, i, j]) with
  zero-based system and grid indices, in walk, step, rotation order.
  The normalized budget is matched. Rotation counts may change with lambda.
* Pool determinant probabilities equally over k including HF, averaging over walks for
  P_mc. Use exp(-i k dt H) for P_ex and U^(kL) for the coherent floor P_coh.
  Rank descending with increasing bit index breaking ties and exclude P <= 1e-20.
  e_M is the lowest selected-subspace energy minus the sector ground energy, using
  all eligible states if fewer than M. M* is the first M with e_M(P_ex) <= 1.6 mHa.
  dE = e_M*(P_mc) - e_M*(P_ex).
* Descriptive only, report deeper-grid dE, support, actual depth, coherent weight,
  pooled singles mass, counts of singles promoted into the top M* and doubles displaced.
  For the cancellation prediction also report max |<single|H|HF>| and the fraction
  of off-diagonal sum |c_j| for draws moving HF to singles.

## Gates, decision and stopping

1. On four modes, compare grouped terms to independently built ladder matrices and
   rotations to dense exponentials by eigendecomposition. Exhaust all draw sequences
   at lengths 1, 2, 3 for a fixed toy with both ranks, both signs, projectors,
   conditional hopping and a double. Check U, the positive semidefinite covariance
   E[W rho W^dagger] - U^N rho (U^N)^dagger, trace identity and diagonal floor
   within 1e-10. Check the walk implementation against explicit products.
2. Require the input and reconstruction checks above, f0ri's HF, FCI and dt checks,
   matching M* and exact e_M* within 1e-9 Ha of f0ri, and normalized walks to 1e-9.
   For both controls in every cell, iterate the exact mixed channel in the sector
   and check covariance minimum eigenvalue >= -1e-10 and trace identity to 1e-10
   at every k >= 1. Compare P_mc to the exact pooled diagonal using f0ri's two-sided
   empirical Bernstein band (delta = 1e-3 / (2 sector_dim) per tail).
   For all 24 cells require P_coh <= P_mc plus f0ri's one-sided band
   (delta = 1e-3 / sector_dim). Use sample variance across walk-level pooled values.
3. Any failed gate kills the measurement and suppresses H3. Otherwise use only
   r = 1/16 on the four main systems. **Neutral-or-helpful** if at least three
   have dE <= 0.5 mHa, **harmful** if at least three have dE >= 1.6 mHa,
   **mixed** otherwise. This is empirical evidence for these four systems.
   The oracle is a finite numerical check. No separate H2 test or adaptive doubling.
4. One run on the laptop, at most 6 hours wall time and 8 GB memory. Incomplete
   execution is inconclusive. No tuning or additional seeds. Record failures and
   open a linked bead before any revised search.

## Reproduction

From the repository root with the pinned inputs, NumPy 2 and a C compiler available, run

    uv run python -m pytest tests/test_coherent_floor.py tests/test_fermionic_floor.py
    uv run python -m mathgraph.discovery.coherent_floor fermionic --out results/mathgraph-zn2s.json

The JSON will record source revision, protocol and input hashes, parameters, checks,
per-cell measurements and verdict.
