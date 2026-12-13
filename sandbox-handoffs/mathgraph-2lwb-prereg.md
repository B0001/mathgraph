# Preregistration: SqDRIFT sign-scramble test on IBM hardware (mathgraph-2lwb)

Written 2026-12-13, before any hardware submission.

**Pinned files.** The study is fixed by the following files.
`sqdrift_hw build` reproduces the circuit list exactly. The file hash of
`circuits.json` changes with its `revision` field, which records the build
checkout.

| Item | sha256 |
|---|---|
| `mathgraph/discovery/sqdrift_hw.py` | 6eda880ff14205b8b36bdbf1c8bcfad4919bf7f39bbcef01886414d5283c59f2 |
| `mathgraph-data/ibm-signscramble/circuits.json` (not committed) | 3f9870e3083e840ab140a3a1dd9dfc8b4387cf1964161bcf8ca4bfde5401d55d |
| Input `qchem/naphthalene_cas1010.json` | (the corpus export; λ_V = 123.726) |

## Question

The question is whether, on real hardware, SqDRIFT samples for the true
Hamiltonian H can be told apart from samples for a sign-scrambled H′ when
the circuits follow the paper's naphthalene protocol. A positive control
checks that the same device and test do detect sign effects when the ideal
circuits carry them.

## Design

**Main arm.** This follows the protocol pin in mathgraph-9bx0.

- **System and drawing.**
  - Hamiltonian: naphthalene π-CAS(10,10)/cc-pVDZ on 20 qubits. Modes are
    spin-blocked, alpha low, qubit p = mode p.
  - Partition: the vacuum partition V (`cascade.vacuum_partition`).
  - Drawing: plain qDRIFT with p_j = |c_j|/λ. This is the paper's
    naphthalene hardware protocol, inferred from its 2q depth of 69 ± 69
    at N = 10.
  - Parameters: N = 10 and t = 1. Draw i uses k = 1 + (i mod 3), so the
    angle is θ = kλ/N = 12.3726k.
  - Draws: 100 sequences from `default_rng([20261213, 8, 0])`.
- **Scrambled Hamiltonian H′.** One global sign vector ε over the 1,904
  terms, from `default_rng([20261213, 8, 1])` (sha256 of the int8 vector
  4b0ed0f2…). H and H′ circuits use the same draws.
- **Gate pruning (exact).**
  - A gate is dropped when its unitary is a global phase on the cascade
    support of the state it acts on.
  - That support, and this test, are sign-blind. So H and H′ keep the same
    gate positions, which `build` asserts.
  - The paper's depth statistics imply the same practice.
  - After pruning, the 100 pairs have 0/1/2/3/4/5 gates in 62/19/10/3/5/1
    pairs.
  - All 100 draws have ν = 0. The ideal distributions of H and H′
    therefore coincide exactly (path-mask T3/T5).

**Positive control.**
- **Pairs.** 20 pairs (a, b) of distinct V terms with the same flip mask,
  each acting on the HF determinant, for example a one-body hop and its
  spectator form. They are drawn from the pool of 540 such pairs with
  `default_rng([20261213, 8, 2])`.
- **Circuits.** Each circuit is [h_a, barrier, h_b] at θ = π/8. H uses the
  true signs. H′ flips the sign of b only. Both pair members' kernel
  vectors have even weight (ν = ν_e = 1), so the relative sign interferes.
- **Ideal outcome.** Exactly one variant of each pair hops with probability
  sin²(2θ) = 1/2, and the other stays at HF.

**Checks before submission.**
- Every one of the 240 compiled logical circuits has an ideal (qiskit-aer
  statevector) distribution that matches `cascade.evolve`'s exact P_W.
  The worst error is 3.9e-15, against a threshold of 1e-9.
- Transpiled for ibm_fez at optimization level 1, seed 20261213, without
  submission:
  - main circuits have a mean of 83 and a maximum of 1,028 2q gates;
  - control circuits have a mean of 55 and a maximum of 80;
  - the schedule-only time is 62 s.

**Execution.**
- **Job.** One SamplerV2 job in job mode on the least-busy operational
  backend with at least 20 qubits.
  - Circuits are interleaved (H, H′) per pair, with barriers between
    rotations.
  - Gate and measurement twirling are off. Each circuit gets 1000 shots.
- **Cap.** The job is cancelled if IBM's `usage_estimation` exceeds 240
  quantum seconds, which is 4 of the 10 free minutes.
