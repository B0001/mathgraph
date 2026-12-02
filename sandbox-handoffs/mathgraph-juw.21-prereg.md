Hypothesis: adding snapshot document-locality features D = [same_file, same_section, log_doc_gap, norm_doc_gap] to MT = S + text_cos (MTD = S + T + D) improves full-candidate 1-180 day horizon Recall@50 beyond MT (juw.15's surviving review queue).

Domain & candidates: exact juw.15 domain (7 evaluation projects: pfr, carleson, FLT, con-nf, sphere-eversion, brownian-motion, infinity-cosmos; juw.14's frozen origins within 180d of tip; all unordered non-adjacent, never-adjacent, mention-free pairs not linked at or before c, with each pair positive only at its earliest qualifying origin).

Features D at origin p (from temporal_score.snapshot ordered uniquely labeled statements):
- same_file: 1.0 if blk_a.file == blk_b.file else 0.0 (both written into the same temp dir in snapshot);
- same_section: 1.0 if blk_a.section and blk_a.section == blk_b.section else 0.0;
- log_doc_gap: log1p(|pos[a] - pos[b]|), where pos[x] is x's 0-based index in snapshot's statement dict;
- norm_doc_gap: |pos[a] - pos[b]| / max(1, len(statements) - 1).
Populate D on all frozen juw.14 rows by replaying their origins p, vectorize D over full candidate sets, and assert frozen S, text_cos (2e-6), and scalar vs vectorized D (1e-12) on all frozen evaluation rows.

Models: MT = S + T, MD = S + D, MTD = S + T + D, fitted LOPO on frozen juw.14 rows (all projects except held-out project, training-fold standardization, lambda=1.0).

Metric & decision: per-origin R@50 averaged equally over origins within each project, then averaged equally over the 7 evaluation projects, with 10,000-draw project-cluster bootstrap Random(20261130).
- Primary contrast: dR@50 = mean_p (R@50(MTD) - R@50(MT)). SURVIVE if dR@50 >= 0.05 and CI lower bound > 0; KILL otherwise.
- INCONCLUSIVE if <150 positives scored, <5 projects with >=10 positives, or any digest/replay/audit/cache/budget failure.

Reported without changing verdict: MTD - MD (semantic increment over S+D), MD - MT, P@k and R@k for k in {10,50,200}, AP*, reviews_per_true_edge@50, per-project deltas, 0-30d vs 30-180d lag splits, and cross-file (same_file=0) vs same-file (same_file=1) splits.

Budget: 60 min wall time, 4 GB RAM, numpy only. Outputs: sandbox-handoffs/mathgraph-juw.21-prereg.md (sha256 pinned), mathgraph/discovery/temporal_doc_queue.py, tests/test_temporal_doc_queue.py, results/mathgraph-juw.21.json, sandbox-handoffs/mathgraph-juw.21.md.