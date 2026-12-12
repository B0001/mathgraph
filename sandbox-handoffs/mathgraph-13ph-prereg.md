# Naphthalene with HF normal ordering and Cartesian selection

Registered for mathgraph-13ph on 2026-12-12 from
`865601f174cb2e34cd9ea8bd5594c70696dba439` before any new walk or string
score. The [qins determinant results](mathgraph-qins-results.md) and
[v0uf construction](mathgraph-v0uf-faithful.md) are known. This is one
fixed-seed empirical test on naphthalene π-CAS(10,10)/cc-pVDZ.

## Protocol

Reuse the [qins protocol](mathgraph-qins-prereg.md) and input unchanged.
Pin SHA-256 of `mathgraph-data/qchem/naphthalene_cas1010.json` to
`ead68ac98c510ccdbea856ec58ff9a8feda0f18a6d5f749f44f60afa9e80646b`
and of `results/mathgraph-qins.json` to
`203c167b93918d424659ffafca4f6fa0ff964e10c4fe3438c4f447a0948d8ad0`.

* V uses the qins term order. NO applies v0uf's `normal_order` to that
  list with HF index 31775, keeping its merged order, occupied and hole
  projectors and 1e-12 Ha cutoff. Exclude scalar phases. Each arm uses its
  own λ = sum of absolute coefficients for the angles and draw probabilities.
* Use N = 10, 25, 50, 100, 200. For each arm and cell use 4,000 independent
  walks or triples in qins draw order with NumPy default_rng seeded by
  [20261212, 6, schedule index, depth index], zero-based. D1 continues
  N draws per step with θ = λ dt/N, dt = π / full Fock spectral width,
  pooling steps 0 through 4. Paper timing restarts from HF with N draws
  at each k = 1, 2, 3 and θ = λ k/N. Average probabilities equally over
  times and walks. Use exact circuit probabilities throughout, no finite
  shots or adaptive repeats.
* Share the exact V evolution, sector FCI, physical H and exact rankings.
  For determinant selection follow qins, including M*, support cutoff and
  bit-index tie break. For string selection embed the pooled probabilities
  in the full sector, zero outside the simulated component. For each of the
  252 five-of-ten strings x, use w(x) = sum_y (P(x,y) + P(y,x))/2.
  Rank w > 1e-20 by decreasing weight then increasing bit index. U_m
  takes up to m eligible strings. Diagonalize H on the **entire** Cartesian
  square U_m × U_m, including determinants outside the walk component.
  Let e_m be this minimum energy minus sector FCI. For each schedule
  find the first m* with e_m(w_exact) ≤ 1.6 mHa by nested prefix search.
  Verify the preceding prefix for both endpoints and report actual sizes.
  Each penalty dE is sampled selection error minus exact selection error
  at the respective exact budget.

## Decisions and checks

Primary H3-str is paper timing N = 10. In mHa, NO helps if
dE_NO ≤ dE_V − 1.6 or if dE_NO ≤ 0.5 and dE_V ≥ 1.6. NO hurts if
dE_NO ≥ dE_V + 1.6. Otherwise the verdict is no difference. Apply this
rule descriptively to all other cells and to determinant selection.
Predict strictly lower determinant dE for NO at N = 10 on each schedule.
No directional string prediction. No pooling of verdicts.

Require exact numeric equality of every original V cell field to qins,
including support and diagnostics. Check NO plus scalar against V over
the full sector to 1e-9 Ha (maximum absolute row sum). Keep qins gates
including PySCF action and energy checks, eigenpair residuals < 1e-8,
squared norm errors ≤ 1e-9 and per-cell empirical Bernstein floor checks
at delta 0.001/63504 per determinant. Check sparse masked terms and
Cartesian selection against small dense oracles first. A failed gate kills
the comparison. Undefined budgets, incomplete execution or exhaustion of
2 hours or 8 GB are inconclusive. Stop after one grid, no tuning. Record
failures and open a linked bead before a revised search.

## Reproduction

Use the [qins environment](mathgraph-qins-results.md#reproduction) with
the same thread limits, input and Bash command array. Record the revision,
hashes, checks, measurements and decisions in the JSON and summarize in
`sandbox-handoffs/mathgraph-13ph-results.md`. Use an absent output path.

```bash
"${qins_python[@]}" -m pytest -q tests/test_{coherent_floor,fermionic_floor,naphthalene_floor}.py
caffeinate -i /usr/bin/time -l "${qins_python[@]}" -m mathgraph.discovery.naphthalene_floor --partition both --out results/mathgraph-13ph.json
```
