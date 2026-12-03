# Keyword-free matching of prerequisite neighborhoods

**Verdict: KILL.** The matcher retrieved the planted counterpart on its first
choice in 81 of 96 trials. Directed degree retrieved it in 5. All six target
projects cleared the preregistered 0.10 precision gain. On the original
blueprints, neither of the two nominated pairs had the required independent
structural witness. Both conditions were required for a pass.

| Target project | Role hits / trials | Degree hits / trials | Precision@1 gain |
| --- | ---: | ---: | ---: |
| PFR | 14/16 | 0/16 | 0.8750 |
| Carleson | 12/16 | 0/16 | 0.7500 |
| FLT | 15/16 | 0/16 | 0.9375 |
| con-nf | 16/16 | 0/16 | 1.0000 |
| LeanAPAP | 11/16 | 1/16 | 0.6250 |
| equational_theories | 13/16 | 4/16 | 0.5625 |

Each trial copied a synthetic prerequisite neighborhood into two different
blueprints and attached each copy to an independently drawn host. Both methods
ranked every target vertex and returned one. The role matcher also compared
the distributions of directed degrees among each root's parents and children.
This often resolved ambiguity in the planted controls. The degree baseline had
a tie for first on all 96 trials. Paired outcomes and a reproducible missed
plant (PFR, seed 5) are in [result.json](result.json).

## What happened on the real graphs

Of 61,727 eligible cross-project pairs, 42 tied at zero role distance. The
preregistered tie-break selected the two pairs below before revealing their
labels. The witness required a common upstream statement to reach the root
through two distinct immediate prerequisites, with exactly those four edges
on the four statements. The protocol miscounts the possible extra edges in
its explanatory text. With those four edges fixed in a DAG, the only
possible extras are the upstream-to-root shortcut and either orientation
between the two middle statements. The runner enforces the protocol's exact
induced-edge-set definition, which the separate isomorphism check verifies.

- FLT’s `Hurwitz.norm_eq_mul_conj` paired with `kis-thm2` in
  equational_theories. Only `kis-thm2` had the diamond. Its prerequisites
  `eq28770` and `eq2` both depend directly on `magma-def`.
- Carleson’s `first-tree-pointwise` paired with FLT’s
  `Frey_curve_no_trivial_quotient`. Neither root had the diamond.

Thus identical local role distributions can hide different shared ancestry.
The verdict applies to the two nominated pairs under this witness rule.
The remaining tied pairs were outside the review budget. Mathematical
equivalence of statements was outside the experiment.

## Reproduction

From the repository root, with the frozen blueprint export staged locally, run

```bash
uv run python -m pytest -q experiments/cloud50/wkg-43/test_oracle.py
MATHGRAPH_DATA="$PWD/mathgraph-data" MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.43/local" uv run python experiments/cloud50/wkg-43/run.py
MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python experiments/cloud50/wkg-43/verify_result.py
```

The [protocol](preregistration.md) was committed at `deecca6` before scoring.
The recorded run used `2a570d68dcf9753aca325047a657fb972c4d6547`, completed all
96 trials in the six projects, and scored all 61,727 planned real pairs.
The JSON records input and protocol digests, corpus revisions, versions and
resource usage. macOS declined the address-space limit. The observed peak
RSS was 52,936,704 bytes in 0.3521 seconds. The artifact directory holds
`roster.json`, `nominations.json`, `trials.jsonl` and `run.log`. The read-only
verification command checks the tie-break using exact rational histograms
and checks each nominated endpoint by induced-subgraph isomorphism.
