# Early measurement and reset · mathgraph-9br0.2

Frozen before execution, independent of the prior-art gate. Project base
`95d31203b538fae822db81d3d22e65a0ebc43688`. Context SHA256 at that base

```
ffea2dcb5ab86316585a8d05263b951dc2082cfc8cc047b7dbccfeacf060c052  mathgraph/discovery/cascade.py
92468641c0bee94df666c41a3c79424791c1a5a19eab490b7adc76bf4244417d  sandbox-handoffs/mathgraph-ks6i-theorem.md
8bb9feb07c00a7502ece1c42e27e021f12f96f0d3923e5b15ff66b66902ff08a  results/mathgraph-ks6i.json
52c2c791caf6f8a80217bac3b0a2ba0037adf705549c5066d3ed2a9c109dc7ab  sqdrift/SqDriftFormal/Stochastic/Cascade.lean
```

For every n ≥ k ≥ 0, signed Clifford encoder, fixed ordered m ≥ 0 signed
Hermitian Pauli rotations exp(−iθP) at arbitrary real angles, preserve the
decoded Z-syndrome instrument on every logical input with arbitrary reference.
For decoded syndrome flip columns M let w_i be the binary ranks of the first
i and remaining columns added together minus rank M, w their maximum.
Prove k+w_i persistent qubits suffice, peak ≤ k+w+1, ≤ m native rotations,
≤ 2m(k+w) CX all-to-all, polynomial preprocessing and binary linear
feed-forward up to constant signs. Include the independent-mask specialization.
No coherent syndrome or optimality claim.

## Exact checks

* Enumerate a=0..3 syndrome bits, m=0..5, every matrix as m little-endian
  a-bit columns in lexicographic order. Forward left pivots, then remove
  duplicate right endpoints by adding later starters into earlier ones.
  Check the full row map and inverse on all words, transformed columns,
  intervals, distinct starts and ends, births, retirements and peak. At every
  cut use explicit sets of XOR sums of original columns on either side and
  their intersection, independent of elimination. For every resulting distinct
  R compare the rule for all signed Pauli masks on all basis states with
  literal basis permutation, including the Y phase.
* Identity encoders, qubit zero first in each word. Each angle is π/4
  except the last X in case A at π/2. Work over Gaussian integers, removing
  a common factor 1/√2 per π/4. Check **every** scaled Kraus entry after
  early measurement against these hand targets in original syndrome order
  (bit zero least significant), retaining even scalar phases.
  A. One syndrome, X Z −Y X gives (0, −2−2i).
  B. Syndrome then logical, XI ZX −IX IZ gives
  (2(I−iZ), 2(I−iZ)X).
  C. Two syndromes, YY IX XX gives (2, 0, −2i, 0).
  Keep each list, R, dimensions and blocks in the record.
* PASS requires the universal proof and all exact checks. On a mismatch
  retain the first matrix or ordered gates, R and discrepant branch where
  applicable. Repair construction bugs within budget. Stop and KILL only
  on a verified counterexample to the theorem. Missing evidence, ambiguity
  or hitting the cap is INCONCLUSIVE. Revise rules or budget only by a
  linked bead. Local generated inputs only, no hardware or cloud, 120 min
  total wall, ≤2 cores and 4 GB RSS. Single-thread the enumeration.

Commit the protocol and implementation before outcomes. Pin their SHA256s
and source revision in `results/syndrome-memory-algebra.json`. Record proof
and verdict in `sandbox-handoffs/syndrome-memory/algebra.md`. Run from root

```sh
uv run python -m mathgraph.discovery.syndrome_memory.algebra --record
uv run python -m mathgraph.discovery.syndrome_memory.algebra --verify
uv run python -m pytest -q tests/test_syndrome_memory_algebra.py
```

Replay in scratch and compare all deterministic fields, excluding host,
timing, RSS and checkout revision. Check resource bounds on both runs.
