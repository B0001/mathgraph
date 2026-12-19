# What the stabilizer normal form gives for the two suffix settings

## KILL

**Manual decision for mathgraph-o731.** The proposed novelty of
[the raw readout, L1–L2](raw.md#statement) fails the
[composition test](raw-prior-prereg.md). A stabilizer circuit with all
outputs measured already gives a single basis measurement with independent
fair bits and an affine map to the original outcomes. Independent syndrome
flips make every reachable row flat. Together these give exactly the
claimed unbiased basis and multiplicities. Neither source needs to have
posed this experiment. This is a derivation from published ingredients,
not a finding that the precise experiment was previously published.

The proof in mathgraph-qe0c stands. This assessment concerns the construction
of the two measurements. It does not decide priority for the quantitative
memory inequality, show a lower bound for a known prefix, or lift the HOLD
on mathgraph-9br0.1. Keep 9br0.3, 9br0.4 and 9br0.5 blocked.

## Specialization to a circuit with no quantum output

Use binary vector spaces. At any cut of an ordered signed Hermitian Pauli
list on $r$ syndrome and $k$ logical wires, let $A,B$ be the prefix and suffix
syndrome flip spans. Write $D=A\cap B$, $t=\dim D$, $b=\dim B$,
$p=t+k$, $d=2^p$. Choose an isomorphism $J:\mathbb F_2^t\to D$.
The input embedding $E|a,l\rangle=|Ja,l\rangle$ adds $r-t$ zero wires
and extends $J$ to an invertible binary change of coordinates. The latter
uses CNOTs and swaps. This is a coordinate description for analysis. An
arbitrary hidden state can already be in the image of $E$.

All zero angles and Z readout give the computational basis labeled by
$(Ja,l)$. For the other setting, write $C$ for the matrix of the earliest
independent suffix flip columns, in order. Set all other angles to zero.
Apply $V=U_b\cdots U_1$, $U_j=(I-iP_j)/\sqrt2$, then Hadamards on the
logical wires, then measure every wire in Z. Equivalently the readout
before the Hadamards is $|s,\hat x\rangle$ with logical X label $x$.
[Dehaene and De Moor, §III, fifth and seventh examples and Eq. (4)](https://arxiv.org/pdf/quant-ph/0304125v1#page=3)
give both the coordinate change and the Pauli quarter turn. Taking an
inverse covers the opposite sign. Signed Y factors are allowed, and
composition requires no commutation. Their Theorems 5–6 give the more
general quadratic representation. Here there is no need to sum phases.

[Kliuchnikov, Beverland and Paetznick, Definition 2.3](https://arxiv.org/pdf/2309.08676v1#page=7)
allow exactly these operations, including destructive readout, with arbitrary
inputs. Their reference [20] is the Dehaene and De Moor paper above.
Apply [Figure 4.1 and Theorem 4.2](https://arxiv.org/pdf/2309.08676v1#page=21)
to the circuit **including** $E$, with $n_{in}=p$ and $n_{out}=0$.
Their inner-qubit count must be zero even when our logical count $k$ is
positive. The general form thus applies $L^\dagger$ to the input, measures
all $p$ bits $m$, and has $h$ independent fair bits $z$. Each reachable
raw outcome $v$ has effect
$$
v=v_0+M(z,m),\qquad F_v=2^{-h}L|m\rangle\langle m|L^\dagger .
$$
The distinction between two claims in that paper matters. Equivalence in
Definition 2.6 alone permits combining proportional maps. The additional
outcome assertion in Theorem 4.2, Definition 4.1 (full column rank) and
[Lemma 4.3](https://arxiv.org/pdf/2309.08676v1#page=22) identify individual
maps on the affine image. There is a bijection onto the *reachable*
strings. We never discard a random bit. The code deformation construction
in their Theorem 9.4 may involve corrections and is unnecessary here.

For a computational input $(Ja,l)$ a term in the expansion of $V$ indexed
by a subset $w$ changes the syndrome to $Ja+Cw$ and takes the logical
word to a single word up to phase. For $s\in B$ exactly one $w$ solves
$Cw=s+Ja$. For $s\notin B$ there is none. Logical X readout contributes
squared modulus $2^{-k}$ for every $x$. Thus the diagonal of $F_{s,x}$
is constant $2^{-(b+k)}$ on the input if $s\in B$, and zero otherwise.
There are $2^{b+k}=2^{p+h}$ reachable outcomes, so $h=b-t$.
Dividing the diagonal by $2^{-h}$ gives $1/d$. Each basis projector
occurs $2^{b-t}$ times, with weight $2^{t-b}$ each. The identities are
operator equalities, so they also determine the unnormalized reference
states for an entangled input. No basis change or grouping is added to
the physical suffix.

## Check by restriction and recovery of the triangular label

There is a short check independent of the general-form theorem. Pull the
commuting readout Paulis back through $V$, writing
$G_y=V^\dagger(Z^{y_s}\otimes X^{y_x})V$ for $y=(y_s,y_x)$.
With $n=r+k$ the joint spectral expansion gives
$$
F_v=2^{-n}\sum_y(-1)^{y\cdot v} E^\dagger G_y E .
$$
The input code is fixed by all $S_z=Z^z\otimes I$, $z\in D^\perp$.
A term anticommuting with any $S_z$ vanishes by inserting $S_z$ on both
sides. Every surviving $G_y$ preserves the code, hence its restriction
commutes with every other surviving restriction. All effects therefore
commute. Each nonzero effect has rank one because it compresses a rank-one
projector. Commuting rank-one effects have equal or orthogonal ranges.
Completeness and the trace $2^{t-b}$ computed above give precisely $d$
ranges with $2^{b-t}$ copies each. This also explains why the
[flat-only control](raw.md#flat-rows-alone-do-not-suffice) fails. Its
scaled X and Y projectors do not commute.

One can even identify the repetitions using just the transvection in
[Eq. (4) and its proof](https://arxiv.org/pdf/quant-ph/0304125v1#page=8).
Push $S_z$ forward through the pivots, ignoring overall Pauli signs. Let
$w_j$ indicate whether step $j$ multiplies the current Pauli by $P_j$.
The anticommutation test gives
$$
w_j=c_j^Tz+\sum_{i<j}[P_j,P_i]_{\rm sp}w_i,\qquad Kw=C^Tz,
$$
where the bracket is the binary anticommutation bit and $K$ has diagonal
ones and these bits below the diagonal. If $H$ collects logical Z masks,
the propagated stabilizer translates measured bits by $(Cw,Hw)$ up to
phase. It fixes the state, so outcomes related by this translation have
identical effects. Put $D'=C^{-1}(D)$ in pivot coordinates. The image
$C^T D^\perp$ equals $(D')^\perp$ by taking annihilators. Hence the shifts
have dimension $b-t$ since $K$ is invertible and $C$ injective. This
exhausts the multiplicity. For $s=C\beta$ the orbit is exactly labeled by
$$
\big(x+H\beta,\quad \mu\mapsto\mu^T K\beta\text{ on } D'\big).
$$
Indeed, equality of labels means the difference in $\beta$ is an allowed
$w$ and the difference in $x$ is $Hw$. This recovers the label of L2,
without attributing its notation to either paper. When $t=b$ the shifts
vanish. For $t=0$ only the logical label remains. For $b=0$ the empty
pivot product gives logical X directly, including the trivial $d=1$ case.

**Proper subspace check.** Take two syndrome wires, no logical wire,
$D=\langle e_1\rangle$ (wire 0 is least significant), $P_1=X_0$,
$P_2=Z_0X_1$. A prefix flip on wire 1 suffices. Here $K$ has a one below
the diagonal. The stabilizer $Z_0$ gives $w=(1,1)$, pairing 0 with 3 and
1 with 2. On input columns 0 and 2 the respective rows are $(1,-i)/2$
and $(-i,1)/2$, giving $(I+Y)/4$ and $(I-Y)/4$. The replay compares all
four effects with direct Gaussian integer matrices from the existing
oracle. A zero below the diagonal would predict the wrong pairing.

## Comparisons and audit record

[Bandyopadhyay et al., Theorem 3.2](https://arxiv.org/pdf/quant-ph/0103162v3#page=7)
start with a partition into a complete family of commuting classes.
We need just two bases and obtain their overlaps directly.
[Ioannou et al., Eq. (1) and Claim 1](https://arxiv.org/pdf/2202.12980v1#page=2)
model compression with a classical record and give a sufficient simulation
condition for noisy bases. That model helps distinguish storage before
the setting is revealed from finding the readouts themselves.

All [searches](raw-prior-queries.txt) and [source rows](raw-prior-matrix.tsv)
are dated 2026-12-19 UTC. Six distinct queries, including a repeated batch
after a result-format error, led to four inspected full works (selected
sections, including a local copy of 2202.12980). Search snippets were used
only for screening. No necessary source was inaccessible. PDF pages are
one-based. PyMuPDF warned about color spaces during extraction. Text and
page anchors were readable. Research stopped at 02:47:18 UTC on the
decisive composition. The decision and timing are manual records.
The oracle reported 32,882 cases and 255,180 effects. The host reported
50,020,352 bytes peak RSS for the oracle and 82,100,224 for the four-PDF
text extraction with PyMuPDF 2.2, measured separately with
`/usr/bin/time -l` (local logs in `.gc/artifacts/mathgraph-o731/`).
These are individual process observations, not a whole-session memory trace.

## Replay

Run from the repository root. The offline check reconstructs the record
in scratch. It checks provenance, the example and the recorded decision.
Reading and evaluating the reduction remain manual.

```sh
uv run python -m mathgraph.discovery.syndrome_memory.raw --verify
uv run python -m mathgraph.discovery.syndrome_memory.raw_prior --verify
uv run python -m pytest -q tests/test_syndrome_memory_raw_prior.py
```

With local PDFs named by the numeric part of each identifier, also run

```sh
uv run --offline --with pymupdf==2.2 python -m mathgraph.discovery.syndrome_memory.raw_prior --verify --pdf-dir .gc/artifacts/mathgraph-o731
```
