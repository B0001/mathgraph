# Naphthalene selection at five fermionic qDRIFT depths

At N = 10, the primary D1 measurement found a **4.55 mHa penalty**
from ranking determinants by fermionic qDRIFT. Both rankings selected
2,625 determinants. The exact-evolution selection had 1.59958 mHa of
ground energy error, versus 6.14894 mHa for qDRIFT. They shared 1,451
determinants. The difference exceeds the [preregistered](mathgraph-qins-prereg.md)
1.6 mHa harmful threshold. This is evidence for one molecule and seed
schedule. All numbers below come from the [run record](../results/mathgraph-qins.json)
unless otherwise attributed.

## Two meanings of N

D1 continues each walk for N draws per step, up to 4N, pooling all five
times including HF. Its time step was 0.228379 inverse Ha. The secondary
schedule follows [SqDRIFT §IV](https://arxiv.org/html/2508.02578v3#S4),
using N draws per circuit at each of times 1, 2 and 3. Each cell averages
4,000 independent walks or circuit triples. M* is the first exact-evolution
prefix within 1.6 mHa of sector FCI. The preceding prefixes missed that
target at 1.60018 mHa (D1) and 1.60057 mHa (paper timing).

| N | D1 penalty (mHa) | D1 coherent share | Paper timing penalty (mHa) | Paper timing coherent share |
|---:|---:|---:|---:|---:|
| 10 | 4.549 | 1.39e-9 | 10.096 | 0.679 |
| 25 | 4.833 | 1.15e-4 | 5.950 | 9.79e-7 |
| 50 | 2.028 | 0.00850 | 6.650 | 4.77e-9 |
| 100 | 1.300 | 0.0579 | 5.575 | 2.11e-20 |
| 200 | 0.891 | 0.168 | 6.484 | 1.78e-9 |

Only N = 10 determined the verdicts. Both penalties meet the harmful
rule, with a qualification for paper timing. **Only 983 of the 2,324
slots could be filled** at N = 10. All 983 eligible sampled determinants
together had 11.69627 mHa error versus 1.59985 mHa for the exact prefix.
That comparison includes limited sampled support. At all other depths
both schedules filled their respective budgets. The separate coherent
ranking had no eligible entries at N = 100 under paper timing, hence
the null energy in the JSON.

The ground-state-weighted coherent share at N = 10 was below 0.2 in
D1 and above 0.5 with paper timing. Both standard errors were below
0.001. A high share can coexist with incomplete coverage. For example,
the first paper-timed angle was 12.373 radians, close to 4π, and HF
alone carries 82.89% of the ground-state weight. The share emphasizes
that determinant. The share and its standard error do not measure the
uncertainty of a top-M energy. The experiment uses exact circuit probabilities
averaged over a finite set of circuits. It does not reproduce the paper's
shot sampling, recombination of spin strings or SQD energy curves.

## Molecular and numerical checks

The [singlet geometry](https://www.rsc.org/suppdata/c6/sc/c6sc05036k/c6sc05036k1.pdf#page=11)
and canonical C 2pz AVAS selection gave CAS(10,10)/cc-pVDZ. The squared HF
overlap was 0.82892 versus the [paper's 0.81](https://arxiv.org/html/2508.02578v3#S4.SS1).
We used PySCF 2.13.1, compared with 2.4.0 in the paper. The reason for the
difference is unknown. No orbitals were adjusted to match it.

PySCF Davidson and sparse diagonalization agreed on the 63,504-determinant
sector energy of −383.50052046 Ha. The action discrepancy on a normalized
test vector was 3.60e-14 Ha. The 1,904 excitation terms connect HF to a
component of 15,912 determinants, counting edges before cancellation.
The 20-bit statevector is stored on this component. All other amplitudes
remain zero. All ten cells passed the simultaneous per-cell floor checks.
The largest walk norm-squared error was 1.17e-14.

## Reproduction

The [registration](mathgraph-qins-prereg.md) is at c140627. The sibling
chem environment lacked NetworkX. The following isolated environment
supplied it with the registered numerical package versions. The first export
at c0c8b6c stopped at Davidson convergence before producing any input or
scoring any walks. In mathgraph-er3v, 6b2829f lowered the squared-vector
cutoff to 1e-24 so the solver could reach the original residual target.
The resulting residual was 5.80e-10. Export once at 6b2829f for the
recorded source field. Reuse the local ignored input when available.
Run the tests and scorer at 4cb1ca0. Output paths must be absent.

```bash
export OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
qins_python=(uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3
             --with pyscf==2.13.1 --with networkx==3.7 --with pytest python)
test -f mathgraph-data/qchem/naphthalene_cas1010.json ||
  "${qins_python[@]}" -m mathgraph.discovery.naphthalene_export
shasum -a 256 mathgraph-data/qchem/naphthalene_cas1010.json sandbox-handoffs/mathgraph-qins-prereg.md
"${qins_python[@]}" -m pytest -q tests/test_{coherent_floor,fermionic_floor,naphthalene_floor}.py
caffeinate -i /usr/bin/time -l "${qins_python[@]}" -m mathgraph.discovery.naphthalene_floor --out results/mathgraph-qins.json
```

The macOS timing wrapper reported 57.21 s elapsed and 1,326,940,160
bytes maximum RSS for the scorer. Input and protocol hashes are in the
run record. Regenerating integrals on another machine may change low
bits, orbital signs and ordering near ties.
