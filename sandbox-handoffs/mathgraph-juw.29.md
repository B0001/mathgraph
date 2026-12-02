# Lean certificate replay and blueprint reachability

**Verified at four pinned tips.** All 782 juw.24 certificates replayed.
The direct authored edge is absent in every case. Adding one suggested edge
at a time, 514 preserve existing reachability, 267 create new ordered
prerequisite relations, and one closes a cycle. Of the 782 declaration
mappings, 774 use exact resolved names at both ends. Thirteen witness paths
pass through at least one Lean auxiliary declaration.

| Project | Certified | Already reachable | Extends reachability | Forms a cycle | Extensions in M0 / MT / M1 top 50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PFR | 450 | 323 | 127 | 0 | 0 / 1 / 10 |
| FLT | 99 | 42 | 57 | 0 | 3 / 2 / 9 |
| Brownian motion | 154 | 99 | 54 | 1 | 0 / 0 / 3 |
| Sphere eversion | 79 | 50 | 29 | 0 | 1 / 1 / 13 |

The last column is a descriptive count at the saved stable ranks. Expected
Recall@50 on all certificates is the juw.24 ranking metric. The truth of
a Lean reference concerns the pinned proof or definition. A different proof
may avoid that reference, and a blueprint may intentionally omit it.

## Two exact witnesses from Brownian motion

- **Square-integrable martingales.** `ProbabilityTheory.continuousPart`
  refers through `ProbabilityTheory.continuousPart._proof_2` to
  `ProbabilityTheory.instCompleteSpaceSquareIntegrable`. Adding the blueprint
  edge from `thm:hilbertSpace_L2Martingales` to
  `def:continuousPartSquareIntegrable` adds 511 already-labeled ordered
  prerequisite relations to the transitive closure, the largest individual
  change in this audit. MT ranked it 7,161st in that project.
- **Doob–Meyer decomposition.** The Lean value of
  `ProbabilityTheory.IsLocalSubmartingale.monotone_predictablePart` directly
  refers to `ProbabilityTheory.IsLocalSubmartingale.doob_meyer`. The latter
  theorem is admitted with `sorry` at the pinned tip. The authored
  blueprint already has a three-edge path pointing the other way, from
  `lem:Submartingale.monotone_predictablePart` through
  `lem:limsup_A_n_tau_is_A_tau_ae` and `thm:Doob_Meyer` to
  `thm:local_doobMeyer`. This is a discrepancy between existing proof
  organization and the exposition. Inserting that edge into the blueprint
  unchanged would create a cycle. The result certifies the reference to the
  admitted theorem. The [follow-up axiom audit](mathgraph-juw.32.md) checks
  all 782 recorded paths, including the 511-relation extension above.

Inspect the pinned source for both witnesses:

```bash
git -C mathgraph-data/r3/fresh-clones/RemyDegenne__brownian-motion \
  grep -n -A8 -E '^theorem doob_meyer |^lemma monotone_predictablePart |^noncomputable def continuousPart ' \
  8fd8dc52830cdd07cf9cc8eadd533e284425fa6f -- BrownianMotion/StochasticIntegral
```

## Verification

For a missing edge `u → v` that extends reachability in a DAG, every new
path must use that edge. Thus the new strict relations are exactly
`(Ancestors(u) ∪ {u}) × (Descendants(v) ∪ {v})` minus the old reachability
relation. The harness cross-checks the five largest changes by constructing
the transitive closure after each insertion. The top five gains were 511,
343, 313, 310 and 128. These counts describe separate insertions and can
overlap. Lean checks the reachability identity and cycle criterion for
arbitrary directed relations. [Lean proof and reproduction](mathgraph-juw.31.md)

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --offline python -m mathgraph.discovery.certified_reachability --out results/mathgraph-juw.29.json
```

The input is the four project dumps and the certified labels from
juw.24. The result pins their SHA-256 digests and the source revision
`a1e21fc8cd91def126c89a94c4e6b65dc685050d`. It contains the full Lean
reference paths, both endpoint mappings, and deterministic ranks. The
canonical audit took 1.43 seconds with 108 MiB peak RSS. The focused
Lean-discovery suite passed ten tests.
