# mathgraph-wkg.48 preregistration

The checksum, export schema, and historical preparation checks were inspected before writing this protocol. No compartments, holdouts or cut scores were computed.

## Domain and fit

Use the six separate frozen graphs and pinned SHA-256 from the bead. The export is already in the statement-collapsed authored uses orientation of `mathgraph.discovery.ablation_bench.blueprint_graph`. Validate the export declaration, unique nodes and edges, endpoints, absence of loops and original isolates, DAG status, and the six node and edge count pins from `ablation_bench.PROJECTS`. Use source commits and TeX digests from the export. No chapter analysis is planned.

For each project and each seed 0 through 15, number nodes by sorted label. Uniformly sample `(E + 2) // 5` edges from the sorted authored edges with Python's seeded random generator. Keep all vertices in training. Rank hubs by decreasing training total degree and then increasing node number. Delete the top `ceil(n/10)` nodes from training and exclude held-out edges incident to them. Keep post-deletion isolates. The model, hub selection and controls see only training edges.

Build the simple undirected graph joining distinct surviving vertices when one reaches the other by a nonempty directed training path. Maximize the usual undirected modularity at resolution 1 using NetworkX greedy modularity from singletons, stopping when the implementation reaches its local stopping rule (at most n−1 merges, no restarts). Return singletons if there are no reachability pairs. Canonical vertex numbers determine ties. The held-out score is the fraction of surviving authored test edges whose endpoints are assigned different communities. Training modularity and scoring are separate computations.

## Matched baseline and decision

For each training DAG after hub deletion, depth is the longest directed path length from any source to the vertex. Strata are exact depth and the two degree bins, one for in-degree and one for out-degree. For degree d the bin is `d.bit_length()`, so zero is its own bin and positive bins have power-of-two lower bounds. Uniformly permute fitted community labels within each stratum. This preserves each community's size and its joint degree-bin and depth profile exactly. Compute the expected number of crossing edges analytically, using sampling without replacement for two endpoints in the same stratum. This finite expectation needs no sampled null instances.

Aggregate cut counts and expected cut counts over seeds within each project, dividing each by the surviving held-out edge count. An eligible project has a nonempty surviving test set in every seed and positive aggregate expected leakage with at least one held-out edge whose null crossing probability is strictly between zero and one. At least four eligible projects are needed. A project meets the margin if observed cut counts are at most 9/10 of expected counts. PASS if at least four projects meet it, FAIL if at least four are eligible and fewer than four meet it, and INCONCLUSIVE for input or runtime failure or fewer than four eligible projects. Skips and denominators are retained. PASS or FAIL is empirical for this design and these snapshots. Overlapping held-out draws do not support independent confidence intervals.

Check exact tiny reachability and conditioned leakage by enumeration, and relabel while preserving the specified vertex tie ranks. Record a one-edge cut disagreement for a failing project whenever there is an observed crossing with null crossing probability below one. This witness shows a local adverse contribution. The project verdict uses all held-out edges.

Run one bounded search with a 25-minute wall ceiling and a 4 GiB address-space ceiling in the scoring process. No optimizer restarts or alternate parameter searches. Run from the repository root:

```sh
OPENBLAS_NUM_THREADS=1 MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" uv run --locked python experiments/cloud50/wkg-48/run.py
```
