# Normal ordering makes randomized Krylov sampling respect Brillouin's theorem

## Abstract

A single fermionic qDRIFT rotation can take a Hartree–Fock determinant
to a single excitation even when the Hamiltonian matrix element is zero.
The cancellation required by Brillouin's theorem occurs across terms
that the sampler draws separately. We give a partition that performs
this cancellation before sampling. For any determinant reference $F$,
each other determinant $D$ is reached directly by at most one term.
Its one-step probability is $\sin^2\theta\,|H_{DF}|/\lambda$, where
$\theta$ is the rotation angle and $\lambda$ the nonscalar coefficient
one-norm. For stationary canonical restricted Hartree–Fock this eliminates
direct singles. Later steps can still populate them.

A single-swap bound certifies shallow coverage where a uniform
first-moment bound vanishes. With 4,000 circuits per time, it certifies
14 of 20 water targets, or all 20 with a refinement, at a 1% joint
miss allowance. The energy results are mixed. In noiseless
walks, the selection penalty falls sharply for water and beryllium hydride,
while stretched H₆ and N₂ retain penalties above 1.6 mHa. On naphthalene,
the primary Cartesian spin-string comparison misses its improvement
threshold. A secondary determinant comparison clears it with unequal
subspace sizes. These results distinguish a one-step identity, a guarantee
of observing particular determinants and the quality of a fixed-size ranking.

## 1. Which cancellation survives sampling?

