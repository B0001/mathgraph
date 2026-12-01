Hypothesis: the juw.6/juw.7 text signal replicates on blueprint histories that were never used for any juw.6-juw.8 fit, threshold or design choice.

Domain. The fresh histories under r3/fresh-clones at their fresh-census.json heads, with events from results/juw6-events.jsonl:

| Project | Events |
|---|---:|
| emilyriehl/infinity-cosmos | 61 |
| james18lpc/GibbsMeasure | 14 |
| b-mehta/unit-fractions | 10 |
| fpvandoorn/BonnAnalysis | 8 |

PrimeNumberTheoremAnd has 0 events and is excluded. brownian-motion and sphere-eversion are excluded because they were used in juw.6.

Rows. Each event is a positive. Draw 10 matched controls per positive with juw.6's secondary-cohort rule: same commit, same strata, no Lean requirement, Random(SEED) advanced in events-file order. Compute S and T features at the parent commit. Drop mention-flagged rows (juw.7 definition), counting both positives and controls.

Models. M0 = S and MT = S+T, each fit once on ALL frozen juw.6 secondary rows from pfr, carleson, FLT, con-nf and equational_theories that are mention-free under results/juw7-mentions.jsonl. Standardization uses the training statistics. No refitting on the test projects.

Metric and decision. For each test commit with at least one positive and one control, d_c = AP*(MT) - AP*(M0).
- Δ = the mean of d_c over all test commits, each commit weighted equally.
- The interval comes from 10,000 resamples of test commits using random.Random(SEED), taking the 2.5th and 97.5th percentiles.
- SURVIVE if Δ ≥ 0.05 and the lower bound is above 0. KILL otherwise.
- INCONCLUSIVE if any of these holds: fewer than 60 mention-free positives that have at least one control; fewer than 15 scored commits; a replay mismatch with the frozen events; a digest mismatch; an embedding cache miss; the budget is exhausted.

Reported without changing the verdict:
- per-project Δ;
- Δ excluding infinity-cosmos, which dominates the events;
- AP* of each model against the random-order expectation;
- a within-commit label-permutation null with 1,000 draws.

Budget: 30 min wall time, 4 GB RAM, 2 CPUs. Stop at the budget.

Inputs (mathgraph.cloud_inputs): r3/fresh-clones, r3/fresh-census.json, emb/bge-small-statements.npz.

Shared setup, fixed in advance:
- Code: main at or after the commit that adds r2/bare fallback and the embed cache. Reuse mathgraph/discovery/{temporal_cohort,temporal_score,temporal_audit}.py unchanged where possible: replay, Origin, match, lean_index, signature, lean_features, fit, expected_ap (AP*), evaluate, cluster_ci. RATIO=10, SEED=20261130, lambda=1.
- Text features: load Encoder(cache="$INPUTS/emb/bge-small-statements.npz") from mathgraph.replay. Never install sentence-transformers or torch, and never call the model. A cache miss raises an error, and that makes the result INCONCLUSIVE.
- Frozen inputs, read from the repo, with digests asserted:
  - results/juw6-events.jsonl
  - results/juw6-rows.jsonl (sha256 2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc)
  - results/juw7-mentions.jsonl
- Mention flags for new rows use juw.7's definition (temporal_audit.parse_mentions at the parent commit).
- Preregistration: before writing scoring code, copy this description verbatim to sandbox-handoffs/<bead-id>-prereg.md. Pin its sha256 in the harness, and make the harness refuse to run on a digest mismatch.
- Outputs:
  - the harness under mathgraph/discovery/;
  - one small test under tests/;
  - results/<bead-id>.json, holding digests, counts, the verdict and every reported metric;
  - the research note sandbox-handoffs/<bead-id>.md, containing the exact reproduction command, the source revision, the observed verdict and caveats.
  Copy the JSON and the note to $MATHGRAPH_ARTIFACT_DIR as well.
- Verification before handoff: uv run python -m pytest -q tests. Report the actual result.
- The verdict is empirical evidence about authored-edge prediction on the named histories. It is not a proof.