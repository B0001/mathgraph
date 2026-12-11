# What the SqDRIFT formalization should certify

**Decision for mathgraph-6dxa.** Bound the error in one computational-basis sample at each Krylov time, averaged over the qDRIFT circuit draw. Start both evolutions at the same normalized reference state. Keep `lanczos_krylov_exp_error_bound` as a separate result about classical time propagation. The verdict for mathgraph-7mo2 is a literature reading. The Lean proposition below specifies an obligation for a later proof.

## Which states the algorithm prepares

Write Δt for the paper's base time and D for its Krylov dimension. For k = 0, …, D − 1 the ideal state is exp(−iHkΔt)ψ₀. The theoretical convergence result uses Δt = π/(Emax − E₀). At each time the protocol draws independent length-N circuits, measures each circuit in the computational basis, pools the bitstrings across times and diagonalizes H in the resulting subspace. The classical eigensolve occurs **after sampling**. It supplies no input state of the form Vₘ exp(−iHₘt)e₁. In the existing hybrid statement the exact channel advances the already-evolved state for a second interval, reaching 2kΔt. [Piccinelli et al., Eqs. (3), (5), (7)–(8), §II.D and Theorem 1](https://arxiv.org/pdf/2508.02578v3#page=4)

## What the two error statements say

- **Compilation.** Section II.C following Eq. (8) says the channel error “grows as” O(λ²t²/N). Eq. (8) averages conjugation by the entire random circuit. Campbell gives the explicit finite-N bound B(t,N) = (2λ²t²/N) exp(2λt/N) for **half** the diamond norm of the channel difference. His Eqs. (A1)–(A3) then bound the half trace norm of the state difference. The coefficient for either corresponding full-norm bound is 4. [SqDRIFT, p. 4](https://arxiv.org/pdf/2508.02578v3#page=4) · [Campbell, Eqs. (A1)–(A3), (B12)–(B13)](https://arxiv.org/pdf/1811.08017v2#page=5)
- **Energy and coverage.** Theorem 1 conditions its energy guarantee on “all the important L bitstrings” being sampled. With ground-state mass at least α on those strings, Eq. (15) bounds the energy excess by √8 ‖H‖ √(1 − √α). Eq. (16) bounds the probability of missing any of them by $L[(1-\delta)(1-p)^S+\delta]^{N_r}$, where S is shots per circuit and Nᵣ is independent circuit draws per time. Here p is the per-string lower bound on a good circuit at a suitable time, obtained from initial ground-state overlap, concentration, spectral gap and compilation accuracy in Eqs. (17)–(19). Using the squared expression in (17) as a lower bound requires its pre-square amplitude lower bound to be nonnegative. [SqDRIFT, Theorem 1, Eqs. (15)–(19)](https://arxiv.org/pdf/2508.02578v3#page=5)
- **Why the first bound alone cannot certify the second.** If q is a string's conditional probability for one drawn circuit, the probability of missing it in S shots from that circuit is $\mathbb E[(1-q)^S]$. The one-shot distribution gives only E[q]. Appendix A.2 controls the circuit-specific amplitude error with high probability, then uses independence across circuit draws. This explains the separate appearances of S and Nᵣ. [SqDRIFT, Eqs. (52)–(61)](https://arxiv.org/pdf/2508.02578v3#page=20)

## Exact Lean target

In the package at revision `68da658`, the following proposition uses the existing unhalved Schatten trace norm. It quantifies over all nonnegative times, so instantiate `t = (k : ℝ) * Δt` for each Krylov index. A step draws j with probability hⱼ/λ and rotates by λt/N under Hⱼ. Independence of the N draws yields the N-fold power of the averaged channel. Zero weights are allowed when the total λ is positive.

```lean
import SqDriftFormal

open SqDriftFormal.Stochastic
open scoped BigOperators

def SqDriftReferenceStateBound : Prop :=
  ∀ {d L : ℕ} (h : Fin L → ℝ) (Hs : Fin L → Op d)
    (p : PMF (Fin L)) (lam t : ℝ) (N : ℕ) (ψ₀ : Hilb d),
    (∀ j, 0 ≤ h j) → (∀ j, IsSelfAdjoint (Hs j)) →
    (∀ j, ‖Hs j‖ ≤ 1) → lam = ∑ j, h j → 0 < lam →
    (∀ j, (p j).toReal = h j / lam) →
    0 ≤ t → 0 < N → ‖ψ₀‖ = 1 →
    let H : Op d := ∑ j, (h j : ℂ) • Hs j
    let ρ₀ := SqDriftFormal.Hybrid.pureDensity ψ₀
    let Q := qdriftChannel p lam Hs (t / (N : ℝ))
    SqDriftFormal.Norms.traceNorm ((Q ^ N) ρ₀ - exactChannel H t ρ₀) / 2 ≤
      (2 * lam ^ 2 * t ^ 2 / (N : ℝ)) * Real.exp (2 * lam * t / (N : ℝ))
```

Prove `SqDriftReferenceStateBound`. For the sampling corollary, take the diagonal of each output density in the measurement basis. For the two distributions P and Q, total variation ½ Σᵦ |P(b) − Q(b)| is at most half the trace norm above by measurement contractivity. At k = 0 the two outputs are ρ₀ and the bound is zero. The concrete proof must justify channel contractivity and the second-order remainder in the chosen norm. The present hybrid theorem assumes contractivity for arbitrary superoperators. Beads mathgraph-8mlv and mathgraph-v8p6 cover those proof issues.

## What the user's solver computes

The sibling checkout `../chem` has Git remote `B0001/krylov-quantum-solver`. Source inspection at remote main `d0c444be7070af3c2c6c3f0f29582f89381fd367` resolves the Lanczos question for two relevant solver paths.

| Solver | How it prepares the states and obtains the energy | What the proposed bound covers |
| --- | --- | --- |
| `qdrift_krylov` | Starts from Hartree–Fock by default. Each walk supplies a basis column after every block of sampled Pauli rotations. It averages the overlap and projected Hamiltonian matrices over walks, then solves the thresholded generalized eigenproblem. | The ensemble state of each unprojected column k > 0, with t = kΔt and N = k × samples_per_step. Certifying the returned energy would also require control of cross-time matrix elements and the overlap cutoff. The optional sector projection is an additional operation. |
| `SampleKrylovSolver.solve` | Applies the full Hamiltonian exponential numerically to build the time states, samples determinants from those states, and diagonalizes the restricted Hamiltonian. | This provides the ideal SKQD sampling distribution for the comparison. This path has no randomized compiler. |

Neither path feeds a classically Lanczos-propagated state into qDRIFT. The one-time state bound therefore has a concrete interpretation in the solver while its scope stops before either energy estimate. [qDRIFT walk and matrix accumulation](https://github.com/B0001/krylov-quantum-solver/blob/d0c444be7070af3c2c6c3f0f29582f89381fd367/qdrift_krylov.py#L91-L145) · [SKQD sampling and diagonalization](https://github.com/B0001/krylov-quantum-solver/blob/d0c444be7070af3c2c6c3f0f29582f89381fd367/hybrid_quantum_solver/skqd.py) · [Statevector propagation in _ensure_basis](https://github.com/B0001/krylov-quantum-solver/blob/d0c444be7070af3c2c6c3f0f29582f89381fd367/hybrid_quantum_solver/quantum_krylov_solver.py)

## Reproduction

Run from the mathgraph root. The commands stage the cited paper, check its digest, build the package and elaborate the proposed proposition.

```sh
mkdir -p mathgraph-data/external/sqdrift
curl -fLsS https://arxiv.org/pdf/2508.02578v3 -o mathgraph-data/external/sqdrift/2508.02578v3.pdf
shasum -a 256 mathgraph-data/external/sqdrift/2508.02578v3.pdf
(cd sqdrift && lake build SqDriftFormal)
awk '/^```lean$/{p=1;next} /^```$/{p=0} p' sandbox-handoffs/mathgraph-7mo2-sqdrift-target.md | (cd sqdrift && lake env lean --stdin)
```

PDF SHA-256 is `1c6e33e2c8f5eb404168ed1fa02159947b207b430b21d3abf8f5bce37b3d7db5` (arXiv v3, 5 October 2026).
