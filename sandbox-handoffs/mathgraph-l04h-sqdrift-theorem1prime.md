# mathgraph-l04h: a first-moment SqDRIFT Theorem 1, and why the Pauli refinement stops at a constant

Bead `mathgraph-l04h` (label `sqdrift`). It builds on `mathgraph-7mo2`, which showed that a trace-distance
bound cannot certify coverage, and on two finished beads:

- `mathgraph-6f5t`: the Lean coherent floor, commit `f3cb32d`.
- `mathgraph-f0ri`: molecular numerics in `results/mathgraph-f0ri.json`, preregistration
  `sandbox-handoffs/mathgraph-f0ri-coherent-floor-prereg.md`.

**Verdicts**

- **Claim 1' is proved.** The proof uses two Lean-verified steps (`coverage_floor`, `miss_prob_le`), one
  cited bias bound (CHKT Prop. 3.2) and the exact-SKQD coverage step of Yu et al.
- **Claim 2, separation of scales, is killed as stated.** A constant-factor refinement for Pauli terms is
  kept. The obstruction is explained in section 5.
- **The requirement table** is in `results/mathgraph-l04h.json`, produced by
  `uv run python -m mathgraph.discovery.coherent_floor requirements --out results/mathgraph-l04h.json`.

Source: arXiv:2508.02578v3 (HTML, 05 Oct 2026), "Quantum chemistry with provable convergence via randomized
sample-based Krylov quantum diagonalization". It was transcribed equation by equation for this note.
Equation numbers below are the paper's.

## 1. SqDRIFT Theorem 1, as stated

**Notation.**

- H = sum_i c_i h_i, with c_i > 0 and ||h_i|| <= 1. Write lam = sum_i c_i.
- The ground state |phi_0> is (alpha_L^(0), beta_L^(0))-concentrated on the bitstrings b_1..b_L.
- Krylov index k takes values 0..d-1, with Krylov step t = pi / (E_max - E_0).
- For each k there are N_r i.i.d. qDRIFT circuits. Each circuit is
  V_m = prod_{j=1}^N exp(-i h_{m_j} k t lam / N), followed by S shots.

**Theorem 1 (Eqs. 16-19).**

- Failure bound: p_fail <= L ((1-delta)(1-p)^S + delta)^{N_r}
- Coverage probability: p = (|gamma_0| sqrt(beta_L)/d - eps)^2
- Error term: eps = (d-1) t lam ((d-1) t lam / N + sqrt(11 ln(2^{n+1}/delta) / N))
- beta_L = beta_L^(0) - 2 sqrt(2) sqrt(1 - sqrt(1 - xi/Delta))

Here xi comes from Lemma A.1 (Eq. 10) and contains eps_Q(N, N_r, delta) (Eq. 14).

**Proof chain (App. A.2).**

- Steps 1-3 put an approximate ground state in the Krylov space.
- Eq. 50 then gives, for each i, some k with |<b_i|psi^k>|^2 >= |gamma_0|^2 beta_L / d^2, where
  psi^k = U^k psi_0 is the *ideal* Krylov state.
- Step 4 is a single-circuit concentration bound (CHKT Prop. 3.3). With probability 1 - delta over one sequence m,
  |sqrt(p(b_i)) - sqrt(p~_m(b_i))| <= eps (Eqs. 52-57).
- Step 5 splits each realization into good and bad sequences (Eqs. 60-62).

## 2. Audit notes on App. A (v3)

