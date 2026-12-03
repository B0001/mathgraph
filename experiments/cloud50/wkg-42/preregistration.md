# Does width change predict downstream obligation count?

Freeze this protocol before scoring. Use only the six projects in
`mathgraph.discovery.ablation_bench.PROJECTS`, with its node and edge
counts. Read the statement-collapsed authored uses graphs (prerequisite to
dependent, including isolates) from `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json`.
Require SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`,
the exact project set, unique vertices and edges, known endpoints and acyclicity.

For every authored edge e=(u,v) in each project G, remove only e and retain
all vertices. Width is the maximum number of mutually unreachable vertices,
computed as |V| minus maximum bipartite matching size on strict reachability.
A treated edge increases width upon deletion. An unchanged width defines a
control. A decrease is an implementation error. Measure load on the intact
graph as 1 + the number of strict descendants of v. This counts the immediate
obligation v and every subsequent reachable obligation once, including those
with alternative prerequisite paths. The question concerns downstream scope,
not how many proofs actually fail.

Match within project on the intact graph, using the following fixed rule.

1. Depth is longest path length from any source (sources have depth zero).
   Require both source and target depths to match their counterparts exactly.
2. For each vertex compute total degree (incoming plus outgoing) and directed
   unweighted shortest-path betweenness (endpoints excluded). Use the vertex
   midrank of each feature, divided by the project vertex count. Round
   betweenness to 12 decimal places after normalization before ranking to
   avoid ordering floating-point ties. Compute rank distances as integers
   using twice-midrank units, which preserves all ties.
3. For each treated edge find the unchanged edge(s) at minimum summed absolute
   rank distance across both features and both endpoints. There is no extra
   caliper. Controls may be reused. Keep all ties and use their median load as
   this treated edge's baseline. Each treated edge contributes once regardless
   of tie size. An empty exact-depth stratum yields an unmatched treated edge.
   Record match distances and control reuse so readers can assess comparability.
4. Divide each matched treated load by its baseline. The paired effect estimate
   is the median of these ratios within each project. A ratio of one is parity.
   No pooling, imputation, inference on independent pairs, or fitted tuning.

Support requires a median ratio of at least 1.25 in at least four of the six
projects and at least 20 distinct matched treated edges overall. With complete
inputs, six estimable medians and sufficient matches, missing the four-project
threshold falsifies this empirical decision rule (KILL). Report INCONCLUSIVE
for a missing project median, fewer than 20 matches, a failed prerequisite,
verification error or exhausted budget. Report denominators and reasons.
This is an exhaustive edge census on six frozen graphs and an empirical
cross-project comparison. It makes no temporal or causal prediction.

One deterministic census, no sampling or retries. Maximum 25 minutes of search
and 4 GiB memory, sequential projects and edge deletions. Pre-score checks
compare widths and deletion labels against brute-force antichains on every
forward-edge subset on four vertices (64 fixtures), verify endpoint load and
matching on hand-built cases, and check invariance to vertex relabeling.
On oracle failure stop with the first smallest available witness. For the
empirical comparison report a concrete matched pair or tie set from a
below-threshold project when available, linked to the exact graph by digest
and labels. Shrinking that graph would change the project-level estimand.

From repo root run
`MATHGRAPH_DATA="$PWD/mathgraph-data" MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.42/local" uv run python experiments/cloud50/wkg-42/run.py`.
Write compact settings, versions, revision, per-project metrics and verdict to
`result.json` beside the runner. Write full per-edge widths, matched sets,
loads, distances and execution log in the artifact directory.
