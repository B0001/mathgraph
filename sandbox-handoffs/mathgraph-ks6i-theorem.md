# Single-mask circuits and the classical cascade

The general weighted-block version of T6 in mathgraph-ks6i is false. T1–T4
hold as stated. T5 holds for Hermitian phase changes and real qDRIFT sign
scrambles with a common draw law. T6 holds for unit off-diagonal blocks under
the printed moment condition, and for arbitrary purely off-diagonal blocks
under a scale-specific moment condition. The [run record](../results/mathgraph-ks6i.json)
gives the finite checks and exact counterexample.

## Block evolution and valid paths

For a nonzero XOR mask $m$, use the ordered basis $(x,x\oplus m)$.
Write the Hermitian block as
$$
 h=\begin{pmatrix}a&\overline o\\o&b\end{pmatrix},
 \qquad
 \mu=(a+b)/2,\quad \delta=(a-b)/2,\quad r=\sqrt{\delta^2+|o|^2}.
$$
Since $(h-\mu I)^2=r^2 I$, the two amplitudes out of $x$ are
$$
 d(x)=e^{-i\theta\mu}\left(\cos(\theta r)-i\delta\frac{\sin(\theta r)}r\right),
 \qquad
 u(x)=-i e^{-i\theta\mu}o\frac{\sin(\theta r)}r.
$$
Use the limit $\theta$ for $\sin(\theta r)/r$ at $r=0$.
For $m=0$, the only transition is a stay with unit modulus. For an
active unit block with zero diagonal, $d=\cos\theta$ and
$u=-io\sin\theta$.

