Hypothesis: the text gain is semantic, not lexical. On the same matched rows, bge-small cosine (text_cos) beats a TF-IDF cosine of the same statement text at predicting authored edges.

Seen before registration: every juw.6-juw.14 output, in which bge text_cos carries a large share of the gain (juw.7 MT vs M0 +0.111 AP*; juw.14 +0.153). No lexical similarity has been computed on these rows.

Rows. Two frozen row sets, each mention-free: (1) juw.6 primary rows with juw7-mentions mention=false (1,841 rows, 144 positives); (2) the juw.14 horizon rows of its seven evaluation projects plus their non-evaluation training projects (results/mathgraph-juw.14-rows.jsonl). Labels, controls, S and text_cos are used as frozen.

Lexical feature. tfidf_cos(a, b) at the row's origin p: tokens are lowercase [A-Za-z]+ runs of length >= 2 from the same "title text" string that was embedded for text_cos (after the juw.6 reader's cleaning; the REF placeholder token is dropped). Term frequency is raw count; IDF = log((1+N)/(1+df)) + 1 over the N uniquely labeled statements of G_p; vectors are L2-normalised; cosine of the two endpoints. IDF uses only statement text at p, never labels. Assert that the replayed "title text" strings hash to the frozen bge cache keys of each row's endpoints.

Models. M0 = S; MT = S + text_cos; MX = S + tfidf_cos; MTX = S + text_cos + tfidf_cos. juw.6 fit settings; leave-one-project-out over each set's evaluation projects (set 1: juw.7's four primary projects; set 2: juw.14's seven evaluation projects, training on all its rows).

Decision (per set; the verdict is set 1's, set 2 is a replication reported alongside):
- D = AP*(MT) - AP*(MX), origins weighted equally within a project, then projects; 10,000-draw project-cluster bootstrap with Random(SEED).
- SEMANTIC if D >= 0.03 and the lower bound > 0. LEXICAL if D <= -0.03 and the upper bound < 0. EQUIVALENT otherwise.
- INCONCLUSIVE on any digest, replay or cache-key failure, or exhausted budget.

Reported without changing the verdict: MX vs M0, MTX vs MT, per-project D, the within-commit permutation null for MT vs MX (1,000 draws), and the Spearman correlation of text_cos with tfidf_cos over all rows.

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