| # | Where | Finding | Consequence |
|---|---|---|---|
| F1 | Eq. 58 / Eq. 17 | It squares sqrt(p~_m) >= \|gamma_0\| sqrt(beta_L)/d - eps without requiring the right-hand side to be >= 0. | The theorem needs eps < \|gamma_0\| sqrt(beta_L)/d, or p := (.)_+^2. As stated, a large eps gives a large p. |
| F2 | Eqs. 42-44, 16, 56, 62 | One delta plays three roles with no union bound: the per-entry events of Lemma A.1 (which enter xi, then beta_L, through eps_Q), the per-sequence event of Eq. 56, and the explicit split in Eqs. 16 and 62. | Under the literal reading (Step 1 in the qDRIFT Krylov space), the failure of the Lemma A.1 event is never charged in Eq. 16. Under reading F3, Steps 1-3 are deterministic: the delta in beta_L only shrinks beta_L, so the bound stays valid but is weaker than it needs to be. |
| F3 | Step 1 vs Eq. 50 | The main-text Step 1 puts \|psi> in the *qDRIFT* Krylov space. Eq. 50 (Lemma 3 of Yu et al.) bounds probabilities of the *ideal* states U^k psi_0, which requires \|psi> in their span. | The consistent reading is that Steps 1-3 are exact SKQD statements. Then eps_Q (with N, N_r and delta) need not enter beta_L. Theorem 1' adopts this reading. |
| F4 | App. A notation | It uses U^j := e^{+ijHt}, while Eq. 3 and the main text use e^{-ikHt}. | This is harmless for probabilities when H and psi_0 are real in the computational basis, since the two are complex conjugates. It should still be unified. |
| F5 | Eqs. 35, 42, 44-47, 61 | Eq. 35 is missing an adjoint (<psi0\|U^i H U^j\|psi0> should have (U^i)^dag). Eq. 42 is missing \|j-i\|. Eqs. 44-47 use H'/S' (N_r -> oo) where they mean H''/S'' (finite N_r). In Eq. 61, X(b_i) is a single-shot indicator used for the all-shots event. | Typographical; none changes the argument. |
| F6 | Eqs. 48-49 vs 19 | Eq. 48 writes xi~ = O(xi/Delta), while Eq. 19 is explicit. They agree only if xi~ = 2(1 - sqrt(1 - xi/Delta)). Eq. 19 also needs xi <= Delta and beta_L >= 0, which are not stated. | These are unstated validity conditions. |

## 3. Theorem 1' (first moments only)

**Setting.** As in Theorem 1, with two differences. beta_L is the *exact-SKQD* concentration from Steps 1-3,
with no N, N_r or delta in it. The premise (E) is SqDRIFT Eq. 50 for exact evolution: for every i <= L
there is k(i) with |<b_i| e^{-i k(i) H t} psi_0>|^2 >= |gamma_0|^2 beta_L / d^2.

**Theorem 1'.** For every N >= 1, N_r >= 1 and S >= 1,

    p_fail <= L (1 - pbar)^{N_r},   pbar = ( max{0, |gamma_0| sqrt(beta_L)/d - (d-1)^2 t^2 lam^2 / N} )^2.

The bound has no delta and no dimension factor ln 2^{n+1}. Both this bound and SqDRIFT's bound the same
per-bitstring miss probability, so
p_fail <= sum_i min{(1 - pbar)^{N_r}, ((1-delta)(1-p)^S + delta)^{N_r}} wherever SqDRIFT's per-bitstring
bound is valid.

**Proof.** Fix i, write k = k(i) and let rho_0 = |psi_0><psi_0|.

1. **Mean circuit.** Let Ubar = sum_j (c_j/lam) exp(-i h_j k t lam / N) be the mean of one step, and
   Q(X) = sum_j (c_j/lam) U_j X U_j^dag the one-step channel. The N steps are i.i.d., so E_m V_m = Ubar^N
   and E_m V_m rho_0 V_m^dag = Q^N(rho_0).
2. **Bias (CHKT Prop. 3.2, as SqDRIFT Eq. 55 uses it).** ||e^{-ikHt} - Ubar^N|| <= (kt)^2 lam^2 / N
   <= (d-1)^2 t^2 lam^2 / N. An elementary check: let theta = k t lam / N. The second-order Taylor
   remainders give ||Ubar - (1 - i (kt/N) H)|| <= theta^2/2 and ||e^{-iHkt/N} - (1 - i (kt/N) H)|| <= theta^2/2,
   because ||H|| <= lam. Since ||Ubar|| <= 1, telescoping over the N steps gives N theta^2 = (kt lam)^2 / N.
   With (E) this gives
   |<b_i|Ubar^N psi_0>| >= |gamma_0| sqrt(beta_L)/d - (d-1)^2 t^2 lam^2 / N.
   Take the positive part, then square: |<b_i|Ubar^N psi_0>|^2 >= pbar.
