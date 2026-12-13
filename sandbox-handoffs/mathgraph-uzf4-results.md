# mathgraph-uzf4 results: SQD energies over shot-noise replicates of three exact laws

Preregistration: `sandbox-handoffs/mathgraph-uzf4-prereg.md` (552edd4).
Evidence: `results/mathgraph-uzf4.json`. It holds all 230 replicate rows, so
the verdict can be recomputed.

## Verdict: equivalent (registered rule)

- **CIs.** Every one of the 12 bootstrap 95% CIs for E(law) − E(P) lies
  within ±0.5 mHa.
- **Effect size.** The largest |mean difference| is 0.161 mHa (Pscr, N = 10,
  D = 29,737).
- **Significance.** No Holm-adjusted permutation p is below 0.05; all are
  1.00.
- **Scope.** At N ∈ {5, 10} and D ≤ 10⁶, the exact law P_W, the cascade
  C_W and the sign-scrambled P'_W give the same mean Cartesian-SQD energy
  within the 0.5 mHa margin.
- **Kind of evidence.** Empirical, over 10 shot replicates per law, on fixed
  circuits.

| law | N | D | mean diff (mHa) | 95% CI (mHa) | SD P / law (mHa) | perm. p | Holm p |
|---|---:|---:|---:|---|---|---:|---:|
| C | 5 | 29,737 | -0.049 | [-0.145, +0.001] | 0.003 / 0.152 | 0.395 | 1.00 |
| Pscr | 5 | 29,737 | +0.001 | [-0.002, +0.003] | 0.003 / 0.003 | 0.650 | 1.00 |
| C | 5 | 100,000 | -0.008 | [-0.137, +0.121] | 0.159 / 0.148 | 0.908 | 1.00 |
| Pscr | 5 | 100,000 | +0.004 | [-0.117, +0.119] | 0.159 / 0.124 | 0.953 | 1.00 |
| C | 5 | 1,000,000 | +0.062 | [-0.069, +0.212] | 0.125 / 0.204 | 0.456 | 1.00 |
| Pscr | 5 | 1,000,000 | +0.058 | [-0.063, +0.176] | 0.125 / 0.157 | 0.412 | 1.00 |
| C | 10 | 29,737 | +0.006 | [-0.182, +0.193] | 0.235 / 0.233 | 1.000 | 1.00 |
| Pscr | 10 | 29,737 | +0.161 | [-0.064, +0.387] | 0.235 / 0.297 | 0.350 | 1.00 |
| C | 10 | 100,000 | -0.015 | [-0.038, +0.004] | 0.033 / 0.012 | 0.212 | 1.00 |
| Pscr | 10 | 100,000 | -0.018 | [-0.042, +0.003] | 0.033 / 0.020 | 0.169 | 1.00 |
| C | 10 | 1,000,000 | +0.023 | [-0.121, +0.166] | 0.147 / 0.197 | 0.784 | 1.00 |
| Pscr | 10 | 1,000,000 | +0.013 | [-0.125, +0.145] | 0.147 / 0.175 | 0.855 | 1.00 |

## Execution

- **Draws.** `gen N=10,5 B=10 laws=C,Pscr` exited 0 at 19:09:57Z. For all
  6,000 circuits, continuing each circuit's stream reproduced the stored P,
  C and Pscr samples exactly.
- **Solves.** The registered, unchanged `coronene_sqd sqd` ran 130 solves
  and all converged. They comprise:
  - R5–R9 at D = 10⁶ for N = 10 and N = 5;
  - C0–C9 and S0–S9 at the three D for both N.
- **Cost.**
  - Wall time 4.0 h (19:07–23:07Z), on the laptop with
    `OMP_NUM_THREADS=8`.
  - Longest solve 333 s; peak RSS 0.83 GB.
  - Within the 8 h / 8 GB bounds, with no spend.
- **Scoring.** The pinned code, solver and Hamiltonian hashes were re-checked
  immediately before scoring.

## Relation to the mathgraph-gfml addendum

The gfml addendum estimated σ_R at D = 10⁶ from 5 P-law replicates
(R0–R4). With R5–R9 added, the spread is 2 to 2.7 times larger:

| N | D | σ(R0–R4) | σ(R0–R9) |
|---:|---:|---:|---:|
| 5 | 10⁶ | 0.062 | 0.125 |
| 10 | 10⁶ | 0.054 | 0.147 |

N = 15 and 20 still have 5 replicates at D = 10⁶.

The addendum's verdict stands as registered, and is scored in gfml's
results note on the addendum's own file. This bead answers the question
behind it directly: averaged over shot noise, the three laws give the same
energy.

## Reproduce

The command block in the preregistration regenerates the replicates and
solves. Scoring alone:

```bash
REP=mathgraph-data/gfml/replicates
uv run python -m mathgraph.discovery.coronene_replicates compare reps=$REP/sqd.jsonl,$REP/sqd-uzf4.jsonl out=results/mathgraph-uzf4.json
```
