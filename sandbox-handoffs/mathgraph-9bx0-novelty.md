# Novelty and hardware parameters for sign-blind SqDRIFT sampling (mathgraph-9bx0)

Verdict: **proceed**. Prior work anticipates none of the paper's claims in
full. Three neighbouring results must be cited and positioned against.

Search date: 2026-12-12. The search used WebSearch and curl fetches of arXiv
HTML and abstract pages. Citing papers came from the Semantic Scholar API
(33 listed) plus five that it misses. The query list is in the appendix.
- "Read" means the cited passage was located in the fetched full text.
- "Abstract" means only the abstract was read.
- Quotes marked "verified" were re-fetched and string-matched on the host by
  the main session.

## Claims tested

- C1, path-mask theorem (mathgraph-ks6i). Products of single-mask rotations
  have the following properties:
  - The support is at most 2^rank(M).
  - Interference occurs only along GF(2) dependencies.
  - With independent masks, the law equals a classical cascade that is blind
    to signs and diagonal terms.
  - There is an exact 2^ν rejection sampler.
- C2: SqDRIFT hardware circuits are exactly classically samplable, nearly
  sign-blind, and close in TV to the samples of a sign-scrambled Hamiltonian.
- C3: averaging over random rotation directions gives the cascade exactly, at
  any depth.

## Verdicts

**C1: partially anticipated.** No source gives the exact cascade law for
state-dependent fermionic hops, sign or diagonal blindness, or the 2^ν·C
rejection sampler.
- Liu & Clark, PRR 8, 023116 (2026), arXiv:2412.17209 (read, verified):
  "the bond-dimension is exponential in the null space of a GF(2) matrix
  induced by a tableau of the twisted Pauli strings".
  - Their GF(2) matrix maps {I,Z}→0 and {X,Y}→1, which is our mask matrix,
    used as a cost parameter for Clifford+T CAMPS.
  - The paper must credit GF(2) nullity as a known complexity parameter.
  - Our contribution is the measurement law, which is exact and sign-blind,
    for excitation generators.
- Kardashin et al., arXiv:2611.35955, §V.2 (read, verified): "each
  excitation can at most double the number of bit strings, one can sample no
  more than BR2^K bit strings using SqDRIFT".
  - The authors call this an "extremely rough upper bound".
  - Our T2 refines it to 2^rank(M).
- Stahlke, PRA 90, 022302 (2014), arXiv:1305.2186 (abstract and passages):
  circuits with low interference can be simulated with Markov chains.
  - This is conceptual background for "interference only along dependencies".

**C2: partially anticipated, for the support bound and classical emulation
only.** No source claims that SqDRIFT is exactly classically samplable. No
source mentions sign-blindness, compares against a sign-scrambled
Hamiltonian, or links Brillouin's theorem to qDRIFT, SQD or QSCI. "Brillouin"
has zero hits in SqDRIFT v3, TE-QSCI and HSB-QSCI.
- Kardashin et al. (above) state the BR2^K bound for SqDRIFT itself.
- Barison et al., arXiv:2611.18071, emulate SqDRIFT classically with a
  tensor-network simulator. They make no simulability claim.
- Kirby et al., arXiv:2603.03496: "SKQD converges at modest Krylov dimension
  such that the circuits remain classically simulable". This concerns
  Trotter-based SKQD, not qDRIFT.
- SqDRIFT v3 itself (Piccinelli, Baiardi, Barison, …, Mezzacapo, Tavernelli;
  arXiv:2508.02578v3), verified in the local text:
  - Section IV and Appendix C: "at 5 excitations the sampling is nearly uniform
    over a limited set of reachable determinants (flat band)".
  - The same passage continues: "at 50 excitations the qDRIFT concentration
    effect re-weights the counts toward the true importance ordering".
  - The paper concludes: "the benefit of SqDRIFT relative to direct
    ground-state sampling originates from the reduced peakedness of the sampled
    distribution".
  - **These are mechanism claims that a sign-blind classical cascade can
    falsify.** If the cascade reproduces the Fig. 7 re-weighting, it is not a
    coherent quantum effect. The study bead mathgraph-1qqh carries a
    descriptive arm matched to Fig. 7 for this test.
