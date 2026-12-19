# Exact late-choice readout with a qutrit memory

**mathgraph-9br0.15–17 · PASS for the mathematical claim.** This closes
the interval left in [tradeoff.md](tradeoff.md) at $(4,3)$.
[Registration](qutrit-prereg.md) and [record](../../results/syndrome-memory-qutrit.json).

## Result

For all signed lists, cuts and unknown inputs in [raw.md](raw.md),
let $d=2^{k+t}\ge4$. With dimension three, unrestricted classical
records, no shared resource and the choice of Z or pivot X made after
storage, the least worst-case raw output TV is
$$
\boxed{\displaystyle \varepsilon^*(d,3)=\frac12\left(1-\frac{5}{3\sqrt d}\right).}
$$
At $d=4$ the value is **1/12** for *any* pair of mutually unbiased
orthonormal bases, even complex ones. Equivalently the maximum common
white-noise visibility simulable with a qutrit in dimension four is
$8/9$. The proof below permits arbitrary complex decoder POVMs. The
result concerns classical distributions on arbitrary states, including
reduced states of entangled inputs. No residual quantum output is required.

## Reduction to a matrix inequality

Use the common coordinates in [tradeoff.md](tradeoff.md#common-coordinates-including-the-logical-shear).
Raw X labels split each basis event uniformly. Grouping and resampling
give the same optimum. More generally write $a,b$ for the two basis
vectors indexed by their labels. On a maximally entangled input measure
the reference in the conjugate bases. The reference prepares the
corresponding input vectors uniformly. If the worst TV is $\varepsilon$,
the mean probability of a correct match across both settings is at least
$1-\varepsilon$.

Fix one classical record. Pad to three dimensions, assigning invalid
outcomes to valid ones. Spectrally decompose the first decoder effects as
sums of $u_i u_i^*$ with label $a_i$ and orthogonal vectors within each
label. Do the same with $v_j,b_j$. Write $U=[u_i], V=[v_j]$ and
$$
UU^*=VV^*=I_3,\quad C=U^*V,\quad
p_i=\|u_i\|^2,\quad r_j=\|v_j\|^2,\quad
S_{ij}=\sqrt d\,\overline{\langle a_i|b_j\rangle},\quad B=S\circ C .
$$
The circle denotes entrywise multiplication. The sum of the two match
operators is the frame operator for $u_i\otimes\bar a_i,v_j\otimes\bar b_j$.
Its norm equals the largest eigenvalue of the Gram matrix
$$
\begin{pmatrix}
 \mathrm{diag}(p)&B/\sqrt d\\
 B^*/\sqrt d&\mathrm{diag}(r)
\end{pmatrix}.
$$
Repeated labels cause no difficulty because the spectral columns within
a label are orthogonal. A uniform norm bound holds also after averaging
records, using the trace measure for continuous records.

Set $c=5/3$. We prove the following for arbitrary sign arrays S of **any**
rectangular size, and also for phase arrays from the complex $d=4$
problem. For every pair of complex coefficient vectors $x,y$,
$$
2\operatorname{Re}x^*By \le
\sum_i[c+2(1-p_i)]|x_i|^2+\sum_j[c+2(1-r_j)]|y_j|^2. \tag{1}
$$
Since $\sqrt d\ge2$, the Gram bound is then $1+c/\sqrt d$, as needed.
This extra cost for small effects is essential to the argument. A
Schur norm estimate for just three labels would leave general POVMs
untreated.

## 1. Concentration on three spectral columns

Write $w(t)=c/(c+2t)$ and
$D_p=\mathrm{diag}(\sqrt{w(1-p_i)})$, likewise $D_r$.
By rescaling x,y, (1) follows if $\|D_p B D_r\|\le c$.
Rows and columns of C have squared norms p,r and each list sums to 3.
Use $2ab\le a^2+b^2$ on the two weights in the squared Frobenius norm.
With $f(t)=(1-t)(1-w(t)^2)$ we obtain
$$
\|D_p B D_r\|_F^2\le
3-\tfrac12\left(\sum_i f(1-p_i)+\sum_j f(1-r_j)\right).
$$
If the summed loss is at least $4/9$, this is at most $25/9$ and we
are done. Otherwise sort each list decreasingly and call its first
three indices heavy and the remaining indices light. Let $\alpha,\beta$
be the sums of light p and light r respectively.

The function f is concave on $[0,1]$ since $1-w^2$ is increasing and
concave, multiplied by the nonnegative decreasing affine factor $1-t$.
Put $a=2/9$. If $\alpha\ge a$, the vector $(1,1,1-a,a,0,\ldots)$
majorizes p by inspection of the first three partial sums. By concavity
the p loss alone would be at least
$f(a)+f(1-a)=138376/303601>4/9$. Thus $\alpha<a$. Now use the same
majorization with $\alpha$ in place of a (pad zeros as needed).
Concavity along the segment from zero to a gives
$f(\alpha)+f(1-\alpha)\ge2\alpha$ since the left side vanishes at zero.
The same argument on r shows
$$
\alpha+\beta<2/9. \tag{2}
$$

## 2. The heavy block and its extensions

Let A be the heavy three-by-three block of S. If it has proportional
rows, its Schur multiplier norm is at most $\sqrt2$. Indeed up to
row phases there are at most two different rows. Represent each entry
as the inner product of a coordinate vector selecting the row type
and a column of at most two unit-modulus entries. The same argument
works for proportional columns. For any such factorization
$F_{ij}=\langle h_i,k_j\rangle$, the form $x^*(F\circ C)y$ is the
pairing of $(x_i h_i)_i$ with $(C\otimes I)(y_j k_j)_j$.
Here C is a contraction. In particular the stated norm bound follows.

In this case the heavy block of $D_p B D_r$ has norm at most $\sqrt2$.
The heavy-light and light-heavy blocks have norms at most $\sqrt\beta$
and $\sqrt\alpha$ by Frobenius. The light-light norm is at most
$\sqrt{\alpha\beta}$ by $|C_{ij}|\le\sqrt{p_i r_j}$. Taking the norms
of the two pieces of each test vector bounds the operator norm by that
of the two-by-two array of block bounds, hence its square by
$2+\alpha+\beta+\alpha\beta<25/9$.

All remaining blocks satisfy
$$
AA^*=4I-hh^*,\qquad A^*A=4I-kk^*,\qquad |h_i|=|k_j|=1.
$$
For a sign matrix, normalize the first row and column to plus by sign
flips. The lower two rows have different nonzero two-bit patterns of
minus signs. Two of the three possible patterns differ in either one
or two positions, and the three pairwise row inner products are
$\pm1$ with product $-1$. This gives h and similarly k. For complex
dimension four the three labels on each side must be distinct. Delete
the remaining row and column of the phased four-by-four Hadamard
matrix to get A, giving the same identities.

Put $G=(AA^*)^{1/2}=2I-hh^*/3$ and $H=(A^*A)^{1/2}=2I-kk^*/3$.
Factor $A=P^*R$ with $P=G^{1/2}$ and $R=P^{-1}A$. Then $P^*P=G$
and $R^*R=H$ by polar decomposition. All six column vectors have
squared norm $5/3$. Extend this factorization to every heavy-light
and light-heavy entry by solving the three inner product equations
for each light vector. For example, a light column with heavy entries z
is represented by $(P^*)^{-1}z$, whose squared norm is
$$
 z^*G^{-1}z=z^*(I/2+hh^*/6)z\le3.
$$
The same holds with H for a light row. The resulting array F agrees
with S except possibly in the light-light block, where the discrepancy
has modulus at most $1+3=4$.

Apply the tensor pairing above and $2ab\le a^2+b^2$. For $F\circ C$
the right side of (1) can be replaced by weights c on heavy entries
and 3 on light entries. The error in twice the real form is at most
$8\sqrt{\alpha\beta}\|x_L\|\|y_L\|$ by the light-light Frobenius bound,
where L denotes the light part. The available slack in (1) on the two
light parts is at least $2/3-2\alpha$ and $2/3-2\beta$. These are
positive and, with $t=\alpha+\beta$, satisfy
$$
(2/3-2\alpha)(2/3-2\beta)-16\alpha\beta
\ge 4/9-4t/3-3t^2>0
$$
by (2). The slack absorbs the entire error by the two-variable
quadratic form criterion. This proves (1).

## 3. Achievability

For the Walsh pair in any $d=2^n\ge4$, take the low two bits, with
higher bits zero, and choose labels $(1,2,3)$ and $(2,1,3)$ respectively.
Their sign block is $2I-J$ with J all ones. Use decoder bases $I_3$ and
$I_3-2J/3$ on those labels and zero effects elsewhere. Then
$B=(2J-I)/3$ has constant row and column sums $5/3$.
The normalized all-ones vector on the six active columns is a Gram
eigenvector at $1+5/(3\sqrt d)$. The [orbit construction](tradeoff.md#a-one-record-optimization-with-an-operational-converse)
turns the corresponding normalized frame vector into an instrument
by reshaping it and multiplying on the right by the shifted and
setting-swapped Walsh frames. All shifts and swaps are classical
records. The induced stochastic matrices have diagonal
$(1+5/(3\sqrt d))/2$ in their respective ideal bases. This attains
the TV bound even on inputs with coherences. Invert the raw label map
and sample within each class as in tradeoff.md.

### Independent four-dimensional construction

This also establishes achievability for an arbitrary complex MUB pair
in dimension four without a group symmetry assumption. In first-basis
coordinates write the second basis as $W/2$, so $|W_{ij}|=1$ and
$WW^*=4I$. Here W uses the physical overlap, before conjugating for
the reference. For each deleted row r and column l take the three
remaining first-basis columns E and second-basis columns F. Put
$A=2E^*F$ and let $V=(AA^*)^{-1/2}A$ be its unitary polar factor.
Use the 16 branches
$$
K_{rl}=(E^*+V F^*)/\sqrt{44}.
$$
Store r,l and measure in the identity or V basis after the choice,
using the corresponding undeleted labels.

For a first-basis label i different from r, the vector for that
decoder outcome pulled back to input space, scaled by $\sqrt{44}$,
has component at k given by
$$
\begin{cases}
2\delta_{ki}- W_{kl}\overline{W_{il}}/6 & k\ne r,\\
-W_{rl}\overline{W_{il}}/2 & k=r.
\end{cases}
$$
Indeed $AV^*=2I-hh^*/3$ with h the undeleted portion of column l,
and $W_{r,\ne l}A^*=-W_{rl}h^*$ by orthogonality. Multiplication on
the right by $(AA^*)^{-1/2}$ leaves the latter row unchanged. Summing
outer products over l kills off-diagonals by row orthogonality of W.
Summing also over the three possible deleted rows and dividing by 44
gives diagonal $12(11/6)^2/44=11/12$ at i and
$4(2/36+1/4)/44=1/36$ elsewhere. The effects sum to identity, proving
trace preservation. For the other setting multiply the branch on the
left by $V^*$, interchanging the bases and replacing A by $A^*$.
The same derivation applies.

The output in each setting is the ideal result with probability $8/9$
and a uniform draw otherwise. Its worst error is $1/12$, attained by
any basis input in its setting. A higher visibility would violate (1).
Equivalently, the same-setting match witness for Schmidt number at most
three against these trusted projectors has average at most $11/12$.
For a pure state restrict the other party to its Schmidt support and
apply the Gram bound. Convexity covers mixtures. The instrument on a
maximally entangled input attains it, retaining the record locally.
No equivalence for unspecified measurements on both sides is asserted.

## 4. Adversarial review and scope

This is an internal review with an independent construction and checker.
It cannot substitute for an external referee. The review of the earlier
[Walsh proof](tradeoff.md) found the following points critical.

* Distinct spectral columns sharing a label must be orthogonal within
  that label. Otherwise the within-setting Gram matrix need not be
  diagonal. The derivation above includes that orthogonality and never
  replaces decoder POVMs by projective ones as an assumption.
* The trace measure of the instrument on the maximally entangled input
  has mass one. Its finite matrix densities are positive almost
  everywhere by testing a countable dense set. Thus a per-record
  estimate survives continuous mixing. Completing invalid outcomes or
  padding smaller memories only increases the available match score.
* In the earlier equality argument, saturation forces unit diagonal
  weights on every active spectral column because a rank-one signed
  overlap of Frobenius norm $\sqrt Q$ has the prescribed nonzero row
  and column norms. Then a repeated label would give proportional rows
  or columns of a unitary. The phase cancellation works for complex
  decoder vectors. Real Walsh signs are needed for the binary spectral
  conclusion.
* In the earlier stability estimate the two block lengths must each
  exceed $1/2$ since $1-\delta/s\ge255/256>\sqrt3/2$. Row norms of
  the signed overlap and its rank-one approximation differ in Euclidean
  norm by at most the Frobenius residual. Replacing both amplitudes
  costs at most two more such residuals. With $\sqrt2<3/2$ the final
  rounded integer correlation has modulus bounded by $759/928<1$.
* The earlier shift instrument sums to identity since summing all
  shifts of the seed Gram gives $dI$ per swap. Averaging over conjugate
  shifts dephases the effects. This is what turns a basis score into
  worst-state TV. For the raw test here the dense readout determines
  the duplicate classes directly, without calling the parallel-class
  formula or assuming its logical-coordinate convention.

The proof replaces the old interval for qutrit memory only. It makes
no claim about larger excluded dimensions, known prefixes, compiler
optimality or priority of the original syndrome compiler. Keep 9br0.1
on HOLD and 9br0.3–5 blocked.

## 5. Priority decision for 9br0.16

**KILL standalone priority for the three-by-three norm value and the
numerical prediction in dimension four. HOLD priority for the proof.**
Nine additional distinct web queries on 2026-12-19. One new full work,
plus targeted reinspection of prior sources. Searches for the general
spectral-pair connection did not yield an additional direct reduction.
This negative search is limited evidence.

* [Holbrook, Johnston and Schoch, Real Schur norms and Hadamard matrices,
  § on order three, Eqs. (10)–(11)](https://arxiv.org/pdf/2206.02863#page=6)
  already compute $5/3$, the sign equivalence classes and the singular
  bound $\sqrt2$. Their Theorem 2 also relates maximal Schur norm
  to existence of a Hadamard matrix. This handles the projective
  three-outcome block by routine application. Their norm maximizes over
  contractions for a fixed matrix size. An unrestricted decoder can
  have many more than three spectral columns. The work needed here is
  the weighted inequality (1), including the light-light correction.
* [D’Alessandro, Tavakoli and Designolle, Eq. (37) and Fig. 2](https://arxiv.org/pdf/2612.22907#page=8)
  report an empirical visibility of 0.8889 for the two-setting,
  $d=4$, Schmidt-number-three case. This is consistent with $8/9$.
  The discussion after the figure describes certificates with a
  visibility reduction of at most $10^{-3}$. Their feasible-side
  estimate alone cannot preclude higher visibility. Under the
  trusted-projector assumption the same-setting match is
  $v+(1-v)/4$. Thus (1) supplies the other direction for *any*
  four-dimensional MUB pair, without needing to identify their exact
  bases. The explicit instrument realizes the full noisy effects and
  hence also the cross-setting probabilities in that equation.
* [D’Alessandro, Roch i Carceller and Tavakoli, Fig. 2 and discussion](https://arxiv.org/pdf/2410.02554#page=3)
  describe finite SDP bounds and how to relax the projectivity
  assumptions. [The preceding audit](tradeoff-prior.md) compares
  the n-simulability and steering reductions. Neither a projective
  calculation nor the definition of a complete hierarchy alone is
  an exact certificate for (1).

### Query log

```text
"Schur norm" "5/3" sign matrices maximal Hadamard norm real order 3 arxiv
"Schur multiplier" "rank" Hadamard matrix Ky Fan 3 trace norm sign matrices rank constrained
"steering" "8/9" "Schmidt number" mutually unbiased 4-dimensional steering "two" qutrit
"Walsh" "simulability" mutually unbiased bases Hadamard submatrix "steering" measurement dimension spectral sets
"real Schur norms" Hadamard matrices arxiv conjecture 2026 rank
"Schur norms" "rank" real maximal Hadamard factorization spectral norm rank matrices arxiv
quantum preparability Schmidt number "two MUBs" high-dimensional "steering" upper bound qutrit SDP 2026 arxiv
"Hadamard"  "Schur norm" "rank" matrix sign trace norm 5/3 rectangular 2026 arxiv quantum memory
qutrit simulation two noisy mutually unbiased bases ququart 0.8889 "steering" 3-preparable Schmidt number 4 arxiv
```

## Replay

```sh
uv run python -m mathgraph.discovery.syndrome_memory.qutrit --verify
uv run python -m pytest -q tests/test_syndrome_memory_qutrit.py
```

The checker for 9br0.15 and .17 enumerates all 512 three-by-three
sign blocks and checks 3,072 one-sided extensions of the 192 invertible
ones. It checks the rational bounds in steps 1–2. It sums the deletion
instrument directly in Gaussian integers for Walsh and Fourier matrices
and compares all event errors after simultaneous diagonalization.
The signed example uses the two pivots $(-1,5,5),(1,2,3)$, one logical
bit and syndrome inputs 0 and 3. It compares against the dense raw
effects of raw.py, including both labels per X class and unreachable Z
outcomes. All 512 raw event checks are exact. The proof resolved the
claim without numerical optimization, so the conditional search did
not run. Verification replays finite certificates and hashes the manual
proof and decisions. It does not machine-check the universal argument.
To generate a separate record use the same module with `--record "$(mktemp -d)/record.json"`.
