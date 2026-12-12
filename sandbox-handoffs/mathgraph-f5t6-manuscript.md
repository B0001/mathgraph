# Coherent floors for randomized sample-based Krylov diagonalization

## Abstract

In sample-based Krylov diagonalization, a circuit must reveal useful determinants
and a classical calculation must decide which ones to retain. We study how
randomized time evolution affects these two tasks. The averaged output state
dominates the outer product of the mean state vector in the Löwner order.
We formalize this covariance argument in Lean, identify the trace of the
positive remainder and bound leakage from a symmetry sector. Given a
deterministic exact-evolution coverage premise, we derive a qDRIFT miss bound
for the ground-state problem using only the mean circuit. Its amplitude
correction scales inversely with circuit length. For Pauli generators we give
a constant-factor refinement. Neither estimate certifies the shallow circuits
in our molecular study. In two preregistered simulations, selecting the same
number of determinants as exact evolution raised the variational energy on
all four systems at the shallowest normalized depth. The penalties ranged
from 4.22 to 32.96 mHa for Pauli strings and from 4.15 to 15.79 mHa for
fermionic excitations. They persisted when every draw conserved both spin
populations. A lower bound on sampling probability leaves room for large
changes in rank.

## 1. Coverage and selection

Suppose a determinant contributes to a low-energy wavefunction. How likely
is it to appear at least once in the measurement record? If the classical
solver can keep only a fixed number of determinants, will it survive the
cut? The distinction matters even with arbitrarily many shots. A positive
addition to the probability of one determinant can move another below the
cutoff.