- Classical-sampling critiques of SQD and QSCI. These cover different
  circuits and are cited as context:
  - Reinholdt et al., JCTC 21, 6811 (2025), arXiv:2501.07231 (abstract).
  - van Rossum et al., arXiv:2608.11569 (abstract): "classical uniform random
    sampling can reproduce SQD benchmarks".
  - The review arXiv:2608.05314v2: "the dequantization proofs are for
    single-layer LUCJ".

**C3: partially anticipated, as the standard twirling identity for Pauli
generators.** No source states it for qDRIFT or SqDRIFT ensembles or for
excitation generators.
- Wallman & Emerson, PRA 94, 052325 (2016), arXiv:1512.01098 (abstract):
  randomized compiling.
- Virmani, Huelga & Plenio, PRA 71, 042328 (2005), arXiv:quant-ph/0408076
  (abstract): randomization can make gate sets classically simulable.
- Haghshenas et al., Nature 653, 56 (2026), arXiv:2503.20870: ±θ gate
  randomization that twirls noise only.
- TE-PAI, arXiv:2410.16850, is not a precedent: its signed weights restore
  exact evolution.
- Present C3 as a remark that follows from the twirling identity, not as a
  headline result.

## Wording requirements for the manuscript

- The cascade hop probability is |o|² sin²(θr)/r². It equals sin²θ only for
  tripotent, purely off-diagonal blocks. The external search reproduced this
  for the generator X+Z: flip probability 0.211 at θ = 0.5, against
  sin²θ = 0.230. This matches the mathgraph-ks6i block formula.
- T6 needs purely off-diagonal blocks and the moment condition at each block's
  scale. That is the correction made in mathgraph-ks6i.
- Matchgate simulability must be acknowledged: circuits of one-body Givens
  rotations alone are classical at any depth. See Terhal & DiVincenzo, PRA
  65, 032325 (2002), and Jozsa & Miyake, Proc. R. Soc. A 464, 3089 (2008).
  The novelty lies in circuits that contain two-body excitations.

## Hardware parameters and the SqDRIFT term partition

The complete table is in results/mathgraph-9bx0.json. Each item below is
either quoted from SqDRIFT v3 or marked as an inference.

- **Angle.** λ = Σ|c_i| over all terms (Eq. 7). Each rotation is λt/N.
  Rejection keeps this step. t = 1 and k ∈ {1,2,3}.
- **Partition (text).**
  - Section II.D maps each Eq. 25 string to an h_i.
  - Section III.A groups strings by "identical support". The text does not
    say whether direct and exchange strings are merged, or how Hermitian
    pairs are formed.
- **Diagonal terms (text).** They are sampled. Number operators are
  disregarded only for layout (Section III.B).
- **Effective-excitation rule (text, Section IV.B.2).**
  - Each particle–hole rail must have one creatable and one annihilable
    endpoint.
  - Touched orbitals join both sets, and the sets start from HF.
  - Rail pairing, spectator rails and diagonal terms are not specified. The
    literal reading rejects active spectator hops n_r a†a until r has been
    touched.
- **Runs.**

  | Run | Backend | N per circuit | Circuits per k | Shots | Rejection |
  |---|---|---|---|---|---|
  | Naphthalene simulation | — | 10, 25, 50, 100, 200 (Fig. 3a); 5, 20, 50 (Figs. 6–7) | 500 | 512 | — |
  | Naphthalene hardware | — | 10, 15, 25 | 1000 | 1024 | Not stated; plain drawing inferred from the 2q depth of 69 ± 69 at N = 10 |
  | Coronene r3 | ibm_boston | 5, 10, 15, 20 (accepted) | 1000 | 1024 | Effective-excitation rule |
  | Coronene r2 | ibm_aachen | 5–25 | 1000 | — | None ("predate the refined protocol") |

**Public reference implementation.** qiskit-fermions 0.1.0 is the version
the IBM SqDRIFT tutorial pins. Its behaviour was verified on the host from
the installed source and by running its grouping. It differs from the paper
text in three ways.

