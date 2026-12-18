# Measuring syndrome parities as soon as their flips end

**mathgraph-9br0.2 · constructive upper bound, proved below.** The
[registration](algebra-prereg.md) fixes the accompanying finite checks.
Their [record and combined verdict](../../results/syndrome-memory-algebra.json)
give the source revision, hashes and exact witnesses.

## Statement

Let $a=n-k$ with $n\ge k\ge0$. Prepare $a$ zeros and any $k$-qubit logical
input, encode by any Clifford $E$, apply $m\ge0$ ordered rotations
$U_j=\exp(-i\theta_jP_j)$ with real angles and signed Hermitian Pauli words,
decode by $E^\dagger$ and measure the first $a$ bits in Z. Use zero-based
indices with gate 0 first. Write
$$
K_s=(\langle s|\otimes I) E^\dagger U_{m-1}\cdots U_0 E (|0^a\rangle\otimes I).
$$
Column $j$ of $M$ contains the syndrome X/Y positions of $E^\dagger P_j E$.
All binary ranks and linear maps below are over $\mathbb F_2$. At cut $i$
after $i$ rotations set
$$
w_i=\operatorname{rank}M_{<i}+\operatorname{rank}M_{\ge i}
-\operatorname{rank}M,\qquad w=\max_{0\le i\le m}w_i.
$$
A dynamic circuit for this fixed list implements exactly
$$
\rho\longmapsto \sum_s |s\rangle\langle s|\otimes K_s\rho K_s^\dagger
$$
also tensored with the identity on any reference. It uses $k+w_i$ live
qubits at the cuts and at most $k+w+1$ even during a gate. A branch of
weight zero contributes the zero map. The circuit produces the classical
label and its conditional quantum state in one run. It need not produce a
coherent superposition of labels or tabulate their distribution. Neither
optimality nor physical fault tolerance follows from the construction.

## Finding the parities

Reduce $M$ from the left, swapping a remaining pivot row into place and
clearing below it. Track the same operations on the identity to obtain
$R$. The nonzero rows now have increasing first positions. Visit them
from bottom to top. Whenever the current last position duplicates one
already processed, add that processed row to the current one. Its later
start leaves the current first position intact and its matching last
position strictly decreases the current end. This terminates with distinct
last positions too. Every operation is invertible, even when some rows of
$RM$ vanish. For the dual matrix start at identity, swap the same rows,
and reverse the direction of each addition, since $(AR)^{-T}=A^{-T}R^{-T}$.

Give each nonzero row $q$ its inclusive interval $[f_q,l_q]$ from first
to last flip. In the prefix exactly the rows with $f_q<i$ survive and
their distinct leading positions make them independent. In the suffix
exactly those with $l_q\ge i$ survive and distinct trailing positions
give independence. Row operations preserve both ranks. Every nonzero
row occurs in at least one count, and subtracting the full rank therefore
counts precisely the rows with $f_q<i\le l_q$. These are the live rows.
Equivalently $w_i$ is the dimension of the intersection of the two
original column spans, by the dimension formula for their sum.
Any row basis needs at least this many straddling rows, since each
restricted rank is at most the number of surviving rows. This last
comparison concerns row bases only.

## Signs and labels

Insert $EE^\dagger$ between gates to decode each generator separately
without changing the order. A signed Clifford tableau suffices. For
example, multiply the images under $E^\dagger(\cdot)E$ of the X factors
and then of the Z factors, carrying the initial phase. In the raw convention
$i^pX^xZ^z$ multiplication by $i^dX^uZ^v$ adds $d+2z^Tu$ to $p$ modulo
four and XORs the two mask pairs. A Hermitian word has
$p=h(x,z)+2b\bmod4$ with $h(x,z)$ the **integer** number of Y factors
and sign $(-1)^b$. This also explains how to propagate the signs through
a supplied Clifford gate circuit by updating generator images.

Conjugate every decoded gate by $T_R|s\rangle=|Rs\rangle$ on syndrome
bits only. It fixes the initial zeros. Write $D=R\oplus I_k$.
A shift by $x$ becomes a shift by $Dx$, and the character
$(-1)^{z^Ts}$ on a full basis word becomes the character of $D^{-T}z$.
Thus for $x'=Dx$, $z'=D^{-T}z$ the sign of the new canonical Pauli is
$$
(-1)^{b+(h(x,z)-h(x',z'))/2}.
$$
The difference is even by binary dot-product invariance. Dropping a
difference of two changes the sign. The final transformed outcome $t$
corresponds to $s=R^{-1}t$, with **all** zero rows included in $t$.
The transformation is a virtual change of basis requiring no physical
encoding or parity network on the original $a$ wires.

## Branch induction

At cut $i$ partition the rows into completed $C$ ($l_q<i$), live $L$,
and unstarted $F$ ($f_q\ge i$ plus all zero rows). Let $V_i$ be the
full transformed prefix applied to the zero-ancilla embedding. Regard
it as a linear map from the logical input. Grouping wires by name, write
$$
V_i=\sum_{c\in\{0,1\}^C}|c\rangle_C |0\rangle_F\otimes B_{i,c},
$$
where $B_{i,c}$ maps into live and logical wires. The zeros follow because
no earlier generator flips any of $F$. We maintain on record $c$ the
subnormalized map $B_{i,c}\rho B_{i,c}^\dagger$. At cut zero the sole
coefficient is the identity.

