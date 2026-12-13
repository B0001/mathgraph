# mathgraph-uzf4 preregistration: SQD energies over shot-noise replicates of three exact laws

Linked from mathgraph-gfml (discovered-from). Registered on 2026-12-13,
before any C-law or Pscr-law replicate energy was computed.

## Why

The gfml replicate addendum (aa869b4) compares each registered arm gap
with the spread of P-law shot-noise replicates.
- It is final at D ≤ 10⁶ with the verdict "exceeds shot noise". Two D = 10⁶
  cells exceed |z| = 3:
  - Pscr at N = 10: gap −0.509 mHa, z = −6.62;
  - C at N = 5: z = −3.48.
- Those cells have only 5 P-law replicates, so σ comes from 4 degrees of
  freedom.
- Arm P's own value is itself 0.36 mHa above the replicate mean at N = 5,
  D = 10⁶.

So one shot sample per arm cannot tell a law difference from shot noise.
This bead draws 10 shot replicates from each law and compares the laws
directly.

## Statement

- **System:** coronene π-CAS(24,24)/cc-pVDZ, effective-excitation replay of
  mathgraph-p7qx (t = 1, k = 1, 2, 3, 1,000 circuits per k, 1,024 shots per
  circuit), at N ∈ {5, 10}.
- **Claim:** at D ∈ {29,737; 10⁵; 10⁶}, the mean Cartesian-SQD energy over
  shot-noise replicates is the same for samples drawn from the exact law
  P_W, the cascade C_W and the sign-scrambled law P'_W.

The circuits are identical across laws and replicates; only the shots and
the law differ.

## Procedure

1. **Replicates.** `coronene_replicates gen` regenerates every circuit.
   - It asserts that continuing each circuit's stream reproduces the stored
     P, C and Pscr samples exactly. Before registration this was verified
     for all 3,000 circuits at N = 5.
   - It draws 10 fresh 1,024-shot samples per circuit from each law:
     `default_rng([20261213, tag, N, k, s, b])` with tag 12 for P (the
     addendum's R0–R9, reused), 13 for C (C0–C9) and 14 for Pscr (S0–S9).
2. **Solves.** The registered, unchanged `coronene_sqd sqd` (sha256 below)
   solves each replicate with the warm-started D-major loop:
   - the C and Pscr replicates at all three D;
   - the P replicates R5–R9 at D = 10⁶, the only cells the addendum lacks.
3. **Comparison.** `coronene_replicates compare` runs 12 tests: C and Pscr
   against P, at 2 values of N and 3 values of D. Each test reports:
   - the difference of means;
   - an exact two-sided permutation p, over all 184,756 splits of 10 + 10;
   - a bootstrap 95% CI, from `default_rng([20261213, 15, N, D, law])` with
     20,000 resamples.

   p is Holm-adjusted over the 12 tests.

## Decision

- **"different":** any Holm-adjusted p < 0.05 with a difference of at least
  0.5 mHa in magnitude.
- **"equivalent":** otherwise, if every 95% CI lies within ±0.5 mHa, the
  margin of mathgraph-gfml.
- **"inconclusive":** otherwise.
- **"incomplete":** any law has fewer than 10 replicates in a cell.

The verdict is empirical evidence over finite replicates, not a proof. The
manuscript may say "the three laws give the same SQD energy within 0.5 mHa
at D ≤ 10⁶" only on "equivalent".

## Inputs (pinned)

- **Code.**
  - `mathgraph/discovery/coronene_replicates.py`, sha256
    `1011de71df31a127c99cdc4af59b601aa83432547cbc7eb59c301babb86ad128`. It adds the C and
    Pscr laws and `compare` to the addendum version, and generates the same
    R files.
  - `mathgraph/discovery/coronene_sqd.py`, sha256
    `553cff4dcc30175072627aa209e0c8de68e3e122104704af7aa193c93f986eff`, unchanged since 979f48d.
- **Hamiltonian:** `mathgraph-data/qchem/coronene_cas2424.json`, sha256
  `b74ca321227c31e0dd02e737a228a68d9ae3d5d50a09833b1cd41dea61aa4694`.
- **Stored replay samples** (the stream checks):

| file | sha256 |
|---|---|
| `P-eff-N5.npz` | `4ae923b4089a13f8935cd4cec968faeef1d8e1c98965c5a8b66c55d481d3fa4a` |
| `C-eff-N5.npz` | `da196a4ff53d56c4231b08b37e5b3cbea21b1dde27c92bb489522a5fce8659a4` |
| `Pscr-eff-N5.npz` | `3f76399fc07e3aa67b96b6abeb653a07cd0defa8701e0f312b12596bbda93e78` |
| `P-eff-N10.npz` | `847c7ba62662e61ff1b305da06af6c216069c6e6dfb8896afd754b3f88f3bd0b` |
| `C-eff-N10.npz` | `17f5d03d82754522851e32bf5ba9e4467a1b6399a7ee5328ae9bdb8a705c4925` |
| `Pscr-eff-N10.npz` | `dab5cafd68bc124b60e518614afe6cd666e8933b6f4fa62f9268d228898f64f3` |

## Disclosure (seen before registration)

- **Already seen:**
  - the arm energies P, C and Pscr at D ≤ 10⁶ for all N;
  - the P-law replicate energies R0–R9 at D ≤ 10⁵ and R0–R4 at D = 10⁶;
  - the addendum's z table;
  - the D = 4×10⁶ arm energies for N = 20 (P and C) and arm P at N = 5, 10
    and 15.
- **Not yet computed:** any C-law or Pscr-law replicate energy, and R5–R9 at
  D = 10⁶.

## Bounds

- Laptop, `OMP_NUM_THREADS=8`, at most 8 h wall and 8 GB.
- N = 10 runs first, then N = 5. Cells unfinished after 8 h make the
  verdict "incomplete".
- No cloud and no new spend.

## Reproduce

```bash
REP=mathgraph-data/gfml/replicates
ENV="uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7"
uv run python -m mathgraph.discovery.coronene_replicates gen N=10,5 B=10 laws=C,Pscr out=$REP
for N in 10 5; do
  OMP_NUM_THREADS=8 MATHGRAPH_DATA=$REP $ENV python -m mathgraph.discovery.coronene_sqd sqd D=1000000 arms=R5,R6,R7,R8,R9 N=$N out=$REP/sqd-uzf4.jsonl
  OMP_NUM_THREADS=8 MATHGRAPH_DATA=$REP $ENV python -m mathgraph.discovery.coronene_sqd sqd D=29737,100000,1000000 \
    arms=C0,C1,C2,C3,C4,C5,C6,C7,C8,C9,S0,S1,S2,S3,S4,S5,S6,S7,S8,S9 N=$N out=$REP/sqd-uzf4.jsonl
done
uv run python -m mathgraph.discovery.coronene_replicates compare reps=$REP/sqd.jsonl,$REP/sqd-uzf4.jsonl out=results/mathgraph-uzf4.json
```
