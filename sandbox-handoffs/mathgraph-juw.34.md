# mathgraph-juw.34 Elaborated-Type Semantic Embeddings on Historical Authored Edges (`Branch A`)

**Verdict: KILL.** Using the `62` successfully built Lean 4 parents from
[mathgraph-juw.28](mathgraph-juw.28.md) (`1,472` both-covered mention-free
historical rows, `115` positives across `pfr`, `FLT`, and
`RemyDegenne/brownian-motion`), adding cross-modal (`E_cross`) and type-to-type
(`E_type`) normalized `BAAI/bge-small-en-v1.5` cosine features to `M1_elab`
changed next-commit AP* by **−0.0096**, with 95% project-cluster interval
**[−0.0630, +0.0393]**, missing the registered +0.03 margin.

## Results (`AP*`)

| Model | Features | `pfr` (`49` pos) | `FLT` (`33` pos) | `brownian-motion` (`33` pos) | 3-Project Mean |
|---|---|---:|---:|---:|---:|
| `M0` | `S` | `0.2093` | `0.2699` | `0.2169` | `0.2320` |
| `SL` | `S + L` | `0.4449` | `0.5055` | `0.3979` | `0.4494` |
| `SLE` | `S + LE` | `0.4610` | `0.4667` | `0.4822` | `0.4700` |
| `M1` | `S + T + L` | `0.4619` | `0.5657` | `0.3618` | `0.4631` |
| `M1E` | `S + T + L + E` | `0.4310` | `0.5202` | `0.3946` | `0.4486` |
| **`M1_elab`** | **`S + T + LE`** | **`0.4973`** | **`0.6095`** | `0.3683` | **`0.4917`** |
| `M1_elabE` | `S + T + LE + E` | `0.4922` | `0.5465` | `0.4076` | `0.4821` |
| `SLE+E` | `S + LE + E` (no `text_cos`) | `0.4953` | `0.4710` | `0.4170` | `0.4611` |

Contrasts (`10,000` bootstrap draws, `Random(20261130)`):
- **`M1_elabE − M1_elab` (primary):** `-0.0096` (`[-0.0630, +0.0393]`) -> **KILL**
- **`M1E − M1`:** `-0.0145` (`[-0.0455, +0.0327]`)
- **`M1_elab+E_cross − M1_elab`:** `-0.0087` (`[-0.0703, +0.0296]`)
- **`M1_elab+E_type − M1_elab`:** `-0.0051` (`[-0.0128, +0.0077]`)
- **`SLE+E − SLE`:** `-0.0089` (`[-0.0652, +0.0343]`)
- **`SL+E − SL`:** `-0.0011` (`[-0.0104, +0.0130]`)
- **`M1_elab − M1` (on same `1,472` rows):** `+0.0286` (`[+0.0065, +0.0438]`)
- **Spearman correlation (`E_type` vs `text_cos`):** `0.3061`

## Interpretation

The tested `bge-small` type features missed the registered improvement on
historical authored `\uses` edges. The dense type and proof-to-type
comparisons also missed their rules on the tip reference benchmark.
Declaration-name overlap in elaborated signatures yielded the measured
cross-project gains on both corpora. [Tip type embeddings](mathgraph-juw.25.md) ·
[Proof-to-type embeddings](mathgraph-juw.27.md) ·
[Historical signatures](mathgraph-juw.28.md) · [Tip signatures](mathgraph-juw.30.md)

## Provenance and Reproduction

- Preregistration: [mathgraph-juw.34-prereg.md](mathgraph-juw.34-prereg.md) (SHA-256 `a33e11c3813d1ffe4d441102c9865de6e7384b402f1c9b9f17305d96ab1f977f`)
- Type cache (`mathgraph-data/emb/bge-small-types-juw34.npz`, `979` unique strings, `43.5s`): SHA-256 `d32c38fdddcf080866e3f328d1e7d387bf2e346a5200a363d885ff29b9d445c9`
- Canonical scoring: `5.9s` at `ac7f3d6`. The scorer checked the pinned
  juw.28 summary, all `62` retained dump digests, and each scored row's
  frozen statement cosine. The rows and both-covered baseline match juw.28.

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline --with sentence-transformers python -m mathgraph.discovery.type_semantics embed --prereg juw34 --data "$PWD/mathgraph-data"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.type_semantics score --prereg juw34 --data "$PWD/mathgraph-data" --out results/mathgraph-juw.34.json
```

Outputs: [results/mathgraph-juw.34.json](results/mathgraph-juw.34.json), [mathgraph/discovery/type_semantics.py](mathgraph/discovery/type_semantics.py), [tests/test_type_semantics.py](tests/test_type_semantics.py).