Pauli masks are their $X/Y$ positions. A Jordan–Wigner excitation and its
adjoint both XOR the symmetric difference of their creation and annihilation
mode sets. Shared ladder indices, number projectors and hole projectors
condition activity. Number products are diagonal. Sums of generators with
the same XOR mask, optionally with a diagonal summand, remain single-mask.
In particular the three pairings of four distinct modes share their mask.
For repeated indices the criterion for grouping is the XOR mask: equality
of the set of distinct index names alone can group different masks if the
repeated mode changes. The vacuum builder uses the repo's
`naphthalene_floor.coefficients`. The two effective rules in the verifier
use index-paired rails and consistent creation/annihilation orientation,
respectively. This run uses a synthetic partition. Molecular studies that
claim the exact SqDRIFT grouping and rule require the separate
mathgraph-9bx0 pin. See the [SqDRIFT setting in the existing manuscript](mathgraph-g66f-manuscript.md#related-work-and-scope).

Insert a computational basis resolution between each pair of gates. Every
surviving history begins at $F$, follows stays or XOR hops and contributes
the product $a(s)$ of its transition amplitudes. A path with an allowed hop
and a zero stay may be kept in the valid-pattern set with zero weight. This
convention includes a slot in $K$ if it can hop from a valid-prefix
endpoint, even when that prefix has a zero stay. Omitting such zero-weight
prefixes also gives a valid set of columns for the bounds. With the stated
convention the endpoint is $F\oplus Ms$, and the insertion gives T1.
Replacing each transition amplitude by its squared modulus instead gives a
Markov law because the two squared moduli sum to one.

Write $r_M=\operatorname{rank}_{\mathbb F_2}M$ and
$\nu=|K|-r_M$. The image has $2^{r_M}$ strings. Each nonempty fiber of
the endpoint map is a coset of the kernel with $2^\nu$ members, and
the valid patterns form a subset of it. This proves T2. At nullity zero
there is at most one term per endpoint, so $P_W=C_W$ (T3).
For $n_b$ valid patterns, Cauchy–Schwarz yields
$$
 P_W(b)=\left|\sum_{s:\ b(s)=b}a(s)\right|^2
 \le n_b\sum_{s:\ b(s)=b}|a(s)|^2
 =n_b C_W(b)\le 2^\nu C_W(b).
$$
Thus $C_W(b)\ge 2^{-\nu}P_W(b)$. Accept a proposal $b\sim C_W$
with probability $P_W(b)/(2^\nu C_W(b))$ on its support. Accepted
mass per trial is $2^{-\nu}P_W(b)$, total acceptance is $2^{-\nu}$,
and the conditional output law is exactly $P_W$. The mean number of
trials is $2^\nu$. The sampler solves $Ms=b\oplus F$ by GF(2)
elimination, then evaluates the valid members of that fiber. Computing
$K$ and enumerating a fiber both have potentially exponential costs.

## Sign blindness and total variation

The hop probability is $|o|^2\sin^2(\theta r)/r^2$ with the
continuous value at $r=0$. A conjugate change of the two off-diagonal
phases leaves it fixed, as do $h\mapsto-h$, changes to the block's
common diagonal offset, and changes to standalone diagonal gates.
A difference between the diagonal entries can change the hop probability
when the block has a hop. Real qDRIFT coefficients multiplying Hermitian
generators admit signs $\epsilon_j=\pm1$. A complex unit phase
multiplying a real coefficient alone generally leaves the Hermitian setting.
In the separate parametrization $cA+\overline c A^\dagger$, an isolated
pure excitation admits a phase change of $c$ with unchanged hop magnitudes.
Rephasing summands within a merged block can change its total hop magnitude.

Couple the two ensembles by drawing the same term indices. Their
cascade law and $K$ coincide. Plain qDRIFT has this coupling because the
draw weights use magnitudes. Effective drawing also has it for the supplied
index-only predicates. A custom coefficient-sensitive predicate requires
its own invariance check. Convexity of TV, T3 on the zero-nullity draws,
and the unit bound on conditional TV give
$$
 \operatorname{TV}(P_N,C_N)\le\Pr(\nu>0),\qquad
 \operatorname{TV}(P_N(H),P_N(H'))\le 2\Pr(\nu>0).
$$
Using the same coupling for $P_N(H)$ and $P_N(H')$ directly gives the
stronger bound $\Pr(\nu>0)$ for the second inequality.

## Random angles and the T6 falsification

Consider two distinct histories with the same endpoint in the expansion
of $P_W(b)$. Their first differing slot starts both at the same $x$.
At that slot the cross term has factor $d(x)\overline{u(x)}$, or its
conjugate. For an active block with equal diagonal entries this factor
is a constant times $\sin(\theta r_x)\cos(\theta r_x)$, where
$r_x=|o(x)|$. The common phase cancels. Histories can be indexed by
all stay/hop choices independently of the angles, assigning zero to
zero products. Independence of angles factors the expectation of
each product, so the cross term vanishes if the indicated moment is
zero at every active scale in the slot. The remaining diagonal
terms use independent expected squared moduli. They are exactly the
cascade with $q_k(x)=\mathbb E\sin^2(r_x\theta_k)$ on active
blocks and zero otherwise. This proves the printed T6 for $r_x=1$.
A distribution symmetric about zero meets the corrected moment
condition for every $r_x$. The same argument allows arbitrary
standalone diagonal steps and equal diagonal offsets within active blocks.

For the printed nonunit generalization, take one qubit, $F=0$, two
generators $X/2$ and both angles deterministically $\pi/2$.
Constant random variables are independent, and the printed moment
$\mathbb E[\sin\theta\cos\theta]$ is zero. The actual gate is
$\exp(-i\pi X/4)$, with hop probability $1/2$, so the two-slot
cascade in order $(0,1)$ is $(1/2,1/2)$. The product is $-iX$,
and its measured law is $(0,1)$. The printed $q=\sin^2(\pi/2)=1$
would give $(1,0)$. The nullity is one. The actual cross moment is
$\sin(\pi/4)\cos(\pi/4)=1/2$.

Unequal diagonal entries can produce interference even with independent
symmetric signs. For example, use $X+Z$ twice at angles
$\pm\pi/(2\sqrt{2})$ independently. Every product is scalar and so
returns the input with probability one. Each gate's cascade has hop
probability $1/2$, yielding equal endpoint probabilities. The
first-divergence cancellation is a sufficient mechanism with the
specified block hypotheses. Path collisions can also be interference-free
because their relative phase has zero real part.

## Necessity of the nullity hypothesis for a universal guarantee

On the one-particle sector, take the ordered four-mode hops
$0\to1\to2\to3\to0$, with all angles $\pi/4$ and initial
particle at mode zero. Their four XOR masks have rank three and nullity
one. The all-stay and all-hop histories back to mode zero have real
amplitudes $1/2$ and $1/4$. At this endpoint $C=5/16$ and
$P=9/16$. Flipping the last generator's sign gives $P=1/16$
with the same $C=5/16$. Both gaps are $1/4$. The proposed
three-mode triangle at this angle has only odd-length mask relations.
For these real, purely off-diagonal hops, the colliding amplitudes
are in quadrature and their cross term contributes zero for either
last sign. Positive nullity permits interference and also permits equality.

## Transfer of the single-swap certificates

Use the same signed partial permutations, iid draw weights, $F,D,N,\theta$
and sets $J_D,A_F,A_D,T_{FD}$ as in the
[original coverage proof](mathgraph-i1ok-coverage.md). In the cascade,
a term in $A_X$ stays at $X$ with probability one. A term in
$J_D$ sends $F$ to $D$ with probability $\sin^2\theta$.

1. On the original event, the cascade stays at $F$ until the
   distinguished swap and retains all mass transferred to $D$, since
   every other slot uses $T_{FD}=A_F\cap A_D$. The events for
   distinct swap slots are disjoint and have probability $at^{N-1}$
   each. This yields the same $q_0=\sin^2\theta\,aNt^{N-1}$.
2. On the relaxed event, the earlier slots use $A_F$ and the later
   ones use $A_D$. The same mass $\sin^2\theta$ remains at $D$.
   No other path enters $D$ on a later fixed-$D$ gate, because the
   corresponding unitary has no off-diagonal entries in its $D$ row.
   The swap is the first slot outside $A_F$, making the events
   disjoint. Independence gives the same
   $q_1=\sin^2\theta\,a\sum_{u=0}^{N-1}f^u g^{N-1-u}\ge q_0$.
   Both bounds hold directly, with no nullity penalty.
3. For $S\ge1$ conditional independent cascade shots, the same
   $\mathbb E(1-C_W(D))^S\le1-\mathbb E C_W(D)$ holds. The best
   time for each target, independent circuit draws, and the union
   bound therefore give the same equal-split and direct-union budgets
   for the original targets and schedules. With the original iid
   partitions and angles, every q0/q1 coverage count and both
   whole-set budgets in the [i1ok record](../results/mathgraph-i1ok.json)
   apply to cascade draws, including zero certificates when $a=0$.
   The old record is the source of those values.
4. Effective selection changes the circuit event weights. The
   fixed-line and single-swap conditional probabilities still apply,
   with the probabilities of the disjoint events evaluated under the
   effective draw law. The iid products need that law's independence.
   The complex-amplitude variance bound and Theorem 1′
   are about quantum amplitudes. These event certificates give
   determinant coverage, with frequency ranking and fixed-size
   selection outside their scope.

## Verification protocol and reproduction

The inherited exhaustive families use six one-body pairs, 48 spectator
variants, 15 two-body pairs including shared-index pairs, 15 nonempty
number products, one randomly weighted merged group, and one hop-plus-diagonal
mixture on four modes. The Pauli family contains all 63 nonidentity
three-qubit words. Test lengths zero through three at the five registered
angles on every input. Draw 10,000 additional short sequences with angles
independent and uniform on $[0,4\pi)$, equally choosing between the two
families and lengths one through three, and test every input.

Use the inherited six-mode, class-balanced mixture of fermionic classes
and Pauli words for the 100,000 seeded sequences. Choose length four
through eight, a uniform basis input, independent fair coefficient signs,
and either a common angle from the fixed set or independent uniform angles,
with equal probability. The primary RNG is NumPy `default_rng(20261213)`.
This last experiment is seeded empirical evidence. Per-slot sign and
conjugate phase checks imply the corresponding cascade equalities under
composition. T6 tests all equiprobable independent rotation directions
literally for the short circuits and by the density-channel sum of the
same sign patterns in the six-mode sample. Apply the T6 pass rule
to equal-diagonal active blocks, retaining the out-of-hypothesis error
as a descriptive control.

Compare path sums with an eigendecomposition of independently assembled
Kronecker Pauli and Jordan–Wigner fermion matrices, at tolerance
$10^{-10}$ for amplitudes. Use the registered $10^{-12}$ for
T3–T6 and the rejection law, and exact counts for T2. Bound the full run
by 3,600 seconds and 4,000,000,000 bytes peak RSS. Rejection sampling
frequency is descriptive. The analytical weighted T6 counterexample
determines the original verdict and has a separate reproduction test.
Finite measurements apply to the checked domain.

```bash
uv run python -m pytest tests/test_cascade.py
uv run python -m mathgraph.discovery.cascade verify --out results/mathgraph-ks6i.json
```

The verifier exits 1 for the reproduced falsification. The JSON field
`finite_checks` records the status of the remaining numerical checks.
