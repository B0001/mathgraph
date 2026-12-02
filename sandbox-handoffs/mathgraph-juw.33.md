# Elaborated signatures recover more witnesses that use standard axioms

**SURVIVE.** Among the 698 juw.32 witness paths using only Lean's standard
axioms, replacing scanned Lean signatures with elaborated signatures
improved project-macro Recall@50 by **0.0539** (95% project-bootstrap interval
**[0.0373, 0.0704]**). All four projects improved, exceeding the registered
0.03 margin for the macro contrast. The code reproduced the original
juw.30 candidate counts, provenance, feature audit, and ranking metrics
exactly before assigning the sensitivity verdict.

| Project | Eligible witnesses | Scanned signatures | Elaborated signatures | Elaborated signatures and proof prose |
| --- | ---: | ---: | ---: | ---: |
| PFR | 450 | 0.0778 | 0.1089 | 0.1089 |
| FLT | 92 | 0.2826 | 0.3261 | 0.3261 |
| Brownian motion | 77 | 0.3247 | 0.3896 | 0.4026 |
| Sphere eversion | 79 | 0.3544 | 0.4304 | 0.4430 |

All candidates stayed in the queue and the original leave-one-project-out
training labels stayed fixed. Recall counts only recorded paths with
verified standard axioms. Those paths are a subset of the complete Lean
reference graph. This study leaves admission status unused in training.

The proof-prose arm adds proof availability and proof-to-statement cosine
to the elaborated-signature model. Its incremental gain was **0.0064**
(95% interval **[0.0000, 0.0128]**). This was the secondary contrast.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --offline python -m mathgraph.discovery.witness_ranking_sensitivity --out results/mathgraph-juw.33.json
```

Inputs include the verified [axiom audit](mathgraph-juw.32.md) and the
frozen [signature ablation](mathgraph-juw.30.md). The run took 4.95 seconds
with 532 MiB peak process RSS at revision `7439cd7`. Results are empirical
for the four pinned tips and their recorded witness paths.