[Yu et al.](https://arxiv.org/pdf/2501.09702#page=17) use time-evolved
reference states to sample a basis for a classical eigenproblem.
[Piccinelli et al.](https://arxiv.org/abs/2508.02578v3) combine this
sample-based Krylov quantum diagonalization (SKQD) with
[Campbell's qDRIFT compiler (2019)](https://arxiv.org/abs/1811.08017)
in SqDRIFT. Their convergence analysis controls individual random circuits.
We ask what can be guaranteed by averaging the circuits first.

Our starting point is the mixing argument of Chen, Huang, Kueng and Tropp
(CHKT, [2021](https://doi.org/10.1103/PRXQuantum.2.040305)).
The [revised proof of Lemma 3.4](https://arxiv.org/pdf/2008.11751v4#page=16)
already centers a random unitary around its mean, uses positivity and computes
the residual trace. We retain that positive operator to bound individual
outcomes and sector leakage. [Park, Jeong and Ahn](https://arxiv.org/html/2610.23138v1)
use mean compiled unitaries to certify support discovery for linear systems
(Eqs. 28–32) and analyze circuit reuse (Theorem 4). Here the target is a
ground-state support, and each target may have a different favorable time.
At each time we require independent realizations within the pool.
Different times can use prefixes of the same walks.

## 2. The coherent floor

Work in finite dimension with a unit reference $\psi_0$ and
$\rho_0=|\psi_0\rangle\langle\psi_0|$. Write $H=\sum_j c_j h_j$ with
$c_j>0$, $h_j=h_j^\dagger$, $\|h_j\|\leq1$ and signs absorbed into $h_j$.
Set $\lambda=\sum_j c_j>0$ and $p_j=c_j/\lambda$. For a time $u\geq0$ and
$N\geq1$ rotations use $\theta=\lambda u/N$. Define

$$
U_j=e^{-i\theta h_j},\qquad
A=\sum_j p_j U_j,\qquad
\mathcal Q(X)=\sum_j p_j U_j X U_j^\dagger .
$$

The random product $W=U_{j_N}\cdots U_{j_1}$ uses independent draws from
$p$. Thus $\mathbb E W=A^N$ and $\mathbb E[WXW^\dagger]=\mathcal Q^N(X)$
by iterated expectation. The mean $A$ is a contraction.

**Proposition 1 (operator and trace forms).** For fixed step angle, every
$X\succeq0$ and integer $N\geq0$ satisfy

$$
C_N(X):=\mathcal Q^N(X)-A^NX(A^N)^\dagger\succeq0 .
$$

Write $v_N=A^N\psi_0$, $C_N=C_N(\rho_0)$. Then

$$
\operatorname{Tr} C_N=1-\|v_N\|^2,\qquad
P_N(b):=\mathbb E|\langle b|W|\psi_0\rangle|^2
=|\langle b|v_N\rangle|^2+\langle b|C_N|b\rangle
$$

for each basis vector $b$. We call the first summand the **coherent floor**.
It is generally subnormalized.

*Proof.* Centering each step gives

$$
\mathcal Q(X)-AXA^\dagger
=\sum_j p_j(U_j-A)X(U_j-A)^\dagger\succeq0 .
$$

The cross terms cancel because $\sum_j p_j(U_j-A)=0$.
With $Y=A^NX(A^N)^\dagger$, the next residual is
$\mathcal Q(C_N(X))+\mathcal Q(Y)-AYA^\dagger$.
Both terms are positive by induction from $C_0(X)=0$ and positivity of
$\mathcal Q$. This part uses no unitarity. For unitary steps the channel
preserves trace. Subtracting the trace of $|v_N\rangle\langle v_N|$ gives
the identity, and taking a diagonal entry gives the probability formula. ∎

Equivalently, $\langle b|C_N|b\rangle$ is the variance of the complex
amplitude over circuits. The comparison is with the squared mean amplitude.
It supplies no ordering between $P_N(b)$ and the ideal probability under
$e^{-iuH}$. We fix the phases of the unitaries as above throughout, since
draw-dependent global phases can change the mean while leaving the channel
unchanged.

### Sector leakage

For signed Pauli strings, or any self-adjoint involutions $h_j^2=I$,

$$
A=\cos\theta\,I-i\sin\theta\,H/\lambda=:g(H).
$$

This is the Pauli first moment used in phase estimation by
[Günther et al., Appendix A, Eqs. A5–A12](https://arxiv.org/pdf/2503.05647v2#page=19)
and [Kanasugi et al., Eqs. 11–13](https://arxiv.org/html/2603.22778v3).
Their angle parametrizations can differ from the linear step angle used here.
The formula follows by separating even and odd powers of each generator.

**Corollary (sector leakage).** Let $\Pi$ be an orthogonal projector with
$[\Pi,H]=0$ and $\Pi\psi_0=\psi_0$. In the involutive case
$\Pi v_N=v_N$ since $\Pi$ commutes with $g(H)$. Consequently

$$
\mathbb E\|(I-\Pi)W\psi_0\|^2
=\operatorname{Tr}[(I-\Pi)C_N]
\leq\operatorname{Tr} C_N=1-\|v_N\|^2 .
$$

Indeed $\operatorname{Tr}(\Pi C_N)=\operatorname{Tr}(\Pi C_N\Pi)\geq0$.
The bound concerns the average. A single Pauli rotation can move probability
out of the sector. If every generator preserves the sector, leakage vanishes
on every path, even when the remainder has large trace. Fixing
$(N_\alpha,N_\beta)$ still allows states of different total spin.
[Barison et al.](https://arxiv.org/abs/2611.18071) study the additional
requirement of closing the selected subspace under total spin squared.

The [Lean module](../sqdrift/SqDriftFormal/Stochastic/CoherentFloor.lean)
proves the operator, diagonal, symmetry and leakage statements. Appendix A
gives the trace corollary in executable form and specifies the boundary of
the formal proof.

## 3. A first-moment bound for the ground-state problem

Let $\phi_0$ be a normalized ground state, $\gamma_0=\langle\phi_0|\psi_0\rangle$
and $\psi_k=e^{-iktH}\psi_0$ for $0\leq k<d$, with $t>0$ and $d\geq2$.
Fix $L$ distinct target determinants $b_i$. Our input from exact SKQD is
the following deterministic premise, in the form of
[SqDRIFT Eq. 50](https://arxiv.org/html/2508.02578v3#A1.SS2).

$$
\tag{E}
\forall i\in\{1,\ldots,L\}\quad\exists k(i)\in\{0,\ldots,d-1\}\quad
|\langle b_i|\psi_{k(i)}\rangle|\geq
a:=|\gamma_0|\sqrt{\beta_L}/d,\qquad 0\leq\beta_L\leq1 .
$$

For example, the triangle inequality gives (E) if an exact Krylov vector
$\sum_k z_k\psi_k$ has amplitude at least $\sqrt{\beta_L}$ on each target
and $\sum_k|z_k|\leq d/|\gamma_0|$ for nonzero overlap. This explains
the coefficient control in the argument of
[Yu et al., Lemma 3](https://arxiv.org/pdf/2501.09702#page=17).
Ground-state weights alone do not establish (E) at a given $d$.

**Theorem 1′ (first-moment coverage).** Assume (E). At each time $kt$,
sample $N_r$ independent qDRIFT circuits of length $N$, each using angle
$\lambda kt/N$. Take $S$ conditionally independent shots per circuit with
fresh state preparation, independently across realizations. For all positive
integers $N,N_r,S$, writing $T=(d-1)t$ and $[x]_+=\max(0,x)$,

$$
\bar p=\left[a-\frac{(\lambda T)^2}{N}\right]_+^2,\qquad
\Pr\{\text{some target never appears}\}
\leq\min\{1,L(1-\bar p)^{N_r}\}.
$$

*Proof.* Fix $i$ and use only its witness time $u=k(i)t$. The bias bound of
[CHKT, Proposition 3.2](https://arxiv.org/pdf/2008.11751v4#page=17) gives
$\|A^N-e^{-iuH}\|\leq(\lambda u)^2/N$. Indeed for Hermitian $B$,
$\|e^{-iB}-I+iB\|\leq\|B\|^2/2$ by integration of the second derivative.
Both $A$ and $e^{-iuH/N}$ lie within $\theta^2/2$ of $I-iuH/N$.
Telescoping their powers costs at most $N\theta^2$ because both are
contractions. By (E) and Proposition 1,

$$
\mathbb E q_W\geq|\langle b_i|A^N\psi_0\rangle|^2
\geq\bar p,\qquad q_W=|\langle b_i|W|\psi_0\rangle|^2 .
$$

Averaging the conditional miss probability gives

$$
\Pr\{\text{miss }b_i\text{ at }u\}
=\left(\mathbb E[(1-q_W)^S]\right)^{N_r}
\leq(1-\mathbb E q_W)^{N_r}\leq(1-\bar p)^{N_r}.
$$

Missing the target everywhere implies missing it at this time. Take the
union bound over targets. ∎

This guarantee counts independent circuits. With only $\mathbb E q_W$
known, a distribution supported on $q_W\in\{0,1\}$ attains the one-circuit
inequality for every $S$. More shots can help in practice. Their benefit
requires information beyond this mean. The argument also covers the
prefix walks below. With $N_k=k\ell$ for $k>0$ the bias is at most
$k(\lambda t)^2/\ell\leq(\lambda T)^2/N_{d-1}$, and time zero is exact.
Each fixed time still has independent walks.

### What changes relative to SqDRIFT Theorem 1

The [version 3 proof, Appendix A](https://arxiv.org/html/2508.02578v3#A1)
uses a good-circuit event with failure probability $\delta$.
For $n$ qubits and $0<\delta<1$, put $r=N/(\lambda T)^2$.
At a common deterministic amplitude $a$, Eqs. 16–18 and 52–58 give the
following comparison after enforcing nonnegativity.

$$
\varepsilon=\frac1r+\sqrt{\frac{11\ln(2^{n+1}/\delta)}{r}},\qquad
p_\delta=[a-\varepsilon]_+^2,\qquad
P_{\rm fail}\leq L\big[(1-\delta)(1-p_\delta)^S+\delta\big]^{N_r}.
$$

This expression assumes the stated per-circuit event is valid. It can
exploit large $S$. Theorem 1′ avoids that event and the explicit logarithm
of the Hilbert-space dimension. Three issues from the
[equation audit](mathgraph-l04h-sqdrift-theorem1prime.md) motivate our
formulation.

* A lower bound on an absolute amplitude may be negative. Squaring it in
  Eq. 58 requires the positive part used above or an explicit sign condition.
* Step 1 of the main proof sketch refers to the sampled Krylov space,
  whereas Eq. 50 needs control of the ideal vectors. If a random matrix
  estimate from Eqs. 42–47 is used to produce a witness, one must justify
  simultaneous control and account for its failure in addition to the
  per-circuit event. Equation (E) keeps the witness deterministic and
  independent of the circuit pool.
* Using Eq. 19 to obtain a real, usable concentration parameter requires
  a positive gap $\Delta$, $0\leq\xi\leq\Delta$ and nonnegative resulting
  $\beta_L$. We use the negative time-evolution sign throughout. Conjugating
  the evolution preserves probabilities for real $H,\psi_0$, a restriction
  unnecessary with a single convention.

For $a>0$, $\bar p>0$ exactly when $r>1/a$. The fluctuation term alone
requires $r>11\ln(2^{n+1}/\delta)/a^2$ for $p_\delta>0$.
The latter is a necessary threshold for that expression, since it omits
the positive bias term. Neither threshold by itself makes the union bound
smaller than one.

### Pauli bias at fixed energy

The [spectral analysis](mathgraph-l04h-sqdrift-theorem1prime.md) splits the
bias into damping and phase. At an eigenvalue $E$, let $x=E/\lambda$.
For $0\leq\theta<\pi/2$, $g(E)=\cos\theta-ix\sin\theta$ has squared
modulus $1-(1-x^2)\sin^2\theta$ and phase $-\arctan(x\tan\theta)$.
Expanding at zero gives modulus loss $(1-x^2)\theta^2/2+O(\theta^4)$
and phase error $-x(1-x^2)\theta^3/3+O(\theta^5)$ relative to $-x\theta$.

A direct bound on their combined effect avoids the angle restriction.
Let $Z$ take values $\pm1$ with probabilities $(1\pm x)/2$, so that
$\mathbb E Z=x$ and $\mathbb E e^{-i\theta Z}=g(E)$. Centering at $x$
and using the same Taylor remainder as above gives

$$
|g(E)-e^{-ix\theta}|
=\left|\mathbb E\left[e^{-i\theta(Z-x)}-1+i\theta(Z-x)\right]\right|
\leq \tfrac12\theta^2(1-x^2).
$$

Telescoping and then maximizing over the spectrum yields

$$
|g(E)^N-e^{-iuE}|\leq\frac{(\lambda^2-E^2)u^2}{2N},\qquad
\|A^N-e^{-iuH}\|\leq\frac{(\lambda u)^2}{2N}.
$$

Thus the Pauli case permits halving the bias subtraction in Theorem 1′.
At $E=0$ and fixed $\lambda u$, $1-\cos^N(\lambda u/N)$ has leading
term $(\lambda u)^2/(2N)$. This refinement still couples $\lambda^2$
to $1/\sqrt{\beta_L}$ in the positivity threshold. We obtain no separation
of these scales and infer no general lower bound on sampling cost.

## 4. Molecular study

### Design and estimands

We use two preregistered noiseless statevector studies. The
[Pauli protocol](mathgraph-f0ri-coherent-floor-prereg.md) followed a
spinless toy pilot. The [fermionic protocol](mathgraph-zn2s-prereg.md)
was registered after seeing the Pauli results and the exploratory analysis
in Section 5. It tests whether the selection penalty persists under a
partition that preserves both spin populations. It reuses the molecules
and baseline.

The main systems are H₂O, linear BeH₂, an H₆ chain with 2.0 Å spacing
and N₂ at 1.6 Å in a complete active space of six electrons in six
spatial orbitals. All use STO-3G. H₂O CAS(4,4) and H₄ at 1.5 Å serve as
density-matrix controls. The [export script](../mathgraph/discovery/coherent_floor_export.py)
specifies the geometries and maps the Hamiltonians to Jordan–Wigner
strings. We start at the Hartree–Fock (HF) determinant and rank within
its $(N_\alpha,N_\beta)$ sector $\mathcal S$.

* **Pauli draws.** Drop the identity string. Sample each remaining
  signed string with probability proportional to its absolute coefficient.
  The walk evolves in the full Fock space.
* **Fermionic draws.** Remove the vacuum scalar. For ordered orbital sets
  $I,J$ of equal size one or two, pair $a_I^\dagger a_J$ with its adjoint,
  counting diagonal projectors once. Here $a_I^\dagger$ creates in increasing
  orbital order and $a_I$ is its adjoint. Keep one term per unordered
  pair, discarding absolute coefficients at or below $10^{-12}$ Ha.
  Each signed generator satisfies $h_j^3=h_j$, so summing its exponential
  gives $A=I-i\sin\theta\,H/\lambda-(1-\cos\theta)\sum_jp_jh_j^2$ for
  the retained Hamiltonian. We iterate this matrix directly in the sector.
  This specific partition follows the fermionic motivation of
  [SqDRIFT §III.1](https://arxiv.org/html/2508.02578v3#S3.SS1).

Scalar shifts cancel in exact probabilities and energy differences.
Sampling weights, angles and rotation counts depend on the partition.
In each study $d=5$, $t=\pi/(E_{\max}-E_{\min})$ uses the full Fock
spectral width, and the target values of $r$ are $1/16,1/4,1,4$.
We set $\ell=\lceil r(d-1)(\lambda t)^2\rceil$, use angle $\lambda t/\ell$
and record each walk at $N_k=k\ell$ for $k=0,\ldots,4$. Integer rounding
can raise the realized $r$. Each system and depth uses $R=4{,}000$
independent walks. The samples at different times within a walk share
prefixes.

For $b\in\mathcal S$ let $P_{\rm ex}$ average the ideal basis probabilities
uniformly over all times, including time zero. For $P_{\rm mc}$ average
the corresponding circuit probabilities over walks and times, without
renormalizing after sector restriction. For $P_{\rm coh}$ average the
squared mean amplitudes from Proposition 1. The Monte Carlo estimate
uses probabilities from statevectors, so there is no shot noise.

The primary endpoint **H3** uses the lowest eigenvalue of the Hamiltonian
restricted to the $M$ highest ranked determinants under $P$, minus the
sector ground energy. Denote this error by $e_M(P)$. Rank by decreasing
probability, break ties by increasing bit index and retain only probabilities
above $10^{-20}$. Define

$$
M_*=\min\{M:e_M(P_{\rm ex})\leq1.6\ \mathrm{mHa}\},\qquad
\Delta E=e_{M_*}(P_{\rm mc})-e_{M_*}(P_{\rm ex}).
$$

Both rankings had enough eligible determinants for the comparisons below.
A positive $\Delta E$ measures the energy cost of changing which determinants
occupy the available slots. At $r=1/16$ the rule is **harmful** if at least
three of four penalties are at least 1.6 mHa, **neutral or helpful** if at
least three are at most 0.5 mHa, and **mixed** otherwise.

The Pauli study also tests **H2**. Let $\pi_b=|\langle b|\phi_0\rangle|^2$
in the sector, and use superscript $+$ for averages omitting time zero.
The ground-state-weighted coherent share is

$$
\rho_{\rm coh}=
\frac{\sum_{b\in\mathcal S}\pi_b P_{\rm coh}^{+}(b)}
     {\sum_{b\in\mathcal S}\pi_b P_{\rm mc}^{+}(b)} .
$$

This ratio measures how much of the probability weighted by ground-state
importance the floor accounts for. At the shallowest depth, three shares
below 0.2 imply incoherent dominance, three above 0.5 imply coherent
dominance, and other outcomes are mixed. A standard error over 0.05
triggers the registered repeat. We estimate the standard error by multiplying
the ratio by the denominator's relative standard error across walks.

### Results at matched subspace size

Both studies passed their registered validation gates (E0). These include
the trace and positivity checks by direct density-matrix iteration on both
controls, comparisons of the simulated and exact pooled probabilities,
and one-sided [empirical Bernstein](https://arxiv.org/abs/0907.3740)
checks of the floor across all 24 cells per study. These checks use
walk-level variance and a per-cell error budget of $10^{-3}$ divided
across sector determinants. The resulting probability bands give no
confidence intervals for energies after sorting.

**Table 1. Preregistered outcomes at target $r=1/16$.** The exact column
gives $e_{M_*}(P_{\rm ex})$. Both penalty columns give $\Delta E$ in mHa.
The share and its standard error are for Pauli draws. The final columns
count rotations through the last time. Sources are the
[Pauli](../results/mathgraph-f0ri.json) and
[fermionic](../results/mathgraph-zn2s.json) runs.

| System | M* | Exact (mHa) | Pauli ΔE | Fermionic ΔE | Pauli share ± SE | Pauli N | Fermionic N |
|---|---:|---:|---:|---:|---:|---:|---:|
| H₂O | 21 | 1.44 | 13.47 | 14.81 | 0.0294 ± 0.0004 | 8 | 84 |
| BeH₂ | 11 | 1.34 | 21.13 | 15.79 | 0.0421 ± 0.0005 | 16 | 244 |
| H₆ | 171 | 1.51 | 32.96 | 4.15 | 0.1713 ± 0.0013 | 64 | 820 |
| N₂ | 140 | 1.51 | 4.22 | 6.17 | 0.0293 ± 0.0003 | 24 | 616 |

All four systems crossed the harmful threshold in each study. The Pauli
share was below 0.2 throughout, giving the preregistered
**incoherence-dominated** verdict. No repeat was triggered.
For H₂O at the final time the Pauli walks lost 44.0% of their weight
from $\mathcal S$ on average, while the trace bound was nearly one
([Pauli run](../results/mathgraph-f0ri.json), `h2o`, first cell,
`leak_mean[-1]` and `incoherent_trace[-1]`). The fermionic walks
stayed in the sector yet incurred a 14.81 mHa penalty on H₂O. Leakage
is therefore unnecessary for the effect. The rotation counts preclude
an equal-cost comparison between the two partitions.

**Table 2. Descriptive depth dependence.** Each pair gives the Pauli and
fermionic penalties, respectively, in mHa. The last column gives the
absolute error of selecting by the Pauli floor alone at $r=1/16$.
Sources are the same cells as Table 1 and the other depths in those runs.

| System | 1/4 | 1 | 4 | Floor error at 1/16 |
|---|---:|---:|---:|---:|
| H₂O | 11.55 / 14.81 | 8.97 / 5.78 | 6.38 / 5.78 | 1.44 |
| BeH₂ | 24.50 / 16.46 | 16.46 / 16.46 | 11.65 / 6.41 | 1.34 |
| H₆ | 6.78 / 2.54 | 2.33 / 0.47 | 0.02 / 0.30 | 0.99 |
| N₂ | 6.09 / 2.73 | 3.85 / 1.48 | 2.28 / 0.95 | 1.51 |

In H₆ the floor alone selects a subspace with lower error than the exact
ranking, while the full Pauli estimate incurs the largest penalty in
Table 1. Thus the small share and the usefulness of the floor as a ranking
can coexist. Computing that ranking here uses classical spectral data.
The study establishes no efficient procedure for recovering it from shots.

### Depth required for a positive bound

For comparison only, substitute the $M_*$-th largest sector ground-state
weight for $\beta_L$ at $L=M_*$, ignoring any degradation in an exact
Krylov witness. The [depth calculation](../results/mathgraph-l04h.json)
uses $d=5$, $\delta=0.01$ and the general bias of Theorem 1′.

**Table 3. Optimistic thresholds in units of $(\lambda T)^2$.**
The columns give $1/a$ and $11\ln(2^{n+1}/\delta)/a^2$, respectively.

| System | Mean circuit | Fluctuation term alone |
|---|---:|---:|
| H₂O | 408.7 | 2.76 × 10⁷ |
| BeH₂ | 184.4 | 5.61 × 10⁶ |
| H₆ | 3035.5 | 1.38 × 10⁹ |
| N₂ | 1457.7 | 3.18 × 10⁸ |

Even halving the first column for Pauli draws leaves every threshold
above the experimental grid. These are diagnostics for the two analytic
bounds. They neither verify (E) for the molecules nor estimate a minimum
physical depth for successful selection.

## 5. Which determinants move up?

**Exploratory Pauli analysis.** After scoring H3, we replayed the same
walks at the shallowest and deepest settings. We asked how large the
Pauli-ranked subspace had to be to reach 1.6 mHa and inspected changes
in the top $M_*$ at the shallow setting. This analysis reuses the data
that motivated the question.

**Table 4. Subspace size needed for 1.6 mHa and shallow replacements.**
The last two columns count single excitations among added determinants
and double excitations among displaced ones, relative to exact selection.
All columns come from the [post-hoc replay](../results/mathgraph-f0ri-explore.json).

| System | Exact | Pauli at 1/16 | Pauli at 4 | Added singles / added | Lost doubles / lost |
|---|---:|---:|---:|---:|---:|
| H₂O | 21 | 42 | 30 | 8 / 9 | 9 / 9 |
| BeH₂ | 11 | 22 | 17 | 6 / 7 | 7 / 7 |
| H₆ | 171 | 200 | 171 | 0 / 24 | 0 / 24 |
| N₂ | 140 | 184 | 176 | 6 / 26 | 8 / 26 |

H₂O and BeH₂ each needed twice as many determinants at the shallowest
depth. The replacements suggest an explanation. For a canonical stationary
HF determinant $F$, the matrix element $\langle s|H|F\rangle$ vanishes
for a single excitation $s$ by
[Brillouin's theorem](https://chem.libretexts.org/Bookshelves/Physical_and_Theoretical_Chemistry_Textbook_Maps/Quantum_Mechanics__in_Chemistry_%28Simons_and_Nichols%29/18%3A_Multiconfiguration_Wavefunctions/18.07%3A_Observations_on_Orbitals_and_Orbital_Energies).
The maximum magnitude in these two exports was below $10^{-6}$ Ha.
The contributions to this matrix element can cancel across terms. A
single Pauli draw instead gives, for $s\neq F$,

$$
\mathbb E|\langle s|U_j|F\rangle|^2
=\frac{\sin^2\theta}{\lambda}
\sum_{j:\,h_j F\propto s} c_j .
$$

The sum involves positive weights. This one-step calculation explains how
a weak coherent transition can attract substantial sampled probability.
In H₂O, the pooled singles mass rose from $2.58\times10^{-8}$ under exact
evolution to 18.1% under shallow Pauli sampling. In BeH₂ it rose from
$1.06\times10^{-6}$ to 10.4%. These are in-sector masses before any
renormalization. The formula alone does not predict the many-step ranking.

**Fermionic follow-up.** The [second registration](mathgraph-zn2s-prereg.md)
specified the cancellation diagnostics as descriptive and the penalty as
the decision endpoint. The [fermionic data](../results/mathgraph-zn2s.json)
give shallow singles masses of 26.4% and 16.1% in H₂O and BeH₂. Singles
accounted for 8 of 9 and 6 of 6 additions, respectively. All displaced
determinants were doubles. The pattern has limits. In H₆ all 24 Pauli
additions were triples, and none of the 22 fermionic additions were
singles. N₂ also has replacements beyond single excitations. A common
mechanism for the four penalties remains unresolved.

## 6. Conclusion

A circuit ensemble can place a positive floor under every target while
making a fixed-size selection less accurate. The covariance supplies
probability wherever its diagonal is positive, with no preference for
determinants that lower the projected energy most. In these simulations,
even the partition that kept every walk in the correct spin-population
sector gave a harmful shallow H3 verdict. The conclusion is limited to
the specified molecules, partitions, seeds and ranking rule. A finite-shot
sample, a different grouping of terms, spin completion or a different
classical selection rule could change the outcome. A useful next question
is whether one can estimate which rankings are stable near the cutoff
without computing the full mean state.

## Appendix A. Formal verification

The library at `f3cb32d` uses the [pinned Lean toolchain](../sqdrift/lean-toolchain)
and [Mathlib revision](../sqdrift/lake-manifest.json). The following names
are in `SqDriftFormal.Stochastic` in
[CoherentFloor.lean](../sqdrift/SqDriftFormal/Stochastic/CoherentFloor.lean).

| Claim | Lean declaration |
|---|---|
| Centered identity and iterated positivity | `qdriftChannel_sub_conj_mean`, `coherent_floor` |
| Diagonal lower bound | `coverage_floor` |
| Pauli step and symmetry | `unitaryPropagator_of_involution`, `qdriftMean_pauli`, `commute_qdriftMean_pauli`, `qdriftMean_pow_apply_of_fixed` |
| Trace preservation and sector bound | `trace_qdriftChannel_pow`, `trace_leakage_le` |
| Single-circuit shot inequality | `miss_prob_le` |

The next proof makes the residual trace explicit using trace preservation
and the trace of a rank-one map. Its `t` is the duration of one step.
The probability model for products, the exact Krylov premise, the bias
bounds, and the assembly of Theorem 1′ are mathematical arguments outside
the Lean verification.

```lean
import SqDriftFormal.Stochastic.CoherentFloor

open SqDriftFormal.Stochastic SqDriftFormal.Hybrid
open scoped InnerProductSpace

theorem residual_trace {d m : ℕ} (p : PMF (Fin m)) (lam t : ℝ)
    (h : Fin m → Op d) (hs : ∀ j, IsSelfAdjoint (h j))
    (ψ : Hilb d) (hu : ‖ψ‖ = 1) (N : ℕ) :
    let v := (qdriftMean p lam h t ^ N) ψ
    LinearMap.trace ℂ (Hilb d)
      (((qdriftChannel p lam h t ^ N) (pureDensity ψ) - pureDensity v) : Op d) =
      1 - (‖v‖ : ℂ) ^ 2 := by
  dsimp only
  rw [ContinuousLinearMap.toLinearMap_sub, map_sub,
      trace_qdriftChannel_pow p lam h t hs]
  simp [pureDensity, InnerProductSpace.trace_rankOne,
        inner_self_eq_norm_sq_to_K, hu]

#print axioms residual_trace
```

From the repository root, build the library, audit its axioms and check
the proof block above separately.

```bash
(
  set -eo pipefail
  cd sqdrift
  lake build SqDriftFormal
  lake env lean checks/AuditAxioms.lean
  awk '/^```lean$/{p=1; next} /^```$/{p=0} p' \
    ../sandbox-handoffs/mathgraph-f5t6-manuscript.md | lake env lean --stdin
)
```

## Appendix B. Data and reproduction

The [Pauli registration](mathgraph-f0ri-coherent-floor-prereg.md) has
SHA-256 `1c0b1b407ad8d0efc43cd4ebbe57b98841331dc940bc20ac5ceca6d88fe8ab7a`.
The [fermionic registration](mathgraph-zn2s-prereg.md) has
SHA-256 `7eefa0f157a74a6b106ae71411728cee487899c54ea79be03210847d2b8552db`.
Each run records the corresponding digest, source revision, input hashes,
parameters and verdicts. Both use NumPy 2.5.1 and
`default_rng([20261212, i, j])` with zero-based system and grid indices.
The system order is H₂O CAS(4,4), H₄, H₂O, BeH₂, H₆ and N₂ CAS(6,6).
The grid runs from shallowest to deepest.

| Evidence | Source revision | Fields and units |
|---|---|---|
| [Pauli run](../results/mathgraph-f0ri.json) | `656e098` | `systems[name].cells` in increasing depth order, `coherent_share`, `coherent_share_se`, `E_Mstar_error`, `dE_Mstar`, `N[-1]` |
| [Fermionic run](../results/mathgraph-zn2s.json) | `9fe8949` | Same energy and depth keys, `singles_mass`, `added_singles`, `added`, `lost_doubles`, `lost` |
| [Depth comparison](../results/mathgraph-l04h.json) | `b86a454` | `r_new`, `r_old` for each main system |
| [Post-hoc replay](../results/mathgraph-f0ri-explore.json) | `b86a454` | `M_star_exact`, `M_star_qdrift`, counts by `level` in `added` and `lost`, `singles.P_ex`, `singles.P`, `singles.max_amp1` |

Energy fields are in Ha. Multiply by 1,000 before rounding to mHa.
The abstract reports extrema from Table 1. The commands below use the
combined implementation at `e80c555` and keep the committed results
untouched. Both `requirements` and `fermionic` read the committed Pauli
baseline. Use the six read-only exports under `mathgraph-data/qchem`.
Their hashes and the export command using sibling `chem` at `4f990d8`
are in the Pauli registration. A C compiler is needed for the fermionic walk.

```bash
out=$(mktemp -d)
uv run python -m pytest tests/test_coherent_floor.py tests/test_fermionic_floor.py
uv run python -m mathgraph.discovery.coherent_floor run --out "$out/pauli.json"
uv run python -m mathgraph.discovery.coherent_floor fermionic --out "$out/fermionic.json"
uv run python -m mathgraph.discovery.coherent_floor requirements --out "$out/depth.json"
uv run python -m mathgraph.discovery.coherent_floor explore --out "$out/explore.json"
```
