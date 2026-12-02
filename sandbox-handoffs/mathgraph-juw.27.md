# mathgraph-juw.27 proof text against elaborated types

**KILL.** On juw.24's full tip candidates and its 782 Lean-certified labels,
adding the single feature max(cos(proof_a, type_b), cos(proof_b, type_a)) to
a baseline of S, statement cosine, both statement/type cross cosines,
type/type cosine, proof count and proof-to-statement cosine changed held-out
recall: **ΔR@50 = +0.004, 95% project-cluster interval [−0.002, +0.010]**.

| Project | ΔR@50 |
|---|---:|
| pfr | −0.004 |
| FLT | 0.000 |
| brownian-motion | +0.006 |
| sphere-eversion | +0.013 |

The [preregistration](mathgraph-juw.27-prereg.md) gives the bar.

## Context

- **Proof coverage is high.** 92.3% of certified pairs have at least one
  endpoint with proof text.
- **Proof features as a group help a little.** The baseline beats a
  no-proof model by +0.011 R@50, and the augmented model beats it by
  +0.015.
- **The proof-to-type channel adds nothing measurable.** Its permutation
  diagnostic (32 draws) has a mean Δ of +0.0037, equal to the observed
  +0.0037. The observed gain is what shuffling gives.

## Interpretation

This is consistent with juw.24 and juw.25. Dense similarity, whether of
statement, proof or elaborated type, does not recover Lean-certified missing
dependencies. Exact symbolic cross-reference (juw.24's L) does.

## Provenance

- **Harness.** `mathgraph/discovery/proof_type_semantics.py`, written by a
  concurrent session (`7caf880` and `06bcd41`).
- **Who ran what.** That session ran the embed step. Its cache of 1,157
  proof and type texts has sha256 `d90a9e86…4841b4`. This session
  re-ran embed, which found no misses, and then ran the registered
  scoring once.

```bash
HF_HUB_OFFLINE=1 uv run --with sentence-transformers --with torch python -m mathgraph.discovery.proof_type_semantics embed
uv run python -m mathgraph.discovery.proof_type_semantics score --out results/mathgraph-juw.27.json
```

The verdict is empirical. It is not a proof.