At gate $i$ allocate the row starting now, if any, as a fresh zero.
No completed row or remaining unstarted row carries X or Y in this gate.
On $|c\rangle$ and the remaining zeros the transformed generator restricts
to its live, newly allocated and logical factors, with its computed sign
multiplied by
$$
(-1)^{\sum_{q\in C}z'_{iq}c_q}.
$$
Exponentiation respects this invariant subspace. Apply that signed
rotation to the coefficient with the fresh zero appended. If a row ends
now, contract the resulting coefficient with $\langle d|$ on that row,
record $d$ and reset the wire. Otherwise leave the coefficient intact.
These are exactly the coefficients $B_{i+1,(c,d)}$ in the next expansion,
with the empty record extension when there is no death. Measurement in
the dynamic circuit applies the same contraction on the ket and its
adjoint on the bra. Reset of the known basis state cannot disturb the
other wires. This proves the induction without normalizing any branch.
Coherences between different completed records never contribute to the
same final label, since completed rows can only supply diagonal phases.

At $i=m$ there are no live rows. Adjoin zeros for the zero rows and
invert $R$. Each reachable coefficient equals $K_s$ and words requiring
a nonzero zero-row bit have $K_s=0$. A purely scalar restricted rotation
can be kept in the proof or omitted in the circuit, since its phase cancels
in that branch's CP map. The argument works unchanged with every operator
tensored by an identity. It uses no commutations between logical gates.
In particular a zero column may still act on logical qubits, or apply Z
to live rows whose amplitudes will later interfere. Even a tail after the
last flip can require the recorded bits.

## Resources and boundary cases

Distinct starts permit one birth per gate. Allocate before the rotation
and retire afterwards, also for distinct rows starting and ending together
or a single row with $f_q=l_q$. Hence peak occupancy is bounded by
$k+w_i+1$ at gate $i$. At most rank $M$ measurements and as many resets
are needed. A weight-$d>0$ restricted word is diagonalized by local
Cliffords (for Y apply $S^\dagger$ then H), then compute parity by
$d-1$ CX into one supported wire, rotate by $R_z(2\theta_i)$ with the
chosen sign, and undo the CX and basis changes. This uses no additional
workspace on all-to-all connectivity. Weight zero costs no gates. Thus
at most $m$ native rotations and $2m(k+w)$ CX suffice.

The controller can store $a$ record bits, the inverse map, per-gate masks
and signs, and a wire assignment. Precompute using polynomial space and
time in $n,m$ and the Clifford description length. For example elimination
uses at most $O(am)$ row additions in each sweep on rows of length
$O(a+m)$, and the transformed masks cost $O(m(n+a^2))$ bit operations
given the decoded list. Angles are carried symbolically with doubling and
sign selection. The measurement dependence is linear over the binary
field up to fixed signs, with at most $O(ma+a^2)$ classical XORs including
output conversion. This controller storage is separate from coherent
memory. The temporary wire can be reused after a reset.

For rank zero all syndromes stay zero, so $k$ wires suffice. With $a=0$
only the logical circuit remains. With $k=0$ the coefficients at the
end are scalars giving the syndrome law. With $m=0$ the sole cut has
width zero and the label is zero with the identity logical map. The
empty register obeys the same formulas.

## Independent masks

If the nonzero syndrome columns are independent, every cut has width
zero. Each such column has one singleton row in the reduced basis.
Equivalently expand each nonzero-flip rotation as a stay $\cos\theta_j I$
and a hop $-i\sin\theta_j P_j$. Distinct hop patterns give distinct
syndromes. On any one pattern the remaining logical factors, including
the intervening zero-flip rotations restricted to that prefix, are unitary
up to the scalar stay and hop factors. Its probability on a normalized
input is therefore the product of $\cos^2\theta_j$ for stays and
$\sin^2\theta_j$ for hops over nonzero columns. Signs can still affect
the conditional logical state through controlled rotations.

For a fixed computational input and measurement of **all** decoded wires
one can instead use the full flip columns and the same injectivity
argument, even if their syndrome projections are dependent. Each endpoint
has at most one history, hence its squared amplitude is the cascade
weight. This recovers the Pauli case of
[mathgraph-cerf](../../sqdrift/SqDriftFormal/Stochastic/Cascade.lean)
and [T3](../mathgraph-ks6i-theorem.md). Full-mask independence alone
does not justify measuring the unknown logical input.

## Hand checks and replay

Use the registration's qubit order and omit $1/\sqrt2$ per quarter-pi
gate. The evaluator retains scalar phases here.

* **A.** X sends zero to $(1,-i)$, Z gives $(1-i,1-i)$, and $I+iY$
  gives $(2-2i,0)$. The last gate $-iX$ gives $(0,-2-2i)$.
* **B.** XI gives the logical blocks $I,-iI$ and the syndrome retires.
  ZX then acts as $I-iX$ or $I+iX$. Multiplication on the left by
  $I+iX$ from the negative IX gives $2I,2X$. IZ gives
  $2(I-iZ),2(I-iZ)X$. Ignoring retirement's sign replaces the second
  block by $-2i(I-iZ)$. Both versions report fair syndromes, but on
  logical zero the second branch should output one.
* **C.** YY on zero creates $|00\rangle+i|11\rangle$ in the scaled
  convention. XX commutes with IX, so apply $I-iXX$ before $I-iIX$ to
  obtain $2|00\rangle-2i|01\rangle$ (wire zero written first). In the
  reduction $R(s_0,s_1)=(s_0,s_0+s_1)$, YY becomes $-XZ$ and XX becomes
  XI. Losing the minus replaces cancellation by constructive interference.

Run from the project root

~~~sh
uv run python -m mathgraph.discovery.syndrome_memory.algebra --verify
uv run python -m pytest -q tests/test_syndrome_memory_algebra.py
~~~

Use the registered record command only for initial generation. Each
shape's triples give maximum cut width, peak syndrome occupancy and
multiplicity. The three scaled blocks use [real, imaginary] pairs.
These checks cover finite algebra and the named examples. Testing an
emitted circuit against an independent physical interpreter belongs to
mathgraph-9br0.4.
