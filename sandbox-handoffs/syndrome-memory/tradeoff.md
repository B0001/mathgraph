# Which memories attain the two-setting readout bound?

**mathgraph-9br0.10–14 · PASS for qubit memory and the criterion below.
KILL for equality at every integer dimension.** The first failure is
$(d,Q)=(4,3)$. Its optimum lies in
$$
\left[\frac{1-\sqrt{3/4}}2+\frac1{18432},\ \frac1{12}\right].
$$
The exact value in this interval is open here. The standalone qubit
construction follows by composition with known work. See the
[priority audit](tradeoff-prior.md), [registration](tradeoff-prereg.md)
and [evidence](../../results/syndrome-memory-tradeoff.json).

## Theorem

Take exactly the [raw delayed-choice model](raw.md#statement), with any
ordered signed Pauli list, any cut, $n=k+t$, $G=\mathbb F_2^n$, $d=2^n$ and
integer $1\le Q\le d$. Compress an arbitrary unknown input before learning
whether to read Z or pivot X. Keep a system of dimension at most Q and
any classical record, with no other access or shared quantum resource.
Minimize the larger of the two worst-input total variation errors on
**all raw outputs**. Write $S_{ab}=(-1)^{a\cdot b}$ for $a,b\in G$,
$H=S/\sqrt d$, $s=\sqrt{Q/d}$ and $e=(1-s)/2$.

* $\varepsilon^*=e$ **iff** there are two Q-element subsets A,B of G
  with $S[A,B] S[A,B]^T=Q I$. This is the binary spectral-pair condition.
* Without such a pair, $\varepsilon^*\ge e+1/(512dQ^2)$.
  This conservative constant is chosen for a simple rounding proof.
* Every $Q=2^q$ works. Through $d=16$ these are exactly the possibilities.
  Some larger spaces admit other sizes, including $Q=12$ at $d=1024$.

This is an existence criterion for every integer, decidable by finite
enumeration. It requires no classification conjecture about Hadamard
orders. Equivalently, some real Hadamard matrix of order Q has sign-bit
matrix of binary rank at most n. A submatrix gives the dot-product
factorization. Conversely factor the bits as $XY^T$ over the binary field,
pad to n columns and use the rows of X,Y as labels. Orthogonality rules
out repeats. The one-dimensional case is immediate.

## Common coordinates, including the logical shear

Use the notation of [raw.md L1–2](raw.md#l2-the-raw-effects-form-d-parallel-classes).
Identify D with its pivot coordinates $D'$ by a binary basis and use
$w=(\mu,l)$ in these coordinates. This linear encoding can be extended
to an invertible binary map on the ambient wires by completing a basis.
Write $A_0\mu=\sum_j\mu_j a_j$ for the logical flip, and $L=x+H_{\rm raw}\beta$
for the logical part of the class label. Divide each nonzero X amplitude
row by the $(\beta,x)=(0,0)$ row entrywise. Up to a constant phase the ratio is
$$
(-1)^{L\cdot l+\mu\cdot K\beta+L\cdot A_0\mu}.
$$
Indeed the expansion in L2 cancels the common quadratic phase. The term
$x\cdot A_0\mu$ splits as $(H_{\rm raw}\beta)\cdot A_0\mu$
(already absorbed into K) and $L\cdot A_0\mu$. L2 compares equal L
after summing over l. Across **different** L the latter term is essential.
Thus the Walsh frequency is $( (K\beta+A_0^T L)|_{D'}, L)$ in dual
coordinates, an invertible relabeling of the classes.

The common row phase, after removing the amplitude scale, is
$W(\mu)(-1)^{\mu^T N\mu+\mu^T C\mu+(H_{\rm raw}\mu)\cdot l}$.
Apply it diagonally to the input. This is Clifford since W is a product
of fourth roots raised to binary linear functions (compute parity,
apply a power of S, uncompute), and the remaining signs are products of
Z and controlled Z. It preserves Z probabilities and turns the second
readout into Walsh measurement on the transformed state. This argument
uses the prescribed Pauli phases. Mere unbiasedness would not suffice.

Map the Z result back by the input coordinate map. For X invert the
frequency relabeling, uniformly sample a solution for $\beta$ of
$(K\beta)|_{D'}$ equal to the required character and recover x from L.
There are $2^{b-t}$ solutions by invertibility of K. Emit the original
syndrome and logical bits. Disjoint uniform splitting preserves TV,
and grouping any simulated raw output (assign impossible outcomes
arbitrarily) contracts it. Thus both optimization problems have the
same value, including when $b=t$, $t=0$ or $n=0$.

## Direct construction for qubits

Split into Q retained dimensions and $m=d/Q$ measured dimensions.
On the latter write $f_j$ for a normalized Walsh column and $s_{ij}$
for its sign at i. Before the choice perform the joint POVM
$$
G_{ij}=\frac{(|i\rangle+s_{ij}|f_j\rangle)
(\langle i|+s_{ij}\langle f_j|)}{2(m+\sqrt m)}.
$$
Summing over j gives $(I+(m+2\sqrt m)|i\rangle\langle i|)/(2(m+\sqrt m))$
by Walsh orthogonality. The other marginal is the same in the Walsh
basis, and summing both indices gives identity. Each marginal is the
ideal basis measurement followed by a stochastic matrix with correct
probability $(1+1/\sqrt m)/2$. Store i,j and the untouched q qubits.
When asked, measure the retained system in that basis and report the
matching component of the record. The full effects are tensor products.
Hence even for entanglement across the split the output is a classical
postprocessing of the ideal **joint** distribution. Coupling with the
ideal outcome bounds TV by the change probability e, attained on a
basis state. For $m=1$ there is a single certain outcome. The converse
is [raw.md L3–4](raw.md#l3-reference-game-with-arbitrary-records).

## A one-record optimization with an operational converse

In the Walsh frame take arbitrary complete Q-dimensional decoder POVMs
$M_a,N_b$ and put
$$
E=\sum_a M_a\otimes|a\rangle\langle a|,\quad
F=\sum_b N_b\otimes|f_b\rangle\langle f_b|,\quad
\lambda=\|E+F\|.
$$
Here $f_b=H|b\rangle$ in dimension d. Padding smaller memories and
assigning impossible labels gives complete POVMs without hurting the
match score. For every record the conditional reference state scores
at most $\lambda/2$ on the uniform basis game of L3. For a continuous
instrument take the trace measure of its positive Choi matrix measure.
Entrywise Radon–Nikodym densities form a positive trace-one matrix
almost everywhere (test a countable dense set of vectors). Integration
gives the same bound. Thus $\varepsilon^*\ge1-\max_{M,N}\lambda/2$.
The maximum exists by finite-dimensional compactness.

Conversely take a unit top eigenvector and reshape it to a Q by d
matrix T, memory index first, $\|T\|_F=1$. For $u,v\in G$ and $r=0,1$
use one Kraus operator per classical record
$$
K_{uvr}=T X^u Z^v H^r/\sqrt{2d}.
$$
Summing the Z signs kills off-diagonals of $T^*T$ and X shifts average
the diagonal, giving $\sum K^*K=I$. Undo the setting swap r in the
choice of decoder. Undo the label shift u for the seed Z setting or v
for seed X. On a basis input the random shifts sum uniformly over seed
labels. For each original setting the correct probability is therefore
$$
\frac12\left(\sum_a\langle Ta|M_a|Ta\rangle+
\sum_b\langle T f_b|N_b|T f_b\rangle\right)=\lambda/2,
$$
where $Ta=T|a\rangle$ and both bases are real. The phase shifts invisible
to each requested setting dephase its effects in that basis (for r=1
the bases interchange). Thus the output again comes from a stochastic
matrix on ideal outcomes, with that constant diagonal. Coupling proves
$$
\varepsilon^*=1-\tfrac12\max_{M,N}\lambda .
$$
Optionally average also over invertible binary coordinate changes, undoing
the corresponding permutation or inverse transpose. Transitivity on
nonzero differences makes all off-diagonal errors uniform in each basis.
For $d>1$ this gives the same optimum in the white-noise visibility
formulation of the audit. No twirl requires knowledge of the setting
at compression time.

## Equality forces a Walsh block

Spectrally split each M effect into columns $u_i$ with labels $a_i$,
orthogonal within a label, weights $p_i=\|u_i\|^2>0$. Likewise use
$v_j,b_j,r_j$ for N. The synthesis matrices U,V satisfy
$UU^*=VV^*=I_Q$. The matrix $C=U^*V$ has squared row and column norms
p,r, and $CC^*=U^*U$, $C^*C=V^*V$ are projections. Let
$B_{ij}=S_{a_i b_j} C_{ij}$. The Gram matrix of the columns
$u_i\otimes|a_i\rangle,v_j\otimes|f_{b_j}\rangle$ is
$$
\begin{pmatrix}\mathrm{diag}(p)&B/\sqrt d\\
 B^*/\sqrt d&\mathrm{diag}(r)\end{pmatrix}.
$$
Its largest eigenvalue is $\lambda$. Test a normalized top vector
$(\alpha x,\beta y)$ with unit x,y and nonnegative block lengths.
The diagonals are contractions, $\|B\|_F=\sqrt Q$ and $2\alpha\beta\le1$.
For $\lambda=1+s$ both lengths must be $1/\sqrt2$, the diagonal terms
must saturate, and Frobenius Cauchy–Schwarz forces $B=\sqrt Q xy^*$.
Every row and column is nonzero, so all weights equal one. Both
decoders are orthonormal bases with Q active columns each. Now
$|x_i|=|y_j|=1/\sqrt Q$ and C is the sign block divided by $\sqrt Q$
up to row and column phases. Unitarity gives the criterion and excludes
repeated labels for $Q>1$.

In reverse take U identity and V the normalized sign block with the
specified labels. B is constant $1/\sqrt Q$ and the uniform block
vector attains $1+s$. The orbit above implements the compressor.
For any optimal ensemble the L3 inequalities must saturate almost
everywhere, including full trace overlap (forcing complete valid-label
POVMs on Q), support on the top eigenspace and the rank-one overlap.
L4 also requires equal worst error on every basis test and no excess
TV from redistribution within a raw class. These are necessary checks
on an ensemble. The existence proof constructs an ensemble explicitly.

## A certified loss without a spectral pair

Here is a quantitative version that avoids any assumption about near
optimal POVMs being projective. Suppose $\lambda\ge1+s-\delta$ with
$\delta=1/(256dQ^2)$. Then $2\alpha\beta\ge1-\delta/s$ so
$\alpha,\beta\ge1/2$ (otherwise $2\alpha\beta\le\sqrt3/2$).
The two diagonal losses each cost at most $\delta$ and the real cross
term before multiplication by $2\alpha\beta$ is at least $s-\delta$.
Consequently
$$
\sum_i(1-p_i)|x_i|^2\le4\delta,\qquad
\|B-\sqrt Qxy^*\|_F\le R=\sqrt{2ds\delta}
$$
and likewise for r,y. The second inequality follows by expanding the
square. Taking row norms gives
$\|\sqrt p-\sqrt Q|x|\|_2\le R$ componentwise in the norm argument,
and likewise for columns. Multiply this difference by
$\mathrm{diag}(\sqrt{1-p})$ and use the triangle inequality to get
$$
\sum_i p_i(1-p_i)\le(R+2\sqrt{Q\delta})^2\le12d\delta.
$$
Round each weight to the nearest bit. Total absolute rounding error is
at most $L=24d\delta$ on either side since $\min(p,1-p)\le2p(1-p)$.
Both lists sum to Q and $L<1$, so there are exactly Q heavy indices
on each side. Each heavy weight is at least $1-L$.

Replace the amplitudes of x,y by $\sqrt{p_i/Q},\sqrt{r_j/Q}$ while
keeping phases (arbitrary at zeros). Both vectors still have norm one.
The scaled outer product changes by at most $2R$ in Frobenius norm.
Undo the entry signs. We have approximated C within $3R$ by
$$
D_{ij}=e^{i(\theta_i-\phi_j)}S_{a_i b_j}\sqrt{p_i r_j/Q}.
$$
Rows of C and D have norm at most one, so pairwise inner products
change by at most $6R$. For distinct heavy rows i,h the modulus of the
C inner product is at most $\sqrt{(1-p_i)(1-p_h)}\le L$ by positivity
of $I-CC^*$. In D this inner product, up to phase, is
$\sqrt{p_i p_h}/Q$ times the r-weighted sign correlation. Rounding r
therefore gives
$$
\left|\sum_{j\ \mathrm{heavy}} S_{a_i b_j}S_{a_h b_j}\right|
\le \frac{Q(6R+L)}{1-L}+L <1.
$$
Indeed $QR\le\sqrt2/16$ and $QL,L\le24/256$. This integer vanishes,
so the heavy square block is Hadamard. Contraposition and the one-record
bound give the claimed extra $\delta/2$ in TV.

## Small cases and exact witnesses

A Walsh corner gives every power-of-two order. Any other Hadamard
order greater than two is divisible by four. Normalize the first row
to all plus, split the second into equal halves, and use orthogonality
to both to balance the third in each half. Also if $Q>d/2$ every
nonzero difference occurs among the chosen rows because any translate
intersects the row set. Orthogonality then annihilates every nonconstant
Walsh coefficient of the chosen column indicator, forcing $Q=d$.
These two obstructions cover all nondyadic cases through 16.

For $(4,3)$ three signs cannot sum to zero. For an explicit upper
bound take row labels $(1,2,3)$ and column labels $(2,1,3)$, interpreted
in binary. With J all ones this gives $2I-J$. Choose the decoder unitary
$I-2J/3$ so $B=(2J-I)/3$ has norm $5/3$. The Gram eigenvalue is
$1+5/6$, giving TV $1/12$ by the orbit construction. The same decoder
need not be optimal among all POVMs.

For $(1024,12)$ use rows
$(0,453,907,790,557,91,183,366,732,440,881,738)$ and columns
$(0,1,2,4,8,16,32,64,128,256,512,1023)$. These are obtained by factoring
the sign bits of the order-12 Paley matrix. The checker verifies integer
orthogonality directly and both seed scores without constructing a
million-record instrument. Zero padding embeds the example for larger n.

## Evidence and review

The first seven formula checks reproduce the percentages below. Only
the fourth fails as an optimum.

| d | Q | Bound (%) | Attained |
|---:|---:|---:|:---|
|2|1|14.6447|yes|
|4|1|25.0000|yes|
|4|2|14.6447|yes|
|4|3|6.6987|no|
|8|2|25.0000|yes|
|8|4|14.6447|yes|
|16|2|32.3223|yes|

The [record](../../results/syndrome-memory-tradeoff.json) includes
all sign-block counts through 8, then exact reasons through 16.
For dyadic pairs the direct check expands every parent effect with
integer coefficients of $1,\sqrt m$. Independently the orbit check
diagonalizes the full game operator and assembles every Kraus branch.
The two constructions need only agree in error. The event oracle
maximizes the absolute eigenvalue of every event-effect difference
through d=8. Larger tested Walsh constructions use diagonalization in
the requested basis and check the confusion diagonal. Raw examples
use two pivots with masks (sign,X,Z) $(-1,5,5),(1,2,3)$, one logical
wire and D equal to zero, the span of 3 or the full two-bit space.
An initial implementation used the parallel-class character without
the logical shear. The direct matrix check rejected it at d=4. The
corrected map above and a regression test preserve this failure mode.

For each excluded pair through 16, the numerical search restricts to
projective decoders on Q labels per setting. Each of 32 NumPy default
RNG seeds 0–31 selects independent uniform subsets without replacement
and the unitary polar factor of a complex Gaussian matrix. Repeat 64
times, taking top singular vectors of B and maximizing their real
bilinear form by the polar factor of the signed outer product. Ties
within $10^{-12}$ take the earliest seed. The seed and subsets
reconstruct each best candidate via `optimize`. The checker compares its
predicted error to the direct orbit and the certified bound and reports
the preceding dyadic baseline. Values in JSON are rounded for display.
No optimization result proves exclusion or global optimality.

The proof handles general complex decoder effects by spectral splitting
within each label. Refining labels as if distinguishable by the
reference would change the game. The diagonal Gram blocks above rely
instead on orthogonality within each label. The continuous-record and
padding arguments preclude improvements by mixing infinitely many
records or using invalid labels. All these claims concern classical
readout distributions, including for inputs reduced from entangled
states. They do not certify a conditional quantum output, a known
prefix lower bound, or a compiler width optimum. The checks use
independent computational routes within this investigation. External
review remains outstanding. Keep 9br0.1 on HOLD and .3–.5 blocked.

## Replay

```sh
uv run python -m mathgraph.discovery.syndrome_memory.tradeoff --verify
uv run python -m pytest -q tests/test_syndrome_memory_tradeoff.py
```

To generate a fresh record use the same module with
`--record "$(mktemp -d)/record.json"`. Verification recomputes the
evidence except for run metadata, checks file hashes and pins the
manual decisions. It cannot automate the proofs or the literature audit.