[Campbell's qDRIFT](https://arxiv.org/abs/1811.08017) samples terms
with probabilities proportional to their strengths. In
[SqDRIFT](https://arxiv.org/abs/2508.02578v3), circuits at several times
supply bitstrings for a classical subspace diagonalization. A partition
of the Hamiltonian therefore influences which determinants compete for
a place in the subspace.

For example, let $X=a_a^\dagger a_i+a_i^\dagger a_a$ exchange occupations
of two same-spin modes and let $n_m$ count a third mode. Start with $i,m$
occupied and $a$ empty. The Hamiltonian $X-Xn_m$ annihilates this state.
Yet a sampler choosing between $X$ and $-Xn_m$ moves the electron from
$i$ to $a$ with probability $\sin^2\theta$ after either rotation of angle
$\theta$. The two rotations have opposite transition amplitudes. Sampling
the single product $X(1-n_m)$ instead leaves the initial state fixed at
every angle. The projector onto a hole at $m$ makes the cancellation
explicit.

This matters for a routine cancellation in electronic structure. At a
stationary Hartree–Fock (HF) reference the bare one-electron hop to a
single excitation cancels the net contribution from occupied spectators.
In the [vacuum-order study](mathgraph-zn2s-results.md), singles nevertheless
accounted for 92.10% of the term weight moving HF in water. We ask what
happens when we combine the amplitudes before randomizing. Sections 2–4
give exact statements. Sections 5–7 evaluate their consequences on fixed
molecular inputs.

### Related work and scope

[Piccinelli et al., Eq. 25 and §III A](https://arxiv.org/pdf/2508.02578v3#page=7)
use ordinary one- and two-electron strings and exploit common index
support. Their [Fig. 6 and Appendix C](https://arxiv.org/pdf/2508.02578v3#page=22)
already analyze excitation classes among distinct sampled determinants
and the advantages of broad coverage. Here the quantity of interest is
the probability transferred from one specified determinant.
[Barison et al., §II C](https://arxiv.org/pdf/2611.18071#page=4) regroup
spin-summed operators to conserve total spin, including a one-body
correction from anticommutation. Our grouping depends on the occupied
set of $F$ and preserves the two spin populations. We make no claim of
total-spin conservation for each draw.

The [IBM SqDRIFT tutorial](https://quantum.cloud.ibm.com/docs/en/tutorials/sqdrift)
explicitly uses normal ordering. Its [operator convention](https://qiskit.github.io/qiskit-fermions/stable/0.1/stubs/qiskit_fermions.operators.FermionOperator.html#qiskit_fermions.operators.FermionOperator.normal_ordered)
places creators before annihilators. The Python workflow also removes
diagonal terms for circuit generation. Our main comparison retains the
diagonal terms and introduces hole projectors on occupied orbitals.
The vacuum baseline here uses Hermitian excitation pairs. It need not
reproduce every grouping or compilation choice in those implementations.

Coefficient norms depend on representation. Related approaches optimize
[orbitals](https://arxiv.org/abs/2103.14753), study
[linear combinations of unitaries](https://arxiv.org/abs/2208.08272)
or shift the Hamiltonian while preserving a target symmetry block
([BLISS](https://arxiv.org/abs/2304.13772)). We keep the orbitals and
the full operator fixed before numerical truncation. The generators may
have kernels. Their coefficient sum need not be the cost of a unitary
decomposition.

A search on 2026-12-12 for “normal-ordered qDRIFT”, “Brillouin randomized
compilation” and variants involving SqDRIFT, particle–hole transformations
and HF found no derivation of the reference-dependent sampling law below
in the works inspected. This limited search establishes no priority claim.

## 2. What the mean circuit guarantees

Use a finite orthonormal determinant basis and a real partition
$H=bI+\sum_j c_j g_j$. Omit zero coefficients, put
$\lambda=\sum_j|c_j|>0$, $p_j=|c_j|/\lambda$ and
$h_j=\operatorname{sgn}(c_j)g_j$. Assume $h_j$ Hermitian with norm at
most one. Drop the common scalar phase throughout, including in ideal
evolution with $H'=H-bI$. At time $u$ use $N\ge1$ independent draws,
$\theta=\lambda u/N$, and write

$$
V_j=e^{-i\theta h_j},\quad A=\sum_j p_jV_j,\quad
Q(X)=\sum_j p_j V_j X V_j^\dagger,\quad W=V_{j_N}\cdots V_{j_1}.
$$

For $\rho_F=|F\rangle\langle F|$, independence gives $\mathbb E W=A^N$.
The [coherent floor](mathgraph-f5t6-manuscript.md) follows by centering
the random vector $W|F\rangle$ about $v=A^N|F\rangle$.

$$
C_N=Q^N(\rho_F)-vv^\dagger\succeq0,\quad
\operatorname{Tr} C_N=1-\|v\|^2,\quad
P_N(D)=|\langle D|v\rangle|^2+(C_N)_{DD}.
$$

Here $P_N(D)$ averages the measurement probability over circuits.
The residual diagonal is the variance of the complex amplitude. There
is no corresponding ordering relative to the ideal probability.

**Theorem 1′ of the [earlier analysis](mathgraph-l04h-sqdrift-theorem1prime.md).**
Suppose each of $B$ targets has ideal amplitude of magnitude at least
$\alpha=|\langle\phi_0|F\rangle|\sqrt{\beta}/d$ at some one of the
$d\ge2$ times $u_k=k\Delta t$, $0\le k<d$, with $\phi_0$ a normalized ground
state and $0\le\beta\le1$. This is an assumption about ideal evolution.
For lengths $N_k$ at positive times, a uniform probability floor at
each target's witness time is the following, with $[x]_+=\max(0,x)$.

$$
q_{\mathrm{coh}}=\left[\alpha-\max_{k>0}(\lambda u_k)^2/N_k\right]_+^2.
$$

Indeed $A$ and $e^{-iuH'/N}$ each differ from $I-iuH'/N$ by at most
$\theta^2/2$ in operator norm by Taylor's integral remainder.
Telescoping the powers of these contractions costs at most
$N\theta^2$ ([Chen et al., Proposition 3.2](https://arxiv.org/pdf/2008.11751v4#page=17)).
Apply the triangle inequality and the coherent floor. Time zero is exact.
With $R$ independent circuits per time and at least one shot each, the
probability of missing any target is at most $B(1-q_{\mathrm{coh}})^R$, using
only the first shot and a union bound. If the subtracted term reaches
$1/d$, even the largest possible $\alpha$ gives zero. A zero guarantee
leaves open both the actual coherent amplitude and the residual contribution.

## 3. A partition faithful to the reference

**Proposition 1 (one rotation).** Suppose each $h_j$ is a Hermitian
signed partial permutation, with at most one nonzero entry per row and
column, equal to $\pm1$. For $D\ne F$ let $x_j=\langle D|h_j|F\rangle$.
Then

$$
P_1(D)=\sin^2\theta\sum_j p_j|x_j|^2,\qquad
|A_{DF}|^2=\sin^2\theta\,|H_{DF}|^2/\lambda^2,\qquad
(C_1)_{DD}=\sin^2\theta\,\operatorname{Var}_p(x_j).
$$

*Proof.* On active basis vectors the generator is a signed loop or
a signed swap. Hence $h_j^2$ is diagonal and $h_j^3=h_j$. Summing the
power series gives
$V_j=I-i\sin\theta\,h_j-(1-\cos\theta)h_j^2$.
Only the sine term connects distinct determinants. Average its squared
magnitude for the channel, then square its average for the coherent part,
using $\sum_j p_j x_j=H_{DF}/\lambda$. Their difference gives the variance. ∎

Call a partition **faithful to $F$** if at most one term reaches each
$D\ne F$ from $F$. Since nonzero $x_j$ have unit magnitude, faithfulness
implies

$$
K(D):=\sum_j |c_j||x_j|^2=|H_{DF}|,\qquad
P_1(D)=\sin^2\theta\,|H_{DF}|/\lambda .
$$

This includes targets with no incoming term. Equality of weights alone
would allow several contributions with the same sign.

**Proposition 2 (construction).** Suppose a real Hamiltonian is a scalar
plus one- and two-body Hermitian excitation pairs, each preserving both
spin populations. For any determinant $F$ the Hamiltonian admits a
partition faithful to $F$.

*Proof.* Write $A_I^\dagger$ for creators in increasing written order
and $A_J$ for the adjoint of the corresponding creator product.
For $|I|=|J|\in\{1,2\}$ use $A_I^\dagger A_J$ plus its adjoint if
$I\ne J$, counting a diagonal product once. This is our vacuum partition
(V). With $S=I\cap J$, $L=I\setminus S$, $R=J\setminus S$ and
$n_m=a_m^\dagger a_m$, the anticommutation relations give

$$
A_I^\dagger A_J=\sigma A_L^\dagger A_R\prod_{m\in S}n_m,\qquad
\sigma=(-1)^{\sum_{m\in S}\sum_{k\in L\cup R}\mathbf 1_{m<k}} .
$$

Each shared pair crosses the higher exclusive indices when brought
together. A completed number projector commutes with every other mode.
Identify $F$ with its occupied set and expand the spectator product as

$$
\prod_{m\in S\setminus F} n_m
\sum_{T\subseteq S\cap F}(-1)^{|T|}
\prod_{m\in T}(1-n_m).
$$

Merge coefficients with identical unordered hop $\{L,R\}$, occupied
mask $S\setminus F$ and hole mask $T$. Remove the scalar. This defines
HF normal ordering (NO) when $F$ is HF. Each restricted hop and its
adjoint exchange disjoint pairs with a unit sign. Spectators constrain
both directions equally. A pure projector contributes only loops.
Removing shared indices preserves both spin counts.

Every remaining spectator constraint fails on $F$. Of the unrestricted
hops, one reaching $D$ must remove $F\setminus D$ and insert
$D\setminus F$. This specifies a unique merged key. All nonscalar terms
have zero diagonal at $F$, so the excluded scalar is $H_{FF}$. ∎

**Brillouin cancellation.** For a spin-conserving single $D=a_a^\dagger a_i F$
with this choice of phase, the vacuum weight is

$$
K_{\mathrm{V}}(D)=|c_{a,i}|+
\sum_{m\in F\setminus\{i\}}|c_{\{a,m\},\{i,m\}}|.
$$

Only a bare hop and hops with one occupied spectator can connect these
determinants. Their signed sum is the Fock element
$H_{DF}=t_{ai}+\sum_{m\in F}\langle am\Vert im\rangle$ by the
[Slater–Condon rules](https://simons.hec.utah.edu/ITCSecondEdition/chapter6.pdf#page=45).
The occupied–virtual block vanishes at canonical restricted HF.
Thus the vacuum transition can reside entirely in $C_1$, whereas
$K_{\mathrm{NO}}(D)=0$. This concerns one draw starting from HF.
Two or more draws can reach a single through another determinant.

## 4. Coverage from a single swap

Use Hermitian signed partial permutations as in Proposition 1, with
any finite law $p$ and independent draws at a common angle. Fix $D\ne F$.
Let $J$ be the indices swapping $F$ and $D$ up to sign and
$A_X=\{j:h_j|X\rangle\in\operatorname{span}(|X\rangle)\}$, including
zero images. Put $a=p(J)$, $t=p(A_F\cap A_D)$, $f=p(A_F)$ and $g=p(A_D)$.
For the qDRIFT law, $a=K(D)/\lambda$. In a faithful partition this
is $|H_{DF}|/\lambda$. The probabilities of leaving the two lines
undisturbed also depend on the partition.

**Proposition 3.** For every $N\ge1$, with $0^0=1$,

$$
P_N(D)\ \ge\
q_1=\sin^2\theta\,a\sum_{u=0}^{N-1} f^u g^{N-1-u}
\ \ge\ q_0=\sin^2\theta\,aN t^{N-1}.
$$

*Proof.* Require $u$ draws preserving the line of $F$, then one in
$J$, followed by draws preserving the line of $D$. Different $u$ give
disjoint events because the swap is the first draw outside $A_F$.
The prefix changes only the phase of $F$. The swap gives amplitude of
magnitude $|\sin\theta|$ on $D$. Each subsequent unitary preserves
both the line of $D$ and its orthogonal complement, hence that magnitude.
Sum the resulting probabilities and discard other nonnegative contributions.
Requiring both lines to be fixed on every nonswap draw yields $q_0$,
also immediate from $f,g\ge t$. ∎

To isolate the contribution to the variance, write
$Z=\langle D|W|F\rangle$ and $\mu=\mathbb E Z$. On either union of
swap events, of probability $p_*$, the reverse triangle inequality gives
$$
(C_N)_{DD}=\mathbb E|Z-\mu|^2
\ge p_*\bigl(|\sin\theta|-|\mu|\bigr)^2 .
$$
When $\mu=0$ the swap contribution is entirely incoherent. In general
$q_0$ and $q_1$ bound total probability. Adding the coherent floor
could count the same contribution twice. One can take the larger bound.
A determinant with no direct swap has $a=0$ and needs another argument.

For either formula take $q_D$ to be its maximum over positive times.
Use $R$ independent circuit realizations per time, each with its own
measurement. Extra shots can only reduce the chance of a miss. Missing
$D$ everywhere implies missing it at its maximizing time. A union bound gives

$$
\Pr(\text{some target unseen})\le\sum_D(1-q_D)^R .
$$

For $B$ targets give each a miss allowance $0.01/B$. The required circuit
count per time is $\lceil\log(100B)/[-\log(1-q_D)]\rceil$ for
$0<q_D<1$, infinite for zero and one for unit probability. No independence
between times or targets is needed. This is a guarantee for a hypothetical
measurement protocol. The selection experiments below average exact
probabilities for each sampled circuit.

## 5. Molecular inputs and coefficient sums

The [structure checks](mathgraph-v0uf-faithful.md) cover six STO-3G
exports and a naphthalene π-CAS(10,10)/cc-pVDZ calculation. They use a
$10^{-12}$ Ha coefficient cutoff, count even sector-inactive retained
terms in $\lambda$ and exclude scalars. The first two systems are controls.
Table 1 gives both full and off-diagonal sums in Ha. The last two columns
give the fraction of total HF-moving weight going to singles under V and
the absolute sum of singles weights under NO in Ha.

| Table 1. System | V | NO | V off | NO off | V singles | NO singles (Ha) |
|---|---:|---:|---:|---:|---:|---:|
| H₂O CAS(4,4) | 36.590 | 23.252 | 2.775 | 2.064 | 87.64% | 1.202e−6 |
| H₄ chain, 1.5 Å | 24.434 | 16.985 | 5.834 | 5.411 | 50.37% | 1.126e−5 |
| H₂O | 244.566 | 137.557 | 34.278 | 22.878 | 92.10% | 2.279e−6 |
| BeH₂ | 94.145 | 63.152 | 11.334 | 9.595 | 76.90% | 6.848e−7 |
| H₆ chain, 2.0 Å | 46.932 | 33.676 | 18.398 | 17.499 | 32.58% | 1.849e−6 |
| N₂ CAS(6,6), 1.6 Å | 77.036 | 48.306 | 12.299 | 12.100 | 55.28% | 6.466e−6 |
| Naphthalene | 123.726 | 85.428 | 37.586 | 35.871 | 42.45% | 8.400e−8 |

All seven NO partitions have maximum target multiplicity one.
The largest absolute matrix-entry reconstruction error after restoring
the scalar was $4.157\times10^{-13}$ Ha. The largest discrepancy between
$K_{\mathrm{NO}}(D)$ and $|H_{DF}|$ was $9.021\times10^{-16}$ Ha. The small
nonzero singles weights reflect the supplied Hamiltonians. We retain
them instead of imposing exact stationarity.

All seven full coefficient sums decreased. A counterexample to a general
inequality is $n_0n_1$ with both modes occupied. Writing $z_i=1-n_i$
gives $1-z_0-z_1+z_0z_1$, raising the nonscalar sum from one to three.

## 6. Coverage and selection on four molecules

**Design.** At times $k\Delta t$ for $k=0,\ldots,4$ use
$\Delta t=\pi/(\text{full Fock spectral width})$. Continue each walk
with $L=\lceil4r(\lambda\Delta t)^2\rceil$ draws per increment, each
at angle $\lambda\Delta t/L$. This schedule is called D1. The registered
grid is $r\in\{1/16,1/4,1,4\}$. The primary depth is $1/16$.
Average determinant probabilities equally over times, including HF,
and over 4,000 independent walks per cell. The exact comparator uses
$e^{-ik\Delta t H}F$ at the same times.

Rank probabilities above $10^{-20}$ in decreasing order, breaking ties
by increasing bit index. Let $e_M(P)$ be the lowest energy on the first
$M$ eligible determinants minus the sector full configuration interaction
(FCI) energy, taking all eligible states if fewer. Set

$$
M^*=\min\{M:e_M(P_{\mathrm{exact}})\le1.6\ {\mathrm{mHa}}\},\qquad
\Delta E=e_{M^*}(P_{\mathrm{walk}})-e_{M^*}(P_{\mathrm{exact}}).
$$

Thus a zero penalty can still leave energy error relative to FCI.
Every arm uses the physical Hamiltonian for these energies.

**Coverage.** Remove HF from the exact prefix to form the $B$ targets.
The first shell consists of targets with $a>0$. Table 2 counts targets
certified under the equal allocation in §4 at 4,000 circuits per time.
The [coverage study](mathgraph-i1ok-coverage.md) registered $q_0$ after a
preliminary probe and registered $q_1$ separately after the first run.
The original criterion required at least half the first shell in any
one shallow arm with Theorem 1′ vacuous. Water clears it with $q_0$ alone.

| Table 2. System | Shell / B | V original / refined | NO original / refined | NO refined R for all |
|---|---:|---:|---:|---:|
| H₂O | 20 / 20 | 0 / 0 | 14 / 20 | 3,779 |
| BeH₂ | 10 / 10 | 0 / 0 | 1 / 10 | 3,551 |
| H₆ | 59 / 170 | 0 / 0 | 0 / 0 | ∞ |
| N₂ | 51 / 139 | 0 / 0 | 0 / 0 | ∞ |

For example, both NO bounds for water determinant 14751 peak at the
fourth positive time, after 28 rotations. Requiring both lines to survive
every other draw gives $q_0=0.001319$ and requires 5,759 circuits per time.
Requiring only the relevant line on each side of the swap raises the
bound to $q_1=0.002010$ and lowers the requirement to 3,779. These
budgets use the unrounded probabilities.

The uniform bias allowance in §2 reaches at least $1/5$ in both arms
at every grid point, so Theorem 1′ gives zero even granting its premise.
The refined counts give a miss bound of 0.01 for each of the first two
systems separately. For H₆ and N₂ the shell misses much of the prefix.
At greater depths the restricted event becomes rare. Neither swap bound
certifies any target on these four systems at the other grid points.
The proofs are exact. The molecular evaluations use floating-point inputs
and probabilities without interval enclosures.

**Selection.** The [vacuum baseline](mathgraph-zn2s-prereg.md) and
[NO comparison](mathgraph-n1oc-prereg.md) use identical ranking rules.
The first NO attempt expired without a recoverable result. A
[separately registered recovery](mathgraph-33ir-prereg.md) retained all
decisions and seeds. Its validation gates passed, including agreement
with the vacuum baseline in all 24 cells and mixed-state checks on the
controls. Table 3 reports penalties in mHa. Both arms filled every listed
budget. The rotation counts are through the final time. The last column
uses NO at V's rotation count as a descriptive control.

| Table 3. System | M* | Rotations V / NO | Singles mass V / NO (%) | V ΔE | NO ΔE | NO at V length |
|---|---:|---:|---:|---:|---:|---:|
| H₂O | 21 | 84 / 28 | 26.376 / 0.0644 | 14.810 | 0.747 | 0.690 |
| BeH₂ | 11 | 244 / 112 | 16.100 / 0.1250 | 15.788 | 0.000 | 0.000 |
| H₆ | 171 | 820 / 424 | 8.691 / 1.0140 | 4.154 | 2.904 | 2.474 |
| N₂ | 140 | 616 / 244 | 13.876 / 0.9316 | 6.167 | 5.768 | 3.756 |

The rule requires at least three penalties at or below 0.5 mHa for
“neutral or helpful”, or three at or above 1.6 mHa for “harmful”.
V was harmful. NO was **mixed**, with one low and two high penalties.
Both water and BeH₂ met the prediction that singles mass would fall
to at most 1% of its vacuum value. Only BeH₂ met the energy prediction
of at most 0.5 mHa.

Water illustrates why coverage alone cannot decide this comparison.
V displaced nine doubles with eight singles and a double. NO displaced
two doubles with two other doubles. The refined certificate controls
whether the desired determinants occur at least once. Their positions
relative to competitors remain unconstrained. In BeH₂, NO recovered the
entire exact prefix. In H₆, all 19 NO additions were triples. In N₂,
19 were triples and four were singles. Removing diagonal terms from NO
during walk generation left penalties of 2.900 and 3.611 mHa on H₆
and N₂, respectively. This last comparison changes both the evolution
and the rotation budget, so it cannot isolate dephasing.

## 7. Naphthalene and Cartesian selection

A determinant can be a poor addition by itself yet supply a useful
spin string when recombined. In the [naphthalene comparison](mathgraph-13ph-prereg.md)
we use the same input as the [vacuum study](mathgraph-qins-results.md).
The squared HF overlap is 0.82892, compared with
[0.81 in SqDRIFT §IV A](https://arxiv.org/pdf/2508.02578v3#page=9).
The cause of the discrepancy is unknown. We did not fit the orbitals
to the published overlap.

For determinant probabilities $P(x,y)$ over the two spin strings define
$w(x)=\sum_y(P(x,y)+P(y,x))/2$. Rank the 252 five-of-ten strings by
$w$, with the same cutoff and tie rule as for determinants. Diagonalize
on the full Cartesian square of the top $m$ strings, including any states
outside the walk component. Define $m^*$ and the penalty as in §6 using
these nested squares. A string budget of 131 gives 17,161 determinants,
so the two endpoints have very different subspace dimensions.

In **paper timing**, restart at HF with $N$ draws at each of times
$1,2,3$ in inverse Ha, using $\theta_k=k\lambda/N$. Average the three
distributions over 4,000 independent circuit triples. In **D1** use
$N$ draws per increment in §6, hence $4N$ at the last time, with 4,000
walks. All ten V cells reproduced the [qins](../results/mathgraph-qins.json)
baseline exactly. Both schedules gave $m^*=131$. Determinant budgets
were 2,324 for paper timing and 2,625 for D1.

**Decision.** The sole primary comparison was paper timing at $N=10$
for strings. In mHa, NO helps if the penalty falls by at least 1.6 or
if NO is at most 0.5 while V is at least 1.6. NO hurts if the penalty
rises by at least 1.6. The remaining category is “no difference”, which
does not imply equivalence. The registration applies this rule
descriptively to the remaining comparisons, without pooling votes.

| Table 4. Timing | N | Strings V | Strings NO | Determinants V | Determinants NO | Selected determinants V / NO |
|---|---:|---:|---:|---:|---:|---:|
| Paper | 10 | 1.54515 | 0.43398 | 10.09642 | **8.25935** | 983 / 1,186 |
| Paper | 25 | 0.37348 | 0.19132 | 5.94996 | 4.60416 | 2,324 / 2,324 |
| Paper | 50 | 0.67627 | 0.21338 | 6.65036 | 6.45847 | 2,324 / 2,324 |
| Paper | 100 | 0.59153 | 0.06120 | 5.57511 | 5.88759 | 2,324 / 2,324 |
| Paper | 200 | 0.49007 | 0.06219 | 6.48381 | **4.83653** | 2,324 / 2,324 |
| D1 | 10 | 0.61898 | 0.47783 | 4.54936 | 5.06227 | 2,625 / 2,625 |
| D1 | 25 | 0.23605 | 0.06194 | 4.83329 | **2.30629** | 2,625 / 2,625 |
| D1 | 50 | 0.52382 | 0.17325 | 2.02834 | 1.02291 | 2,625 / 2,625 |
| D1 | 100 | 0.44885 | 0.05755 | 1.29985 | 0.73879 | 2,625 / 2,625 |
| D1 | 200 | 0.44893 | 0.00044 | 0.89088 | 0.59834 | 2,625 / 2,625 |

Table 4 reports penalties in mHa. Bold entries clear the descriptive
improvement threshold. For the primary endpoint the decrease was
1.11117 mHa and V was already below 1.6 mHa. The verdict was **no
difference**. The actual errors above FCI were 1.57741 mHa for exact
selection, 3.12256 for V and 2.01139 for NO. Even the lower walk error
exceeded 1.6 mHa.

For determinants at the same timing and depth, the decrease of
1.83707 mHa clears the descriptive threshold. Neither arm filled the
budget. The larger NO subspace confounds ranking with support size.
At D1 $N=10$, both arms filled the budget and the penalty rose by
0.51292 mHa, falsifying the prediction of a decrease on both schedules.
Two deeper comparisons clear the descriptive threshold at equal sizes.
No string comparison clears it.

## 8. Interpretation

The strongest conclusion concerns the first draw. At stationary HF
a single excitation has no direct NO transition, even if it has a large
vacuum sampling weight. Faithfulness does not force multistep probabilities
to follow exact evolution. In particular, the shallow change of partition
also changes the probability of drawing projectors, the angle and, at
matched normalized depth, the number of rotations. The fixed-length
control changes the angle as well. These comparisons cannot identify
a unique cause for each energy difference or establish a hardware speedup.

For water the difference between coverage and ranking is observable
within the same protocol. The refined bound permits a high-confidence
claim about seeing every target while the sampled ranking still exchanges
two doubles. For naphthalene a Cartesian product can restore configurations
absent from the sampled determinant list. Its primary result limits what
can be inferred about that selection strategy from the determinant gains.
All energy comparisons use a fixed seed schedule and noiseless circuit
probabilities. They exclude finite shots, device noise, configuration
recovery and iterative SQD refinement. Probability checks on the walks
give no confidence interval for a discontinuous ranking near a tie.

## Appendix A. Proof and evidence audit

The [Lean development](../sqdrift/SqDriftFormal/Stochastic/Tripotent.lean)
at `243b8a2` proves the tripotent exponential and the mean, channel and
faithful transition identities. The last theorem assumes uniqueness and
unit magnitude of nonzero transitions. A tripotent alone need not have
that magnitude. [The declaration table](mathgraph-kgyw-lean.md) lists
the exact hypotheses. The construction, Brillouin argument and swap
bounds are mathematical proofs outside Lean.

```bash
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
uv run python -m pytest tests/test_sqdrift_lookup.py
```

**Evidence status.** The [four-molecule report](mathgraph-n1oc-results.md)
and the [naphthalene report](mathgraph-13ph-results.md) record both
primary decisions. The shallow determinant improvement on naphthalene
is a prespecified descriptive comparison. The circuit counts in Table 2
come from evaluating probability bounds. No new walk outcomes were
collected for this synthesis.

## Appendix B. Data and reproduction

The [six STO-3G exports](mathgraph-f0ri-coherent-floor-prereg.md#inputs-pinned)
use sibling `chem` at `4f990d8`. The [naphthalene export](mathgraph-qins-results.md#reproduction)
uses `6b2829f` and PySCF 2.13.1. Both links give production commands.
Use the pinned read-only files under `mathgraph-data/qchem`. The result
records include the input hashes. Regenerating orbitals can change signs
or ordering near ties.

| Evidence | Scored source | Data used |
|---|---|---|
| [Structure](../results/mathgraph-v0uf.json) | `a264f5a` | Table 1, multiplicities, entry and weight errors |
| [Coverage](../results/mathgraph-i1ok.json) | `2f0da44` | Table 2, targets, circuit budgets and bias |
| [Vacuum walks](../results/mathgraph-zn2s.json) | `9fe8949` | Table 3 baseline, with [exact reference](../results/mathgraph-f0ri.json) |
| [Recovery](../results/mathgraph-n1oc.json) | `65947a5` | Table 3, singles, set differences and controls |
| [Naphthalene vacuum](../results/mathgraph-qins.json) | `4cb1ca0` | Table 4 baseline, HF overlap and budgets |
| [Naphthalene comparison](../results/mathgraph-13ph.json) | `c602ae5` | Table 4, selected sizes and string errors |

**Reading the archive.** Run from the repository root at `ad00f7f` or
a checkout retaining these records. The first command verifies the
recovery against its protocol, baselines and decision rules. The second
prints the table inputs and checks the coverage counts and the two
naphthalene endpoints. It requires no molecular data or new walks.

```bash
uv run python -m mathgraph.discovery.verify_normal
uv run python - <<'PY'
import json
from pathlib import Path

def read(bead):
    return json.loads(Path(f"results/mathgraph-{bead}.json").read_text())

structure = read("v0uf")["systems"]
for name, s in structure.items():
    v, h = s["vacuum"], s["normal"]
    assert h["max_terms_per_target"] == 1
    print(name, *(a[k] for k in ("lam", "lam_offdiag") for a in (v, h)),
          100*v["singles_kick_fraction"], h["singles_kick"])
print(max(s[a]["reconstruction_max_error"] for s in structure.values()
          for a in ("vacuum", "normal")),
      max(s["faithfulness_error"] for s in structure.values()))

walks = read("n1oc")["systems"]
for name, s in read("i1ok")["systems"].items():
    B = len(s["targets"])
    for arm in ("vacuum", "normal"):
        a = s[arm]
        for i, c in enumerate(a["cells"]):
            assert c["bias"] >= c["amplitude_ceiling"]
            for q in (c, c["relaxed"]):
                budgets = [r for _, _, r in q["rows"]]
                assert q["certified"] == sum(r <= 4000 for r in budgets)
                assert i == 0 or q["certified"] == 0
                if i == 0:
                    total = max(budgets) if len(budgets) == B else None
                    assert total == q["all_targets_Nr"]
                    print(name, arm, a["first_shell"], B, q["certified"], total)
                    if name == "h2o" and arm == "normal":
                        j = next(j for j, m in enumerate(a["masses"]) if m[0] == 14751)
                        print(14751, c["draws"], q["rows"][j])
    for arm in ("V", "NO", "NO-eqL", "NO-off"):
        c = walks[name]["arms"][arm]["cells"][0]
        print(name, arm, c["M_star"], c["N"][-1], 100*c["singles_mass"]["qdrift"],
              1000*c["dE_Mstar"], c["added_by_level"], c["lost_by_level"])

def verdict(v, h):
    if h <= v - 1.6 or (h <= 0.5 and v >= 1.6):
        return "NO helps"
    return "NO hurts" if h >= v + 1.6 else "no difference"

base, run = read("qins"), read("13ph")
print(run["system"]["hf_overlap_squared"])
for timing in ("paper", "D1"):
    s = run[timing]
    print(timing, s["M_star"], s["strings"]["m_star"],
          s["strings"]["exact_support"], 1000*s["strings"]["exact_error"])
    for c, old in zip(s["cells"], base[timing]["cells"], strict=True):
        assert c["V"] == old
        strings = [c["strings"][a] for a in ("V", "NO")]
        det = [c[a] for a in ("V", "NO")]
        ds = [1000*(x["error"]-s["strings"]["exact_error"]) for x in strings]
        dd = [1000*(x["E_Mstar_error"]["qdrift"]-s["exact_error"]) for x in det]
        assert verdict(*ds) == c["H3_str"] and verdict(*dd) == c["H3_det"]
        print(c["N"], *ds, *dd, *(x["selected"]["qdrift"] for x in det),
              ds[0]-ds[1], dd[0]-dd[1],
              *((x["dimension"], 1000*x["error"]) for x in strings))
PY
```

**Producing commands.** These document the existing runs. For a
reproduction use fresh output paths and retain the archived baseline
files, which the scorers read by name. The combined implementation is
available at `ad00f7f`. The six-system walks used NumPy 2.5.1 and a C
compiler. The naphthalene commands use the isolated environment below.
The seed is NumPy `default_rng([20261212, i, j])` with zero-based system
index in Table 1 and depth index in ascending order for the first six
systems. Naphthalene uses `[20261212, 6, s, j]` with D1 first and paper
timing second. The [coverage arithmetic check](mathgraph-i1ok-coverage.md#reproduction-and-checks)
independently evaluates the swap sums and integer ceilings.

```bash
out=$(mktemp -d)
cf=mathgraph.discovery.coherent_floor
uv run python -m pytest tests/test_{coherent_floor,fermionic_floor,fermionic_coverage,verify_normal}.py
uv run python -m "$cf" structure --out "$out/v0uf.json"
uv run --with scipy==1.15.3 python -m "$cf" coverage --naphthalene --out "$out/i1ok.json"
uv run python -m "$cf" run --out "$out/f0ri.json"
uv run python -m "$cf" fermionic --out "$out/zn2s.json"
uv run python -m "$cf" normal --out "$out/n1oc.json"

export OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
chem=(uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3
      --with pyscf==2.13.1 --with networkx==3.7 --with pytest python)
nf=mathgraph.discovery.naphthalene_floor
"${chem[@]}" -m pytest -q tests/test_{coherent_floor,fermionic_floor,naphthalene_floor}.py
"${chem[@]}" -m "$nf" --out "$out/qins.json"
"${chem[@]}" -m "$nf" --partition both --out "$out/13ph.json"
```
