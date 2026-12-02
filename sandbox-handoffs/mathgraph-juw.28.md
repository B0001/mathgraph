# mathgraph-juw.28 Per-Parent Elaboration via Local Mathlib Mirror

**Verdict: SURVIVE.** Rebuilding `14` of the `17` network-failed parents from
[mathgraph-juw.12](mathgraph-juw.12.md) against a local bare Mathlib mirror raised
mention-free positive endpoint coverage from `63.4%` (`INCONCLUSIVE`) to
**`89.2%`** (`239 / 268` positive endpoints across `62 / 69` Lean 4 parents, gate
`≥ 70%`). Across all three evaluation projects (`pfr`, `FLT`,
`RemyDegenne/brownian-motion`, `116` evaluation positives out of `120` on
built parents), elaborated
Lean signatures `LE` outperformed line-scanned heads `L`:
**`ΔAP*(M1_elab − M1) = +0.0329`**, 95% project-cluster CI **`[+0.0069, +0.0546]`**
(registered threshold: `≥ 0.03` and lower bound `> 0`).

## Primary and Ablation Results (`AP*`)

| Model | Features | `pfr` (`50` pos) | `FLT` (`33` pos) | `brownian-motion` (`33` pos) | 3-Project Mean |
|---|---|---:|---:|---:|---:|
| `M0` | `S` | `0.2087` | `0.2699` | `0.2164` | `0.2317` |
| `ML` | `S + L` (scanned) | `0.4449` | `0.4946` | `0.4062` | `0.4486` |
| `ML_elab` | `S + LE` (elaborated) | `0.4612` | `0.4654` | `0.4823` | `0.4696` |
| `M1` | `S + T + L` (scanned) | `0.4590` | `0.5552` | `0.3617` | `0.4586` |
| **`M1_elab`** | **`S + T + LE` (elaborated)** | **`0.4962`** | **`0.6097`** | **`0.3685`** | **`0.4915`** |
| `M1_elab − sig_jaccard_elab` | `S + T + LE \ {jaccard}` | `0.5064` | `0.6119` | `0.3722` | `0.4968` |
| `M1_elab − sig_xref_elab` | `S + T + LE \ {xref}` | `0.3861` | `0.4392` | `0.3110` | `0.3788` |
| `M1_elab − same_module_elab` | `S + T + LE \ {module}` | `0.4880` | `0.5973` | `0.4486` | `0.5113` |

- **Primary contrast (`M1_elab − M1`):** `+0.0329` (`pfr +0.0373`, `FLT +0.0546`, `brownian-motion +0.0069`), 95% CI `[+0.0069, +0.0546]` -> **SURVIVE**.
- **Leave-one-out confirms `sig_xref_elab` drives the lift:** Dropping `sig_xref_elab` drops `M1_elab − M0` from `+0.2598` to `+0.1471` (`-0.1127` AP\*).
- **Both-covered subset (`1,472` rows, `115` positives):** `ΔAP* = +0.0286`, 95% CI `[+0.0065, +0.0438]` (`pfr +0.0354`, `FLT +0.0438`, `brownian-motion +0.0065`).
- **Within-commit label-permutation null (`1,000` draws):** `[-0.0492, -0.0001, +0.0509]`, `p_ge_observed = 0.080`.

## Build Coverage, Fallbacks, and Residual Failures

- **Built parents:** `62` of `69` Lean 4 parents `OK`. The retained build
  records sum to `25,303s`. Adding the original attempt's `19,062s` and all
  `17` retry durations (`6,836s`) gives `25,898s` (`7.19h / 12.0h`). Nine
  Lean 3 sphere-eversion parents were excluded before building, with `107`
  rows and `10` positives. The two built Lean 4 sphere-eversion parents had
  `4` positives, below the evaluation threshold of `10`.
- **Mapping fallback rate (`23 / 3,409 = 0.67%`):** `FLT` (`0 / 766`), `brownian-motion` (`0 / 829`), `sphere-eversion` (`0 / 99`), `pfr` (`23 / 1,715 = 1.34%`, all `"absent"`, zero `"ambiguous"`).
- **Remaining `7` `FAILED` parents:**
  - `3` `lake build` compile errors (untouched): `FLT@a8c8a84d2d27`, `pfr@055b5f830b00`, `pfr@5223844f9b5a`.
  - `1` dump overrun (untouched): `pfr@3ccb3cf33a6c` (`SIGTERM`, `483s`).
  - `3` mirror-retried failures: `FLT@7c470bcf3ee3` (`DumpDecls_juw12.lean` import conflict `OreLocalization.liftExpand`), `brownian-motion@331382e7c9da` (`lake build` failed), `pfr@fc915be6eee5` (`lake exe cache get`, `24s`).

## Sanity Sample (`tau-def`, `FLT.Mazur_Frey`, `def:RightContinuous`)

- `pfr` `tau-def`: scanned omitted implicit package binder; elaborated reveals `refPackage Ω₀₁ Ω₀₂ G → ... → MeasureTheory.Measure Ω₁ → MeasureTheory.Measure Ω₂ → Real`.
- `FLT` `FLT.Mazur_Frey`: elaborated resolves `FLT.FreyPackage` and `FLT.Qbar` cleanly.
- `brownian-motion` `def:RightContinuous`: elaborated exposes `{ι : Type u_1} → {E : Type u_2} → [TopologicalSpace ι] → [TopologicalSpace E] → [PartialOrder ι] → (ι → E) → Prop`.

## Provenance and Reproduction

- Preregistration: [mathgraph-juw.28-prereg.md](mathgraph-juw.28-prereg.md) (SHA-256 `5b130961527e013af3575c737ae0f3d9c0f4825b1f9c9c732f0d11a5cf305d1b`), `mathgraph-juw.12` backup saved under `mathgraph-data/elab/juw12-attempt/`.
- Protocol & harness: `8aa02ae` (`temporal_elab.py`).

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --offline python -m mathgraph.discovery.temporal_elab \
  score-parents --prereg juw28 --data "$PWD/mathgraph-data" --out results/mathgraph-juw.28.json
```

Outputs: [results/mathgraph-juw.28.json](results/mathgraph-juw.28.json), [mathgraph/discovery/temporal_elab.py](mathgraph/discovery/temporal_elab.py).
