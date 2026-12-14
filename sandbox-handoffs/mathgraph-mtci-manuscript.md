# Shallow randomized Krylov sampling is a sign-blind classical cascade

## Abstract

Sample-based quantum diagonalization uses a quantum processor to propose determinants for a classical eigensolver. We ask which proposals require interference in SqDRIFT, a randomized Krylov method used on up to 48 qubits.

For rotations that each flip a single bit mask, we prove that the measurement law from a determinant has support at most $`2^{\operatorname{rank}M}`$, where $`M`$ collects the masks over $`\mathbb F_2`$. Independent masks give a classical cascade insensitive to rotation signs and intervening diagonal phases. At nullity $`\nu`$, the cascade dominates the quantum law up to a factor $`2^\nu`$, yielding an exact rejection sampler. We formalize the independent-mask identity in Lean.

At the hardware settings studied, the ideal naphthalene and coronene ensembles lie within 0.005 total variation of the cascade. Replaying 45,000 coronene circuits took under one CPU-hour. An IBM Heron experiment detected a sign effect in control circuits but none in the tested naphthalene circuits. On coronene, replacing the ideal sampler with the cascade or a sign scramble shifted single-sample energies by at most 0.628 mHa. Mean shifts met a 0.5 mHa equivalence criterion on a smaller replicated grid. Plain noiseless replay missed the published hardware energies, which include configuration recovery. Coverage bounds become positive only far beyond hardware depths under the tested assumptions. We propose a controlled sign-scramble test to assess whether a sampler uses Hamiltonian signs.

## I. Introduction

Sample-based quantum diagonalization (SQD) \[1\] and quantum-selected configuration interaction (QSCI) \[2\] use a quantum processor only to propose Slater determinants. A classical computer diagonalizes the Hamiltonian in the proposed subspace. As the SqDRIFT paper puts it, “since both approaches share the same classical diagonalization step, any quantum advantage over classical SCI can originate only from the determinant-selection step” \[3\]. SqDRIFT samples from qDRIFT-compiled \[4\] time-evolution circuits at several Krylov times \[5\] and comes with a convergence guarantee. It has been run on IBM hardware for naphthalene (20 qubits) and coronene (48 qubits) \[3\], and follow-up work applies it to a manganese–salen complex \[6\], the nuclear shell model \[7\] and the Zundel cation \[8\]. A recent review asks such hardware studies to state whether their sampling circuits can be simulated classically \[9\].

We answer that question for SqDRIFT at the depths used on hardware, and the answer is stronger than classical simulability. Every qDRIFT generator in these protocols flips one bit mask: an excitation with its spectator projectors, a Pauli string, or a number operator. For products of such rotations acting on a determinant we prove a path-mask theorem (Section II):

- the output has at most $`2^{\operatorname{rank}_{\mathbb F_2}M}`$ determinants, where $`M`$ collects the flip masks;

- interference occurs only along linear dependencies of $`M`$ over $`\mathbb F_2`$;

- when the masks are independent, the measurement law is a classical cascade in which each allowed hop uses a fresh coin, regardless of the coefficient signs and intervening diagonal phases;

- in general the law is dominated by $`2^\nu`$ times the cascade, where $`\nu`$ is the nullity of the reachable hop masks, which gives an exact rejection sampler.

The core identity is formalized in Lean.

The masks of reachable hops are almost always independent in our replays. In exact replays of the hardware protocols for naphthalene (three depths) and coronene (four depths), at least 98% of drawn circuits have $`\nu=0`$. Drawing naphthalene with coronene’s effective-excitation rule lowers this to 89%. The ensemble total variation (TV) between the quantum law and the cascade is at most 0.005, and replaying 45,000 coronene circuits takes under one CPU-hour (Section VI, Section VII). Scrambling the signs of all off-diagonal Hamiltonian coefficients changes the sampled ensemble by the same negligible amount. On naphthalene, exact time evolution under the same scrambles changes by TV 0.31–0.50. On an IBM Heron processor, the preregistered sign-scramble test cannot tell SqDRIFT samples for naphthalene under $`H`$ apart from those under a sign-scrambled $`H'`$. Two-rotation control circuits on the same device show the sign effect clearly, with $`p=10^{-4}`$ (Section IX).

Three consequences follow for how these experiments should be read.

- **The mechanisms are classical.** The mechanisms proposed for SqDRIFT’s sampling, a “flat band” at shallow depth and a “concentration effect” that “re-weights the counts toward the true importance ordering” \[3\], are reproduced by the classical, sign-blind cascade. They do not depend on the Hamiltonian’s signs.

- **Brillouin violations are explained.** Drawing individual fermionic terms separately loses the sign cancellation in Brillouin’s theorem. This explains direct singles leakage in plain fermionic qDRIFT. Normal ordering removes the direct singles channel by moving the cancellation into the term magnitudes before sampling (Section III).

- **The guarantee does not reach hardware depths.** SqDRIFT’s convergence guarantee becomes nontrivial only at depths far beyond those used on hardware under our stated assumptions (Section VIII).

For coronene the three proposal laws yield similar energies, yet plain replay can lie 30.34 mHa above the published hardware curve, whose horizontal axis records truncations of one large solution (Section VII).

These results do not rule out an advantage for deeper randomized circuits. A laptop reproduced the ideal laws in the two protocols we studied. Individual circuits with independent masks are exactly sign-blind, and the ensemble shows little sensitivity to signs. The exact statement survives several common noise channels (Remark 4). We propose the sign-scramble null test (Section IX) as a cheap diagnostic for any Hamiltonian-simulation sampler. A detectable change under a scramble is evidence of sign sensitivity. A null result constrains only the tested observables and precision.

### Related work.

- Liu and Clark show that Clifford-augmented MPS for Clifford$`+T`$ circuits have bond dimension exponential in the null space of a GF(2) matrix of twisted Pauli strings \[10\]. That matrix is our mask matrix, used as a cost parameter.

- Kardashin *et al.* note that each excitation at most doubles the number of sampled bit strings \[7\]. Our support bound refines this to $`2^{\operatorname{rank}_{\mathbb F_2}M}`$.

- Stahlke relates low interference to classical Markov-chain simulation \[11\].

- Circuits of one-body Givens rotations are matchgate circuits and are classically simulable at any depth \[12, 13\]. Our results concern circuits that contain two-body excitations.

- Averaging over random rotation signs is the twirling identity behind randomized compiling \[14, 15\]. Our random-angle corollary (T6) is a remark in this tradition.

- Classical uniform or heuristic sampling has been shown to match SQD benchmarks for other circuit families \[16, 17\].

To our knowledge none of these gives the exact sign-blind measurement law, the $`2^\nu`$ sampler, or a sign-scramble comparison for SqDRIFT. The search and its queries are documented in the repository (Appendix A).

## II. The path-mask theorem

### Single-mask generators.

We work in the computational basis $`\{\lvert x\rangle:x\in\mathbb F_2^n\}`$. Under the Jordan–Wigner map, this is the determinant basis of $`n`$ spin-orbitals. A Hermitian generator $`G`$ is *single-mask* with mask $`m\in\mathbb F_2^n`$ if $`\langle y\rvert G\lvert x\rangle=0`$ unless $`y\in\{x,x\oplus m\}`$. Three families are single-mask:

- A Pauli string, whose mask is its set of $`X`$ and $`Y`$ positions.

- A fermionic excitation $`A+A^\dagger`$, with any product of spectator number or hole projectors. Its mask is the symmetric difference of the creation and annihilation mode sets.

- A number product, whose mask is $`m=0`$.

Sums of generators with the same mask stay single-mask; in particular, the three pairings of four distinct modes share their mask. Every term that a qDRIFT step of SqDRIFT draws is therefore single-mask. This holds for the exact Hermitian-pair decomposition, for the normal-ordered partition and for the grouping in the public reference implementation (Appendix A).

