Hypothesis: the direction of a new dependency is predictable. Given that {a, b} gets its first authored edge at commit c, a model using structure, text position and Lean kind at the origin p predicts which endpoint uses the other better than the document-order baseline "the statement appearing later in the blueprint uses the earlier one".

Seen before registration: juw.6-juw.14 outputs, all of which score unordered pairs. Edge direction has not been examined.

Instances. Every juw.6 event (results/juw6-events.jsonl, all 12 projects, 1,156 events) whose pair is linked in exactly one direction at c (drop pairs linked both ways and count them). Target y = 1 if the lexicographically smaller label uses the larger one at c (the \uses edge a -> b in G_c where a < b), else 0. Mention-flagged pairs are kept (direction, not existence, is the target); report results with and without them.

Baseline. Document order at p: position of each statement in the concatenated blueprint source (files in path order, blocks in file order). Predict the later statement uses the earlier one. Ties are impossible for distinct blocks.

Model features (antisymmetric: feature(a) - feature(b) for a < b): in-degree, out-degree, depth (longest path to a sink in G_p), descendants count, document position rank (normalised to [0,1] within G_p), statement kind (definition=1, else 0), text length in tokens, and is-Lean-resolved. Logistic regression with juw.6 fit settings, no intercept (antisymmetry), leave-one-project-out over projects with at least 20 instances.

Decision. Accuracy per project (instances weighted equally within a project), then averaged over projects. D = acc(model) - acc(baseline), 10,000-draw project-cluster bootstrap with Random(SEED).
- SURVIVE if D >= 0.05 and the lower bound > 0. KILL otherwise.
- INCONCLUSIVE if fewer than 4 projects have at least 20 instances, on any digest or replay failure, or exhausted budget.

Reported without changing the verdict: baseline accuracy alone (is document order already near-perfect?); per-project accuracies; coefficient signs; accuracy on mention-free instances; the count of both-direction pairs.

Inputs (mathgraph.cloud_inputs): r2/bare, r3/fresh-clones, r3/fresh-census.json.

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
