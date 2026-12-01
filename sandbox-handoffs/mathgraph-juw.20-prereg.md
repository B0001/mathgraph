Hypothesis: on full-candidate 1-180 day horizon review queues (juw.15's domain), the zero-dependency lexical model MX = S + tfidf_cos improves Recall@50 over structure alone (M0 = S), and we measure how close MX comes to semantic MT = S + text_cos.

Domain & candidates: exact juw.15 domain (7 evaluation projects: pfr, carleson, FLT, con-nf, sphere-eversion, brownian-motion, infinity-cosmos; juw.14's frozen origins within 180d of tip; all unordered non-adjacent, never-adjacent, mention-free pairs not linked at or before c, with each pair positive only at its earliest qualifying origin).

Features: S + text_cos (exact juw.15) plus tfidf_cos (exact juw.16 definition: lowercase [A-Za-z]+ runs of length >= 2 from 'title text', dropping REF, raw TF, IDF = log((1+N)/(1+df)) + 1 over the N uniquely labeled statements of G_p, L2-normalized cosine). Populate tfidf_cos on all frozen juw.14 rows by replaying their origins p, vectorize tfidf_cos via stmt_mat @ stmt_mat.T over full candidate sets, and assert frozen S, text_cos (2e-6), and scalar vs vectorized tfidf_cos (1e-12) on all frozen evaluation rows.

Model: M0 = S, MX = S + tfidf_cos, MT = S + text_cos, fitted LOPO on frozen juw.14 rows (all projects except held-out project, training-fold standardization, lambda=1.0).

Metric & decision: per-origin R@50 averaged equally over origins within each project, then averaged equally over the 7 evaluation projects, with 10,000-draw project-cluster bootstrap Random(20261130).
- Primary test (MX vs M0): dR@50_lex = mean_p (R@50(MX) - R@50(M0)). SURVIVE if dR@50_lex >= 0.05 and CI lower bound > 0; KILL otherwise.
- Secondary contrast (MT vs MX): dR@50_sem = mean_p (R@50(MT) - R@50(MX)), reported with 95% CI (and whether MT beats MX by >= 0.03 with CI > 0).
- INCONCLUSIVE if <150 positives scored, <5 projects with >=10 positives, or any digest/replay/audit/cache/budget failure.

Reported without changing verdict: P@k, R@k for k in {10,50,200}, AP*, reviews_per_true_edge@50, per-project deltas, 0-30d vs 30-180d lag splits for M0, MX, MT.

Budget: 60 min wall time, 4 GB RAM, numpy only. Outputs: sandbox-handoffs/mathgraph-juw.20-prereg.md (sha256 pinned), mathgraph/discovery/temporal_lexical_queue.py, tests/test_temporal_lexical_queue.py, results/mathgraph-juw.20.json, sandbox-handoffs/mathgraph-juw.20.md.