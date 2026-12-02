# mathgraph-juw.25 Elaborated-Type Semantic Embeddings (`Branch B`)

**Verdict: KILL.** Because [mathgraph-juw.12](mathgraph-juw.12.md) closed as
`INCONCLUSIVE`, the registered protocol selected **Branch B**: evaluating
cross-modal (`E_cross`) and type-to-type (`E_type`) normalized `BAAI/bge-small-en-v1.5`
cosine features on the complete `juw.24` candidate set across all four pinned
Lean tips (`782` Lean-proof-certified missing dependencies). Adding `E_cross` and
`E_type` to `ST = S + text_cos` did not improve full-candidate `Recall@50`:
**`ΔRecall@50(STE − ST) = +0.0024`**, 95% project-cluster CI **`[-0.0170, +0.0190]`**
(registered threshold: `+0.05` and lower bound `> 0`).

## Primary and Ablation Results (`Recall@50`)

| Project | Certified | `S` | `ST` | `STE` | `ST+E_cross` | `ST+E_type` | `S+E` (no `text_cos`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | `450` | `0.0600` | `0.0533` | `0.0533` | `0.0556` | `0.0533` | `0.0533` |
| `FLT` | `99` | `0.1313` | `0.1616` | `0.1717` | `0.1717` | `0.1717` | `0.1212` |
| `RemyDegenne/brownian-motion` | `154` | `0.1299` | `0.1104` | `0.0844` | `0.0974` | `0.1104` | `0.1299` |
| `leanprover-community/sphere-eversion` | `79` | `0.2700` | `0.2532` | `0.2785` | `0.2658` | `0.2785` | `0.2785` |

Branch B contrasts (`10,000` project-cluster bootstrap draws, `Random(20261130)`):
- **`STE − ST` (primary):** `+0.0024` (`[-0.0170, +0.0190]`) -> **KILL**
- **`ST+E_cross − ST`:** `+0.0030` (`[-0.0072, +0.0114]`)
- **`ST+E_type − ST`:** `+0.0089` (`[0.0000, +0.0190]`)
- **`S+E_cross − ST`:** `+0.0049` (`[-0.0240, +0.0289]`)
- **`S+E_type − ST`:** `+0.0036` (`[-0.0179, +0.0224]`)
- **`S+E − ST`:** `+0.0011` (`[-0.0254, +0.0224]`)
- **`S+E − S` (type embeddings alone over structure):** `-0.0021` (`[-0.0084, +0.0047]`)
- **Spearman correlation (`E_type` vs `text_cos`):** `0.2141`

## Interpretation

1. **Weak prose-type alignment (`r_s = 0.2141`):** Dense embeddings of pretty-printed
   Lean 4 types (`<kind> <name> : <type>` with `pp.notation false`, `pp.fullNames true`)
   rank pairs very differently from informal statement-text cosine.
2. **Type-string boilerplate dominates `E_type`:** Same-module theorems sharing
   implicit binders and Mathlib namespaces (`AddCommGroup`, `MeasurableSpace`,
   `IsUniform`, etc.) routinely reach `E_type > 0.90` even when neither proof uses
   the other. Replacing `text_cos` with `E_cross` + `E_type` fails to improve
   over structure alone (`S+E − S = -0.0021`).

## Provenance and Reproduction

- Preregistration: [mathgraph-juw.25-prereg.md](mathgraph-juw.25-prereg.md) (SHA-256 `9b0ee57d0bdd3d93e2bd3512c86055713ecaefe0dd22a3b6021f1f56a0cca4df`)
- Source revision at run: `c02cb93` (`700` unique formatted type strings embedded in `57.6s`; `2.4s` scoring)
- Type embedding cache (`mathgraph-data/emb/bge-small-types-juw25.npz`): `57449ca6c47d5d67bdb67f6f78eb929bdcdf2ebf2a7610caf4fd965af5f0f7d2`

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline --with sentence-transformers python -m mathgraph.discovery.type_semantics embed --data "$PWD/mathgraph-data"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.type_semantics score --data "$PWD/mathgraph-data" --out results/mathgraph-juw.25.json
```

Outputs: [results/mathgraph-juw.25.json](results/mathgraph-juw.25.json), [mathgraph/discovery/type_semantics.py](mathgraph/discovery/type_semantics.py), [tests/test_type_semantics.py](tests/test_type_semantics.py).
