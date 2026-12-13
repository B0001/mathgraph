# Parity refinement of the path-mask bound (mathgraph-z8kj)

R1 as printed in the bead is false in two places, each with an exact witness
below. First, the hop-parity formula for $P_W$ drops the signs that
$(-i)^{|s|}$ carries inside a parity class. Second, the hypothesis
"active blocks purely off-diagonal" admits diagonal entries on inactive
blocks, and those break (a) and (b). The corrected statement R1′ needs
zero diagonal on every block and uses signed parity sums. It is proved
here. Its finite checks and the (d) necessity instances are in the
[run record](../results/mathgraph-z8kj.json). Notation and the
valid-pattern convention follow the [ks6i note](mathgraph-ks6i-theorem.md).

## Corrected statement R1′

Hypothesis H. Every step $U_k=\exp(-i\theta_k h_k)$ has a single-mask
generator with nonzero mask $m_k$, zero diagonal
$\langle x|h_k|x\rangle=0$ for every $x$, and real off-diagonal elements
$o_k(x)=\langle x\oplus m_k|h_k|x\rangle$. The angles $\theta_k$ are
arbitrary reals, so coefficient signs are allowed. H holds for real
excitation pairs with or without spectators, real-weighted sums of
excitations with one mask, and Pauli strings with an $X/Y$ part and an
even number of $Y$. A standalone diagonal step has mask zero and is
therefore excluded. `cascade.real_offdiagonal` tests H on all strings.

- (a′) Every valid pattern has $a(s)=(-i)^{|s|}\rho(s)$ with $\rho(s)$
  real. Write $A_e(b)$ and $A_o(b)$ for the sums of $a(s)$ over valid
  $s$ with $b(s)=b$ and $|s|$ even or odd. Then $A_e$ is real, $A_o$ is
  imaginary, and
  $$
  P_W(b)=A_e(b)^2+|A_o(b)|^2
  =\Big(\sum_{|s|\ \mathrm{even}}(-1)^{|s|/2}\rho(s)\Big)^2
  +\Big(\sum_{|s|\ \mathrm{odd}}(-1)^{(|s|-1)/2}\rho(s)\Big)^2 .
  $$
  Patterns of different hop parity never interfere.
- (b) Let $E=\{k\in\ker M: |k|\ \mathrm{even}\}$ and
  $\nu_e=\dim E$. Then $\nu_e=\nu-1$ if $\ker M$ has an odd-weight
  vector, and $\nu_e=\nu$ otherwise. Also $P_W\le 2^{\nu_e}C_W$,
  $P_W=C_W$ when $\nu_e=0$, and the rejection sampler with bound
  $2^{\nu_e}$ is exact with $2^{\nu_e}$ expected proposals.