- **Grouping.**
  - It calls `normal_ordered().simplify(atol=0)` and then
    `group_terms_by_electronic_structure`, keyed on unordered rail pairs.
  - A same-spin quadruple splits into a 2-term group and a 4-term group. The
    4-term group merges two different pairings.
  - Group weights are the **mean** |c|. A sampled group is evolved with its
    coefficients reduced to their signs.
  - So Σ_g w_g h_g ≠ H whenever a group mixes magnitudes. The measured
    one-norm gaps are 2.06 Ha on naphthalene (116 mixed groups,
    λ = 108.99) and 27.41 Ha on coronene (8,766 mixed groups, λ = 590.83).
- **Rule.** `filter_trivial` defaults to False. When enabled, it accepts a
  term whose support intersects both the known-occupied and the
  known-unoccupied sets. This is weaker than the rail rule.
- **Constant.** Operators built from FCIDUMP carry the core energy as a
  rank-0 group unless diagonal terms are filtered. The tutorial's Python path
  filters them.

**Pins for scored runs.** These are recorded in results/mathgraph-9bx0.json.
- **Primary partition: V.** This is the exact Hermitian-pair decomposition. It
  equals the public operator before the pairing merge, and λ_V = 123.726 for
  naphthalene and 749.479 for coronene.
- **Secondary partition: the exported IBM groups.**
  - Files: mathgraph-data/qchem/*_ibm_groups.json, produced by
    mathgraph/discovery/ibm_groups.py.
  - The secondary arm also uses the public intersects-both rule.
- **Drawing for the naphthalene primary cells.**
  - Plain drawing, inferred for the hardware runs.
  - The rails rule, from the paper text.
- **Drawing for coronene.**
  - Primary: the rails rule.
  - Control: plain drawing.
  - Secondary: IBM groups with the intersects-both rule.
- **Constant.** Always excluded, because it only adds a global phase.
- **Mechanism test.** SqDRIFT's Fig. 7 claim, "at 50 excitations the qDRIFT
  concentration effect re-weights the counts toward the true importance
  ordering", gets a descriptive arm matched to Fig. 7 in mathgraph-1qqh.
  - Settings: plain drawing, V, N ∈ {5, 20, 50}, 500 circuits per k, 512 shots.
  - Comparison: quantum P against the cascade C and the scrambled P′.

## Appendix: queries

1. "SqDRIFT"
2. "randomized sample-based Krylov" quantum diagonalization
3. qDRIFT with "classically simulable", "classical simulation" or
   dequantization, plus SQD
4. SqDRIFT circuits, classical simulation and sparse statevectors
5. qDRIFT QSCI with Givens excitations that "at most" double the
   determinants
6. Begušić–Chan sparse Pauli dynamics
7. sparse-wavefunction circuit simulators
8. IQP X-programs with linearly independent X parts (Shepherd–Bremner)
9. qubit coupled cluster flip indices
10. Pauli rotations, affine GF(2) subspaces and nullity
11. Clifford-augmented MPS and GF(2) null space
12. "sign-blind" or "phase-blind" sampling
13. Brillouin's theorem with qDRIFT, SQD or QSCI
14. random-sign rotations, randomized compiling and stochastic Pauli noise
15. classical or uniform sampling for SQD
16. dequantizing sample-based Krylov methods
17. SqDRIFT with sparse simulation, the sign problem or dequantization
18. Kardashin, nuclear shell model, SqDRIFT
19. SQD, fermionic sign problem, stoquastic
20. dephasing quantum walks (classical, Kendon)
21. rejection sampling of Feynman paths with Cauchy–Schwarz
22. commuting Pauli rotations with linearly independent X components
23. qDRIFT and Pauli propagation
24. qDRIFT, dequantization and Hartree–Fock

Direct fetches: the Semantic Scholar citations API, arXiv abstract and HTML
pages, and the APS abstract page.
- Google Scholar redirected to a bot page.
- The arXiv export API returned HTTP 429.

Five citing papers are missing from Semantic Scholar: 2611.35955,
2608.05314, 2603.08696, 2509.02525 and 2603.13160.

Reproduce the group exports:
```bash
uv run --no-project --python 3.13 --with qiskit-fermions==0.1.0 --with pyscf==2.13.1 \
  --with numpy==2.4.6 --with scipy==1.15.3 --with networkx==3.7 \
  python -m mathgraph.discovery.ibm_groups naphthalene_cas1010   # and coronene_cas2424
```