For $`m\neq0`$, $`G`$ is block diagonal on the pairs $`\{x,x\oplus m\}`$. On a block, write it in the ordered basis $`(x,x\oplus m)`$ as $`h=\left(\begin{smallmatrix}a&\bar o\\ o&b\end{smallmatrix}\right)`$, and define
``` math
\mu=\tfrac{a+b}{2},\quad \delta=\tfrac{a-b}{2},\quad r=\sqrt{\delta^2+|o|^2}.
```
Because $`(h-\mu)^2=r^2`$, the rotation $`U=e^{-i\theta G}`$ sends $`\lvert x\rangle`$ to $`d(x)\lvert x\rangle+u(x)\lvert x\oplus m\rangle`$, with
``` math
\tag{2}
\begin{aligned}
d(x)&=e^{-i\theta\mu}\Bigl(\cos\theta r-i\delta\tfrac{\sin\theta r}{r}\Bigr),\\
u(x)&=-ie^{-i\theta\mu}\,o\,\tfrac{\sin\theta r}{r}.
\end{aligned}
```
At $`r=0`$ we use the continuous limit $`\sin(\theta r)/r=\theta`$. The hop probability is therefore $`|u|^2=|o|^2\sin^2(\theta r)/r^2`$. For a qDRIFT excitation term, normalized so that $`|o|\in\{0,1\}`$ with zero diagonal on active blocks, this is $`\sin^2\theta`$ where the excitation can act and $`0`$ elsewhere. A step with $`m=0`$ has $`d(x)=e^{-i\theta\langle x\rvert G\lvert x\rangle}`$ and $`u(x)=0`$.

### Paths.

Consider a circuit $`W=U_N\cdots U_1`$ of single-mask rotations with masks $`m_1,\dots,m_N`$, applied to a determinant $`\lvert F\rangle`$. Insert a resolution of the identity between gates.

- A history is a pattern $`s\in\{0,1\}^N`$ of stays and hops. Its endpoint is $`F\oplus Ms`$, where $`M=[m_1\cdots m_N]`$.

- Its amplitude $`a(s)`$ is the product of the transition amplitudes (2) along the way. A history (or prefix) is *valid* if every hop slot $`s_j=1`$ has $`u_j(x)\neq0`$ at the state $`x`$ reached before slot $`j`$.

- The set $`K`$ collects the slots $`j`$ with $`u_j(x)\neq0`$ at the endpoint $`x`$ of some valid prefix.

- Let $`r_M=\operatorname{rank}_{\mathbb F_2}M_K`$, and let $`\nu=|K|-r_M`$ be the nullity of the hops that can actually occur.

Replacing each amplitude by its squared modulus defines a Markov chain, the *cascade*. At slot $`j`$ it hops from $`x`$ to $`x\oplus m_j`$ with probability $`|u_j(x)|^2`$. Let $`C_W`$ denote its endpoint law and $`P_W(b)=|\langle b\rvert W\lvert F\rangle|^2`$ the quantum law.

### Theorem 1. Path-mask theorem

For any circuit of single-mask rotations and any input determinant $`F`$:

1.  **T1.** (path expansion) $`\langle b\rvert W\lvert F\rangle=\sum_{s:\,F\oplus Ms=b}a(s)`$.

2.  **T2.** (support) $`P_W`$ is supported on $`F\oplus\operatorname{span}M_K`$, which has $`2^{r_M}`$ strings. Each output has at most $`2^\nu`$ nonzero histories.

3.  **T3.** (cascade) If $`\nu=0`$ then $`P_W=C_W`$.

4.  **T4.** (domination) $`P_W\le 2^\nu C_W`$ pointwise. Proposing $`b\sim C_W`$ and accepting it with probability $`P_W(b)/(2^\nu C_W(b))`$ samples $`P_W`$ exactly, with $`2^\nu`$ expected trials.

5.  **T5.** (blindness) $`C_W`$, $`M_K`$ and $`\nu`$ (and $`K`$, up to reindexing when diagonal gates are added or dropped) are unchanged by the following:

    - sign changes $`c_j\mapsto\pm c_j`$ of real coefficients;

    - conjugate rephasing of the off-diagonal entries;

    - a common diagonal offset of a block;

    - insertion or removal of diagonal ($`m=0`$) gates.

    For qDRIFT ensembles $`P_N`$ drawn with magnitude-only weights (including rejection rules with sign-independent acceptance), this gives
    ``` math
    \begin{gathered}
      \operatorname{TV}(P_N,C_N)\le\Pr(\nu>0),\\
      \operatorname{TV}\bigl(P_N(H),P_N(H')\bigr)\le\Pr(\nu>0)
    \end{gathered}
    ```
    for every sign scramble $`H'`$ of $`H`$.

6.  **T6.** (random angles) Suppose the angles are independent, every active block has equal diagonal entries, and $`\mathbb E\sin(\theta r)\cos(\theta r)=0`$ at each active block’s scale $`r`$. Then $`\mathbb E P_W`$ is the cascade with hop probabilities $`\mathbb E\sin^2(\theta r)`$ on active blocks and $`0`$ elsewhere, at any depth.

### Proof sketch

- **T1–T2.** T1 is the inserted resolution of the identity. The affine map on all binary choices in $`K`$ has image of size $`2^{r_M}`$. Its nonempty fibers are cosets of $`\ker M_K`$, each of size $`2^\nu`$. Valid histories form subsets of these fibers.

- **T3.** At $`\nu=0`$ each reachable output has one nonzero history, so $`|\sum a|^2=\sum|a|^2`$.

- **T4.** By Cauchy–Schwarz, $`P_W(b)\le n_b\sum_{s\to b}|a(s)|^2\le2^\nu C_W(b)`$, where $`n_b`$ is the number of histories reaching $`b`$. The accepted mass per trial is therefore $`2^{-\nu}P_W(b)`$. The sampler finds the fiber of $`b`$ by Gaussian elimination over $`\mathbb F_2`$ and sums its histories.

- **T5.** Each listed change leaves every $`|u_j(x)|^2`$ fixed. Couple $`P_N(H)`$ and $`P_N(H')`$ by drawing the same term indices; their cascade laws coincide. Convexity of TV and T3 on the draws with $`\nu=0`$ then give both bounds.

- **T6.** Two histories with the same endpoint first differ at a slot that starts both of them at the same $`x`$. Their cross term carries the factor $`d(x)\overline{u(x)}`$. With equal diagonal entries, this factor is proportional to $`\sin(\theta r_x)\cos(\theta r_x)`$, whose expectation vanishes by assumption. Independence factorizes the expectation of each product.

The theorem and its finite checks are in the repository (Appendix A).

- **Exhaustive checks.** They cover every circuit of length at most three, at five common angles and from every input, over a library of 86 four-mode fermionic generators or over the 63 nonidentity three-qubit Pauli words.

- **Seeded checks.** $`10^5`$ seeded circuits of length four to eight on six modes, plus $`10^4`$ circuits with uniformly random angles. These are compared with independently assembled dense matrices, with amplitude tolerance $`10^{-10}`$ and probability tolerance $`10^{-12}`$.

- **Lean.** T1 and the all-masks form of T3 are formalized in Lean 4 with mathlib (`SqDriftFormal.Stochastic.Cascade`). The proof treats steps with arbitrary complex stay and hop coefficients and assumes the masks are linearly independent over $`\mathbb Z/2`$. It uses only the standard axioms.

### Remark 2. Hypotheses are needed

Positive nullity permits interference, but does not force it. Take the one-particle hops $`0\to1\to2\to3\to0`$ with all angles $`\pi/4`$.

- The masks have rank three and nullity one.

- At mode zero, $`C=5/16`$ while $`P=9/16`$.

- Flipping the sign of the last generator gives $`P=1/16`$ with the same $`C`$.