- (c) For qDRIFT over terms satisfying H with real coefficients, plain
  or effective with an index-only predicate,
  $\mathrm{TV}(P_N,C_N)\le\Pr(\nu_e>0)$ and
  $\mathrm{TV}(P_N(H),P_N(H'))\le\Pr(\nu_e>0)$ for every real sign
  scramble $H'$ under the common-draw coupling.

## Proofs

**(a′).** With zero diagonal, each active block has $a=b=0$, so
$\mu=\delta=0$ and $r=|o|$ in the ks6i block formula. The amplitudes are
$d(x)=\cos(\theta|o(x)|)$ and
$u(x)=-i\,o(x)\sin(\theta|o(x)|)/|o(x)|$. On an inactive block
$o(x)=0$, and with zero diagonal the stay is $1$ and the hop is $0$.
So every stay amplitude is real and every hop amplitude is $-i$ times a
real number. This holds at every $x$ and every step, including steps
outside $K$, which contribute only stays. The amplitude of a pattern is
the product of its step amplitudes, so $a(s)=(-i)^{|s|}\rho(s)$ with
$\rho(s)$ the product of the real factors. Since $(-i)^{|s|}$ equals
$(-1)^{|s|/2}$ for even $|s|$ and $-i(-1)^{(|s|-1)/2}$ for odd $|s|$,
$A_e$ is real and $A_o$ is imaginary. By T1, $\langle b|W|F\rangle=A_e+A_o$.
A real and an imaginary number add in quadrature, which gives the
displayed formula.

**(b).** Parity is a linear functional $\pi$ on $\ker M$, and
$E=\ker\pi$. If $\pi=0$, then $E=\ker M$. Otherwise $\pi$ is onto
$\mathbb F_2$ and $\dim E=\nu-1$. The valid patterns reaching $b$ lie in
one coset $s_0+\ker M$. If $s$ and $s'$ reach $b$ with equal parity,
then $s\oplus s'\in\ker M$ and $|s\oplus s'|\equiv|s|+|s'|\equiv 0$.
So the even patterns lie in one coset of $E$, as do the odd ones, and
each class has $n_e,n_o\le 2^{\nu_e}$ members. Cauchy–Schwarz in each
class and (a′) give
$$
P_W(b)=|A_e|^2+|A_o|^2\le n_e\sum_{\mathrm{even}}|a(s)|^2+n_o\sum_{\mathrm{odd}}|a(s)|^2
\le 2^{\nu_e}C_W(b).
$$
If $\nu_e=0$, each class has at most one pattern and $P_W(b)=C_W(b)$. If
$C_W(b)=0$, every pattern reaching $b$ has zero amplitude, so
$P_W(b)=0$. Proposing $b\sim C_W$ and accepting with probability
$P_W(b)/(2^{\nu_e}C_W(b))\le1$ therefore accepts total mass
$2^{-\nu_e}$. The output law is exactly $P_W$, and the mean number of
proposals is $2^{\nu_e}$. `cascade.even_nullity` computes $\nu_e$ by
eliminating the masks of $K$ with a parity bit appended, since
$\sum_k s_k(m_k,1)=0$ exactly when $Ms=0$ and $|s|$ is even.
`cascade.sample(..., parity=True)` uses that bound. It raises an error
if a proposal violates the bound, which can happen only outside H.

**(c).** A qDRIFT gate is $\exp(-i\theta\,\mathrm{sign}(c_j)h_j)$, and
$\mathrm{sign}(c_j)h_j$ satisfies H. Condition on the draw sequence $W$.
By (b), $\mathrm{TV}(P_W,C_W)=0$ when $\nu_e(W)=0$, and it is at most
one otherwise. Convexity of TV gives the first bound. For a scramble,
use the same draws, which the magnitude-based draw law and index-only
predicates permit. Hop magnitudes are sign-invariant, so $K$, $M$,
$\nu_e$ and $C_W$ coincide for $H$ and $H'$ (ks6i T5). When
$\nu_e(W)=0$, (b) gives $P_W(H)=C_W(H)=C_W(H')=P_W(H')$, and convexity
gives the second bound. The same argument with
$\nu'(W)=\nu_e(W)$ for diagonal-free draws and $\nu'(W)=\nu(W)$
otherwise (ks6i T3) gives both bounds with $\Pr(\nu'>0)$ for partitions
that also contain diagonal terms.

**The ks6i triangle.** Three hops around a mode triangle have masks
that sum to zero. Their kernel is $\{0,111\}$, with odd weight, so
$\nu=1$ and $\nu_e=0$. By (b), $P=C$ for either sign of the last hop,
as ks6i observed. The ks6i square has kernel $\{0,1111\}$, so
$\nu_e=\nu=1$, and its gap of $1/4$ is allowed.

## The printed R1 fails as worded

1. **Formula.** Take one qubit, $F=0$, and two steps of $X$ at
   $\pi/4$. This satisfies H. The all-stay pattern has $a=\rho=1/2$. The
   two-hop pattern has $a=(-i/\sqrt2)^2=-1/2$ and $\rho=1/2$. The printed
   $(\sum_{\mathrm{even}}\rho)^2+(\sum_{\mathrm{odd}}\rho)^2$ gives $1$ at
   $b=0$ and $1$ at $b=1$, a total mass of $2$. The true law is
   $P=(0,1)$, since $W=\exp(-i\pi X/2)=-iX$. The corrected
   $A_e(0)=1/2-1/2=0$ is right.
2. **Hypothesis.** Use four modes, $F=\{0,3\}$, and three steps at $\pi/4$:
   $g_1=A_2^\dagger A_3+\mathrm{h.c.}$,
   $g_2=A_1^\dagger A_0n_2+\mathrm{h.c.}+2n_0(1-n_2)$, and
   $g_3=A_0^\dagger A_3^\dagger A_2A_1+\mathrm{h.c.}$
   All off-diagonal elements are real. Wherever $g_2$ has a nonzero
   off-diagonal element, mode 2 is occupied and its diagonal is zero, so
   every step meets the printed hypotheses (`cascade.printed_r1`). The
   block of $g_2$ at $F$ is inactive with diagonal entry $2$, so the
   all-stay path gains the phase $e^{-i\pi/2}$. The masks $1100$,
   $0011$ and $1111$ give $\nu=1$ and $\nu_e=0$. At $b=F$ the all-stay
   amplitude $-i/2$ and the all-hop amplitude are both imaginary, which
   gives $|P-C|=\sqrt2/4$ and $\max|\operatorname{Im}\rho|=1/2$. Both (a)
   and (b) fail. R1′ excludes $g_2$ because its diagonal is nonzero.

Both witnesses are exact, with recomputed values in the record under
`witnesses.printed_formula` and `witnesses.inactive_block_diagonal`.

## (d) The hypotheses are needed

Each instance has $\nu=1$, $\nu_e=0$ and an odd kernel relation, and it
violates both (a) and $P=C$. The input is mode $0$ ($F=1$) unless
stated otherwise.

- *Standalone diagonal step:* hops $0\to1$, $1\to2$, $2\to0$ at
  $\pi/4$, with $\exp(-i\frac\pi2n_0)$ inserted after the first. The
  all-stay amplitude turns imaginary and adds to the all-hop amplitude,
  so $|P-C|=\sqrt2/4$.
- *Diagonal part on an active block:* the same triangle with the first
  generator $A_1^\dagger A_0+\mathrm{h.c.}+n_0$. Then $|P-C|\approx0.167$.
- *Imaginary generator:* $X_0$, $X_1$, $X_0Y_1$ at $\pi/4$ from
  $F=00$. The odd $Y$ count makes $o$ imaginary. Then $P(00)=1/2$ while
  $C(00)=1/4$. The control $X_0$, $X_1$, $X_0X_1$ gives $P=C$.

## Verification protocol

The protocol follows the bead. The registered tolerance is $10^{-12}$,
and $10^{-10}$ applies to comparisons with eigendecompositions. The
budget is 3,600 s and $4\times10^9$ bytes of peak RSS, with numpy only.

- **A′:** the ks6i family A on four modes (`default_rng([20261213, 0])`
  merged weights), filtered by `real_offdiagonal`. It keeps 6 one-body
  hops, 48 spectator forms, 15 two-body pairs and the merged 4-index
  group, 70 generators in all. Number products and the hop+diagonal
  mixture fail the filter. **B′:** the 28 three-qubit Pauli words with
  an $X/Y$ part and even $Y$ count. Every sequence of length 0–4 runs at
  each of the five common angles on every basis input: 24,357,971
  sequences per angle for A′ and 637,421 for B′.
- **Per-step factors:** both the block formula and the eigendecomposition
  of the independently assembled Jordan–Wigner or Kronecker matrix have
  real stays, imaginary hops, no entries off the mask structure and no
  inactive hop. Per-pattern (a′) follows from these factors by
  multiplication.
- **Per-sequence checks:** state vectors live on the (input, string)
  pairs closed under the pool's hops. The block route carries $A_e$
  and $A_o$, and the eigh route carries the amplitude that defines $P$.
  The checks are: $A_e$ real and $A_o$ imaginary; $A_e+A_o$ equal to
  the eigh amplitude; $P=|A_e|^2+|A_o|^2$; $P\le2^{\nu_e}C$; $P=C$ at
  $\nu_e=0$; and $\nu_e\in\{\nu-1,\nu\}$ by the odd-vector rule.
  $\nu$ and $\nu_e$ come from counting XOR-null subsets of $K$, not
  from `eliminate`.
- **Seeded:** $10^5$ sequences of length 4–8 on six modes or qubits,
  from `default_rng([20261213, 2])`. Each step chooses a class
  uniformly from hop, spectator, double, merged (the six-mode R1′
  family, merged weights `default_rng([20261213, 1])` as in ks6i) and
  Pauli (2,016 six-qubit words), then a uniform member. Each step gets a
  fair coefficient sign. With probability 1/2 the sequence uses a
  common angle from the fixed set, and otherwise iid uniform angles on
  $[0,4\pi)$. The input is uniform. The run enumerates per-pattern
  $\rho$ and computes $P$ by an eigh product. It compares the library
  $\nu_e$ with subset counting, requires per-parity pattern counts of
  at most $2^{\nu_e}$, and checks the exact rejection law with rate
  $2^{-\nu_e}$. The printed formula's error is descriptive.
- **(c):** the exact ensemble of the eight non-diagonal terms of the
  4-spin-orbital vacuum partition (`small_integrals([20261213, 3])`),
  from $F=0101$. It covers the plain, rails and oriented rules with
  $N=2,3$, $\theta=\lambda t/N$ and $t=1/2$, and 16 real sign scrambles
  per row from `default_rng([20261213, 4])`.
- **Naphthalene (descriptive):** the vacuum partition of
  `naphthalene_cas1010.json` from the HF determinant under paper timing
  $\theta=k\lambda/N$ ($t=1$). It covers the rails and oriented rules
  with $N\in\{5,\dots,25\}$, $k\in\{1,2,3\}$, and $R=1000$ circuits per
  cell from a fresh `default_rng([20261213, 3, N, k])` per rule. It
  reports the fraction of circuits without diagonal steps, $\Pr(\nu=0)$
  and $\Pr(\nu_e=0)$ among those circuits, and over all circuits
  $\Pr(\nu=0)$ and $\Pr(\nu'=0)$.

```bash
uv run python -m pytest tests/test_cascade.py
uv run python -m mathgraph.discovery.cascade parity --out results/mathgraph-z8kj.json
```

The verifier exits with 1 when the printed R1 is falsified and every R1′
check passes, and with 2 when a check fails or the budget runs out. It
reads `$MATHGRAPH_DATA/qchem`, which defaults to `mathgraph-data/qchem`
under the repository root.
