Hypothesis: the semantic score anticipates authored edges beyond the very next commit, which is less like bookkeeping. Pairs whose first edge comes later, within 180 days, are ranked above matched pairs that are not linked in that window.

Domain. juw.7's primary cohort: pfr, FLT, brownian-motion and sphere-eversion, with histories in r2/bare and r3/fresh-clones. Origins are the parent commits p of juw.6 primary event commits c, taken in replay order.

Positives. A pair {a, b} is a positive at origin p if all of these hold:
- both endpoints are uniquely labeled and Lean-resolved at p;
- the pair is non-adjacent in G_p, was never adjacent before, and is not mention-flagged at p;
- its first authored edge appears in a replayed commit strictly after c, and within 180 days of c's commit time.

Pairs linked AT c are excluded; they were juw.6's target. Each pair contributes one positive row, at the earliest origin where it qualifies. This deduplicates overlapping origins.

Controls. Draw 10 per positive, matched in juw.6's strata at the same origin and meeting the same endpoint conditions. Controls must have no authored edge at c, nor within 180 days after c, nor at any commit before that horizon. Draw with Random(SEED), with positives in replay order. Exclude any origin whose 180-day horizon passes the pinned tip.

Models. M0 = S and M1 = S+T+L, with juw.6's features at p. Refit leave-one-project-out on these horizon rows, with juw.6's fit settings.

Metric and decision.
- Score each origin with AP*; average with commits weighted equally within a project, then average over projects.
- Δ = AP*(M1) - AP*(M0).
- The interval comes from 10,000 project-cluster bootstrap draws with Random(SEED).
- SURVIVE if Δ ≥ 0.05 and the lower bound is above 0. KILL otherwise.
- INCONCLUSIVE if any of these holds: fewer than 100 positives; fewer than 4 projects with at least 10 positives; a digest or replay failure; an embedding cache miss; the budget is exhausted.

Reported without changing the verdict:
- MT and ML, each against M0;
- Δ split by lag (positives linked within 30 days of c versus 30 to 180 days);
- a within-origin label-permutation null with 1,000 draws.

Budget: 60 min wall time, 8 GB RAM, 2 CPUs.

Inputs (mathgraph.cloud_inputs): r2/bare, r3/fresh-clones, r3/fresh-census.json, emb/bge-small-statements.npz.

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