Our original T6 conjecture for nonunit blocks under the moment $`\mathbb E\sin\theta\cos\theta=0`$ is false. With $`G=X/2`$ and $`\theta=\pi/2`$, the unscaled moment vanishes. Two deterministic $`e^{-i\pi X/4}`$ gates give the law $`(0,1)`$, while the cascade gives $`(1/2,1/2)`$. The correct condition is the moment at each block’s own scale, as in T6.

### Remark 3. Parity refinement

Suppose every gate has $`m\neq0`$, zero diagonal and real off-diagonal entries. Then each history’s amplitude has the form $`(-i)^{|s|}\rho(s)`$ with $`\rho`$ real, so histories with hop counts of different parity never interfere. The nullity in T4 can then be replaced by $`\nu_e=\dim(\ker M_K\cap\{\text{even weight}\})`$, and the TV bounds of T5 by $`\Pr(\nu_e>0)`$. This applies to protocols that drop diagonal terms. Under SqDRIFT’s timing almost every naphthalene circuit samples a diagonal step, so $`\nu_e`$ rarely improves on $`\nu`$ there.

### Remark 4. Noise

Suppose the noise between rotations is independent of the coefficient signs and admits Kraus operators of the form
``` math
A_\ell\lvert x\rangle=w_\ell(x)\lvert x\oplus f_\ell\rangle.
```
The weight may vanish, but the flip $`f_\ell`$ is fixed for each operator. Pauli errors, dephasing and amplitude damping admit this representation. For instance, a damping jump kills the zero state and flips the one state.

Fix a Kraus trajectory. Its endpoint is $`F\oplus Ms`$ translated by the XOR of the trajectory’s flips. If the masks of all non-diagonal rotations in the circuit are independent, at most one history reaches each endpoint. Each trajectory’s computational-basis probabilities are then products of squared moduli, invariant under rotation sign changes. Summing over trajectories and applying any sign-independent classical readout assignment channel (or fixed-flip Kraus readout before computational-basis measurement) preserves sign invariance and equality with the corresponding noisy cascade; coherent readout rotations mix off-diagonal coherences and can restore sign dependence. Independence must cover all non-diagonal circuit gates (not only $`K`$), since noise can enable previously inactive hops.

A general monomial operator can permute the masks. Starting in $`\lvert 00\rangle`$, rotate the first qubit by $`e^{-i\pi X/4}`$, swap the qubits, then rotate the second by $`e^{\mp i\pi X/4}`$. The bare masks are independent, yet the return probability is zero for equal signs and one for opposite signs. The swap brings both rotations onto the same qubit.

A density-matrix test with depolarizing probability 0.2 and damping probability 0.3 after each gate confirms the fixed-flip result to $`10^{-12}`$ for all 16 sign choices of a four-rotation example. The cycle in Remark 2 retains a sign effect above 0.05 under the same noise.

### Corollary 5. Exact classical replay

A SqDRIFT circuit with $`N`$ rotations from a determinant has at most $`2^{\min(N,\,n)}`$ nonzero amplitudes. A sparse state-vector simulation therefore computes $`P_W`$ exactly in $`O(N\,2^{r_M})`$ operations, and the cascade gives an exact sampler with $`2^\nu`$ expected trials. The measured costs for the two replayed molecules appear in Section VI, Section VII.

## III. Sign blindness and Brillouin’s theorem

In SqDRIFT, each drawn generator is a single Hamiltonian term with its coefficient reduced to a sign, applied at the common angle $`\theta=\lambda t/N`$, where $`\lambda=\sum_j|c_j|`$. Both the term index and the angle depend only on $`|c_j|`$, and the cascade hop probability $`\sin^2\theta`$ does not depend on the sign. By T5, whenever $`\nu=0`$ the circuit’s output law depends only on:

- which terms were drawn, and

- which of them can act on the determinants reached so far.

For fixed draws and angles, coefficient signs and separate diagonal phases have no effect. Changing diagonal term magnitudes can still change $`\lambda`$ and the distribution of draws.

### Brillouin’s theorem is a sign cancellation.

For canonical Hartree–Fock, the matrix element between $`F`$ and a single excitation $`F_i^a`$ is the Fock element
``` math
f_{ai}=h_{ai}+\sum_{j\in\mathrm{occ}}\bigl[(ai|jj)-(aj|ji)\bigr]=0.
```
In the exact Hermitian-pair partition, the terms that move an electron from $`i`$ to $`a`$ are $`h_{ai}(a_a^\dagger a_i+\mathrm{h.c.})`$ and the two-body terms with a spectator $`n_j`$. Their contributions cancel in $`H`$. A sampler that draws them separately fires each with probability $`\sin^2\theta`$, and their signs, which carry the cancellation, are invisible to it. The cascade therefore populates single excitations at a rate set by the term magnitudes.

The same mechanism explains the shallow selection penalties found for plain fermionic qDRIFT sampling. At the shallowest normalized depth, selecting the same number of determinants as exact evolution raised the variational energy by 4.15–15.79 mHa on water, beryllium hydride, stretched H$`_6`$ and stretched N$`_2`$, with every term conserving both spin populations (Appendix A).

### Normal ordering is classical sign injection.

Normal ordering with respect to $`F`$ merges every term that moves $`F`$ to a given determinant $`D`$ into one generator. Its coefficient has magnitude $`|H_{DF}|`$. Each $`D`$ is then reached from $`F`$ by at most one term, with one-step probability $`\sin^2\theta\,|H_{DF}|/\lambda`$. For stationary canonical Hartree–Fock, this eliminates direct singles. The cancellation that the sign-blind sampler cannot perform is done classically, before sampling, and stored in the term magnitudes.

At the same depth, normal ordering removed the penalty for BeH$`_2`$ and reduced it by 14.06 mHa for water. Stretched H$`_6`$ and N$`_2`$ kept penalties above 1.6 mHa. Later steps of a deeper walk can still populate singles, because only the first step is fixed.

## IV. Exact sampling and coverage transfer

T4 turns the theorem into an algorithm. Draw $`b`$ from the cascade by simulating its Markov chain, which takes one coin flip per active slot. Then accept $`b`$ with probability $`P_W(b)/(2^\nu C_W(b))`$, which requires summing at most $`2^\nu`$ path amplitudes and their squared moduli. The output is an exact sample of $`P_W`$. At $`\nu=0`$ every proposal is accepted. Computing $`K`$ and enumerating a fiber are both worst-case exponential, but at hardware depths $`\nu`$ is 0 or 1 in essentially every drawn circuit (Section VI, Section VII).

### Coverage guarantees transfer to the cascade.

Consider independent draws of signed excitation terms with angle $`\theta`$. Write $`a`$ for the probability of drawing a swap between $`F`$ and a target $`D\ne F`$. Let $`f`$ and $`g`$ be the probabilities of drawing terms that preserve the lines of $`F`$ and $`D`$, respectively, and $`u`$ the probability of preserving both. A swap after $`j`$ terms preserving $`F`$, followed by $`N-1-j`$ terms preserving $`D`$, leaves at least $`\sin^2\theta`$ of the cascade mass at $`D`$. These events are disjoint because the swap is the first term that moves $`F`$. Hence
``` math
\mathbb E C_W(D)\ge a\sin^2\theta
 \sum_{j=0}^{N-1} f^j g^{N-1-j}
 \ge a\sin^2\theta\,N u^{N-1}.
```
The same argument holds for quantum probabilities since later rotations preserve the $`D`$ line. With 4000 independent circuits per time at normalized depth $`1/16`$ under Hartree–Fock normal ordering, the weaker bound certifies 14 of 20 water targets and the stronger one all 20, at a 1% joint miss allowance. Effective drawing would require recomputing the event probabilities under its conditional draw law.

## V. The coherent floor

