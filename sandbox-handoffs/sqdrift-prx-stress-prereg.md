# Adversarial Stress Test for PRX Trajectory Commutator-Variance & Hybrid Krylov Bounds

Bead `mathgraph-orqn.1` (Epic `mathgraph-orqn`). Base revision `fe003a4334225e8037d84583c2904234eba6f4e5`.
Run from the repository root with `uv run python experiments/stress_sqdrift_prx_theorem.py`
and verify witnesses with `uv run python -m pytest tests/test_sqdrift_prx_stress.py`.
Write `results/sqdrift_prx_stress.json` with script and protocol SHA-256 digests, versions,
per-arm slack metrics, verdicts, and reproducible witnesses. No outcome-dependent tuning.

## Mathematical Statements Under Test

For any Hermitian decomposition $H = \sum_{j=0}^{L-1} h_j H_j$ on $\mathbb{C}^d$ with $h_j \ge 0$,
$H_j^\dagger = H_j$, $\|H_j\|_{\mathrm{op}} \le 1$, $\lambda = \sum_j h_j > 0$, $p_j = h_j/\lambda$,
$A_j = \lambda H_j$, $\Delta_j = A_j - H$, $t \ge 0$, integer $N \ge 1$, $\tau = t/N$,
and normalized initial pure state $\rho_0 = |\psi_0\rangle\langle\psi_0|$:

1. **Master Trajectory Commutator-Variance & State-3rd-Order Bound (`traj_state3`):**
   $$D\big(\mathcal{Q}_\tau^N(\rho_0), \mathcal{E}_{H,t}(\rho_0)\big) := \frac{1}{2}\big\|\mathcal{Q}_\tau^N(\rho_0) - \mathcal{E}_{H,t}(\rho_0)\big\|_1 \le \frac{\tau^2}{4}\sum_{r=0}^{N-1}\big\|V(\rho_r)\big\|_1 + \frac{\tau^3}{12}\sum_{r=0}^{N-1}\left(\big\|\mathcal{L}_H^3(\rho_r)\big\|_1 + \sum_{j=0}^{L-1} p_j\big\|\mathcal{L}_{A_j}^3(\rho_r)\big\|_1\right),$$
   where $\rho_r = \mathcal{E}_{H,r\tau}(\rho_0)$, $\mathcal{L}_A(X) = -i(AX - XA)$, and
   $V(\rho) = \mathcal{L}_H^2(\rho) - \sum_j p_j \mathcal{L}_{A_j}^2(\rho) = \sum_j p_j [\Delta_j, [\Delta_j, \rho]]$.

2. **Asymmetric & Preregistered Cubic Corollaries (`traj_Hnorm` and `traj_orig`):**
   $$D\big(\mathcal{Q}_\tau^N(\rho_0), \mathcal{E}_{H,t}(\rho_0)\big) \le B_{\text{state3}} \le \frac{\tau^2}{4}\sum_{r=0}^{N-1}\big\|V(\rho_r)\big\|_1 + \frac{2}{3}\frac{(\|H\|_{\mathrm{op}}^3 + \lambda^3)t^3}{N^2} \le \frac{\tau^2}{4}\sum_{r=0}^{N-1}\big\|V(\rho_r)\big\|_1 + \frac{4}{3}\frac{(\lambda t)^3}{N^2}.$$

3. **Born-Rule Computational-Basis Total-Variation Corollary (`tv_le_half_trace`):**
   $$\mathrm{TV}\big(P_{\mathrm{qDRIFT}}^{(N)}(t), P_{\mathrm{exact}}(t)\big) := \frac{1}{2}\sum_{b=0}^{d-1}\big|\langle b|\mathcal{Q}_\tau^N(\rho_0)|b\rangle - \langle b|\mathcal{E}_{H,t}(\rho_0)|b\rangle\big| \le D\big(\mathcal{Q}_\tau^N(\rho_0), \mathcal{E}_{H,t}(\rho_0)\big) \le B_{\text{state3}}.$$

4. **Dominant-Term Skew Separation (`skew_variance_bound`):**
   For $j_0 \in \{0,\dots,L-1\}$ and $\lambda_{\mathrm{rest}} := \lambda - h_{j_0} = \sum_{j \ne j_0} h_j$,
   $$\|V(\rho)\|_1 \le 16\,\lambda_{\mathrm{rest}}\!\left(\lambda + \frac{h_{j_0}\lambda_{\mathrm{rest}}}{\lambda}\right)\|\rho\|_1 \le 32\,\lambda\,\lambda_{\mathrm{rest}}\,\|\rho\|_1.$$

5. **Hybrid Lanczos–Krylov Compression & *A Posteriori* Trajectory Certificate (`krylov_hybrid` and `krylov_aposteriori`):**
   For an $m$-step exact Lanczos decomposition $H V_m - V_m H_m = \beta_m v_{m+1} e_m^\dagger$ from $V_m e_1 = \psi_0$,
   with $\tilde{\rho}_m(s) := |V_m e^{-isH_m} e_1\rangle\langle V_m e^{-isH_m} e_1|$ and $M_m(t) := \max_{s \in [0,t]} |\langle e_m, e^{-isH_m} e_1\rangle|$:
   - $D\big(\mathcal{Q}_\tau^N(\rho_0), \tilde{\rho}_m(t)\big) \le B_{\text{state3}}(t,N;\rho_0) + t\,\beta_m\,M_m(t)$,
   - $D\big(\mathcal{Q}_\tau^N(\rho_0), \mathcal{E}_{H,t}(\rho_0)\big) \le \frac{\tau^2}{4}\sum_{r=0}^{N-1}\big\|V(\tilde{\rho}_m(r\tau))\big\|_1 + (\|H\|_{\mathrm{op}}^2 + \lambda^2)\,\beta_m\,M_m(t)\,\frac{t^3}{N} + \frac{2}{3}\frac{(\|H\|_{\mathrm{op}}^3 + \lambda^3)t^3}{N^2}$.

