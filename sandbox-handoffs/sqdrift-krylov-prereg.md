# SQDrift falsification protocol

Base revision 9614ed32b1d43f29f2d58d558411988d26ef54fc. Run from the repository root
with `uv run python experiments/falsify_sqdrift_krylov.py`. Write
`results/sqdrift_krylov_falsification.json` with script digest, parameters, versions,
per-case metrics, verdicts and reproducible witnesses. No outcome-dependent tuning.

For each open chain of n = 4, 5, 6 qubits use H = sum of XX + YY + ZZ over bonds
(Heisenberg, Néel input 0101…) or H = −sum ZZ − 0.8 sum X (TFIM, all zeros).
Write H = sum h_j P_j for positive weights and signed Pauli words.
Set λ = sum h_j, p_j = h_j/λ, A_j = λ P_j, Δ_j = A_j − H.
Use dense Hermitian diagonalization for E0, width W = Emax − E0, and
exact states ψ(k) at t = kπ/W for k = 0,…,5. Each circuit at k > 0 has
N = 8, 32 or 128 independent draws with replacement, angle λt/N per draw.
Noise here means random compilation only.

## Channel

Compare the half trace distance D of the N-fold averaged channel from the exact
reference evolution for every k > 0, using deterministic density propagation.
The channel and sampling conventions follow
[the project target](mathgraph-7mo2-sqdrift-target.md). Test these separate
candidate upper bounds on D, with trace norm denoted by ||·||₁.

* Pairwise surrogate t²/(2N) E_{i,j} ||[A_i,A_j]||op for independent terms.
* Frozen commutator variance t²/(4N) ||V(ρ₀)||₁, where
  V(ρ) = E_j [Δ_j,[Δ_j,ρ]] = E_j [A_j,[A_j,ρ]] − [H,[H,ρ]].
* Trajectory bound (t/N)²/4 sum_{r=0}^{N−1} ||V(ρ_exact(rt/N))||₁
  + (4/3)(λt)³/N². The quadratic term comes from the one-step Taylor
  difference. Each of the two unitary channels has third derivative bounded
  by (2λ)³ in trace norm on density inputs. Use both remainders, the factor
  1/2 for distance and N steps of contractive telescoping.
* Lean reference control 2(λt)² exp(2λt/N)/N.

## Eigenvalues

For each m = 2, 4, 6 use prefixes k < m. Follow the sample-based convention
for E0_sqdrift(m,N). Take 16 independent single-shot circuits per time, pool
observed computational labels and diagonalize the H principal minor. Draw
directly from the averaged diagonal (identical law for independent circuits).
Compare with the same budget from exact evolution. Also diagonalize in the
span of m independently compiled state vectors, with exact time span baseline.
Use SVD cutoff 1e−10 relative to the largest singular value. Report mean,
median, maximum absolute error to E0, and worst replicate for each estimate.
Test the variational floor and the noisy span estimate
|E_noisy − E0| ≤ |E_exact_span − E0| + W ||Π_noisy − Π_exact||op,
where Π denotes orthogonal projection onto the retained span.
Use 32 trials per setting with NumPy PCG64 seed 43702 and independent streams
by model, n, N. Save worst sampled label sets and noisy circuit indices.

All tests are empirical. A single excess > 1e−9 falsifies that candidate on
the grid. Otherwise report no violation observed, never a proof. Nonfinite
values, failed density normalization/positivity, failed small direct channel
oracle, incomplete grid or budget exhaustion make the run inconclusive.
Stop at the full grid, 120 seconds or 1 GiB peak RSS, whichever comes first.
