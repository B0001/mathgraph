# HF normal ordering reduces the shallow penalty on all four systems

**E0 passed. H3 was mixed.** At normalized depth $r=1/16$, normal ordering
removed the selection penalty for BeH₂ and reduced it by 14.06 mHa for H₂O.
H₆ and N₂ still exceeded the 1.6 mHa harm threshold. The
[registered rule](mathgraph-n1oc-prereg.md#decisions) requires three systems
on the same side. Only one met the 0.5 mHa neutral threshold and two met the
harm threshold. The prediction that H3 would avoid a harmful verdict held.

The [original attempt](mathgraph-n1oc-prereg.md) at `c6bc5b2` was
**inconclusive**. Its time window expired without a recoverable result file.
All measurements below come from the single [separately registered recovery
run](mathgraph-33ir-prereg.md) with the same inputs, seeds and decisions.

## Selection at the shallowest depth

For each molecule, M\* is the smallest number of determinants ranked by
exact evolution that gives an energy within 1.6 mHa of the sector ground
state. ΔE is the extra energy from selecting M\* determinants by the walk
instead. All arms had enough eligible
states. V uses the vacuum partition and NO uses the Hartree–Fock partition.
N counts rotations through the last Krylov time. All energies below are in mHa.

| System | M* | V ΔE | NO ΔE | NO − V | N (V → NO) |
|---|---:|---:|---:|---:|---:|
| H₂O | 21 | 14.810 | 0.747 | −14.063 | 84 → 28 |
| BeH₂ | 11 | 15.788 | 0.000 | −15.788 | 244 → 112 |
| H₆ chain, 2.0 Å | 171 | 4.154 | 2.904 | −1.250 | 820 → 424 |
| N₂ CAS(6,6), 1.6 Å | 140 | 6.167 | 5.768 | −0.399 | 616 → 244 |

Both predictions about singles held. The pooled probability of singly excited
determinants fell from 26.376% to 0.0644% for H₂O and from 16.100% to 0.1250%
for BeH₂. Those are 0.244% and 0.777% of their respective V values, below
the predicted 1% ceiling.

The selected sets explain why the two energy predictions split. In H₂O,
V added eight singles and one double in place of nine doubles. NO added no
singles but still exchanged two doubles for two others. Its 0.747 mHa penalty
missed the 0.5 mHa target. In BeH₂, V substituted six singles for six doubles
and NO recovered the exact selected set. On H₆ all 19 NO additions were
triples. On N₂, 19 were triples and four were singles. The
[one-step transition identity](mathgraph-v0uf-faithful.md) alone cannot
guarantee the ranking after many rotations.

## Descriptive comparisons

Matching normalized depth gives different rotation counts because the
coefficient sum changes. NO-eqL uses V's rotation count. The two off-diagonal
arms sample only $H-\mathrm{diag}(H)$ with their own lengths. Every energy and
the exact ranking still use the full Hamiltonian.

| System | NO-eqL ΔE | V-off ΔE | NO-off ΔE | N (V-off → NO-off) |
|---|---:|---:|---:|---:|
| H₂O | 0.690 | 14.810 | 0.044 | 4 → 4 |
| BeH₂ | 0.000 | 16.461 | 0.000 | 4 → 4 |
| H₆ | 2.474 | 19.217 | 2.900 | 128 → 116 |
| N₂ | 3.756 | 4.205 | 3.611 | 16 → 16 |

At equal rotation counts the H₂O penalty still exceeded 0.5 mHa. Removing
projectors brought it below that threshold at the shallowest depth, but the
NO-off penalty rose to 1.548 mHa at $r=1/4$. At $r=4$, full NO penalties
were within 0.001 mHa of zero on H₂O, BeH₂ and H₆ and 0.741 mHa on N₂.
These comparisons do not enter H3. This is fixed-seed evidence from noiseless
statevectors. The probability bands give no confidence interval for the
energy effect of changing the ranking.

## Evidence and reproduction

The [JSON](../results/mathgraph-n1oc.json) stores all six systems, five arms
and four depths. Read `systems[name].arms[arm].cells[0]` for the tables,
multiply `dE_Mstar` and `dE_minus_V` by 1,000 and take the last entry of
`N`. Each cell also records support, singles mass, coherent weights and
counts by excitation level. The arm records λ. Each cell uses 4,000 walks.

All 24 V cells reproduced the [zn2s](../results/mathgraph-zn2s.json) lengths,
energy differences and both energy errors exactly. Across 120 cells the
minimum floor slack exceeded 0.0065258 and the maximum norm error was
below 1.84 × 10⁻¹². All 40 control comparisons were within the Monte Carlo
bands. Across their 160 endpoints the smallest covariance eigenvalue was at least
−1.17 × 10⁻¹⁶ and the trace error was below 2.59 × 10⁻¹². Reconstruction
errors were below 4.16 × 10⁻¹³ Ha.

The scorer ran at `65947a594fdbcff485a8dfb6c04195cbb3141fbd` with
NumPy 2.5.1. The [recovery commands](mathgraph-33ir-prereg.md) use the
[six pinned exports](mathgraph-f0ri-coherent-floor-prereg.md). The scorer
recorded 442.58 s. macOS `/usr/bin/time -l` reported 713,113,600 bytes
maximum resident size. Verify the archived result without running walks
from the checkout containing this note.

    uv run python -m mathgraph.discovery.verify_normal
    uv run python -m pytest tests/test_coherent_floor.py tests/test_fermionic_floor.py tests/test_verify_normal.py

The [independent verifier](../mathgraph/discovery/verify_normal.py) checks
the recorded statistics and computes H3 from the four pairs of energy errors.
The scorer and four-mode tests check the operators and individual walks.