Averaging over random circuits has a positive-semidefinite lower bound. With $`\bar\psi=\mathbb E\,W\lvert F\rangle`$,
``` math
\mathbb E\,W\lvert F\rangle\!\langle F\rvert W^\dagger\succeq\bar\psi\bar\psi^\dagger .
```
This bounds individual outcome probabilities and sector leakage, and it gives a qDRIFT miss bound from the mean circuit alone, with an amplitude correction that scales as $`1/N`$. The bound is formalized in Lean. Neither it nor SqDRIFT’s own Theorem 1 certifies the shallow circuits used on hardware. Section VIII quantifies the gap. The path-mask theorem explains why the floor is weak at shallow depth. There, a determinant $`b\neq F`$ is typically reached by a single history, and only in the draws that contain one specific term. The cascade probability of $`b`$ is linear in that draw probability. The mean amplitude $`\bar\psi(b)`$ is also linear in it, so the floor $`|\bar\psi(b)|^2`$ is quadratic in it.

## VI. Naphthalene and small molecules

We tested two preregistered hypotheses on naphthalene $`\pi`$-CAS(10,10) (20 qubits) at SqDRIFT’s hardware depths, using 2000 exact-law circuits per $`k`$ (versus 1000 circuits of 1024 shots on hardware \[3\]):

- $`t=1`$, $`k=1,2,3`$ and $`\theta=k\lambda t/N`$;

- $`N\in\{10,15,25\}`$;

- plain drawing, which the hardware runs appear to use, and the paper’s effective-excitation (“rails”) rule.

H1 states that the exact ensemble $`P`$ is equivalent to the cascade $`C`$. H2 states that $`P`$ is equivalent to qDRIFT run on each of three sign-scrambled Hamiltonians $`P'_s`$, which randomize the signs of all off-diagonal terms. The pass rule was ensemble $`\operatorname{TV}\le0.05`$ and $`|\Delta E|\le0.5`$ mHa at matched subspace size, at both determinant and spin-string level. The positive control requires exact time evolution under the same scrambles to show $`\operatorname{TV}\ge0.2`$ or $`|\Delta E|\ge1.6`$ mHa.

**Table I.** Naphthalene at hardware depth: exact qDRIFT ensemble $`P`$ against the cascade $`C`$ and the worst of three sign scrambles $`P'`$, under the same draws. The noise column compares $`P`$ with a second ensemble of fresh draws. The last column is the largest determinant-level energy change at matched size $`M^\ast=2324`$, for $`C`$ and for $`P'`$. String-level changes are at roundoff, $`\le3\times10^{-14}`$ Ha.

| rule | $`N`$ | $`\operatorname{TV}(P,C)`$ | $`\operatorname{TV}(P,P')`$ | noise | $`\Pr(\nu{>}0)`$ | $`\lvert\Delta E\rvert/\mu`$Ha |
|:---|---:|---:|---:|---:|---:|---:|
| plain | 10 | 0.00022 | 0.00028 | 0.014 | 0.0015 | 0.0 / 0.0 |
| plain | 15 | 0.00090 | 0.00112 | 0.068 | 0.0057 | 1.9 / 1.9 |
| plain | 25 | 0.00154 | 0.00148 | 0.132 | 0.0192 | 3.3 / 5.5 |
| rails | 10 | 0.00162 | 0.00151 | 0.031 | 0.0265 | 4.7 / 3.3 |
| rails | 15 | 0.00342 | 0.00178 | 0.167 | 0.0465 | 4.3 / 11.7 |
| rails | 25 | 0.00496 | 0.00395 | 0.235 | 0.1133 | 15.0 / 23.6 |

[Figure 1](../paper/figures/fig_tv.pdf). Distance of the exact qDRIFT ensemble $`P`$ from the classical cascade $`C`$ and from qDRIFT on a sign-scrambled Hamiltonian $`P'`$, against circuit depth, under the effective-excitation rule. (a) Naphthalene: cells pooled over $`k=1,2,3`$, worst of three scrambles, and the distance to an independent ensemble with fresh draws. (b) Coronene: worst cell over $`k`$. The dashed line is the theorem’s bound $`\Pr(\nu>0)`$. Values below $`10^{-5}`$, including exact zeros, are drawn at $`10^{-5}`$.

Both hypotheses hold, as preregistered (Table I, Figure 1).

- **Equivalence.** Every primary cell is at least ten times inside both thresholds. The theorem’s bound $`\operatorname{TV}\le\Pr(\nu>0)`$ holds in all 150 study cells.

- **Control.** Exact evolution under the scrambles differs from evolution under $`H`$ by $`\operatorname{TV}=0.307`$, 0.383 and 0.496 at $`t=1,2,3`$. It worsens determinant selection at $`M^\ast`$ by 3.65, 4.43 and 4.67 mHa.

- **The sign signal is there, but the sampler cannot see it.** The Hamiltonian’s signs strongly shape its true dynamics, and qDRIFT circuits at hardware depth are blind to them.

- **Sampling noise dominates.** A second ensemble with fresh draws differs from $`P`$ by $`\operatorname{TV}`$ 0.014–0.235, ten to a hundred times more than either the cascade or the scrambles.

### The importance re-weighting is classical.

SqDRIFT attributes its sampling quality to depth. At five excitations “the sampling is nearly uniform over a limited set of reachable determinants (flat band)”. At fifty, “the qDRIFT concentration effect re-weights the counts toward the true importance ordering” \[3\]. We repeated that analysis with plain drawing, 500 circuits per $`k`$ and 512 shots, at $`N=5`$, 20 and 50.

- The Spearman correlation between sampled frequency and FCI amplitude magnitude, over the reachable component, rises with depth: 0.164, 0.229, then 0.405.

- The classical cascade reproduces the rise: 0.164, 0.230, 0.408.

- So does qDRIFT with scrambled signs: 0.164, 0.227–0.231, 0.403–0.406 across the three scrambles.

- The log–log slopes agree within 1%.

The re-weighting is therefore a property of the classical hop process. It uses neither interference nor the Hamiltonian’s signs. The top-1000 correlation does not improve with depth (0.50, 0.57, 0.49).

### Other partitions and small molecules.

- **Other partitions.** The normal-ordered partition and the public implementation’s term groups give the same picture on naphthalene: the largest $`\operatorname{TV}(P,C)`$ is 0.0019 and 0.0032, and the largest $`\operatorname{TV}(P,P')`$ is 0.0004 and 0.0033.

- **Six STO-3G systems** (8–14 qubits) at the paper’s timing, with $`N/n`$ from 0.36 to 3.1. Here $`n`$ is the number of qubits, so the largest $`N`$ exceed every possible mask rank. Both TVs stay at or below 0.026. Occasional determinant-level shifts up to 2.33 mHa occur where the selected sizes are 3–180 and near-ties swap; fresh-draw energy shifts on the same grid reach 22.5 mHa.

### When do circuits see signs?

On the Krylov grid of earlier work, where $`N`$ grows with the normalized depth $`r`$, the small systems do become sign-aware. $`N_\pm`$ is the first depth at which a scramble moves the ensemble by $`\operatorname{TV}\ge0.2`$ or the energy by $`\ge1.6`$ mHa.

- H$`_6`$ and H$`_4`$ reach $`N_\pm`$ at $`r=1/16`$ ($`N=205`$ and 119 rotations).

- Water, N$`_2`$ and H$`_2`$O CAS(4,4) reach it at $`r=1/4`$.

- BeH$`_2`$ reaches it at $`r=4`$ ($`N=3883`$).

- Naphthalene does not reach $`N_\pm`$ up to 200 rotations per Krylov step, eight times its largest hardware depth.

In H$`_6`$ and H$`_4`$ the cascade gap opens as well, to $`\operatorname{TV}=0.26`$–$`0.28`$ at $`r=4`$.

## VII. Coronene at 48 qubits

### Hamiltonian.

We rebuilt the SqDRIFT coronene Hamiltonian:

