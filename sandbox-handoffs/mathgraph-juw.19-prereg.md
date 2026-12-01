Hypothesis: adding juw.17's proof-to-statement TF-IDF similarity and proof count (MTP = S + text_cos + proof_x + has_proof) improves full-candidate 1-180 day horizon Recall@50 beyond MT = S + text_cos (juw.15's surviving review queue).

Domain & candidates: exact juw.15 domain (7 evaluation projects: pfr, carleson, FLT, con-nf, sphere-eversion, brownian-motion, infinity-cosmos; juw.14's frozen origins within 180d of tip; all unordered non-adjacent, never-adjacent, mention-free pairs not linked at or before c, with each pair positive only at its earliest qualifying origin).

Features: S + text_cos (exact juw.15) plus proof_x and has_proof (exact juw.17 definition: concatenated proof blocks with proof_of==x via temporal_audit.read_origin_blocks at origin p, cleaned statement & nonempty proof texts in origin TF-IDF corpus, proof_x = max(tfidf(proof(a), stmt(b)), tfidf(proof(b), stmt(a))), has_proof in {0,1,2}). Compute proof_x and has_proof for all frozen juw.14 rows (training and evaluation) by replaying their origins p, and vectorize proof_x + has_proof over full candidate sets via sparse/dense TF-IDF matrix products.

Model: MT and MTP fitted LOPO on frozen juw.14 rows (all projects except held-out project, training-fold standardization, lambda=1.0). Assert frozen S and text_cos reproduction (text_cos to 2e-6, S to 1e-12) and assert vectorized proof_x/has_proof match scalar origin_features to 1e-12 on all frozen evaluation rows.

Metric & decision: per-origin R@50 averaged equally over origins within each project, then averaged equally over the 7 evaluation projects. dR@50 = mean_p (R@50(MTP) - R@50(MT)), 10,000-draw project-cluster bootstrap with Random(20261130).
- SURVIVE if dR@50 >= 0.03 and CI lower bound > 0.
- KILL otherwise.
- INCONCLUSIVE if <150 positives scored, <5 projects with >=10 positives, <40% positive proof coverage (at least one endpoint with nonempty proof at p), or any digest/replay/audit/cache/budget failure.

Reported without changing verdict: P@k, R@k for k in {10,50,200}, AP*, reviews_per_true_edge@50, MTP-has_proof vs MT (proof_x alone), per-project dR@50, 0-30d vs 30-180d lag splits, positive proof coverage per project.

Budget: 60 min wall time, 4 GB RAM, numpy only. Outputs: sandbox-handoffs/mathgraph-juw.19-prereg.md (sha256 pinned), mathgraph/discovery/temporal_proof_queue.py, tests/test_temporal_proof_queue.py, results/mathgraph-juw.19.json, sandbox-handoffs/mathgraph-juw.19.md.