3. **Coverage floor (Lean `SqDriftFormal.Stochastic.coverage_floor`).** For the one-shot hit probability
   qbar = sum_m p_m p~_m(b_i):
   qbar = <b_i| Q^N(rho_0) |b_i> >= |<b_i|Ubar^N psi_0>|^2 >= pbar.
   The Lean theorem holds for any finite family of unitaries exp(-i lam tau H_j) with PMF weights. It
   needs no unitarity, Pauli or concentration hypotheses.
4. **Shots per circuit (Lean `miss_prob_le`).** The chance that b_i is never seen at index k is
   P[b_i unseen] = (sum_m p_m (1 - p~_m(b_i))^S)^{N_r} <= (1 - qbar)^{N_r} <= (1 - pbar)^{N_r},
   for every S >= 1.
5. **Union bound** over i <= L. ∎

**Remarks.**

- **Shots per circuit cannot help a first-moment bound.** Per circuit, 1 - qbar is the best miss bound
  available from first moments: it is attained when every p~_m is 0 or 1. Using S needs
  single-circuit concentration (SqDRIFT's route), so the two bounds are complementary. Theorem 1' wins
  wherever depth is the scarce resource.
- **The phase freedom strengthens the floor.** Multiplying each sampled unitary by a phase leaves the
  channel unchanged. So P(b) >= |<b|(sum_j p_j e^{i a_j} U_j)^N psi_0>|^2 holds for every choice of phases
  a_j, and the best floor is the maximum over them. In Lean this is `coverage_floor` applied to the
  shifted generators H_j - (a_j/(lam tau)) 1. The identity term of a Pauli Hamiltonian is such a phase:
  chem's walks keep it, so their mean step, and therefore their floor, differs from the identity-free
  one even though the sampled distribution is the same (see `g4` in `results/mathgraph-f0ri.json`).
- **The proof works for any i.i.d. random-unitary compiler.** For RTE or TE-PAI, absorb the signs into
  the unitaries so that E[W] is proportional to e^{-iHt}. Step 2 then has no bias, and the floor becomes
  Gamma^{-2} times the exact probability. This was not formalized here.

## 4. How much depth each theorem needs

**Nonvacuity conditions.**

- Theorem 1 is nonvacuous only if eps < |gamma_0| sqrt(beta_L)/d. That needs
  N > N_old = 11 ln(2^{n+1}/delta) d^2 (d-1)^2 t^2 lam^2 / (|gamma_0|^2 beta_L).
- Theorem 1' is nonvacuous exactly when N > N_new = d (d-1)^2 t^2 lam^2 / (|gamma_0| sqrt(beta_L)).

**Ratio.**

    N_old / N_new = 11 ln(2^{n+1}/delta) d / (|gamma_0| sqrt(beta_L)).

Because eps_Q >= 0 makes SqDRIFT's beta_L no larger than the exact one, Theorem 1' is never worse.

**SqDRIFT's own systems.** The paper reports no lam, beta_L or delta. The inputs are d = 4 (Krylov
indices 0..3), naphthalene n = 20 with |gamma_0| = 0.9, and coronene n = 48 with |gamma_0| <= 1, which
makes the coronene ratio a lower bound. Ratios times sqrt(beta_L):

| | delta = 0.1 | 0.01 | 0.001 |
|---|---|---|---|
| naphthalene | 824 | 937 | 1049 |
| coronene (lower bound) | 1596 | 1697 | 1798 |

**Our molecules.** The settings are d = 5 and delta = 0.01, with beta = the L-th largest ground-state
weight at L = M\* from f0ri. This is optimistic for both theorems, because it ignores the Krylov
degradation of beta_L. The columns give r = N / (lam T)^2, with T = (d-1) t.