- $`\pi`$-CAS(24,24)/cc-pVDZ on the geometry of Ref. \[18\];

- 24 AVAS orbitals of carbon $`2p_z`$ character, with the other 66 doubly occupied orbitals frozen.

Its Hartree–Fock, CISD, CCSD and CCSD(T) energies agree with the published values within 0.51 mHa. We read the reference lines of Fig. 5a from the figure’s vector paths. Its CISD, CCSD and CCSD(T) lines sit within $`0.2~\mu`$Ha of our values, meeting our Hamiltonian matching criterion.

A DMRG calculation (block2 \[19\]) in Edmiston–Ruedenberg localized active orbitals \[20\] gives a reference energy:

- bond dimension up to 2000, with discarded weight $`9.2\times10^{-6}`$;

- linear extrapolation in discarded weight gives $`-916.29043`$ Ha with uncertainty $`0.05`$ mHa;

- this is 0.43 mHa below the paper’s FCIQMC estimate and below its HCI energies.

### Exact replay.

We evaluated the ideal circuit laws exactly under the following settings.

- effective-excitation rule, $`t=1`$, $`k=1,2,3`$, $`N\in\{5,10,15,20,25\}`$;

- 1000 circuits per $`(N,k)`$ and 1024 shots each;

- each circuit evaluated under three laws, the exact law $`P_W`$, the cascade law $`C_W`$, and the exact law $`P'_W`$ of a sign-scrambled Hamiltonian.

The theorem’s bound of $`2^N`$ allows up to $`3.4\times10^7`$ determinants per circuit. The largest circuit we drew reaches 1048. Three facts keep the supports small:

- The effective-excitation rule accepts many terms that cannot act on the determinants reached so far.

- On average only 2.0 gates allow a hop at $`N=5`$, and 6.8 at $`N=25`$.

- Nullities are 0 in at least 97.9% of circuits, and at most 2 in any.

**Table II.** Exact replay of the coronene hardware protocol (48 qubits, effective-excitation rule, 1000 circuits per $`k`$). Supports are numbers of determinants per circuit. The last three columns are the worst over $`k=1,2,3`$; TVs compare exact ensemble mixtures under the same draws.

| $`N`$ | max support | median support | $`\Pr(\nu{=}0)`$ | $`\operatorname{TV}(P,C)`$ | $`\operatorname{TV}(P,P')`$ |
|---:|---:|---:|---:|---:|---:|
| 5 | 32 | 3–4 | 0.997 | 0.00047 | 0.00000 |
| 10 | 104 | 6 | 0.994 | 0.00164 | 0.00095 |
| 15 | 234 | 9–10 | 0.986 | 0.00296 | 0.00095 |
| 20 | 576 | 14–15 | 0.981 | 0.00360 | 0.00219 |
| 25 | 1048 | 18–19.5 | 0.979 | 0.00363 | 0.00176 |

We used three drawing rules, with 15,000 circuits per rule. For the effective rule, $`N=25`$ was a descriptive extension of the four scored depths. Plain drawing and the public implementation’s grouping gave TVs below 0.00132. Across all rules the largest absolute discrepancy from dense simulation on the full mask closure was below $`5.4\times10^{-14}`$ (450 circuits, up to $`2^{22}`$ determinants). Computing all three laws for all 45,000 circuits took 0.83 CPU-hours on a laptop. This timing excludes the energy solves.

[Figure 2](../paper/figures/fig_energy.pdf). Coronene energies relative to the extrapolated DMRG reference. Open symbols show separate Cartesian solves at their actual dimensions. The three symbols often overlap. The blue curve shows truncations of the largest $`P`$ solution. Gray points and dotted lines reproduce the hardware and heat-bath CI (HCI) data of Fig. 5a of Ref. \[3\]. The dash-dotted line connects five independent PySCF selected-CI solves at their own dimensions. Both classical baselines are repeated for context.

### From proposals to energies.

For $`N=5,10,15,20`$ we pooled the 3,072,000 shots per law over $`k`$. We counted each spin string in both spin positions, ranked by combined frequency and broke ties by string value. The first $`m`$ strings served both spins. We diagonalized the original Hamiltonian in their Cartesian product with PySCF \[21\], without configuration recovery. For each target $`D`$ we used $`m=\operatorname{round}(\sqrt D)`$, so the largest space contained $`3162^2=9{,}998{,}244`$ determinants.

The preregistered single-sample comparison was *mixed*. At target dimensions $`29{,}737`$, $`10^5`$, $`10^6`$, $`4\times10^6`$ and $`10^7`$, 35 of the 40 absolute energy differences from $`P`$ were at most 0.5 mHa. All five exceptions occurred at $`N=10`$. The largest was 0.628 mHa for $`P'`$ at $`4\times10^6`$, below the 1.6 mHa threshold for a difference. At $`10^7`$ the largest gap was 0.244 mHa. The proposals gave similar energies even where all three missed chemical accuracy (Figure 2).

[Figure 3](../paper/figures/fig_replicates.pdf). Mean energy differences on fixed coronene circuits, with individual 95% bootstrap intervals over ten shot replicates per law. The shaded band is the registered equivalence margin. $`D`$ denotes the target dimension.

### Sensitivity to shot noise.

An initial diagnostic divided each gap by $`\sqrt{2}`$ times the sample standard deviation of repeat draws from $`P`$. At $`D=10^6`$ two gaps exceeded three such units, $`C`$ at $`N=5`$ ($`-3.48`$) and $`P'`$ at $`N=10`$ ($`-6.62`$). That diagnostic had five replicates per cell at this dimension. Extending the sample to ten increased the respective standard deviations from 0.062 to 0.125 and from 0.054 to 0.147 mHa.

A separately registered comparison tested the mean energies directly at $`N=5,10`$ and the three smallest target dimensions. With ten shot replicates per law, all twelve intervals fell inside the 0.5 mHa margin (Figure 3). The largest absolute mean shift was 0.161 mHa. This equivalence concerns repeated shots on the same circuits. It leaves the two largest dimensions and fluctuations across circuit draws untested.

### What the hardware dimension measures.

Figure 5a of Ref. \[3\] describes a single full-space diagonalization per curve, followed by nested subsets ordered by CI coefficient magnitude. We read off energies from our largest solution by retaining the $`D`$ largest coefficients in magnitude, renormalizing and evaluating the energy. Reoptimizing in each subset could lower these values. A second comparison used fresh Cartesian diagonalizations at the plotted target sizes. Equal plotted $`D`$ alone does not establish equal solver cost.

Both comparisons gave the registered verdict *replay worse than hardware somewhere*. The test allowed replay to exceed the digitized hardware energy by at most 1.6 mHa at each of 32 points. The read-off exceeded that margin at 31 points and the separate solves at all 32. At $`N=20`$ the read-off excess ranged from 1.58 to 9.46 mHa. At $`N=10`$ it reached 30.34 mHa at $`D=10^7`$. The registered digitization uncertainty of $`\pm1`$ mHa affects the count near the threshold but leaves the verdict unchanged. The hardware study used iterative configuration recovery with carry-over of high-weight configurations and reports strong hardware noise at $`N=20`$ \[3\]. The comparison cannot separate the effects of noise, recovery and proposal quality.

As a descriptive baseline, PySCF selected CI starting from Hartree–Fock reached 18.10 mHa above DMRG at 75,742,209 determinants. This last cutoff crossed the stopping dimension. HCI \[22\] in the published figure reached 8.68 mHa near $`9.54\times10^6`$ determinants (and 3.50 mHa at $`1.32\times10^8`$). The best $`P`$ energy at the largest target remained 41.43 mHa above DMRG.

## VIII. The guarantee gap