- **Record.** The job ID, backend, calibration timestamp, 2q counts and
  QPU seconds go to `mathgraph-data/ibm-signscramble/job.json`.

## Statistics and decision

**Two statistics.** These follow the bead.
- **Level:** excitation level relative to HF (0–10), plus one bin for
  particle-number violations.
- **Strings:** the alpha and beta strings, each as the 50 most frequent
  strings in the group's pooled data plus "other", averaged over the two
  marginals.

**Primary statistic (deviation from the bead, see below).**
- Statistic: the mean over pairs of the TV between the H and H′ histograms
  of each pair.
- Null distribution: exact within-pair shot permutations. Each pair's 2000
  shots are split into two halves of 1000 by multivariate hypergeometric
  draws. There are 10⁴ permutations.
- RNG: `default_rng([20261213, 8, 3])` for main and `[20261213, 8, 4]` for
  control.
- p-value: (1 + #{null ≥ observed}) / (1 + 10⁴).
- Effect: the observed value minus the null mean.

**Decision.** Holm's correction at α = 0.01 is applied over the two
statistics within each group. A group is "significant" if either statistic
is rejected. The rules are applied in order:

1. Control not significant: **inconclusive (noise-limited)**.
2. Control significant and main significant: **sign-aware device**.
3. Control significant, main not significant, and both main effects ≤ 0.05:
   **device-confirmed sign blindness**.
4. Otherwise: **inconclusive (underpowered)**.

**Deviation from the bead's statistic, and why.** The bead specified
pooled-histogram TVs with a paired sign-flip permutation. Before any
hardware data existed, the noiseless design showed that this statistic
cannot see the control.
- A sign flip moves weight in opposite directions for pairs whose two terms
  are aligned or anti-aligned. Pooling cancels these shifts.
- The control's ideal pooled TV is only 0.10 (level) and 0.075 (strings),
  against an ideal per-pair TV of 0.5 and 0.25.
- On simulated counts (ideal laws plus 2% symmetric readout flips, RNG 1),
  the pooled test gives the control p = 0.44 and 0.74. It would have
  declared even a near-ideal device "inconclusive".
- The per-pair test gives the control p = 1e-4 on both statistics, with
  effects 0.32 and 0.22. It gives the main arm p = 0.72 and 0.47, with
  effects of about 0.
- Under the rules above, that simulated run reads "device-confirmed sign
  blindness".
- The pooled statistic is still reported, as a secondary that does not
  enter the decision.

**Predictions (noiseless).**

| Group | Level | Strings |
|---|---|---|
| Main, mean per-pair TV | 0 | 0 |
| Control, mean per-pair TV | 0.5 | 0.25 |

**Descriptive outputs (outside the decision).**
- **Readout model.** A symmetric per-bit flip probability r is fitted by
  maximum likelihood around the cascade law C_W and around P_W, per arm.
- **SQD energies.**
  - Samples: the pooled main-arm H samples and, separately, the H′ samples.
  - Subspace: the Cartesian product of the K most frequent alpha and beta
    strings, for K = 20, 50 and all.
  - Recovery: configuration recovery off (number-conserving shots only) and
    on (one round of `qiskit-addon-sqd` recovery seeded by the "off"
    occupancies).
  - Reference: FCI is −383.500520 Ha.

## Limits stated in advance

- None of the 100 main draws has ν > 0. A null main result therefore tests
  whether device noise is sign-blind on the paper's protocol. It does not
  test interference among drawn terms. The control covers interference.
- 62 of the 100 main pairs keep no gates after exact pruning. They enter
  the mean per-pair TV as the protocol prescribes. A version restricted to
  pairs with at least one gate may be reported descriptively.

## Reproduce

```bash
ENV="--with qiskit==2.6.3 --with qiskit-ibm-runtime==0.52.1 --with qiskit-aer==0.18.4 \
  --with qiskit-addon-sqd==0.14.2 --with pyscf==2.13.1 --with numpy==2.4.6 --with scipy==1.15.3 \
  --with networkx==3.7"
uv run --no-project --python 3.13 $ENV python -m mathgraph.discovery.sqdrift_hw build
uv run --no-project --python 3.13 $ENV python -m mathgraph.discovery.sqdrift_hw submit  # IBM_CLOUD_API_KEY
uv run --no-project --python 3.13 $ENV python -m mathgraph.discovery.sqdrift_hw score   # no QPU access
```
