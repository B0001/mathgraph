# mathgraph-juw.25 elaborated-type embeddings

**KILL, on Branch B.** juw.12 was INCONCLUSIVE, so the
[preregistration](mathgraph-juw.25-prereg.md) routed this test to juw.24's
tip candidates and Lean-certified labels. Adding embeddings of elaborated
Lean types to structure plus statement text left recall unchanged:
**ΔR@50(STE − ST) = +0.002, 95% project-cluster interval [−0.017,
+0.019]**.

| Project | ΔR@50 |
|---|---:|
| pfr | 0.000 |
| FLT | +0.010 |
| brownian-motion | −0.026 |
| sphere-eversion | +0.025 |

Both features were added:
- E_cross: the larger cosine of one endpoint's statement text with the
  other endpoint's type text;
- E_type: the cosine of the two type texts.

Models were fitted leave-one-project-out on the 782 certified labels. The
bar was Δ ≥ 0.05 with a lower bound above 0.

## Reported analyses (not used for the verdict)

Every variant falls within ±0.01 of ST:

| Variant | ΔR@50 vs ST |
|---|---:|
| ST + E_cross | +0.003 |
| ST + E_type | +0.009 [0.000, 0.019] |
| S + E (text_cos replaced by the type features) | +0.001 |
| S + E vs S | −0.002 |

- **The type embedding can stand in for the statement embedding** (S + E
  is about equal to S + T), but **it adds nothing to it**.
- The Spearman correlation of E_type with text_cos is 0.21, so the type
  embedding is far from a copy of the statement embedding. Yet neither
  dense representation separates Lean-certified missing edges from other
  candidates.
- In juw.24, the scanned signature features (L) did separate them:
  M1 − M0 = +0.068.

## Interpretation

Dense bge-small embeddings of `pp.notation false` elaborated types carry
little usable dependency signal beyond what statement text already
carries. The signal juw.24 found in L comes from **symbolic cross-reference**,
where one signature names the other's declaration. Embedding similarity
of the whole type does not capture it. Grounding against elaborated Lean
is informative through exact constant references, not through a general
semantic embedding of the type.

## Provenance

- **Harness.** `mathgraph/discovery/type_semantics.py`, written by a
  concurrent session (`7caf880`) and run by this one. It pins the prereg
  sha256 and asserts that its candidate and certified counts match juw.24
  exactly in every project.
- **Type embedding cache.** `mathgraph-data/emb/bge-small-types-juw25.npz`,
  700 type texts, sha256 `65bb49ee…204a68`.

```bash
uv run --with sentence-transformers --with torch python -m mathgraph.discovery.type_semantics embed
uv run python -m mathgraph.discovery.type_semantics score --out results/mathgraph-juw.25.json
```

The verdict is empirical. It is not a proof.
