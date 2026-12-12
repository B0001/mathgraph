# Fermionic qDRIFT retains the shallow selection penalty

At the shallowest normalized depth, the fermionic walk gave a higher variational
energy than exact evolution on all four main systems. Each difference exceeded
1.6 mHa. Three were required for the [preregistered](mathgraph-zn2s-prereg.md)
**harmful** verdict. Every sampled term preserves both spin populations, so
leakage out of that sector is unnecessary for this effect.

## Equal subspace sizes at r = 1/16

M* is the smallest number of determinants ranked by exact evolution that gives
a ground energy within 1.6 mHa of the sector minimum. Each penalty is the extra
energy incurred by selecting the same number using the pooled walk probabilities.
N counts rotations through the last Krylov time.

| System | M* | Exact error (mHa) | Fermionic penalty (mHa) | Pauli penalty (mHa) | Fermionic N | Pauli N |
|---|---:|---:|---:|---:|---:|---:|
| H₂O | 21 | 1.44 | 14.81 | 13.47 | 84 | 8 |
| BeH₂ | 11 | 1.34 | 15.79 | 21.13 | 244 | 16 |
| H₆ chain, 2.0 Å | 171 | 1.51 | 4.15 | 32.96 | 820 | 64 |
| N₂ CAS(6,6), 1.6 Å | 140 | 1.51 | 6.17 | 4.22 | 616 | 24 |

Sources are the first cell of each main system in the
[fermionic run](../results/mathgraph-zn2s.json) and the
[earlier Pauli run](../results/mathgraph-f0ri.json). The partitions have different
coefficient sums λ. Matching the target N/(λT)² therefore gives very different
rotation counts, with additional rounding from integer step lengths. These results
cannot rank the methods at equal circuit cost.

## What changed in the selected subspaces

For H₂O, 8 of the 9 additions were single excitations of Hartree–Fock. For BeH₂,
all 6 additions were singles. Every displaced determinant in both systems was a
double. The pooled probabilities of singles rose from 2.58 × 10⁻⁸ to 26.4% in H₂O
and from 1.06 × 10⁻⁶ to 16.1% in BeH₂. Of the coefficient weight that moves
Hartree–Fock, 92.1% and 76.9% respectively goes to singles, even though the
largest absolute Hamiltonian matrix element from Hartree–Fock to a single is
below 10⁻⁶ Ha in both systems. This is consistent with the
[cancellation hypothesis](mathgraph-l04h-sqdrift-theorem1prime.md#7-mechanism-post-hoc-not-preregistered).

That explanation has limits. H₆ added zero singles among 22 replacements.
N₂ added 6 singles among 26 replacements. Neither displaced a double.
At r = 4 the penalties fell to 0.30 and 0.95 mHa for H₆ and N₂, while H₂O and
BeH₂ still lost 5.78 and 6.41 mHa. These are descriptive comparisons from
the same run.

## Verification and scope

All 24 cells passed the pooled floor check. Both controls passed the exact
mixed-state comparisons at all four depths. Across 32 control endpoints the
minimum covariance eigenvalue was at least −7.2 × 10⁻¹⁷ and the largest trace
discrepancy was below 2.6 × 10⁻¹². The [four-mode oracle](../tests/test_fermionic_floor.py)
checks all 399 paths of lengths one through three for seven terms.

Use the [reproduction commands](mathgraph-zn2s-prereg.md#reproduction) at
`9fe89493634a579470ff6aa2a94fb0ab81ee5797`. Each cell uses 4,000 walks.
The bands check probabilities. They give no confidence interval for the
energy of a ranking near a tie. The verdict concerns these fixed seeds,
systems and canonical Hermitian excitation pairs. It does not establish a
general penalty for all partitions or for finite-shot hardware experiments.
