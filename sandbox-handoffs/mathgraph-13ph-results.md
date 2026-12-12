# HF normal ordering and spin-string selection on naphthalene

**Primary H3-str verdict — no difference.** At paper timing and N = 10,
Hartree–Fock normal ordering (NO) lowered the Cartesian selection penalty
from 1.54515 to 0.43398 mHa relative to vacuum ordering (V). The 1.11117
mHa reduction fell short of the [registered](mathgraph-13ph-prereg.md)
1.6 mHa threshold. The second route to “NO helps” requires both NO ≤ 0.5
and V ≥ 1.6 mHa. V missed that threshold by 0.05485 mHa. This verdict
does not establish equivalence.

The [run record](../results/mathgraph-13ph.json) covers one naphthalene
π-CAS(10,10)/cc-pVDZ input and one fixed seed schedule. Each cell averages
exact circuit probabilities over 4,000 walks or circuit triples per arm.
Paper timing starts from HF for each of times 1, 2 and 3 with N draws each.
D1 pools HF and four successive steps of N draws each. The study excludes
finite-shot sampling and subsequent SQD refinement.

## What changed at N = 10

The penalty is the sampled ranking's energy error above sector FCI minus
the exact-evolution ranking's error at the same target budget. In the
primary comparison, averaging the two spin marginals yielded 191 eligible
strings for V and 210 for NO. Both rankings filled all 131 places and
shared 115 and 122 strings respectively with the exact top 131. Solving on
each full 131 × 131 Cartesian product gave errors of 3.12256 mHa for V and
2.01139 mHa for NO, against 1.57741 mHa for exact evolution. Even the
lower sampled error exceeded 1.6 mHa.

The prediction of a strictly lower **determinant** penalty held only for
paper timing. Its 1.83707 mHa reduction qualifies as “NO helps” under the
descriptive rule. **Neither arm filled the 2,324 slots.** V supplied 983
eligible determinants and NO supplied 1,186. This comparison includes
the effect of support size. At D1 both selected 2,625 determinants and
the penalty rose by 0.51292 mHa, falsifying the directional prediction
while remaining within the “no difference” band.

## Full grid

Penalties in mHa, rounded after applying the decision rule. Bold NO entries
meet “NO helps” descriptively. Every other comparison falls in the
“no difference” band. Only the first row's string comparison is primary.

| Timing | N | Strings V | Strings NO | Determinants V | Determinants NO |
|---|---:|---:|---:|---:|---:|
| Paper | 10 | 1.5452 | 0.4340 | 10.0964 | **8.2594** |
| Paper | 25 | 0.3735 | 0.1913 | 5.9500 | 4.6042 |
| Paper | 50 | 0.6763 | 0.2134 | 6.6504 | 6.4585 |
| Paper | 100 | 0.5915 | 0.0612 | 5.5751 | 5.8876 |
| Paper | 200 | 0.4901 | 0.0622 | 6.4838 | **4.8365** |
| D1 | 10 | 0.6190 | 0.4778 | 4.5494 | 5.0623 |
| D1 | 25 | 0.2360 | 0.0619 | 4.8333 | **2.3063** |
| D1 | 50 | 0.5238 | 0.1732 | 2.0283 | 1.0229 |
| D1 | 100 | 0.4488 | 0.0575 | 1.2999 | 0.7388 |
| D1 | 200 | 0.4489 | 0.0004 | 0.8909 | 0.5983 |

The exact budgets are the first prefixes reaching 1.6 mHa. Errors below
are in mHa. Both arms filled every budget except the paper-timed
determinant case at N = 10. Each string budget spans 17,161 determinants,
including recombinations outside the 15,912-dimensional walk component.
The two selection methods therefore use different subspace sizes.

| Timing | Ranking | Budget | Error one place earlier | Error at budget |
|---|---|---:|---:|---:|
| Paper | Strings | 131 | 1.644690 | 1.577407 |
| Paper | Determinants | 2,324 | 1.600567 | 1.599854 |
| D1 | Strings | 131 | 1.649458 | 1.570207 |
| D1 | Determinants | 2,625 | 1.600182 | 1.599577 |

## Verification and reproduction

E0 passed. Every field of all ten V cells matched
[qins](../results/mathgraph-qins.json) exactly. Both partitions have
1,904 terms. The coefficient norm λ changed from 123.72609 to 85.42768 Ha,
so the angles and draw probabilities changed together. After restoring the
NO scalar, the maximum absolute row sum of the Hamiltonian difference
was 2.85e-14 Ha across 63,504 determinants. The PySCF action discrepancy
was 3.60e-14 Ha. The largest selected eigenpair residual was 1.31e-12,
the largest walk norm-squared error was 1.17e-14 and all 20 floor checks
passed. The smallest slack was 0.0108876.

The registration is at `a14d68c`. Run at `c602ae5` with the archived
[qins input and environment](mathgraph-qins-results.md#reproduction).
The scorer checks both protocols, the baseline JSON and the input against
the pinned SHA-256 digests. Use an absent output path in a fresh checkout.
The chemistry tests passed all 20 cases before scoring. The timing wrapper
reported 147.31 s elapsed and 1,847,214,080 bytes maximum RSS.

```bash
export OMP_NUM_THREADS=4 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1
qins_python=(uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3
             --with pyscf==2.13.1 --with networkx==3.7 --with pytest python)
"${qins_python[@]}" -m pytest -q tests/test_{coherent_floor,fermionic_floor,naphthalene_floor}.py
caffeinate -i /usr/bin/time -l "${qins_python[@]}" -m mathgraph.discovery.naphthalene_floor --partition both --out results/mathgraph-13ph.json
```
