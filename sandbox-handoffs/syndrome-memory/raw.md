# Two raw suffix readouts cost error 0.146 below k + dim D qubits

**mathgraph-qe0c · PASS: universal proof below and every registered exact
check.** The [registration](raw-prereg.md) was frozen at e6dae03 before any
check ran. The checker is at 1e1e9c3. The
[record](../../results/syndrome-memory-raw.json) gives the source revision,
hashes, counts and the route control. The theorem concerns one delayed-choice
interface. It gives no lower bound for a known prefix and no optimality for
the compiler. Each gate held by 9br0.1 stays held.

## Statement

Work in the decoded frame with $r$ syndrome wires, $k$ logical wires and
$n=r+k$. Write a signed Hermitian Pauli as
$P=\varepsilon\, i^{y}X^{x}Z^{z}$ with $x=(c,a)$ and $z=(g,h)$. Here
$c,g\in\mathbb F_2^r$, $a,h\in\mathbb F_2^k$, $\varepsilon=\pm1$, and
$y=|x\wedge z|$ counts the Y letters. Then $X^xZ^z|w\rangle=(-1)^{z\cdot w}|w+x\rangle$.
At a cut let $A$ and $B$ be the spans of the prefix and suffix syndrome
columns, $D=A\cap B$, $t=\dim D$ and $d=2^{k+t}$. Pivots are the earliest
suffix gates whose columns are independent and span $B$, kept in their
original order as $P_1,\dots,P_b$ with columns $c_1,\dots,c_b$. Write
$s=\sum_j\beta_jc_j$ for $s\in B$. Every other suffix gate, including any
repeated or dependent column, gets angle zero and acts as the identity.
$D$ is nonzero when the prefix and suffix spans overlap, for instance
through a repeated column.

The input is any state on
$H_{\rm in}=\operatorname{span}\{|u,l\rangle: u\in D,\ l\in\mathbb F_2^k\}$,
possibly entangled with a reference.

* **Setting Z** applies no rotation and reads all $n$ wires in Z.
* **Setting X** applies $V=U_b\cdots U_1$ with
  $U_j=e^{-i\pi P_j/4}=(I-iP_j)/\sqrt2$. It reads the syndrome wires in Z
  and the logical wires in X, with $|\hat x\rangle=2^{-k/2}\sum_{l}(-1)^{x\cdot l}|l\rangle$.

In both settings the output is the raw string $(s,l)$ or $(s,x)$. No
correction or grouping is applied. A *compressor* applies any instrument
$\{\Lambda_c\}$ to the input. It keeps an unrestricted classical record $c$
and a quantum system of dimension at most $Q$. It has no further access to the
input and no quantum resource shared with the decoder. After compression a
setting $\sigma\in\{Z,X\}$ is chosen. A decoder then applies a POVM
$\{N^{\sigma,c}_o\}$ to the quantum system, producing a raw outcome $o$.

**Theorem.** For every ordered signed Pauli list, every cut and every such
compressor,
$$
\varepsilon:=\max_{\sigma}\max_{\rho}\ \mathrm{TV}\big(p_\sigma(\cdot\,|\rho),\,q_\sigma(\cdot\,|\rho)\big)
\ \ge\ \frac{1-\sqrt{Q/d}}{2},
$$
where $p$ is the true raw distribution, $q$ the decoded one, and $\rho$ runs
over density operators on $H_{\rm in}$. In particular $\varepsilon=0$ forces
$Q\ge d$. A register of qubits has $Q$ a power of two, so fewer than
$k+t$ qubits give $Q\le d/2$ and $\varepsilon\ge(1-2^{-1/2})/2\approx0.146$.
With a reference included the corresponding trace distance is at least
$\varepsilon$, so the bound also holds there.

## L1. Raw effects are rank one with flat diagonals

Setting Z restricted to $H_{\rm in}$ has effects $|u,l\rangle\langle u,l|$
on the outcomes $(u,l)$ with $u\in D$, and zero on all other outcomes. It is
the computational-basis measurement of the input.

