Hypothesis: on the full candidate set, M1 (S+T+L) surfaces the next commit's authored edges far better than structure alone. This is the practical review-queue question that juw.6's matched controls could not answer.

Domain. juw.7's primary cohort: pfr, FLT, brownian-motion and sphere-eversion. Use their Lean-resolved, mention-free events (juw6-events plus juw7-mentions). Replay histories from r2/bare (pfr, FLT) and r3/fresh-clones.

Candidates. At each event commit c with parent p, the candidates are all unordered pairs {a, b} that meet every condition below:
- both are uniquely labeled statements of G_p;
- both are Lean-resolved at p;
- they are non-adjacent in G_p and were never adjacent earlier;
- the pair is not mention-flagged at p.
The positives are c's eligible events. Every other candidate is a negative. Do not subsample.

Models. M0 = S and M1 = S+T+L, with juw.6's features computed at p. Fit leave-one-project-out on the frozen juw.6 primary rows that are mention-free. This is exactly juw.7's V1 training set: the held-out project is excluded, and standardization uses training-fold statistics. Assert that recomputing the features of every frozen matched row at p reproduces the frozen values.

Metric and decision.
- For each commit: R@50 is the fraction of the commit's positives ranked in the top 50 of all its candidates. Ties are broken by expected value, matching AP*.
- Δ = the mean over the four held-out projects (commits weighted equally within a project) of R@50(M1) - R@50(M0).
- The interval comes from 10,000 project-cluster bootstrap draws with Random(SEED).
- SURVIVE if Δ ≥ 0.05 and the lower bound is above 0. KILL otherwise.
- INCONCLUSIVE if fewer than 100 positives are scored, any check or digest fails, the embedding cache misses, or the budget runs out.

Reported without changing the verdict:
- P@k and R@k for k in {10, 50, 200};
- full-set AP*;
- the random baseline k/|candidates|;
- the median candidate count;
- reviews per true edge at k=50, which is the operational cost.

Budget: 60 min wall time, 8 GB RAM, 2 CPUs. brownian-motion has commits with tens of thousands of candidates, so vectorize the pair features in numpy.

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
