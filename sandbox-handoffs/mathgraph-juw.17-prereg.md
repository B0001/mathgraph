Hypothesis: proof text anticipates dependencies that statement text misses. At the origin, the lexical similarity between one endpoint's proof and the other endpoint's statement adds signal beyond statement-to-statement text, on rows where neither proof already references the other.

Seen before registration: juw.7 (proof refs flagged 24 of 77 pfr positives; removing mention-flagged rows did not shrink the gain) and all later outputs. No proof-text feature has been computed.

Rows. juw.6 primary rows with juw7-mentions mention=false (statement and proof refs already excluded): 1,841 rows, 144 positives, four projects. Labels, controls, S and text_cos as frozen.

Feature. At origin p, for each endpoint x, proof(x) = concatenated text of proof blocks with proof_of == x (temporal_audit.parse_mentions's reader), cleaned like statement text. stmt(x) = the "title text" string used for text_cos. proof_x = max(tfidf(proof(a), stmt(b)), tfidf(proof(b), stmt(a))), with TF-IDF defined as: lowercase [A-Za-z]+ tokens of length >= 2, REF dropped, raw counts, IDF = log((1+N)/(1+df)) + 1 over the statement and proof texts of G_p, L2-normalised. A missing proof contributes 0. has_proof = number of endpoints with a nonempty proof (0, 1 or 2) is added alongside proof_x.

Models. MT = S + text_cos; MTP = S + text_cos + proof_x + has_proof. juw.6 fit settings, leave-one-project-out over the four projects.

Decision. D = AP*(MTP) - AP*(MT), commits weighted equally within a project, then projects; 10,000-draw project-cluster bootstrap with Random(SEED).
- SURVIVE if D >= 0.03 and the lower bound > 0. KILL otherwise.
- INCONCLUSIVE if fewer than 40% of positives have at least one endpoint with a nonempty proof at p, on any digest or replay failure, or exhausted budget.

Reported without changing the verdict: MTP - has_proof (proof_x alone added); proof coverage per project for positives and controls; per-project D; a within-commit permutation null for MTP vs MT (1,000 draws).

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
