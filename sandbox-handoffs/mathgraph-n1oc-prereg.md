# Does HF normal ordering remove the shallow selection penalty?

Registered 2026-12-12 at base 865601f174cb2e34cd9ea8bd5594c70696dba439
before any normal-ordered or off-diagonal walks for this experiment, including
controls. The [one-step structure checks](mathgraph-v0uf-faithful.md) and
[vacuum results](mathgraph-zn2s-results.md) are known.

## Design

Inherit the entire [zn2s protocol](mathgraph-zn2s-prereg.md)
(SHA-256 7eefa0f157a74a6b106ae71411728cee487899c54ea79be03210847d2b8552db)
including its f0ri pins, subject to the arms, endpoint and budget below.
Use the six read-only exports in order h2o_cas44, h4_chain_r1.5 (controls),
h2o, beh2, h6_chain_r2.0, n2_cas66_r1.6 (main).
Use the original full Hamiltonian H for dt = π / full Fock spectral width,
exact evolution, determinant selection baseline and all energies in every arm.

* V repeats zn2s on H. Compare with results/mathgraph-zn2s.json
  (SHA-256 c6344142aac7d7d488376013ea795c16ba9cf4fa28242d5028bbc0f3e838e419).
* NO is primary. Use the v0uf HF partition on H, excluding the HF scalar,
  retaining its merged term order and 1e-12 Ha truncation.
* V-off and NO-off remove all projector-only terms from the respective
  partitions, preserving order, to sample O = H − diag(H).
* NO-eqL uses NO with V's L at each system and grid point.

For each arm, λ sums all retained absolute coefficients, including inactive
terms. At each r in (1/16, 1/4, 1, 4), D = 5, L = ceil(r (D−1)(λ dt)²)
except for the override above, θ = λ dt/L even with that override.
Restart default_rng([20261212, i, j]) per cell with zero-based system and
grid indices. Draw in walk, step, rotation order. Average over 4,000 walks,
pooling probabilities over k = 0..4 including HF. Rank descending, ties by
increasing bit index, omit probabilities ≤ 1e-20. M* is the first size at
which exact evolution selects within 1.6 mHa of sector FCI. Use all eligible
states if fewer. dE is the sampled minus exact selection energy at M*.

## Decisions

E0 requires the zn2s four-mode oracle and input, spin, HF, FCI, dt and
exact baseline checks. Require full sector reconstruction (restoring
each scalar), both off-diagonal reconstructions and their mutual agreement
to 1e-9 Ha entrywise. In all 24 V cells require identical L and differences
≤ 1e-12 Ha in dE and both M* energy errors versus zn2s. For all 120 cells
require norm error ≤ 1e-9 and nonnegative minimum pooled floor slack. On
both controls for every arm and depth require the mixed-state MC check
within its band and at each k = 1..4 covariance minimum eigenvalue ≥ −1e-10
and trace error ≤ 1e-10. Use the inherited empirical Bernstein bands with
walk-level pooled sample variance and per-tail δ = 1e-3 / sector dimension
for the floor and half that for the two-sided MC check. A failed gate kills
E0 and suppresses H3. Independently recompute decisions from the JSON.

Only NO on the four main systems at r = 1/16 determines H3. Neutral-or-helpful
requires ≥ 3 dE ≤ 0.5 mHa, harmful requires ≥ 3 dE ≥ 1.6 mHa, otherwise mixed.
Predict H3 will not be harmful. For each of H₂O and BeH₂ predict NO dE
≤ 0.5 mHa and pooled NO singles probability ≤ 0.01 times V's at that depth.
No individual prediction for H₆ or N₂. Report all cells descriptively with
dE, differences from V (also NO-off versus V-off), singles mass, added and
lost counts by excitation level relative to exact, coherent weights, support,
λ and rotations. Evidence is empirical for these seeds and noiseless systems.

One scored run on the laptop, at most two hours and 8 GB. Incomplete means
inconclusive. No tuning or retries under this registration. Save the source
revision, hashes, measurements and decisions in the JSON, with interpretation
in sandbox-handoffs/mathgraph-n1oc-results.md.

    uv run python -m pytest tests/test_coherent_floor.py tests/test_fermionic_floor.py
    uv run python -m mathgraph.discovery.coherent_floor normal --out results/mathgraph-n1oc.json
