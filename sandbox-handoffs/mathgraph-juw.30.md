# mathgraph-juw.30 Elaborated vs Scanned Lean Signatures (`LE` vs `L`)

**Verdict: SURVIVE** (`M1_elab − M1_scan` $\Delta\text{Recall@50} = +0.0385$, 95%
project-cluster CI $[+0.0150, +0.0647]$; $\Delta\text{AP*} = +0.1223$, 95% CI
$[+0.0544, +0.2281]$).

Evaluated across the complete `juw.24` candidate set at all four pinned Lean
project tips (`782` Lean-proof-certified missing dependencies across `pfr`, `FLT`,
`RemyDegenne/brownian-motion`, and `leanprover-community/sphere-eversion`; `4.7s`
runtime, `0.0` max audit difference against scalar `temporal_score.lean_features`
across all `2,782` audited rows).

## Per-Project Results (`Recall@50` / `AP*`)

| Project | Certified | `ST` | `M1_scan` | `M1_elab` | `M1_elab_proof` |
|---|---:|---:|---:|---:|---:|
| `pfr` | `450` | `0.0533` / `0.1794` | `0.0778` / `0.2277` | **`0.1089` / `0.5132`** | `0.1089` / `0.5529` |
| `FLT` | `99` | `0.1616` / `0.1691` | `0.2727` / `0.3252` | **`0.3131` / `0.3810`** | `0.3131` / `0.3873` |
| `brownian-motion` | `154` | `0.1104` / `0.1583` | `0.2403` / `0.3387` | **`0.2468` / `0.3916`** | `0.2597` / `0.4197` |
| `sphere-eversion` | `79` | `0.2532` / `0.3047` | `0.3544` / `0.4598` | **`0.4304` / `0.5549`** | `0.4430` / `0.5752` |

Summary contrasts (`10,000` bootstrap draws, `Random(20261130)`):
- **`M1_elab − M1_scan` (`R@50`, primary):** **`+0.0385`** (`[+0.0150, +0.0647]`) -> **SURVIVE**
- **`M1_elab − M1_scan` (`AP*`):** **`+0.1223`** (`[+0.0544, +0.2281]`)
- **`M1_elab_proof − M1_scan` (`R@50`):** **`+0.0449`** (`[+0.0247, +0.0742]`)
- **`M1_elab_proof − M1_scan` (`AP*`):** **`+0.1459`** (`[+0.0716, +0.2642]`)
- **`M1_elab_proof − M1_elab` (`R@50`):** `+0.0064` (`[0.0000, +0.0128]`)
- **`M1_elab − ST` (`R@50`):** `+0.1302` (`[+0.0795, +0.1670]`)

## Why Elaborated Grounding Beats Scanned Signatures (and Dense Type Embeddings)

1. **Notation expansion unlocks explicit cross-references (`sig_xref_elab`):**
   Line-scanned declaration heads obscure notation-heavy definitions (`I[X : Y | S]`,
   coercions, implicit binders), whereas pretty-printed elaborated types
   (`pp.notation false`, `pp.fullNames true`) expose the exact referenced constants:

   | Project | Scanned `sig_xref` (+ / −) | Elaborated `sig_xref_elab` (+ / −) |
   |---|---:|---:|
   | `pfr` | `0.0400` / `0.0000` | **`0.4000`** / `0.0001` |
   | `FLT` | `0.2020` / `0.0027` | **`0.2727`** / `0.0029` |
   | `brownian-motion` | `0.2208` / `0.0004` | **`0.3312`** / `0.0011` |
   | `sphere-eversion` | `0.3038` / `0.0067` | **`0.4177`** / `0.0079` |

2. **Leave-one-out ablation confirms `sig_xref_elab` carries the signal:**
   - Dropping `sig_xref_elab` from `M1_elab`: **`-0.1322`** `R@50` (`[-0.1917, -0.0825]`, negative in all 4 projects).
   - Dropping `sig_shared_elab`: `-0.0010` (`[-0.0083, +0.0079]`).
   - Dropping `sig_mod_elab`: `-0.0078` (`[-0.0363, +0.0096]`).

3. **Contrast with dense type embeddings (`juw.25`, `juw.27`):**
   Whereas `bge-small` embeddings of elaborated type strings (`E_cross`, `E_type`,
   `proof_type_max`) drown in shared Mathlib typeclass boilerplate (`+0.0024` and
   `+0.0037` `R@50`, both `KILL`), discrete identifier cross-referencing over the
   exact elaborated expressions (`sig_xref_elab`) raises `Recall@50` across every
   project and multiplies `pfr` `AP*` (`0.2277 -> 0.5132`). Combining `M1_elab`
   with prose proof-to-statement cosine (`proof_stmt_max`) raises `AP*` further
   in all four projects (`+0.1459` over `M1_scan`).

## Reproduction

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.elab_sig_ablation \
  --data "$PWD/mathgraph-data" --out results/mathgraph-juw.30.json
```

Outputs: [results/mathgraph-juw.30.json](results/mathgraph-juw.30.json), [mathgraph/discovery/elab_sig_ablation.py](mathgraph/discovery/elab_sig_ablation.py), [tests/test_elab_sig_ablation.py](tests/test_elab_sig_ablation.py).
