# mathgraph-p7qx preregistration: exact replay of SqDRIFT's coronene circuits

Written 2026-12-13 before any scored run. Base revision d001c63.

## Inspected before writing

A timing prototype drew 9 circuits per rule (k = 1, N in {5, 15, 25},
s = 0..2, registered seeds) and printed support, |K|, rank and nu. Support
was at most 61 and nu was 0 in all 18. A second probe used an unregistered
seed stream `[20261213, 6, 25, 1, s]` for 100 circuits per rule at N = 25.
It printed only the GF(2) rank of all drawn masks, which was at most 21.
That value sizes the dense closure check. No P, C or TV value was computed.

## Inputs and pins

- Hamiltonian: `qchem/coronene_cas2424.json` (sha256 b74ca321…, mathgraph-c1lh).
  F = `hf_index` (12 alpha + 12 beta, alpha on low bits).
- PRIMARY `eff`: the vacuum partition V (`naphthalene_floor.coefficients`,
  106,058 terms, lambda_V = 749.479) with `cascade.rails`.
- CONTROL `plain`: V with i.i.d. draws (`accept=None`).
- SECONDARY `ibm`: `qchem/coronene_cas2424_ibm_groups.json` (145,800 groups,
  lambda = 590.83). Each group is drawn with its mean-|c| weight. Its
  generator is the sum of its members with coefficients reduced to signs, as in
  qiskit-fermions `QDriftTrotterization`. Draws use the intersects-both rule:
  accept when the group's mode support meets both the known-occupied and the
  known-unoccupied set. Accepted support joins both sets.
- theta = k lambda t / N with the lambda of the partition in use, t = 1,
  k in {1, 2, 3}, N in {5, 10, 15, 20, 25}. 1000 circuits per (rule, N, k)
  cell and 1024 shots.

## Per-circuit procedure

- Seed `default_rng([20261213, 7, N, k, s])` for circuit s. The same seed is
  used for all three rules. The rng draws the circuit. It then draws 1024
  shots each from P_W, C_W and P'_W, in that order.
- P_W comes from `cascade.evolve`, C_W from `evolve(law=True)`, and nu, |K|
  and rank from `cascade.structure`. Support is the number of strings in the
  sparse state, which equals supp C_W and contains supp P_W.
- Sign scramble H': one fixed vector eps. For V, eps is
  `default_rng([20261213, 8]).choice((-1, 1), 106058)` applied per term. For
  IBM, eps is `default_rng([20261213, 8, 1]).choice((-1, 1), 485280)` over
  member terms in file order. A Hermitian pair takes the eps of its member
  whose canonical (I, J) is the smaller. P'_W uses the same drawn indices.
- Dense closure check: in each cell, select 10 circuits (1%) with
  `default_rng([20261213, 9, rule_index, N, k]).choice(1000, 10, replace=False)`,
  where rule_index is 0 for eff, 1 for plain and 2 for ibm. Each is
  re-simulated as a dense vector over the coset F XOR span(all drawn masks).
  Each block is exponentiated with `numpy.linalg.eigh`, independently of
  `cascade.block`. Pass if max |P_dense - P_sparse| and
  max |C_dense - C_sparse| over the coset are both <= 1e-12. A coset with
  more than 2^24 strings is skipped and counted.
- Ensemble laws per cell are the exact mixtures (1/1000) sum_W P_W, and
  likewise for C and P'. TV is computed over the union support. The
  target is the 1000-circuit empirical mixture, not the infinite qDRIFT
  ensemble.

## Decision rules (scored on the primary `eff` cells)

- P1 is confirmed iff in every cell max support <= 2^N and median support
  <= 2^(N/2). "Far below" is registered as this square-root threshold.
- P2 is confirmed iff in each of the 9 cells with N <= 15 the fraction of
  circuits with nu = 0 is >= 0.5 (point estimate). Wilson 95% intervals are
  descriptive.
- P3 is confirmed iff in each of the 12 cells with N <= 20 both
  TV(P, C) <= 0.05 and TV(P, P') <= 0.05.
- Consistency checks (theorem, not predictions) are expected to hold in every
  cell: TV(P, C) <= Pr(nu > 0) + 1e-12 and TV(P, P') <= Pr(nu > 0) + 1e-12.
  This uses the same-draw coupling bound from the host note.
- The same rules are evaluated on `plain` and `ibm` and reported as
  descriptive control and secondary verdicts.
- Kill: support > 5e7 cannot occur, because support <= 2^rank <= 2^N
  <= 2^25 < 5e7. The rejection-sampler switch is therefore not
  implemented. A support above 5e7 would raise.
- Pass/inconclusive: total CPU time <= 4 h and peak RSS <= 8 GB per the bead.
  Otherwise the run is inconclusive.
- Not reported: Pr(nu_e = 0), because mathgraph-z8kj was open when this was
  written.

Reproduce: `uv run python -m mathgraph.discovery.cascade coronene --out results/mathgraph-p7qx.json`