| system | L | beta | \|gamma_0\| | r_old (Thm 1) | r_new (Thm 1') | ratio | N_new |
|---|---|---|---|---|---|---|---|
| H2O / STO-3G | 21 | 1.5e-4 | 0.987 | 2.8e7 | 409 | 6.7e4 | 4.7e4 |
| BeH2 / STO-3G | 11 | 7.6e-4 | 0.986 | 5.6e6 | 184 | 3.0e4 | 3.7e4 |
| H6 chain, R = 2.0 A | 171 | 8.5e-6 | 0.565 | 1.4e9 | 3036 | 4.5e5 | 3.0e6 |
| N2 CAS(6,6), R = 1.6 A | 140 | 5.4e-5 | 0.468 | 3.2e8 | 1458 | 2.2e5 | 5.5e5 |

**What the table means.**

- Theorem 1' lowers the depth for a certified coverage guarantee by 4 to 6 orders of magnitude on these
  molecules.
- Its requirement is still r of about 10^2-10^3, far above the r = 1/16 to 4 that f0ri ran and that
  hardware uses. In that regime both theorems are vacuous.
- At d = 5, the exact-SKQD degradation of beta_L is also large, because the Krylov term
  8(1 + pi Delta/(4||H||))^{-2d+1} is close to 8. This affects both theorems equally.

## 5. Claim 2, separation of scales: killed as stated, constant refinement kept

**Exact Pauli bias (proved here).** Let a = E/lam, theta = lam T / N < pi/2 and g(E) = cos theta - i a sin theta.
Split g^N into its modulus and its phase phi = arctan(a tan theta). For every eigenvalue E with |E| <= lam,

    |g(E)^N - e^{-iET}| <= (1 - |g|^N) + N |phi - a theta|
                        <= (lam^2 - E^2) T^2 / (N (1 + cos theta)) + N |a| (1 - a^2) (tan theta - theta).

- The first term uses 1 - |g| = (1 - a^2) sin^2 theta / (1 + |g|) and |g| >= cos theta.
- The second term uses d/dtheta (phi - a theta) = a (1 - a^2) tan^2 theta / (1 + a^2 tan^2 theta).
- To leading order the bound is (lam^2 - E^2) T^2 / (2N) + |E| (lam^2 - E^2) T^3 / (3 N^2).

So the bias in Step 2 shrinks by a factor of at least 2, and by more when |E| is close to lam. It still
scales as lam^2 T^2 / N.

**Why the claim fails, along both natural routes.**

1. **Additive route.** The bound above *is* the additive bias, and it keeps lam^2.
2. **Multiplicative route.** Treat span{g(H)^{kL} psi_0} as its own Krylov space. Its spectrum lies
   strictly inside the unit disk, at radius r(E) = |g(E)|^L ~ exp(-(lam^2 - E^2) t^2 / (2L)). Take a
   degree-(d-1) filter with |f| <= 1 on the circle. By Bernstein's inequality its values move by up to
   d (1 - r) ~ d (lam^2 - E^2) t^2 / (2L) on these points. Keeping that below a tolerance set by beta_L
   makes L scale as lam^2 t^2 times a beta_L-dependent factor again.

Neither route separates lam^2 from 1/sqrt(beta_L). This shows that these routes fail, not that no
separation is possible. Kill rule applied; the constant refinement is the reported result.

## 6. What this means for practice (from f0ri)

The preregistered measurement ran Pauli-qDRIFT SKQD on H2O, BeH2, an H6 chain and N2 CAS(6,6), with d = 5
and R = 4000.

- **Coherent share (H2).** At r = 1/16, the coherent part carries only 3-17% of the sampled probability
  on ground-state determinants.
- **Selection quality (H3).** Choose the subspace size M\* at which exact-evolution SKQD selection reaches
  1.6 mHa. qDRIFT's top-M\* selection is then 13.5, 21.1, 33.0 and 4.2 mHa worse than exact evolution, so
  the preregistered verdict is harmful.
- **Deeper circuits.** At r = 4 the coherent weight is 0.8. The gap closes for H6 (+0.02 mHa) but not
  for H2O (+6.4 mHa), BeH2 (+11.7 mHa) or N2 (+2.3 mHa).
- **The coherent floor ranks well.** Ranking by the floor alone reproduces exact-evolution selection.
  The incoherent remainder C_N is what misranks.

The theorem certifies that C_N >= 0 cannot *lose* coverage. The data show that C_N reshapes the sampling
distribution in a way that costs selection quality at matched subspace size. Section 7 analyses the
mechanism post hoc.

## 7. Mechanism (post hoc, not preregistered)

**Source.** `uv run python -m mathgraph.discovery.coherent_floor explore --out results/mathgraph-f0ri-explore.json`.
It reruns the scored walks with the same seeds, on the main systems at r = 1/16 and r = 4. It was
designed after the f0ri verdicts were seen, so it is exploratory.

**Subspace needed for 1.6 mHa.** M\* for qDRIFT's ranking against exact evolution's:

| system | M\*_exact | M\*_qDRIFT at r = 1/16 | M\*_qDRIFT at r = 4 |
|---|---|---|---|
| H2O | 21 | 42 (2.0x) | 30 (1.4x) |
| BeH2 | 11 | 22 (2.0x) | 17 (1.5x) |
| H6 | 171 | 200 (1.2x; its whole support) | 171 (1.0x) |
| N2 | 140 | 184 (1.3x) | 176 (1.3x) |

So randomization costs subspace size, which is classical cost, rather than reachability. With every
sampled determinant kept, all four systems still reach chemical accuracy.

### Weakly correlated systems: the incoherent part violates Brillouin's theorem

For H2O and BeH2, the determinants that qDRIFT promotes into the top-M\* are almost all single
excitations of HF: 8 of 9 and 8 of 8 for H2O; 6 of 7 and 5 of 5 for BeH2. The determinants they push out
are all doubles.

- **Coherent amplitude.** For canonical RHF, <S|H|HF> = F_ia = 0. The measured maximum is 6e-7 for H2O
  and 2e-7 for BeH2.
- **Exact evolution.** It reaches singles only at second order. The singles' pooled exact probability is
  2.6e-8 for H2O and 1.1e-6 for BeH2.
- **Single Pauli strings.** Each string still maps HF to a single with a sizeable coefficient. The
  incoherent first-order weight w1(S) = sum over j with P_j HF ~ S of |c_j| has a median of 1.1-1.2 Ha
  for the promoted H2O singles and 0.32 Ha for BeH2. The coherent first-order amplitude of the doubles
  they displace is 0.04-0.06 Ha, so the singles' weight is about 25x larger for H2O and 5x for BeH2.
- **Share of the kick weight.** Singles take 85% (H2O) and 62% (BeH2) of the in-sector off-diagonal
  first-order incoherent weight.
- **Sampled probability.** Singles hold 18% (H2O) and 10% (BeH2) of qDRIFT's pooled probability at
  r = 1/16. At r = 4 they still hold 1.5% and 0.95%, about 6 x 10^5 and 9 x 10^3 times their
  exact-evolution share. Their ground-state weight is only about 1e-5 each.

**Mechanism.** The coherent part of a qDRIFT circuit sees the matrix elements of H. Its incoherent part
C_N sees the L1 structure of the decomposition H = sum_j c_j P_j. Cancellations across terms are
invisible to C_N. Brillouin's theorem is such a cancellation: F_ia = h_ia + sum_j [2(ia|jj) - (ij|ja)] is a
sum over many distinct terms.

The theorem guarantees that C_N >= 0 cannot remove coverage. This shows how C_N still hurts a fixed-size
selection. The same cancellation spans distinct *fermionic* terms, so the prediction carries over to
SqDRIFT's grouped excitations. Bead `mathgraph-zn2s` will test it.

### Strongly correlated systems: open

For H6 and N2 the swapped determinants are triples and higher, with no first-order connection to HF
(w1 = <b|H|HF> = 0). The first-order picture does not explain them.

- N2 also promotes 6 singles. Its singles carry 34% of the ground-state weight but only 0.3% of the
  exact pooled probability, because exact evolution reaches them only at second order.
- In H6 the penalty disappears at r = 4.

## 8. Open problems

- **Fermionic-excitation qDRIFT,** which is SqDRIFT's actual scheme. Particle number is conserved, but
  the incoherent part still ignores cross-term cancellations. Section 7 predicts the same selection
  penalty. Follow-up bead.
- **A floor that is not worst-case.** Evaluate |<b|Ubar^N psi_0>|^2 directly; for Pauli terms it is a
  spectral filter of H. It could also be optimized over phase choices.
- **Choosing the identity shift** so that |g(E)| favors E_0, which turns the coherent part into a
  ground-state filter.
