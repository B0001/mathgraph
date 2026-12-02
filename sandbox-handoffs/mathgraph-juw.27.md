# mathgraph-juw.27 Proof Text vs Elaborated Lean Types

**Verdict: KILL.** Adding dense blueprint proof-to-elaborated-type similarity
(`proof_type_max = max(cos(Pa, Eb), cos(Pb, Ea))`) to a baseline containing
structure `S`, statement cosine, `E_cross`, `E_type`, `has_proof`, and
proof-to-statement similarity (`proof_stmt_max`) yielded **`ΔRecall@50 = +0.0037`**
(95% project-cluster CI **`[-0.0022, +0.0096]`**) across the complete `juw.24`
candidate set (`782` Lean-certified missing blueprint edges across `4` tips).
All eligibility and coverage gates passed (`92.33%` positive proof coverage vs
`40%` floor; `0` audit or digest failures).

## Per-Project Results

| Project | Nodes (`with proof`) | Certified (`with proof`) | `no_proof` `R@50` | `base` `R@50` | `aug` `R@50` | `no_proof` `AP*` | `base` `AP*` | `aug` `AP*` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `pfr` | `202` (`179`) | `450` (`444`) | `0.0778` | `0.0911` | `0.0867` | `0.2467` | `0.2997` | `0.2930` |
| `FLT` | `148` (`120`) | `99` (`97`) | `0.1313` | `0.1313` | `0.1313` | `0.1525` | `0.1605` | `0.1568` |
| `RemyDegenne/brownian-motion` | `295` (`179`) | `154` (`119`) | `0.1039` | `0.1364` | `0.1429` | `0.1441` | `0.1993` | `0.1970` |
| `leanprover-community/sphere-eversion` | `63` (`38`) | `79` (`62`) | `0.3671` | `0.3671` | `0.3797` | `0.3852` | `0.3959` | `0.3936` |

- **Primary contrast (`aug − base` `R@50`):** `+0.0037` (`[-0.0022, +0.0096]`) -> **KILL**
- **Proof-statement baseline effect (`base − no_proof` `R@50`):** `+0.0115` (`aug − no_proof`: `+0.0151`), and `AP*` rose in all four projects (`+0.0530` on `pfr`, `+0.0552` on `brownian-motion`) when adding `proof_stmt_max`, whereas adding `proof_type_max` slightly *lowered* `AP*` in all four projects (`-0.0067` `pfr`, `-0.0037` `FLT`, `-0.0023` `brownian-motion`, `-0.0023` `sphere-eversion`).
- **32-draw within-project type permutation diagnostic:** `mean_perm_delta = +0.00372` vs `observed_delta = +0.00368` (`p_ge_observed = 0.59375`), confirming vertex-specific elaborated-type pairing adds no signal beyond generic variance.

## Selected Certified Discoveries and Hard Negatives (`mathgraph-juw.27-witnesses.jsonl`)

Top-50 retrieved certified missing edges (`108` pairs total across `base`/`aug` top-50s, including exact auxiliary chains):
- **`pfr` (`cond-multidist-nonneg` uses `multidist-def`, ranks `4 -> 4`):** `condMultiDist_nonneg` -> `multiDist` (`PFR.MoreRuzsaDist`).
- **`pfr` (`cond-dist-def` used by `gen-ineq`, ranks `43 -> 34`):** `gen_ineq_00` (`PFR.ImprovedPFR`) -> `condRuzsaDist` (`PFR.ForMathlib.Entropy.RuzsaDist`).
- **`FLT` (ranks `1 -> 1`):** `IsDedekindDomain.HeightOneSpectrum.Extension.adicCompletionSemialgHom_image_adicCompletionIntegers` uses `...adicCompletionSemialgHom` (`FLT.DedekindDomain.Completion.BaseChange`).
- **`brownian-motion` (`thm:IsPavingAnalytic.isCapacitable` uses `def:Capacity`, ranks `3 -> 4`):** `MeasureTheory.IsPavingAnalytic.isCapacitable` -> `MeasureTheory.Capacity`.
- **`sphere-eversion` indirect auxiliary chain (`lem:transfer` uses `def:one_jet_extension`, ranks `6 -> 6`):** `["OneJetSec.localize", "OneJetSec.localize._proof_1", "oneJetExt"]` (`SphereEversion.Global.Relation` -> `SphereEversion.Global.OneJetBundle`).

Hard negatives (top-ranked uncertified pairs, `20` recorded across 4 projects):
- `FLT` rank `2` (`adicCompletionSemialgHom` vs `baseChangeAlgEquiv`): `E_type = 0.987`, `proof_type_max = 0.744` — both live in the same module with shared typeclass signatures without direct proof-term calls.
- `brownian-motion` rank `1` (`def:IsSquareIntegrable` vs `lem:IsPurelyDiscontinuous.stoppedProcess`): `E_type = 0.960`, `proof_type_max = 0.675`.
- `pfr` rank `7` (`cond-distance-lower` vs `tau-def`): `E_type = 0.954`, `proof_type_max = 0.542`.

## Provenance and Reproduction

- Preregistration: [mathgraph-juw.27-prereg.md](mathgraph-juw.27-prereg.md) (SHA-256 `0d070efa1a13984a8e89e7ad81ffc3bd1721f68ea537a8d061d953c2a5de1656`)
- Source revision: `c02cb93` (`1,157` unique proof + raw type strings embedded in `43.0s`; `4.7s` scoring)
- Proof+Type cache (`mathgraph-data/emb/bge-small-proof-type-juw27.npz`): `d90a9e86edec27e80fd243501e3c4815abd8bbfe0b3df6cb0a5cd5e754b841b4`

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline --with sentence-transformers python -m mathgraph.discovery.proof_type_semantics embed --data "$PWD/mathgraph-data"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.proof_type_semantics score --data "$PWD/mathgraph-data" --out results/mathgraph-juw.27.json
```

Outputs: [results/mathgraph-juw.27.json](results/mathgraph-juw.27.json), [results/mathgraph-juw.27-witnesses.jsonl](results/mathgraph-juw.27-witnesses.jsonl), [mathgraph/discovery/proof_type_semantics.py](mathgraph/discovery/proof_type_semantics.py), [tests/test_proof_type_semantics.py](tests/test_proof_type_semantics.py).
