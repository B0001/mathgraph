# Temporal void-closure test

Hypothesis. In statement-level authored dependency DAGs, endpoints of a
detected topological void at a monthly snapshot receive a first-ever authored
dependency within 90 days more often than matched pairs without a void.

## Sampling and extraction

Use the six histories named by the ablation benchmark under
`mathgraph-data/r2/clones/`. Pin their current tips and follow each tip's
first-parent history through its committer date. Use UTC month starts and
skip months without a usable DAG or 90 days of subsequent history. Read only
`blueprint/src/**/*.tex` through Git, with the existing parser, proof collapse,
and authored uses filter. Compare only explicitly and uniquely labeled
statements. An event for an unordered pair is the first observed authored edge
in either direction along the first-parent history, including earlier history
before the first eligible month. Ignore vanished and reintroduced edges.
Month-start exposures may overlap and may share an event, so report distinct
event counts and resample whole projects.

## Comparison and decision

Use the unmodified default detector and deduplicate voids by unordered
middle pair. The risk set consists of currently present labeled endpoints
without a previous edge. Match without replacement within project, month,
undirected distance (2, 3, or at least 4/disconnected), sorted endpoint
degree bins (0, 1, 2–3, 4–7, 8 or more), and directed comparability. In each
stratum, randomly subsample both groups to the smaller group size with fixed
seed 20261130. Use the percentage-point difference in 90-day event rates
pooled over matched exposures. A 10,000-draw percentile interval resamples
eligible projects as whole clusters with the same seed in a new RNG.
Report every project's rates and missing/whether a matching stratum exists.

INCONCLUSIVE if there are fewer than 100 distinct at-risk first edge events
across eligible months, fewer than three projects contributing matched pairs,
or an input/time budget is exhausted. Otherwise SURVIVE only if the pooled
difference is at least one percentage point and its interval excludes zero
on the positive side. KILL otherwise. This tests recorded author behavior.
A newly recorded edge may reflect an edit or relabeling. Six project clusters
limit precision and generalizability.

Use at most 20 wall-clock minutes locally. Emit independent project results,
source tips, per-month counts, distinct event counts and pooled verdict as
`results/discovery-temporal.json`. The harness accepts the registered protocol
digest to protect against edits after scoring begins.
