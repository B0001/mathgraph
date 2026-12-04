# Preregistration for mathgraph-wkg.7

Written before generating or scoring any benchmark instances. Source checkout
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. This tests deletion sensitivity of
existing edges on synthetic DAGs. The earlier edge masking and temporal replay
protocols concern predicting missing edges. The degree-only null and future
void closure experiments are outside this protocol.

## Domain and generators

Use generator version 1 in `run.py`, with CPython's `random.Random(seed)`
reset for each instance and family. Each family has all seeds 0 through 127,
all held out. Size is (40, 80, 120, 160)[seed % 4]. There is no fitting or
optimizer.

- Small-world DAGs. Start with an undirected ring lattice on vertices
  0 through n-1. Visit each vertex u in ascending order and offsets 1, 2, 3
  in ascending order, giving original edges {u, (u+offset) mod n}. Visit
  these original edges in that same order. With probability 0.15 replace the
  second endpoint with a uniform vertex from the ascending list excluding u
  and its current neighbors, if such a vertex exists. Orient every resulting
  edge from its lower to its higher label.
- Random recursive DAGs. For each vertex v in ascending order from 1, sample
  min(3,v) distinct members of range(v) uniformly without replacement and add
  edges from these parents to v.

## Target, score and baselines

For every existing edge e, the target is the number of distinct ordered
reachable pairs (x,y), x != y, made unreachable by deleting e. Compute it
exactly by reverse-topological bitset closure before and after deletion.

The local interval split score is a bounded-path proxy. For every pair (x,y)
with a directed path of at most three edges, restrict the order interval to
those paths. Count one local split for e if e lies on every such path. Equivalently,
deleting e destroys all paths from x to y within the three-edge limit. Sum
local splits over all ordered pairs. Longer bypasses can make a local split a
false positive, and pairs with only longer paths are outside the score.
The radius of three is fixed before scoring.

Rank descending by each score. Baselines are tail outdegree, endpoint depth
(the sum of the longest source-to-vertex path lengths at the two endpoints),
and directed unweighted edge betweenness (unnormalized and computed exactly
with rational arithmetic, splitting each reachable ordered pair's unit mass
over its shortest paths).

## Decision and evidence

Use k = ceil(m/10) for m edges. At the boundary of either the true or predicted
ranking, give every tied member its uniform fractional inclusion weight.
Recall is the sum of products of true and predicted inclusion weights divided
by k, equivalent to expected recall under independent uniform boundary ties.
Average across graphs equally within each family. Pass only if the interval
score exceeds the strongest family-level baseline by at least 1/10 on each
family, comparing exact rational means. A completed run below that threshold
on any family is a negative empirical result on the tested domain. Missing
cases, failed checks or budget shortfalls give INCONCLUSIVE with denominators,
skips and the error.

Save the three most severe edge misses per family, from any instance. A severe
miss has true inclusion weight 1, interval inclusion weight 0, and exact loss
at least 2. Order by descending loss, then ascending seed and edge. Save
original edge lists and greedily minimize the first witness in each family by
edge deletion with a fixed target, recomputing the severe criterion on each
candidate. Repeat ascending edge scans until a complete scan makes no
deletion, and drop isolated vertices. This gives a one-edge-minimal witness
for the criterion, without a claim of global minimality or generator membership.

Check all forward-edge subsets on four vertices against independent DFS
reachability and capped-path deletion, plus shortest-path enumeration for
betweenness, reversed-label invariance and a tie check. The sole benchmark
attempt uses a 1500-second wall-clock timeout and a four-GiB address-space
limit with one process doing the search. Witness minimization never increases
graph size and performs at most m(m+1)/2 candidate checks per family. Stop
after the prescribed instances and witness checks. Save per-instance metrics
and run logs to MATHGRAPH_ARTIFACT_DIR.
