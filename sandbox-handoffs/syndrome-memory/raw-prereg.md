# Raw two-setting suffix readout · mathgraph-qe0c

Frozen before any check on 2026-12-18 UTC. Base revision
`1cd93afe0b50db6f985d1815f82cd6b91d3b5a3a`. Host only, claimed 11:37:28 UTC,
hard stop 13:07:28 UTC (90 min) or at a verified witness. At most two cores
and 3 GB RSS, single-threaded linear algebra. No literature budget: only the
two local PDFs below are read. No benchmark, and no release of the 9br0.3,
9br0.4 or 9br0.5 gates.

## Locked inputs (SHA256)

    8e48070d66ae2d010d17f342e33ea3d5745f2a7f4c187c0699bdd42c140602b1  bead mathgraph-qe0c
    4a2701d79ac435de094737abf10d2b37e8de2e4dd5efc37526be3c58abec4cfc  sandbox-handoffs/syndrome-memory/prior.md
    8b4d554fb730c02db89d56d8f92a873508c95627c855891f1c84a2a46299fd26  sandbox-handoffs/syndrome-memory/algebra.md
    29b2b3a6fd8f23fe3dbe98e507046976b1e4d49efb9aa6738733ab7ef340c848  arXiv 2007.02718v2 (Designolle et al.)
    ef00147949151a9b61bcd0efa1df83c59e6b36399dcedbe36e343d87a2de73c8  arXiv quant-ph/0608014v2 (Ballester et al.)

The bead hash covers the UTF-8 output of print(description, notes, sep=newline)
from bd show --json, as in prior-prereg.md. The PDFs are the 9br0.1
acquisition copies in .gc/artifacts/mathgraph-9br0.1/prior/.

## Assertion

