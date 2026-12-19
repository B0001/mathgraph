# Priority review for mathgraph-9br0.10

**KILL standalone priority for the qubit construction. HOLD priority of
the full converse and the spectral-set criterion.** This is a bounded
source review, with no independent referee sign-off. It leaves 9br0.1
and [the raw-normal-form finding](raw-prior.md) unchanged.

## Reduction and comparisons

1. The known two-basis parent already supplies the needed measurement.
   [Designolle et al., Eq. (11) and discussion of k=2](https://arxiv.org/pdf/1805.09609#page=3)
   give the maximal-eigenvalue construction. See also
   [Carmeli et al., Eqs. (5)–(8)](https://arxiv.org/pdf/1904.09451#page=4)
   and the [finite Fourier discrete cost example](https://arxiv.org/pdf/1604.00382#page=10).
   For two MUBs in dimension m the white-noise visibility is
   η=(1+1/(1+√m))/2, as also stated after
   [Ioannou et al., Claim 1](https://arxiv.org/pdf/2202.12980#page=2).
   The TV error on an eigenstate is (1−η)(1−1/m)=(1−1/√m)/2.
   Tensor the parent with identity storage on Q, m=d/Q. In each
   retained outcome block multiply that error by the block probability,
   then sum. The result holds for arbitrary inputs and uniform raw
   refinement preserves it. Thus the qubit upper bound after the
   coordinate reduction is a routine composition. With raw.md L3–4 in
   hand, the dyadic optimum follows. This does not assign external
   priority for L3 itself.
2. [Ballester, Wehner & Winter, Lemmas 5.1 and 6.5](https://arxiv.org/pdf/quant-ph/0608014#page=20)
   allow a record and bounded storage with basis information later.
   Perfect discrimination forces full dimension for these labels.
   The task scores ensembles and functions, whereas our demand is
   all-state TV. The cited rank and commutant test uses perfect success.
   [Bluhm et al., Thm 5.1](https://arxiv.org/pdf/1708.04898#page=7)
   allow arbitrary classical side information and show a positive
   stability radius for compression followed by a common decompression
   channel. A setting-specific POVM on memory need not factor this way.
3. The operational model for a pair of target POVMs is precisely
   [n-simulability, Eq. (1)](https://arxiv.org/pdf/2202.12980#page=2).
   Its Claim 1 gives a sufficient visibility 1−(d−Q)/(2(d−1)) for two
   bases, or TV (1−Q/d)/2, weaker at interior Q. Compare the classical
   communication distinction in [the bottleneck framework](https://arxiv.org/pdf/2608.25010#page=4).
   [Jones et al., Thms 1–2](https://arxiv.org/pdf/2207.04080#page=4)
   connect simulation to Schmidt-number steering. On maximally entangled
   input the assemblage consists of transposed effects divided by d.
   With the Walsh symmetry averaging in [tradeoff.md](tradeoff.md), the
   noisy-pair visibility problem is equivalent here, via
   ε=(1−η)(1−1/d), d>1. A noise restriction alone would not justify this.
4. [Designolle et al., Eq. (6)](https://arxiv.org/pdf/2007.02718#page=3)
   imply average match ≤(1+1/√d)√Q/(1+√Q), strictly looser for
   1<Q<d as computed in [raw.md L5](raw.md#l5-comparison-with-designolle-et-al-eq-6).
   [The many-setting extension](https://arxiv.org/pdf/2110.14435)
   targets additional settings. [Symmetric extensions, Eq. (7)](https://arxiv.org/pdf/2212.12544#page=3)
   provide a hierarchy for noisy MUB assemblages.
   [SDP relaxations, Fig. 2 and surrounding assumptions](https://arxiv.org/pdf/2410.02554#page=3)
   report finite visibility bounds, with projectivity constraints on
   the untrusted side in the displayed approach. [Conditional gradient,
   Eq. (37) and Fig. 2](https://arxiv.org/pdf/2612.22907#page=8)
   estimates visibility with specified trusted measurements, explicitly
   empirical beyond Schmidt number one. Neither a projective-only test
   nor a numerical threshold for an unspecified MUB pair establishes
   equality or exclusion for arbitrary decoders of the Walsh pair.
5. The combinatorial object is classical. See [Kadowaki, introduction
   and §2](https://arxiv.org/pdf/2610.24022) for binary spectral pairs,
   log-Hadamard rank and the order-12 precedent. No priority claimed
   for those facts. The remaining question of attribution concerns
   forcing such a pair from saturation with arbitrary quantum decoders
   and the explicit loss in its absence. No matching reduction identified
   in the sources checked. This is insufficient to assert novelty.

## Search log

Web search, 2026-12-18 local, 21 distinct queries (first repeated).
Fourteen relevant full-text sources consulted at the linked passages,
plus one excluded identifier. A mirror hit for binary dimension nine
pointed to 2611.03171, which returned an unrelated work on arXiv.
No result depends on that hit. Search rankings can change.

```text
approximate measurement compression mutually unbiased bases dimension classical memory error arxiv
bounded quantum memory guessing two mutually unbiased bases postmeasurement information optimal probability dimension
two MUBs n simulability Schmidt number steering sqrt bound tight measurement incompatibility arxiv
joint measurability conjugate observables mutually unbiased bases optimal approximation variation distance Carmeli
arxiv simulability high-dimensional quantum measurements MUBs Hadamard submatrix projective dimension
"high-dimensional steering" "Schmidt number" two measurements tight analytical bounds MUBs arxiv 2026
"n-simulability" mutually unbiased bases 2026 measurement compression dimension lower bounds
"quantum memory" "two mutually unbiased bases" guessing bounded storage tight upper bound probability dimension
"measurement compression" quantum dimension approximate simulation classical record incompatible measurements arxiv 2026
"Equivalence between simulability" arxiv
Walsh Hadamard submatrices spectral sets binary rank log Hadamard F2 Fuglede
"mutually unbiased bases" "Schmidt number" steering correlation upper bound bases recent arxiv two settings "guessing"
"quantum memory" approximate "post-measurement information" guessing probability dimension uncertainty two settings quantum compression
"measurement uncertainty" finite observables variation distance Fourier related optimal errors arxiv
"mutually unbiased bases" "simulability" Schmidt number 2026 white noise tight bounds arxiv steering inequalities
"spectral sets" F2 10 log Hadamard order 12 arxiv Ferguson Sothanaphan
site:arxiv.org "Fuglede" "Sothanaphan" binary ten dimensions failures 10
site:arxiv.org "two mutually unbiased bases" joint measurements Carmeli Heinosaari incompatibility noisy measurements arbitrary
"Robust genuine high-dimensional steering" arxiv
"high-dimensional steering" semidefinite programming hierarchy Schmidt number MUBs projective arxiv
"two mutually unbiased bases" "quantum memory" guessing probability uncertainty arxiv postmeasurement intermediate dimension novel
```
