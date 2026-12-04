# mathgraph-wkg.45 preregistration

Written on the host on 2026-12-04, before any influence, betweenness or loss
was computed on the frozen graphs. Only the input checksum and the export
schema were inspected. The three cloud attempts stopped at provisioning, two
on the sandbox quota and one before the worker started. None produced research
output.

## Question

On a dependency DAG, an edge's *one-edge lost reachability* L(e) counts the
ordered pairs (x, y), x != y, such that y is reachable from x but no longer
reachable once e alone is deleted. A pair is a "potentially fragile proof
obligation": one statement sits on a dependency path to another through e and
nothing else. This is a reachability notion only. The result makes no claim
that any authored edge is semantically necessary or that any proof is valid or
invalid.

Hypothesis: when a reviewer may inspect 5% of the edges, ranking edges by an
approximate reachability influence captures at least 10% more exact lost
reachability than ranking by edge betweenness with the same budget.

## Domain and residual DAGs

Use the six frozen graphs in `MATHGRAPH_DATA/cloud50-wkg/blueprints.json`,
SHA-256 `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`.
Score each project separately. Validate unique nodes and edges, valid
endpoints, no loops, acyclicity, and the node and edge counts in
`mathgraph.discovery.ablation_bench.PROJECTS`.

For each project and seed 0 through 19, form the residual DAG exactly as
`ablation_bench.run_seed` does: sort the edges, draw `n_masked(m)` (10%,
rounded half up) with `random.Random(seed).sample` and delete them. Keep every
vertex. The 20 residual DAGs per project are the replicates. Every score, the
oracle and every control are computed on the same residual DAG. The masked
edges play no other role, and nothing here predicts missing edges, so this
does not repeat juw.2 to juw.5.

## Scores

- **Oracle.** L(e) for every residual edge, computed exactly by
  reverse-topological bitset closure on the residual and on the residual minus
  e.
- **Approximate influence (candidate).** Subdivide each edge e = (u, v) with a
  new vertex w_e. For a source x, e lies on every x-to-y path exactly when w_e
  dominates y. L_x(e) is the number of original vertices y != x in w_e's
  dominator subtree rooted at x. Draw S = min(16, n) distinct sources uniformly
  with `random.Random("wkg45/sources/<project>/<seed>").sample(sorted_vertices, S)`.
  The score is the sum of L_x(e) over the drawn sources. With all n sources the
  sum equals L(e). The estimate is unbiased after scaling by n/S, and the
  scaling does not change the ranking.
- **Betweenness (baseline).** Directed unnormalized edge betweenness,
  `networkx.edge_betweenness_centrality(residual, normalized=False)`, rounded
  to 9 decimal places before ranking. The rounding keeps floating-point noise
  from splitting exact ties.

## Budget, capture and controls

Use budget k = ceil(5m'/100) for m' residual edges, the same for both methods.
Rank each method's scores in descending order. Edges ranked strictly above the
k-th score are included with weight 1. The tied group at the boundary shares
the remaining budget with equal fractional weights. This gives the exact
expected capture under uniform tie-breaking. *Captured influence* is the sum
over edges of weight times L(e). The cost of reviewing any edge is one.

The edge's two endpoints enter twice. Each lost pair (x, y) charged to e has x
an ancestor of e's tail and y a descendant of its head. The secondary,
descriptive *union capture* counts distinct lost pairs covered by the
weight-1 edges. It is a lower bound when a tied group is split, and the
split weight is reported beside it.

The depth-stratified control is descriptive. An edge's depth is the
longest-path depth of its tail in the residual. For each depth d, give a
uniformly random selection of total weight c_d among the stratum's edges,
where c_d is the candidate's selected weight at depth d. Its expected capture
is c_d times the stratum's mean L. Report this capture for the candidate's
depth profile and, by the same rule, for betweenness's. Also report the
oracle's optimum, the top-k sum of L.

## Decision

For each project, average the candidate's and betweenness's captured
influence over the 20 seeds. A project is eligible if betweenness's mean
capture is positive. A project meets the margin if the candidate's mean is at
least 1.10 times betweenness's.

- **PASS:** at least four projects meet the margin.
- **FAIL:** at least four projects are eligible and fewer than four meet it.
- **INCONCLUSIVE:** a checksum, validation, oracle check or budget failure, or
  fewer than four eligible projects. Record the error, skipped cases and
  denominators.

Pass and fail are empirical results on these six snapshots. Replicates share
most edges, so no independent confidence interval is claimed.

Use one sanity gate. On seed 0 of every project, the all-source dominator sum
must equal the bitset oracle for every edge. Otherwise the result is
INCONCLUSIVE.

Witness: for every project that misses the margin, record the seed with the
lowest candidate/betweenness capture ratio. Save its residual edge list and
both selections with weights and exact L. `verify_witness.py` recomputes L by
brute-force DFS for the recorded edges. No minimization is attempted, because
the claim is aggregate and a sub-instance would not carry it.

## Checks and bounds

`test_run.py` checks the following:

- On all 64 forward-edge subsets of four ordered vertices, the bitset oracle
  and the all-source dominator sum both equal brute-force DFS deletion.
- Fractional tie inclusion matches brute-force averaging over orderings on
  small ties.
- Relabeling a fixed small DAG by a permutation transports L and betweenness.

Run one scoring process with a 1,500-second alarm and a 4 GiB memory budget.
On Linux the address-space limit applies. On macOS, which rejects
RLIMIT_AS, peak RSS is checked. There is no retry, tuning or alternate
parameter. Run from the repository root:

```sh
OPENBLAS_NUM_THREADS=1 MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" \
  MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.45/host}" \
  uv run --locked python experiments/cloud50/wkg-45/run.py
```
