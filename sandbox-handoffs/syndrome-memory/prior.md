# Can existing methods already compress a coherent syndrome round?

## HOLD

The strongest reason to pause is the compiler. A minimal-span parity schedule
from distance computation combines directly with early measurement and classical
control. The combination gives a credible route to the proposed space bound
even with a reference. The search did not identify a source giving the entire
package, including the prescribed delayed-angle experiment. The memory
argument depends on which measurements the *actual suffix* can realize.
The torus proposal has close planar precedents.

This is the bounded manual assessment for mathgraph-9br0.1. It establishes
neither priority nor an impossibility result. The [decision rule](prior-prereg.md)
puts an anticipated pillar on HOLD. No benchmark or dependent research is
released. The narrower question is [the raw readout below](#raw-readout)
in mathgraph-qe0c.

## Scope and provenance

On 2026-12-18 UTC the audit used [36 distinct queries](prior-queries.txt)
in order and 44 works including the local theorem. The [matrix](prior-matrix.tsv)
gives the versioned URL, PDF digest, page count, one-based anchor page, text
anchor, relevant section and manual comparison for each of the 43 external
works, including false hits. The date applies to every query and row. I means
a relevant ingredient or comparison, and a dash means no applicable ingredient
identified. No row claims a whole-package reduction. Numbers below refer to
those versions. The 20 seeds include the author's manuscript for Kashyap's
DOI. The audit used selected sections of full texts, with abstracts sufficient
to reject unrelated hits. It did not compare every publisher revision. The
IEEE reprint 2007.09963 lacks a version stamp, so v2 comes from the arXiv
submission history. One malformed concatenation of two identifiers returned
an error page. Both papers were obtained separately.

The protocol was committed at 3512647 before lookup. The host session
recorded the query log and matrix by 01:59:41, filed mathgraph-qe0c at
02:00:23, checked the 43 PDFs at 02:01:19 and reported HOLD at 02:01:28.
The session stopped at 02:01:58 before delivering the write-up or JSON.
The decision and the limits in the original protocol stand. This report and
the replay record were assembled **after** the 03:32 cutoff from the saved
material at 60e0dae. No searches, works or scored experiments were added.
The time and RSS limits describe the audit budget. No measured peak RSS for
that interrupted session survives. The replay checks the files, not the
original session's resource usage or the human judgment.

## A. The compiler is closely anticipated by composition

[Kashyap, §2](https://arxiv.org/pdf/0705.1384v1#page=4) gives the
connectivity parameter. [Duursma, Lemmas 2.1–2.2](https://arxiv.org/pdf/1509.08376v1#page=6)
gives the distinct endpoints of minimal spans, citing Kschischang and
Sorokine [15]. [Stylianou et al.](https://arxiv.org/pdf/2410.07897v1)
trace the stabilizer case to Ollivier and Tillich [29]. Physical positions
in a decoding trellis need not be the ordered gates of this problem.
The closer match is [B. Cheng, Guo and Pan, Supplement §3.1](https://arxiv.org/pdf/2611.08247v1#page=24).
They track the intersection of the prefix image and a translated suffix
image, keep active check parities, and test completed rows against a target.

Here is the composition test. Decode each signed axis first. For the binary
syndrome flip matrix M choose invertible row operations R giving minimal
spans and zero rows. At cut i, distinct starts give the prefix rank by
counting rows already started, and distinct ends give the suffix rank by
counting rows still needed. Their overlap has size
`w_i = rank(prefix) + rank(suffix) − rank(M)`. At most one row starts at
the next gate, including a possible singleton. No reordering is required.

Implement the coordinate change symbolically. The map on syndrome labels
is `s ↦ R s`, fixes zero and sends the X and Z parts to `R x` and
`R⁻ᵀ z`. Track the Hermitian sign under Clifford conjugation, including
the change in the number of Y factors. Before a row starts, Z acts on zero.
After it ends every remaining axis has only I or Z there. Measure the row
in Z and substitute the recorded eigenvalue in later rotation signs.
Retain the outcome in place of the distance algorithm's rejection test.
Invert R on the complete record, including zero rows. The measurement
projectors commute with the entire suffix, so each fixed branch acts as
before on the logical register tensored with an arbitrary reference. This
accounts for k logical wires, w_i live checks, one possible fresh wire and
at most one Pauli rotation per gate with polynomial binary bookkeeping.

The quantum steps have close precedents. [Rovara et al., §IV](https://arxiv.org/pdf/2511.22712v2#page=3)
extend the reorder/reset setting of DeCross et al. [10] with measurement
and classical substitution. [Clifft, pp. 9–10](https://arxiv.org/pdf/2604.27058v2#page=10)
pulls commuting readouts earlier. MASQ discusses Clifft and SymFT [12–13].
[Huang et al., Supplement S2](https://arxiv.org/pdf/2611.24044v1#page=12)
handle activation, release and readout in a Clifford frame. A classical
simulator alone gives no physical branch-channel guarantee. The short
bridge above is why the joint argument carries little novelty weight.

The local [path-mask theorem, T1–T5](../../paper/sections/theorem.tex#L69)
is an A ingredient only. For a fixed input determinant it expands amplitudes,
bounds support and relates endpoint probabilities to a cascade. Nullity zero
removes path collisions. A probability law cannot in general recover the
conditional logical coherences of an unknown input. T5 concerns the cascade.

## B. The missing step is a restriction on the available measurements

[Houshmand et al., Theorem 4](https://arxiv.org/pdf/1105.0649v4#page=5)
price prescribed independent memory Paulis by the matrix size minus half
its commutation rank. The later 1209.0082 cites that work [3].
The longest paths in 1004.5179 and 1009.2242 price encoder schedules.
These constraints need not hold for an arbitrary instrument with free
classical storage. [Bisio et al., Proposition 3](https://arxiv.org/pdf/1112.3853v1#page=5)
allow classical branching but require a rank-constrained decomposition
of the strategy. Jenčová [5] cites that result without evaluating this game.

Let D be the intersection at a cut, d = 2^(k + dim D), and Q = 2^q the
entire retained quantum dimension. The encoder receives arbitrary hidden
input on D times the logical space before learning the setting, with no
later input or shared entanglement. Suppose the two suffixes give two
mutually unbiased projective readouts after allowed postprocessing.
Then [Ballester et al., Lemma 5.1](https://arxiv.org/pdf/quant-ph/0608014v2#page=20)
already obstruct perfect compression. Apply it to the corresponding two
ensembles of basis states. A transcript effect must commute with both
families of projectors and have rank at most Q. A matrix diagonal in the
first basis with a full-support eigenvector from the second must be scalar.
A nonzero effect therefore forces Q ≥ d. This says nothing about storing
a particular known prefix.

For the robust comparison, Jones et al. [3–4] link the steering and
measurement-simulability literature. With a maximally entangled test
input the retained system and reference have Schmidt number at most Q
even when mixed over classical records. For two unbiased bases,
[Designolle et al., Eq. 6](https://arxiv.org/pdf/2007.02718v2#page=3)
bounds the average matching probability by
`(1 + 1/√d) √Q / (1 + √Q)`. This follows by combining the two sides
of that equation and dividing the correlation sum by two. It equals one
at Q = d. For 1 < Q < d it exceeds the proposed `(1 + √(Q/d))/2` by
`(√Q − 1)(1 − √(Q/d)) / (2(1 + √Q))`. Thus that comparison alone
does not furnish the target error. Neither the generic uncertainty
inequality nor a sufficient noisy-measurement simulation selects the
required Pauli pivots.

### Raw readout

The narrower claim in mathgraph-qe0c keeps the original axes in order.
Choose all suffix angles zero and read logical Z, or choose π/4 only at
independent suffix pivots and read logical X. Retain every syndrome and
logical bit. With independent flips, a fixed input label and reachable
output label specify a unique pivot subset. Its logical action is Pauli,
so the X readout suggests flat magnitudes even when ordering changes
phases. For a proper D the second readout can have more outcomes than d.
One must check the effects and the guessing argument with those raw
outcomes, arbitrary classical transcripts and no logical correction or
grouping. The proposed worst-case total variation lower bound is
`(1 − √(Q/d))/2`. This is a question for independent verification.
No claim of a robust converse is made here.

## C. The strip and the mixed noise each have precedents

[Z. Cheng et al., §V and Fig. 6](https://arxiv.org/pdf/2412.04414v2#page=10)
combine staircase encoding and decoding with on-site noise and a 3d-qubit
strip on an open surface code. They retain a logical output. Their [64–67]
give the holographic context and Bejan et al. [68] compare to their model.
Their [87], [Bao and Anand, Supplement IV](https://arxiv.org/pdf/2411.05785v2#page=16),
already uses coherent X and horizontal XX, a row sweep and measurement
of the remaining wires for sampling. Together these make a linear-width
sweep plausible. They leave the two winding labels, periodic seam and
both pair directions to be accounted for in one branch-preserving circuit.

The proposed comparison counts two logical wires and up to five rows
(y, y+1, y+2, 0, 1 modulo L) for the two endpoints and wraparound.
Four terms per vertex and at most two endpoints plus two winding bits
suggest at most six CX per rotation by computing and uncomputing parity.
The targets are 5L+2 peak wires, 4L² rotations, 24L² CX and L² readouts.
These are proposed bounds. They require a phase-consistent decoder and
a verified schedule. For the separate order lower bound, deleting the
pair columns leaves the single-edge incidence matroid. Kashyap Lemma 2.1
transfers a lower bound from that minor. A grid-width argument is still
needed, and would concern linear trellises only.

[Darmawan et al., Theorem 1 and Eq. 42](https://arxiv.org/pdf/2609.40279v1#page=12)
concern pointwise relative error for classical sampling on odd rotated
planar codes prepared in logical zero, with programmable discrete Z and ZZ
angles. That hardness implication cannot be transferred to this toric
quantum instrument by interchanging X and Z. The sign and decoder controls
in the matrix likewise give no toric gate count.

## Replay

From the repository root run

```sh
uv run python -m mathgraph.discovery.syndrome_memory.prior --verify
uv run python -m pytest -q tests/test_syndrome_memory_prior.py
```

The verifier rebuilds the record in scratch, checks seed coverage, budgets,
locator structure, local theorem lines and file hashes, and compares the
whole JSON. For the stronger offline check use the saved PDFs named by
numeric identifier without version, e.g. 0512041.pdf for quant-ph/0512041.
The PDFs are local acquisition artifacts, excluded from Git.

```sh
uv run --offline --with pymupdf==2.2 python -m mathgraph.discovery.syndrome_memory.prior --verify --pdf-dir .gc/artifacts/mathgraph-9br0.1/prior
```

This also checks PDF bytes, page counts, available version stamps and
normalized page anchors. Section interpretation and every assessment in
the matrix remain manual.