Coverage guarantees for qDRIFT Krylov sampling bound the probability that a target determinant $`b`$ is never observed. They are nonvacuous only above a minimum depth. Let $`\gamma_0`$ be the reference overlap with the ground state, $`\beta=|\langle b|\phi_0\rangle|^2`$ the target’s ground-state weight, $`d`$ the number of Krylov states and $`T`$ the largest evolution time, and set $`a=|\gamma_0|\sqrt\beta/d`$. Assume some sampled time $`t_b\le T`$ has $`|\langle b\rvert e^{-iHt_b}\lvert F\rangle|\ge a`$. For independent qDRIFT draws we compare two bounds on the hit probability at that time.

- **Coherent floor.** The floor of Section V gives $`[a-(\lambda T)^2/N]_+^2`$. It is positive exactly when $`N>(\lambda T)^2/a`$.

- **SqDRIFT’s Theorem 1.** The theorem of Ref. \[3\], with the positive part its proof requires, also subtracts a single-circuit concentration term \[23\]. With probability at least $`1-\delta`$ over circuits its floor is $`[a-(\lambda T)^2/N-\lambda T\sqrt{c/N}]_+^2`$, with $`c=11\ln(2^{n+1}/\delta)`$, so it needs roughly $`N>c(\lambda T/a)^2`$.

$`N_{\rm guar}`$ is the smallest integer $`N`$ at which a floor is positive.

We evaluate both floors optimistically:

- $`d=3`$ and $`T=3`$, the hardware protocol’s largest time ($`t=1`$, $`k\le3`$). Counting the $`k=0`$ state, $`d=4`$, would raise the coherent-floor $`N_{\rm guar}`$ by a factor $`4/3`$.

- $`\delta=0.01`$.

- For the small systems and naphthalene we use the Hartree–Fock overlap and the $`M^\ast`$-th largest exact ground-state weight. $`M^\ast`$ is the first size reaching chemical accuracy in the exact-evolution ranking. For coronene we use the proxies described below.

These choices ignore the loss of concentration inside the Krylov construction. We use the same independent-draw formulas as a reference scale for effective drawing. We have not established either the exact-time premise or these guarantees for the conditional draw law.

We also mark where exact replay itself becomes expensive. $`N_{\rm cl}`$ is the first depth at which replaying one circuit costs $`10^{12}`$ operations. The cost is taken as $`N\,S(N)`$, where $`S(N)`$ is the mean support from a log-linear fit to the coronene replays of Section VII, capped by $`2^N`$ and by the dimension of the particle-number sector. $`N_{\rm cl}`$ is a descriptive scale, not a lower bound on classical cost.

**Table III.** Depth scales of SqDRIFT configurations. $`N_{\rm hw}`$: rotations per circuit in the published runs. $`2^{N_{\rm hw}}`$: the path-mask support bound. $`\Pr(\nu{>}0)`$ and $`\operatorname{TV}(P,C)`$: measured at $`N_{\rm hw}`$ in the exact replays. For coronene, $`\operatorname{TV}`$ is the largest over $`k`$ and $`\Pr(\nu{>}0)`$ is the mean over $`k`$. $`N_\pm`$: onset of sign awareness on the Krylov grid of Section VI. $`N_{\rm cl}`$: extrapolated depth at which exact replay of one circuit costs $`10^{12}`$ operations. $`N_{\rm guar}`$: first depth with a positive coverage floor, under the coherent floor (Section V) and under SqDRIFT’s Theorem 1 \[3\]. Coronene uses approximate-state proxies. Last column: coherent-floor $`N_{\rm guar}/N_{\rm hw}`$. Notes: $`^a`$No hardware run; the SqDRIFT protocol at its largest hardware depth, with plain drawing. $`^b`$$`N`$ counts excitation groups; the bound assumes one flip mask per group. $`^c`$Not reached up to 200 rotations per Krylov step.

|  | qubits | $`N_{\rm hw}`$ | $`2^{N_{\rm hw}}`$ | $`\Pr(\nu{>}0)`$ | $`\operatorname{TV}(P,C)`$ | $`N_\pm`$ | $`N_{\rm cl}`$ | $`N_{\rm guar}`$ floor | Thm. 1 | ratio |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H$`_2`$O CAS(4,4)$`^a`$ | 8 | 25 | $`3.4{\times}10^{7}`$ | 0.18 | 0.00072 | 348 | $`2.8{\times}10^{10}`$ | $`8.5{\times}10^{5}`$ | $`7.2{\times}10^{9}`$ | $`3.4{\times}10^{4}`$ |
| H$`_4`$ chain$`^a`$ | 8 | 25 | $`3.4{\times}10^{7}`$ | 0.31 | 0.0024 | 119 | $`2.8{\times}10^{10}`$ | $`1.2{\times}10^{6}`$ | $`3.0{\times}10^{10}`$ | $`4.7{\times}10^{4}`$ |
| H$`_2`$O$`^a`$ | 14 | 25 | $`3.4{\times}10^{7}`$ | 0.21 | 0.0047 | 84 | $`2.3{\times}10^{9}`$ | $`1.3{\times}10^{8}`$ | $`5.3{\times}10^{12}`$ | $`5.3{\times}10^{6}`$ |
| BeH$`_2`$$`^a`$ | 14 | 25 | $`3.4{\times}10^{7}`$ | 0.056 | 0.00098 | 3883 | $`8.2{\times}10^{8}`$ | $`8.8{\times}10^{6}`$ | $`1.6{\times}10^{11}`$ | $`3.5{\times}10^{5}`$ |
| H$`_6`$ chain$`^a`$ | 12 | 25 | $`3.4{\times}10^{7}`$ | 0.19 | 0.0035 | 205 | $`2.5{\times}10^{9}`$ | $`4.5{\times}10^{7}`$ | $`1.5{\times}10^{13}`$ | $`1.8{\times}10^{6}`$ |
| N$`_2`$ CAS(6,6)$`^a`$ | 12 | 25 | $`3.4{\times}10^{7}`$ | 0.082 | 0.00028 | 615 | $`2.5{\times}10^{9}`$ | $`4.7{\times}10^{7}`$ | $`6.1{\times}10^{12}`$ | $`1.9{\times}10^{6}`$ |
| naphthalene | 20 | 25 | $`3.4{\times}10^{7}`$ | 0.019 | 0.0015 | n.r.$`^c`$ | $`1.6{\times}10^{7}`$ | $`5.6{\times}10^{8}`$ | $`4.7{\times}10^{14}`$ | $`2.2{\times}10^{7}`$ |
| coronene, Heron r3 | 48 | 20 | $`1.0{\times}10^{6}`$ | 0.016 | 0.0036 | – | 197 | $`6.6{\times}10^{11}`$ | $`3.7{\times}10^{19}`$ | $`3.3{\times}10^{10}`$ |
| coronene, Heron r2 | 48 | 25 | $`3.4{\times}10^{7}`$ | 0.0023 | 0.00048 | – | 380 | $`6.6{\times}10^{11}`$ | $`3.7{\times}10^{19}`$ | $`2.7{\times}10^{10}`$ |
| Mn-salen \[6\] | 48 | 15 | $`3.3{\times}10^{4}`$ | – | – | – | – | – | – | – |
| shell model \[7\] | 44 | 20 | $`1.0{\times}10^{6}`$ | – | – | – | – | – | – | – |
| Zundel$`^b`$ \[8\] | 40 | 2 | 4 | – | – | – | – | – | – | – |
| Zundel$`^b`$ | 52 | 3 | 8 | – | – | – | – | – | – | – |

Table III gives four results.

- **The guarantees need orders of magnitude more depth.** For every system with a Hamiltonian, the coherent floor needs at least $`3.4\times10^4`$ times the hardware depth. SqDRIFT’s Theorem 1 needs at least $`2.8\times10^8`$ times.

- **Naphthalene.** The hardware depth of 25 sits far below $`N_{\rm cl}=1.6\times10^7`$, which the 63,504-determinant sector sets. The coherent floor starts at $`5.6\times10^8`$, 35 times beyond $`N_{\rm cl}`$. So the guarantee applies only where exact replay has already become expensive. Theorem 1 needs $`4.7\times10^{14}`$.

