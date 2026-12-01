Hypothesis: the text ranker is a usable review queue beyond the next commit. On the full candidate set at each origin, MT = S+T surfaces pairs first linked 1-180 days later (juw.14's positives) better than structure alone (M0 = S).

Seen before registration: juw.13 (next-commit queue, M1 vs M0 dR@50 +0.180 on 4 Lean projects) and juw.14 (horizon matched rows, MT vs M0 AP* +0.153 on 7 projects). No horizon queue metric has been computed.

Domain. juw.14's seven evaluation projects (pfr, carleson, FLT, con-nf, sphere-eversion, brownian-motion, infinity-cosmos) and juw.14's origins: the frozen snapshots of juw.6 event commits, excluding origins whose 180-day horizon passes the pinned tip.

Candidates. At origin p of event commit c, all unordered pairs {a, b} that: are both uniquely labeled statements of G_p; are non-adjacent in G_p and were never adjacent before; are not mention-flagged at p; and are not first linked at or before c. Positives: candidates first linked strictly after c and within 180 days of c's commit time. Negatives: every other candidate, including pairs linked after the horizon. Each pair is a positive only at its earliest qualifying origin; at later origins it is dropped from the candidate set. Do not subsample. No Lean requirement.

Model. MT and M0 fitted leave-one-project-out on the frozen juw.14 rows (results/mathgraph-juw.14-rows.jsonl), training on all rows from every other project (including juw.14's non-evaluation projects), training-fold standardization. Assert that recomputing S and text_cos at p for every frozen juw.14 row of the evaluation projects reproduces the frozen values (text_cos to 2e-6 absolute, others to 1e-12).

Metric and decision. Per origin, R@50 = fraction of its positives ranked in the top 50 of all its candidates (ties by expected value, as AP*). Origins with no positive are skipped. dR@50 = mean over projects (origins weighted equally within a project) of R@50(MT) - R@50(M0). 95% interval from 10,000 project-cluster bootstrap draws with Random(SEED).
- SURVIVE if dR@50 >= 0.05 and the lower bound > 0. KILL otherwise.
- INCONCLUSIVE if fewer than 150 positives are scored, fewer than 5 projects have at least 10 scored positives, any check or digest fails, the embedding cache misses, or the budget runs out.

Reported without changing the verdict: P@k and R@k for k in {10, 50, 200}; AP*; the random baseline min(k,n)/n; median and max candidates; reviews per true edge at 50; per-project dR@50; dR@50 split by lag (0-30 vs 30-180 days).

Vectorize pair features in numpy (carleson and pfr origins have 10k+ candidates).

Inputs (mathgraph.cloud_inputs): r2/bare, r3/fresh-clones, r3/fresh-census.json, emb/bge-small-statements.npz.

Shared setup, fixed in advance:
- Code: main at or after 566c036. Reuse mathgraph/discovery/{temporal_cohort,temporal_score,temporal_audit,temporal_horizon,temporal_queue}.py unchanged where possible: replay, Origin, match, lean_index, signature, lean_features, fit, expected_ap (AP*), evaluate, cluster_ci, permutation_null, queue_metrics. RATIO=10, SEED=20261130, lambda=1. Origins are frozen blueprint snapshots (the `parent` field of juw6-events, i.e. temporal_score.replay's origin), never the Git first parent (settled in juw.13).
- Histories: temporal_cohort.histories(MATHGRAPH_DATA); staging drops .git, so pfr/FLT/carleson/con-nf/LeanAPAP/equational_theories replay from r2/bare.
- Text embeddings, where used: Encoder(cache="$MATHGRAPH_DATA/emb/bge-small-statements.npz") from mathgraph.replay (sha256 5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1). Never install sentence-transformers or torch and never call the model; a cache miss is an error and makes the result INCONCLUSIVE.
- Frozen inputs, read from the repo, with digests asserted: results/juw6-events.jsonl (be2454826a5efb41a664cb5d6307eecd1442552c368d878693a5945533901f43), results/juw6-rows.jsonl (2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc), results/juw7-mentions.jsonl (a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5), results/mathgraph-juw.14-rows.jsonl (625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a).
- Mention flags for new rows use juw.7's definition (temporal_audit.parse_mentions at the origin).
- Preregistration: before writing scoring code, copy this description verbatim to sandbox-handoffs/<bead-id>-prereg.md. Pin its sha256 in the harness, and make the harness refuse to run on a digest mismatch.
- Outputs: the harness under mathgraph/discovery/; one small test under tests/; results/<bead-id>.json holding digests, counts, the verdict and every reported metric; the research note sandbox-handoffs/<bead-id>.md with the exact reproduction command, source revision, observed verdict and caveats. Copy the JSON and the note to $MATHGRAPH_ARTIFACT_DIR as well.
- Budget: 60 min wall time, 4 GB RAM, 2 CPUs, numpy only (no new dependencies).
- Verification before handoff: uv run python -m pytest -q tests. Report the actual result.
- The verdict is empirical evidence about authored-edge prediction on the named histories. It is not a proof.