Work in the decoded frame: r syndrome wires starting in Z, k logical wires,
ordered signed Hermitian Paulis P_j = ε_j i^{#Y} X^{x_j} Z^{z_j}. At a cut let
A and B be the prefix and suffix spans of syndrome flip columns,
D = A ∩ B, t = dim D, d = 2^{k+t}. Pivots are the earliest suffix gates whose
columns are independent and span B, in original order, b = dim B.

The input is an arbitrary state on span{|u⟩ : u ∈ D} ⊗ (C²)^{⊗k}, possibly
entangled with a reference. Setting Z applies no suffix rotation, then
reads every syndrome bit and every logical bit in Z. Setting X applies
exp(−iπ/4 P) at each pivot in order, all other angles zero, then reads every
syndrome bit in Z and every logical bit in X. Both outputs are the raw bit
strings, with no correction or grouping applied. A compressor acts on the input
before the setting is chosen. It keeps an arbitrary classical record and a
quantum system of dimension at most Q. It has no further input access and no
shared quantum resource. A decoder sees the setting, the record and the quantum
system. The assertion is that, for Q < d, the maximum over inputs and both
settings of the total variation distance between the true and decoded raw
output distributions is at least (1 − √(Q/d))/2. This is a delayed-choice
interface statement. It gives no lower bound for a known prefix.

## Proof plan

L1. Raw effects. A fixed input label u and an output label s ∈ B determine a
unique pivot subset, because the pivot columns are independent. Each setting X
outcome (s, x) has a rank-one effect on the input space whose entries all have
modulus 2^{−(b+k)/2} for s ∈ B, so the diagonal is flat with trace 2^{t−b}.
The effect is zero for s ∉ B. Setting Z restricted to the input is the
computational basis measurement, and labels outside D have zero effect.

L2. Classes. In pivot coordinates s = Σβ_i c_i and u = Σμ_i c_i. The inner
product of two setting X effect vectors is a sum over μ ∈ D' of a single
character. Its kernel is y = x + Σβ_i h_i together with Kβ restricted to D',
where h_i is the logical Z part of pivot i and K is unit lower triangular
with K_ij equal to the commutation bit of P_i and P_j for i > j. Hence any two
raw effects are parallel or orthogonal. There are exactly d classes of 2^{b−t}
outcomes each. Their unit vectors form an orthonormal basis mutually unbiased
to the computational basis. A raw outcome is that basis outcome followed by an
input-independent uniform label within its class.

L3. Reference game. Feed half of a maximally entangled state and read the
reference in the conjugate setting basis, the Z labels or the classes. For
each classical record c let E_c and F_c be the correlation effects built from
reference projectors and the decoder POVM, coarse-grained to classes for X.
Show ‖E_c + F_c‖ ≤ 1 + ‖√E_c √F_c‖ ≤ 1 + √tr(E_c F_c) and
tr(E_c F_c) = Q/d by unbiasedness. Average over records.

L4. TV. The steered inputs give deterministic Z outputs and uniform raw
outputs on one class for X. The event "same label or same class" bounds each
TV from below. The worst case is at least the average, at least
(1 − √(Q/d))/2. Show that Q ≥ d is necessary for zero error, and relate that
to Ballester et al. Lemma 5.1 on the class ensembles. Raw labels within a class
are not orthogonal, so that lemma does not apply to them directly.

L5. Comparison. Show why Designolle et al. Eq. 6 holds for arbitrary
measurements on the memory side. Derive its average matching bound
(1 + 1/√d)√Q/(1 + √Q) and compare it with (1 + √(Q/d))/2.

## Exact checks

Domain. r = 2 and k = 0, 1. Ordered lists of b = 0, 1, 2 pivots with distinct
nonzero syndrome columns, which are automatically independent. Each pivot has a
sign ±1, a syndrome Z mask in {0,1}² and, for k = 1, a logical letter
I, X, Z or Y. Every subspace D of B is included. That gives
409 + 6241 = 6650 lists and 1969 + 30913 = 32882 cases.

For each case build each pivot as a Kronecker product of the standard 2×2
matrices I, X, Y, Z, which is independent of the mask phase rule. Form
Π(I − iP) and the scaled logical X readout Σ(−1)^{x·l}|l⟩. Then compute every
setting X effect V†(|s,x̂⟩⟨s,x̂|)V on the input columns. Use int64
Gaussian-integer pairs after removing the common scale 2^{(b+k)/2}. Compare:

* scaled diagonal identically 1 for s ∈ B and the zero matrix for s ∉ B,
  so trace d, true trace 2^{t−b};
* F² = tr(F)F (rank at most one) and Σ F = 2^{b+k} I;
* setting Z: each input label is read by exactly one raw outcome and
  labels outside D by none;
* the Gram matrix of effect vectors is zero or of modulus d, and is nonzero
  exactly when the L2 labels agree, with d classes of size 2^{b−t}.

Route control. On one qubit, pair the Z basis with the flat, rank-one,
trace-½ POVM {½|±x⟩⟨±x|, ½|±y⟩⟨±y|}. A classical simulator (Q = 1) uses the
joint measurements (I + ¾sZ + (√7/4)s'P)/4 with P = X or Y at probability ½,
recording the letter. Predicted worst-case TV over all input states is
max(1/8, (1 − √7/4)√2/4) = 1/8 < (1 − 1/√2)/2. This shows that flat rank-one
raw effects alone do not imply the assertion, so the proof must use L2. It does
not decide the Pauli assertion.

## Decision rule

PASS only with the universal proof L1–L5 written in raw.md and every exact
check satisfied. KILL the corresponding assertion if any case shows a
non-flat diagonal, a wrong trace or a nonzero effect off B. Save the exact
list, D and the first discrepant effect. Also KILL on an exact simulator
violating the bound for a Pauli witness. A failure of only L2's labels or
classes leaves the flat-row claim standing but voids this proof route. That
outcome is INCONCLUSIVE unless a violating strategy is exhibited. Missing proof
steps, numerical ambiguity or the cap are INCONCLUSIVE. Revise rules or
budget only through a linked bead.

## Outputs and replay

Proof and verdict in sandbox-handoffs/syndrome-memory/raw.md. Provenance,
hashes, counts and any witness in results/syndrome-memory-raw.json.
Implementation mathgraph/discovery/syndrome_memory/raw.py and
tests/test_syndrome_memory_raw.py. From the repository root:

```sh
uv run python -m mathgraph.discovery.syndrome_memory.raw --record
uv run python -m mathgraph.discovery.syndrome_memory.raw --verify
uv run python -m pytest -q tests/test_syndrome_memory_raw.py
```

--verify recomputes in scratch and compares every field except host, timing,
RSS and checkout revision, and checks resource limits on both runs.