- **Small systems.** For the six small systems, $`N_{\rm cl}`$ exceeds the coherent-floor $`N_{\rm guar}`$. Their sectors hold 36 to 1225 determinants, so replay stays cheap at every depth, and these systems say nothing about a classical frontier.

- **Sign awareness comes first.** Where the scrambles reach $`N_\pm`$, the coherent floor needs about $`10^3`$ to $`10^6`$ times more depth. This ordering on the measured grid does not establish monotonicity of sign sensitivity with depth.

### Coronene estimates.

No truncation of the largest $`N=20`$ replay solution reached chemical accuracy. We used its millionth largest weight, $`6.89\times10^{-10}`$, for $`\beta`$ and the square root of its largest weight, 0.870, for $`|\gamma_0|`$. These bound later weights and the reference overlap within this approximate state. They give no rigorous bounds for the exact ground state. Under these proxies the two floors first become positive near $`6.64\times10^{11}`$ and $`3.70\times10^{19}`$ rotations. The coherent threshold is $`3.32\times10^{10}`$ times the Heron r3 depth of 20 and $`2.66\times10^{10}`$ times the r2 depth of 25. The corresponding replay estimates are 197 and 380 rotations.

For the follow-up studies without a staged Hamiltonian, only the support bound applies. It allows at most $`3.3\times10^4`$ strings per circuit for Mn-salen and $`2^{20}`$ for the shell model, as Kardashin et al. note \[7\].

## IX. The sign-scramble null test

The comparisons above use one simple diagnostic that applies to any sampler built from Hamiltonian simulation:

1.  Draw a random sign $`\epsilon_j=\pm1`$ for every off-diagonal term of $`H`$, keeping the Hermitian pairs consistent.

2.  Run the sampler on $`H'=\sum_j\epsilon_jc_jh_j`$ with the same random seeds.

3.  Compare the output ensembles, or the energies of the subspaces they select.

The scramble preserves every term magnitude, the qDRIFT draw law and the one-norm. It can disrupt cancellations such as the one in Brillouin’s theorem. A null result for one scramble need not imply invariance under all sign changes. For an ideal SqDRIFT ensemble, T5 bounds the change by $`\Pr(\nu>0)`$.

The test is only informative if the sampler could, in principle, have seen the signs. Each use therefore needs a positive control. In Section VI the control was exact time evolution. On hardware the control must also show that the device and the statistic can resolve a sign effect at the circuit depths involved.

### Hardware test.

We ran the test on the 156-qubit IBM Heron processor `ibm_fez`. The design and decision rule were preregistered before submission.

- **Main arm.** 100 SqDRIFT circuits for naphthalene ($`N=10`$, plain drawing, $`k`$ cycling through 1–3), each compiled for $`H`$ and for one fixed sign scramble $`H'`$, giving 100 circuit pairs.

- **Compilation.** Gates that act as a global phase on the cascade support were removed exactly, by a sign-blind rule. Every compiled circuit was checked against the exact path-sum law to $`4\times10^{-15}`$.

- **What the main arm can show.** Every main pair has $`\nu=0`$, so the ideal laws of $`H`$ and $`H'`$ coincide by T3 and T5, and 62 pairs keep no gates at all. The main arm therefore tests whether the device’s noise separates the two sign variants.

- **Control.** 20 pairs of two same-mask rotations that act on the Hartree–Fock state ($`\nu=1`$). After transpilation they have a mean of 55 two-qubit gates (maximum 80), against 83 across all main circuits and 219 across the 38 non-empty pairs. In $`H'`$ the second rotation’s sign is flipped. The ideal effects are 0.5 in excitation-level TV and 0.25 in spin-string TV.

- **Run.** All 240 circuits went in one job, at 1000 shots per circuit with twirling off. It was charged 66 QPU-seconds.

The primary statistic is the mean over pairs of the per-pair TV. Its null distribution is estimated from $`10^4`$ within-pair permutations of shots. It is computed for two histograms, with a Holm correction at $`\alpha=0.01`$:

- the excitation level relative to Hartree–Fock, 0–10, plus a bin for particle-number violations;

- the alpha- and beta-string marginals, averaged. Each marginal uses the 50 most frequent pooled strings plus an “other” bin.

The preregistered verdict is *device-confirmed sign blindness* (Table IV):

- The control is significant on both statistics.

- The main arm is significant on neither, and both of its effects are below 0.05 (restricting to the 38 non-empty pairs gives effects $`+0.0019`$ and $`+0.0005`$, with $`p=0.12`$ and 0.36).

- The device keeps about a third of the control’s ideal level effect and half of its string effect.

**Table IV.** Sign-scramble test on `ibm_fez`. Effect = observed mean per-pair TV minus its permutation-null mean; $`p`$ from $`10^4`$ within-pair shot permutations. The main arm has 100 circuit pairs, the control 20.

| arm     | statistic | observed |   null |      effect |       $`p`$ | ideal |
|:--------|:----------|---------:|-------:|------------:|------------:|------:|
| main    | level     |   0.0184 | 0.0172 | $`+0.0012`$ |        0.13 |     0 |
| main    | strings   |   0.0424 | 0.0422 | $`+0.0003`$ |        0.34 |     0 |
| control | level     |    0.196 |  0.025 |       0.172 | $`10^{-4}`$ |   0.5 |
| control | strings   |    0.188 |  0.058 |       0.130 | $`10^{-4}`$ |  0.25 |

Subspace energies from the two main-arm sample sets, with configuration recovery, differ by 0.11 mHa (both within 0.14 mHa of FCI). For naphthalene, the Cartesian closure of either noisy sample set spans 94% of the 63,504-determinant sector. Such extensive overlap leaves little room for this energy test to distinguish the two samplers.

### A statistical pitfall.

The statistic first registered for this test compared pooled histograms. Simulations made before submission showed that it cancels the control’s sign effects, which point in different directions in different pairs: its ideal pooled TVs are only 0.10 and 0.075. On the device data it would have read “noise-limited” ($`p=0.57`$ and 0.86). Comparing matched circuits preserves those effects.

## X. Limits

### Noiseless replay against noisy hardware.

- **The replays are noiseless.** Hardware noise adds determinants that no ideal circuit produces, and configuration recovery maps particle-number violations back into the sector. Both can change the hardware subspaces, as the SqDRIFT authors note for coronene.

- **What a classical sampler must match.** Our claims concern the ideal circuit law, which the hardware is meant to sample. The energy comparison in Figure 2 combines sampling, noise and post-processing. Isolating the effect of the sampler would require applying the same recovery and selection procedure to both inputs.

- **What the device test checks.** At $`N=10`$ on naphthalene, neither measured statistic detected sign sensitivity. This does not identify the noise channel or exclude effects below the test’s resolution.

### Partition and protocol ambiguities.

- **The term partition is unspecified.** The SqDRIFT text maps each string of its Eq. (25) to a term, groups strings by “identical support”, and does not say how direct and exchange strings or Hermitian pairs are combined.

- **What we used instead.** Our primary partition is the exact Hermitian-pair decomposition. We also replayed the public reference implementation’s grouping. That grouping assigns each group its mean coefficient magnitude and evolves sign-reduced members, so its terms do not sum to $`H`$. On coronene $`\|H_{\rm eff}-H\|_1=27.41`$ Ha in the term basis.

- **Sensitivity to grouping.** The alternative partitions we tested also give small ensemble TVs. The energy study used the primary partition.

- **Inferred settings.** The naphthalene hardware drawing rule and the rail pairing of the effective-excitation rule are inferred. We report both readings where they differ.

### Scope of the verdicts.