The setting X outcome $(s,x)$ has effect
$F_{s,x}=|\varphi_{s,x}\rangle\langle\varphi_{s,x}|$ with
$|\varphi_{s,x}\rangle=\Pi_{\rm in}V^\dagger|s,\hat x\rangle$. A full
basis readout pulls back to rank at most one. Expand
$V=2^{-b/2}\sum_{\tau\in\mathbb F_2^b}\prod_{j:\tau_j=1}(-iP_j)$, with later
factors on the left. Each product maps $|u,l\rangle$ to a unit multiple of
$|u+c_\tau,\ l+a_\tau\rangle$, where $c_\tau=\sum\tau_jc_j$. Since the $c_j$
are independent, $u+c_\tau=s$ has exactly one solution $\tau=\beta+\mu$ when
$s\in B$, where $u=\sum\mu_jc_j$ and $D\subseteq B$, and none otherwise. Hence
$$
|\langle s,\hat x|V|u,l\rangle| = 2^{-(b+k)/2}\quad(s\in B),\qquad
\varphi_{s,x}=0\quad(s\notin B).
$$
Every diagonal entry of $F_{s,x}$ is $2^{-(b+k)}$ and its trace is $2^{t-b}$.
Signs, Y letters, Z masks and noncommutation change only phases. This is the
flat-row claim of [prior.md](prior.md#raw-readout). For $t<b$ there are
$2^{b+k}>d$ nonzero raw effects.

## L2. The raw effects form $d$ parallel classes

Track the phases. With $\omega_j=-i\,\varepsilon_j i^{y_j}$ the term $\tau$
acts on $|w\rangle$, $w=(u,l)$, as
$$
\textstyle\prod_{\tau_j=1}\omega_j\cdot(-1)^{\tau^{\!\top}\!N\tau}\,(-1)^{\sum_j\tau_j z_j\cdot w}\,|w+x_\tau\rangle ,
$$
where $N_{jj'}=z_j\cdot x_{j'}$ for $j>j'$ and $0$ otherwise, because each
factor sees the flips of the earlier ones. Write $z_j\cdot w=g_j\cdot u+h_j\cdot l$,
$H\tau=\sum\tau_jh_j$ and $C_{jj'}=g_j\cdot c_{j'}$. Then
$$
\langle s,\hat x|V|u,l\rangle = 2^{-(b+k)/2}\,W(\tau)\,(-1)^{\tau^{\!\top}\!N\tau+\tau^{\!\top}C\mu+(H\tau+x)\cdot l+x\cdot a_\tau},
\qquad W(\tau)=\textstyle\prod_{\tau_j=1}\omega_j ,
$$
with $\tau=\beta+\mu$ as in L1.
Compare two outcomes $(s,x)$ and $(s',x')$ in $B$, with coordinates $\beta,\beta'$
and $\delta=\beta+\beta'$. In
$\langle\varphi_{s,x}|\varphi_{s',x'}\rangle=\sum_{u,l}\langle s,\hat x|V|u,l\rangle\overline{\langle s',\hat x'|V|u,l\rangle}$
the $l$-dependence is $(-1)^{(x+H\beta+x'+H\beta')\cdot l}$, because the $H\mu$
terms cancel. The sum over $l$ therefore vanishes unless
$$
x+H\beta = x'+H\beta' .
$$
Assume it holds, so $x+x'=H\delta$. Every remaining factor is a character of
$\mu$:

* $W(\beta+\mu)=W(\beta)W(\mu)\prod_{j:\beta_j=\mu_j=1}\omega_j^2$ with
  $\omega_j^2=(-1)^{y_j+1}$, giving $(-1)^{\sum_j\mu_j\delta_j(y_j+1)}$ up to a constant.
* The quadratic terms differ by $\mu\cdot(N+N^{\top})\delta$, as
  $\mu^\top N\mu$ cancels mod 2.
* The $C$ terms give $\mu\cdot C^{\top}\delta$, and the $a$ terms
  $(x+x')\cdot a_\mu=\sum_j\mu_j\,a_j\cdot H\delta$.

Collect them as $\mu\cdot K\delta$. On the diagonal
$K_{jj}=y_j+1+g_j\cdot c_j+h_j\cdot a_j=y_j+1+y_j\equiv1$. For $j<j'$ the
two contributions are both $z_{j'}\cdot x_j$ and cancel. For $j>j'$,
$K_{jj'}=z_j\cdot x_{j'}+z_{j'}\cdot x_j$ is the commutation bit of $P_j$ and
$P_{j'}$. So $K$ is unit lower triangular, hence invertible, and
$$
\big|\langle\varphi_{s,x}|\varphi_{s',x'}\rangle\big|
=2^{-b}\,\Big|\sum_{\mu\in D'}(-1)^{\mu\cdot K\delta}\Big|
\in\{0,\ 2^{t-b}\},
$$
where $D'$ is $D$ in pivot coordinates. The value is $2^{t-b}=\|\varphi\|\|\varphi'\|$
exactly when $K\delta\perp D'$. Two raw effects are thus either orthogonal
or parallel. They are parallel if and only if their labels agree:
$$
\Lambda(s,x)=\big(x+H\beta,\ \mu\mapsto\mu\cdot K\beta \text{ on } D'\big).
$$
The label map is onto a set of size $2^k\cdot2^t=d$. Here $x\mapsto x+H\beta$
is a bijection, and $\beta\mapsto(K\beta)|_{D'}$ is onto because $K$ is
invertible. Each class has $2^{b-t}$ outcomes. Pick a unit vector $e_a$ for
each class; the $d$ classes are mutually orthogonal, so the $e_a$ form an
orthonormal basis of $H_{\rm in}$. By L1, $|\langle u,l|e_a\rangle|^2=2^{b-t}2^{-(b+k)}=1/d$,
so this basis is mutually unbiased with the computational one. Therefore
$$
F_{s,x}=2^{t-b}\,|e_{\Lambda(s,x)}\rangle\langle e_{\Lambda(s,x)}| .
$$
Setting X is a projective measurement in $\{e_a\}$ followed by a uniform
choice among the $2^{b-t}$ raw labels of the class, independent of the
input. The readout never computes $\Lambda$. The label serves only as an
event in the converse. Cases: $t=0$ leaves only the logical frame. $D=B$
makes every class a singleton. $b=0$ is the logical X basis.

## L3. Reference game with arbitrary records

Let $|\Phi\rangle=d^{-1/2}\sum_a|a\rangle_{\rm in}|a\rangle_R$ over the
computational basis, with conjugation $\bar v$ in that basis. Then
$(I\otimes\langle\bar v|)|\Phi\rangle=d^{-1/2}|v\rangle$. Reading $R$ with
$|\bar v\rangle\langle\bar v|$ therefore steers the input to $|v\rangle$ with
probability $1/d$. Put $\rho_c=(\Lambda_c\otimes{\rm id})(\Phi)$, which is
subnormalized with $\sum_c{\rm tr}\,\rho_c=1$. For the record $c$ define the
correlation effects
$$
E_c=\sum_a N^{Z,c}_{a}\otimes|a\rangle\langle a|,\qquad
F_c=\sum_a N^{X,c}_{[a]}\otimes|\bar e_a\rangle\langle\bar e_a|,
\qquad N^{X,c}_{[a]}=\sum_{\Lambda(o)=a}N^{X,c}_o .
$$
Here $N^{Z,c}_a$ is the decoder effect for the raw outcome $a=(u,l)$.
Distinct labels and classes are disjoint sets of raw outcomes, and the
reference projectors are orthogonal, so $0\le E_c,F_c\le I$. A decoder may
also emit outcomes that never occur, such as $s\notin B$, so only
$\sum_{a'}N^{X,c}_{[a']}\le I$ holds. For effects,
$\|E+F\|\le1+\|\sqrt E\sqrt F\|$. To see this, write
$E+F=XX^\dagger$ with $X=[\sqrt E\ \sqrt F]$. Then
$\|X^\dagger X\|\le\max_{p^2+q^2=1}(p^2+q^2+2pq\gamma)=1+\gamma$ with
$\gamma=\|\sqrt E\sqrt F\|$. Also $\gamma^2=\|\sqrt FE\sqrt F\|\le{\rm tr}(EF)$.
Unbiasedness gives $|\langle a|\bar e_{a'}\rangle|^2=1/d$, so
$$
{\rm tr}(E_cF_c)=\frac1d\sum_{a,a'}{\rm tr}\big(N^{Z,c}_aN^{X,c}_{[a']}\big)
\le\frac1d{\rm tr}\Big(\sum_aN^{Z,c}_a\Big)\le\frac Qd ,
$$
since ${\rm tr}(ST)\le{\rm tr}\,S$ for $S\ge0$ and $0\le T\le I$.
Define the average matching probabilities
$m_Z=\frac1d\sum_aq_Z(a\,|\,a)$ and $m_X=\frac1d\sum_aq_X(\Lambda^{-1}(a)\,|\,e_a)$.
By steering they equal $\sum_c{\rm tr}(\rho_cE_c)$ and $\sum_c{\rm tr}(\rho_cF_c)$. Hence
$$
\frac{m_Z+m_X}2\le\frac{1+\sqrt{Q/d}}2 .
$$
The record enters only through the sum over $c$. Its size is irrelevant, and
a continuous record replaces the sum by an integral.

## L4. Total variation and the exact case

On input $|a\rangle$ setting Z outputs $a$ with certainty. On $|e_a\rangle$
setting X outputs the class $a$ with certainty, uniformly within it. Testing
the events $\{a\}$ and $\Lambda^{-1}(a)$ gives
${\rm TV}\ge1-q_Z(a|a)$ and ${\rm TV}\ge1-q_X(\Lambda^{-1}(a)|e_a)$. The
worst case is at least the average over these $2d$ inputs:
$$
\varepsilon\ \ge\ 1-\frac{m_Z+m_X}2\ \ge\ \frac{1-\sqrt{Q/d}}2 .
$$
TV is convex in $\rho$, so mixed inputs cannot raise the maximum. A reference
can only increase the distance. Only the steered basis inputs are used, so
the same bound holds for the prepare-and-measure game on those $2d$ states.
This is the
reduction the registration asked for. It handles overcomplete raw
outcomes and arbitrary transcripts, but it does use the classes as events.

At $\varepsilon=0$ the bound forces $Q\ge d$. This matches
[Ballester et al., Lemma 5.1](https://arxiv.org/pdf/quant-ph/0608014v2#page=20).
Zero-error identification with $q$ qubits holds exactly when every
instrument POVM element $M$ has rank at most $2^q$ and commutes with every
support projector. For the class ensembles $\{|a\rangle\}$ and $\{|e_a\rangle\}$,
commutation makes $M$ diagonal in the computational basis with each $e_a$ an
eigenvector. Every $e_a$ has full support, so $M$ is scalar. A nonzero
element then has rank $d$. The lemma assumes that states with different
labels are orthogonal for a fixed setting. Raw labels in the same class share
one state, so the lemma applies only after L2. It covers only the
zero-error case.

## L5. Comparison with Designolle et al., Eq. 6

Let the memory side, with its record, play Alice and the reference play
Bob, who measures the transposed projectors.
[Eq. 6](https://arxiv.org/pdf/2007.02718v2#page=3) reads
$\lambda^{-1}\sum_{a,x}{\rm Tr}[(M_{a|x}\otimes M^{T}_{a|x})\rho]-1\le{\rm SR}\le(\sqrt n-1)/(\sqrt n+1)$
with $\lambda=1+1/\sqrt d$. The left inequality is a witness bound and
holds for arbitrary Alice measurements. Unsteerable assemblages give
$\sum_{a,x}{\rm Tr}(M^T_{a|x}\sigma^{\rm LHS}_{a|x})\le\lambda$, the $Q=1$ case of L3. If $\sigma+\nu\tau=(1+\nu)\sigma^{\rm LHS}$,
positivity gives $\sum_{a,x}{\rm Tr}(M^T_{a|x}\sigma_{a|x})\le(1+\nu)\lambda$. The state
$\sum_c|c\rangle\langle c|\otimes\rho_c$ has Schmidt number at most $n=Q$.
Hence $(m_Z+m_X)/2\le(1+1/\sqrt d)\sqrt Q/(1+\sqrt Q)$, as derived in prior.md.
That bound minus $(1+\sqrt{Q/d})/2$ equals
$$
\frac{(\sqrt Q-1)\big(1-\sqrt{Q/d}\big)}{2(1+\sqrt Q)}\ \ge 0 ,
$$
with equality only at $Q=1$ or $Q=d$. L3 is never weaker. The matching bound
of L3 is attained, for example, with $k=2$, $t=b=0$ and $Q=2$. Keep one
logical qubit and read the other once along the bisector of Z and X, which
gives $(1+2^{-1/2})/2$. This registration does not test whether the TV
bound itself is attained.
No novelty is claimed for L3. Under the 9br0.1 rules the
uncertainty-type step earns no credit. The Pauli-specific content is L1–L2.

## Flat rows alone do not suffice

The prior note expected flat magnitudes, so the registration tested whether
L1 by itself carries the bound. On one qubit, pair the Z basis with the raw
POVM $\{\tfrac12|\pm x\rangle\langle\pm x|,\tfrac12|\pm y\rangle\langle\pm y|\}$.
It is rank one, flat and of trace $\frac12$, like a Pauli witness with
$b-t=1$. Here, though, $|{+x}\rangle$ and $|{+y}\rangle$ are neither parallel nor orthogonal.
A classical simulator ($Q=1$) chooses $P=X$ or $Y$ at random and measures
$(I+\tfrac34 sZ+\tfrac{\sqrt7}4s'P)/4$. For Z it reports $s$. For the raw
readout it reports the letter and $s'$. Its worst-case TV is
$\max(1/8,\,(1-\sqrt7/4)\sqrt2/4)=1/8<(1-2^{-1/2})/2$. Hence L1 with the
trace pattern cannot imply the theorem. This proof therefore uses L2,
which every Pauli witness satisfies.

## Exact checks

The checker builds each pivot from standard $2\times2$ matrices. That is
independent of the mask phase rule. It forms $\prod(I-iP_j)$ and the scaled
logical X readout, and computes every raw effect
$V^\dagger(|s,\hat x\rangle\langle s,\hat x|)V$ on the input columns in int64
Gaussian integers. The domain has $r=2$ and $k=0,1$. It covers all ordered
lists of 0, 1 or 2 pivots with distinct nonzero columns, all signs, Z masks
and logical letters, and every $D\le B$. That is 6650 lists, 32882 cases and
255180 raw effects. Every case passed all of these checks:

* scaled diagonal identically 1 on $B$ and zero effect off $B$;
* $F^2={\rm tr}(F)F$ and $\sum F=2^{b+k}I$;
* setting Z reads each input label once;
* the Gram matrix of effect vectors is 0 or of modulus $d$, nonzero exactly
  on equal labels $\Lambda$, with $d$ classes of size $2^{b-t}$.

Counts by $(k,b,t)$ are in the record. All $t<b$ cases are overcomplete
(26 232), and $t=0$ has 6 650. The domain includes every signed Y,
anticommuting pair and Z mask. Repeated columns are not pivots and act as
the identity. Unit tests check a hand-derived anticommuting example. Three
mutants are caught: dropping the commutation bits of $K$, dropping the
logical frame $H\beta$, and dropping a pivot rotation. The route control
gives worst-case TV 0.125 for Z and 0.11970 for the raw readout, both below
the target 0.14645.

A pre-record run took 9 s and 50 MB single-threaded. The record stores the
registered run's usage against 90 min, 2 cores and 3 GB.

## Scope

This is a delayed-choice interface statement. The compressor sees an
unknown input on $D$ times the logical space, and the setting arrives later.
It bounds neither memory for a known prefix nor an offline simulator, and it
makes no novelty claim. 9br0.1 found the compiler closely anticipated. This
review confirms only the narrower converse it isolated, with raw outputs.
Whether 9br0.3, 9br0.4, 9br0.5 or any manuscript should be released is a
separate scope decision.

Registration erratum, without effect on any check: its L1 sentence gives
$2^{-(b+k)/2}$ as the modulus of effect entries. That is the amplitude
modulus. Effect entries have modulus $2^{-(b+k)}$, which matches the
registered trace $2^{t-b}$ and the scaled checks.

## Replay

```sh
uv run python -m mathgraph.discovery.syndrome_memory.raw --verify
uv run python -m pytest -q tests/test_syndrome_memory_raw.py
```

--verify recomputes the record in scratch and compares every field outside
`run`, which holds host, Python and numpy versions, timing, RSS and checkout
revision.