6. **Nested Rayleigh–Ritz Noise-Limited Prefix Envelope (`rayleigh_prefix`):**
   For nested noisy Krylov spans $\mathcal{S}_1 \subseteq \dots \subseteq \mathcal{S}_m$ and ideal spans $\mathcal{K}_1 \subseteq \dots \subseteq \mathcal{K}_m$ with spectral width $W = E_{\max}(H) - E_0(H)$:
   $$0 \le E_0(\mathcal{S}_m) - E_0(H) \le \min_{1 \le m_0 \le m}\Big[\big(E_0(\mathcal{K}_{m_0}) - E_0(H)\big) + W\big\|\Pi_{\mathcal{S}_{m_0}} - \Pi_{\mathcal{K}_{m_0}}\big\|_{\mathrm{op}}\Big].$$

## Three Adversarial Test Arms

Use NumPy `PCG64` base seed `43703` with deterministic sub-streams per arm and setting.

### Arm A: Mutually Anticommuting Majorana Cliques & Extreme Weight Skew ($n \in \{4, 6\}$)
- Construct $L = 2n + 1$ mutually anticommuting Jordan–Wigner Majorana involutions $\{P_0,\dots,P_{2n}\}$ ($\{P_i, P_j\} = 2\delta_{ij} I$) on $d = 2^n$.
- Weight profiles:
  1. `uniform`: $h_j = 1$ ($\lambda / \|H\|_{\mathrm{op}} = \sqrt{2n+1}$).
  2. `skew_50x`: $h_0 = 50$, $h_{j>0} = 0.2$ ($\lambda_{\mathrm{rest}} \ll \lambda$).
  3. `zipf_1p5`: $h_j = (j + 1)^{-1.5}$.
- Initial state: Haar-random normalized complex state $\psi_0$ (maximally non-commuting across all $2n+1$ axes).
- Depths $N \in \{16, 64, 256\}$ at $t = 0.5$. Check exact 3rd-order Bochner Taylor quadrature oracle at $n=4$ (`atol = 1e-11`) and verify inequalities (1)–(4), plus confirm `skew_50x` at $N=256$ achieves $>10\times$ improvement over static `lean_reference` $2(\lambda t)^2 e^{2\lambda t/N}/N$.

### Arm B: Near-Degenerate Spectral Gaps & Molecular / Hubbard Benchmarks ($n \in \{4, 8\}$)
- Systems (matching `~/Downloads/chem/hybrid_quantum_solver/model_hamiltonians.py` Jordan–Wigner conventions in pure NumPy, with optional live cross-check when `~/Downloads/chem` is present):
  1. Half-filled 2-site Hubbard dimer ($n=4$ qubits) at strong coupling $U/t_{\mathrm{hop}} \in \{8.0, 16.0\}$ (near-degenerate singlet-triplet superexchange gap $\Delta = \frac{1}{2}(\sqrt{U^2 + 16t_{\mathrm{hop}}^2} - U) \ll W$), starting from a symmetry-broken reference state overlapping the low-energy manifold.
  2. Half-filled 4-site open Hubbard chain ($n=8$ qubits, matching stretched $\text{H}_4$-like strong correlation) at $U/t_{\mathrm{hop}} = 8.0$, starting from Néel-occupied reference determinant $|1001\,0110\rangle$.
- Times $t_k = k\pi/W$ for $k = 1,\dots,6$, depths $N \in \{32, 128\}$, Lanczos dimensions $m \in \{2, 4, 6\}$, and 16 noisy-span trials. Verify inequalities (1)–(3) and (5)–(6).

### Arm C: Complete Un-Short-Circuited $10\text{--}12$ Qubit Skewed Spin-Chain Trajectories
- Open chains at $n \in \{10, 12\}$ with inhomogeneous/skewed bond and field weights ($h_{ZZ,0} = 6.0$, remaining $ZZ$ bonds $1.0$, transverse $X$ fields $0.35$; and skewed Heisenberg with bond-0 weight $5.0$, remaining bonds $0.5$).
- Depths $N \in \{128, 512\}$ at $t = \pi/W$ ($k = 1$). Evaluate **100% of trajectory steps** (`terms_used == N`, no short-circuiting) for `traj_state3`, `traj_Hnorm`, and `traj_orig` via sparse Pauli permutation actions, and compare against simultaneous 99% family-wise one-sided Hoeffding lower limits on infidelity from $64 \times 64 = 4096$ independent compiled circuits per setting.

## Decision Rule & Stopping Bounds

- **Empirical Pass:** Zero violations above `1e-9` tolerance across all checks in Arms A, B, and C; Arm A `skew_50x` ($N=256$) ratio `lean_reference / traj_state3 > 10.0`; Arm C evaluates all $N$ terms with nonvacuous `traj_state3 < 1.0` at $N=512$.
- **Falsification (Kill):** Any single observed excess $> 10^{-9}$ over any candidate bound records the offending witness and halts Lean proof lock-in for that constant.
- **Inconclusive:** Nonfinite arrays, density trace/Hermiticity/positivity drift $> 10^{-9}$, failed 3rd-order quadrature oracle, wall time $> 120\text{ s}$, or peak RSS $> 1.5\text{ GiB}$.