- **Kinds of evidence.** The path-mask theorem is a proof, and its core is machine-checked. We computed the ideal laws for the drawn circuits up to roundoff. The primary TV comparisons used fixed seeds and 1000–2000 circuits per cell. They provide empirical evidence for the full ensembles. The energy comparisons also depend on finite shots.

- **Deeper circuits.** A detected sign response at $`N_\pm`$ leaves open whether deeper circuits can improve selection. Section VIII places $`N_\pm`$ and the guarantee depths relative to hardware.

- **Other follow-up systems.** For the systems we did not replay, we report only the theorem’s support bound at their published depths.

### Implications for sampling benchmarks.

The circuit law and the final energy answer different questions. For coronene, the cascade tracks the ideal proposal distribution closely, yet none of the three proposal laws with plain SQD reproduces the best published energies. A direct comparison would pass hardware, replay and cascade samples through the same recovery loop, then compare energies at matched solver budgets. Reporting a sign-scramble control alongside those energies would show whether a change in selection is sensitive to the Hamiltonian signs.

## A. Data and reproduction

All code, preregistrations, result records and verifiers are in the `mathgraph` repository. Each scored study was preregistered with pinned input or protocol SHA-256 hashes (for `p7qx`, exported in the worker commit before host verification; for `gfml`, with a mid-run replicate addendum registered before inspecting $`D\ge10^6`$). Table V maps every reported number to its record and producing command. The run records include the registered negative outcomes. In particular, the original T6 conjecture failed at nonunit block scale (Remark 2). The verifier returns a nonzero exit code for that counterexample even when all checks of the corrected statement pass.

- **Inputs.** The coronene and naphthalene Hamiltonians and the replay samples live under `mathgraph-data/`, with SHA-256 hashes recorded in the result files.

- **Environment.** Python packages are pinned in the commands: NumPy 2.4.6, SciPy 1.15.3, PySCF 2.13.1, Qiskit 2.6.3, qiskit-ibm-runtime 0.52.1, qiskit-aer 0.18.4 and block2 0.5.3.

- **Figures.** From the repository root run `python paper/make_figures.py` with Matplotlib 3.10.7 and NumPy 2.4.6. In `paper/`, run `latexmk -pdf main.tex`.

**Table V.** Sources of the reported numbers. A bead is the repository’s task identifier; bead `xxxx` has its record in `results/mathgraph-xxxx.json` and its preregistration or notes in `sandbox-handoffs/mathgraph-xxxx-*.md`. Python modules are relative to `mathgraph.discovery`.

| content | bead | command |
|:---|:---|:---|
| Theorem 1, Remark 2, finite checks | `ks6i` | `cascade verify` |
| Remark 3 | `z8kj` | `cascade parity` |
| Lean formalization; axiom audit in `sqdrift/checks/` | `cerf` | `lake build SqDriftFormal` |
| SqDRIFT parameters, term partitions, novelty search | `9bx0` | `ibm_groups` |
| Shallow selection penalties, normal ordering (Section III) | `zn2s`, `n1oc` | see notes |
| Coverage certificates (Section IV) | `i1ok` | see note |
| Table I, importance re-weighting, $`N_\pm`$ | `1qqh` | `cascade study`; `verify_cascade` |
| Coronene Hamiltonian and references | `c1lh` | `coronene_export` |
| Coronene DMRG | `b7b5` | `coronene_export dmrg basis=localized` |
| Coronene replay (Table II) | `p7qx` | `cascade coronene` |
| Coronene energies, Fig. 5a digitization | `gfml` | `coronene_sqd` |
| Shot diagnostic and three-law means | `gfml`, `uzf4` | `coronene_replicates` |
| Noise examples (Remark 4) | `mtci` | `pytest tests/test_cascade.py` |
| Regime table (Section VIII) | `tggn` | `cascade regime` |
| Hardware test (Table IV) | `2lwb` | `sqdrift_hw` |

## References

\[1\] J. Robledo-Moreno *et al.*, Chemistry beyond the scale of exact diagonalization on a quantum-centric supercomputer, Sci. Adv. **11**, eadu9991 (2025), arXiv:2405.05068.

\[2\] K. Kanno *et al.*, Quantum-selected configuration interaction: classical diagonalization of Hamiltonians in subspaces selected by quantum computers, arXiv:2302.11320.

\[3\] S. Piccinelli, A. Baiardi, S. Barison *et al.*, Quantum chemistry with provable convergence via randomized sample-based Krylov quantum diagonalization, arXiv:2508.02578v3.

\[4\] E. Campbell, Random compiler for fast Hamiltonian simulation, Phys. Rev. Lett. **123**, 070503 (2019).

\[5\] J. Yu *et al.*, Quantum-centric algorithm for sample-based Krylov diagonalization, arXiv:2501.09702.

\[6\] S. Barison, S. Piccinelli, A. Baiardi, F. Tacchino and I. Tavernelli, Spin-adapted sample-based quantum diagonalization with randomized time evolution, arXiv:2611.18071.

\[7\] A. Kardashin *et al.*, Sample based Krylov diagonalization of the nuclear shell model on a superconducting quantum computer, arXiv:2611.35955.

\[8\] A. Khandelwal *et al.*, Towards large-scale ab initio Molecular Dynamics Simulation with Efficient Sampling-based Quantum Computing Algorithms, arXiv:2611.11084.

\[9\] N. Bonilla Vargas, Machine learning for sample-based quantum diagonalization: a review of generative configuration recovery and the classical-simulability frontier, arXiv:2608.05314v2.

\[10\] Z. Liu and B. K. Clark, Classical simulability of Clifford+T circuits with Clifford-augmented matrix product states, Phys. Rev. Research **8**, 023116 (2026), arXiv:2412.17209.

\[11\] D. Stahlke, Quantum interference as a resource for quantum speedup, Phys. Rev. A **90**, 022302 (2014).

\[12\] B. M. Terhal and D. P. DiVincenzo, Classical simulation of noninteracting-fermion quantum circuits, Phys. Rev. A **65**, 032325 (2002).

\[13\] R. Jozsa and A. Miyake, Matchgates and classical simulation of quantum circuits, Proc. R. Soc. A **464**, 3089 (2008).

\[14\] J. J. Wallman and J. Emerson, Noise tailoring for scalable quantum computation via randomized compiling, Phys. Rev. A **94**, 052325 (2016).

\[15\] S. Virmani, S. F. Huelga and M. B. Plenio, Classical simulability, entanglement breaking, and quantum computation thresholds, Phys. Rev. A **71**, 042328 (2005).

\[16\] P. Reinholdt *et al.*, Critical limitations in quantum-selected configuration interaction methods, J. Chem. Theory Comput. **21**, 6811 (2025), arXiv:2501.07231.

\[17\] C. van Rossum, J. Cohn, S. Shrapnel and R. Gupta, Improved quantum sampling methods for molecular simulations, arXiv:2608.11569.

\[18\] N. S. Blunt, Fixed and partial-node approximations in Slater determinant space for molecules, J. Chem. Theory Comput. **17**, 6092 (2021), arXiv:2105.09875.

\[19\] H. Zhai *et al.*, Block2: a comprehensive open source framework to develop and apply state-of-the-art DMRG algorithms in electronic structure and beyond, J. Chem. Phys. **159**, 234801 (2023).

\[20\] C. Edmiston and K. Ruedenberg, Localized atomic and molecular orbitals, Rev. Mod. Phys. **35**, 457 (1963).

\[21\] Q. Sun *et al.*, Recent developments in the PySCF program package, J. Chem. Phys. **153**, 024109 (2020).

\[22\] A. A. Holmes, N. M. Tubman and C. J. Umrigar, Heat-bath configuration interaction, J. Chem. Theory Comput. **12**, 3674 (2016).

\[23\] C.-F. Chen, H.-Y. Huang, R. Kueng and J. A. Tropp, Concentration for random product formulas, PRX Quantum **2**, 040305 (2021).
