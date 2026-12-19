# Qutrit follow-up registration

Base 3193cce97349b9df81362e5687af3d761d8cca46, [prior result](tradeoff.md)
and its linked raw model. All ordered signed lists and cuts, arbitrary
unknown states on d=2^(k+t), free classical record and 1≤Q≤d quantum
dimensions, no shared resource or further input. Maximize output TV over
states and the two raw settings chosen after storage. Minimize over all
compressors. No conditional state guarantee.

* 9br0.15, 90 minutes. Challenge the spectral-pair and quantitative gap
  arguments for arbitrary complex effects and continuous records. Use an
  independent exact qutrit instrument at d=4, checking trace preservation,
  both full effect families and all event errors. Include a signed Pauli
  example with raw redundancy using raw.py. Distinguish internal checks
  from independent external review.
* 9br0.16, 90 minutes. Up to nine additional distinct queries and sixteen
  new works, including simulation, steering, spectral sets and rank or
  Schur multiplier estimates. Compare operational metrics and constants.
  Kill priority per claim on prior theorem or routine composition, otherwise
  HOLD. No change to prior gates.
* 9br0.17, 180 minutes. Test exact optimum 1/12 at d=4,Q=3 against
  the certified interval [(1−√(3/4))/2+1/18432,1/12]. Equivalently
  bound the sum of the two matching effects by 11/6. Investigate
  arbitrary decoder Gram matrices, weighted sign matrices and Ky Fan
  bounds. Seek any direct extensions of a proof. Verify finite reductions
  by integer or rational certificates where possible. If needed explore
  weighted four-by-four matrices or four-vector frames over 32 seeds
  0..31 with at most 1000 iterations each to find witnesses. Such
  diagnostics cannot certify an optimum.

Per bead local two cores, 3 GB RSS, stop at decision or cap. PASS requires
proof and independent construction checks. KILL requires rigorous
contradiction. Unresolved steps or cap are INCONCLUSIVE. No publication,
hardware or downstream work. Save proof, audit and commands in qutrit.md
here and results/syndrome-memory-qutrit.json with source revision and
hashes. Reproduce with
`uv run python -m mathgraph.discovery.syndrome_memory.qutrit --verify`
and `uv run python -m pytest -q tests/test_syndrome_memory_qutrit.py`.
