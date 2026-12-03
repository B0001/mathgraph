# Interval repair preregistration

Protocol for mathgraph-wkg.10, frozen before executing any graph cases. The
budgets, stream count, and 25% threshold come from the bead. The experiment
uses its own graph generator and no corpus inputs.

A graph is a simple directed graph on integer vertex IDs, maintained as a DAG.
A request for an existing edge is an accepted no-op. A self-loop or a request
that closes a directed cycle is rejected without changing the graph or order.
Ranks are positions in the maintained total topological order, initially the
vertex ID order unless an exact case specifies another order.

For a backward request u → v, restrict reachability to ranks [rank(v), rank(u)].
Any old v-to-u path stays in this interval because edges strictly increase in
rank. Forward-only repair searches from v. If u is unreachable, it stably
partitions the interval into nonreachable vertices followed by reachable
vertices. The candidate alternates single vertex expansions forward from v and
backward from u. It rejects on intersecting visited sets. Each frontier's
exhaustion certifies closure under the corresponding in-interval neighbors.
On acceptance, the candidate takes the sorted union of the two visited sets'
old rank slots, fills them with backward vertices followed by forward vertices
(each group in old order), and leaves other slots fixed. Both algorithms
accept an already forward request directly. Fresh Kahn sorting starts over
at each request and validates every emitted order and cycle verdict. For
exact cases, the existence of a compatible permutation independently checks
the Kahn verdict.

Stream generator v1 produces 40 streams, each on 256 vertices with 512 requests.
All start empty. Sparse streams use seeds 0 through 23. Each seed independently
shuffles each consecutive block of 16 IDs to define a hidden topological order.
It samples 512 distinct pairs with initial ID distance at most 16, orients them
by that hidden order, and inserts them in sample order. Eight reverse streams
(seeds 0 through 7) first insert the descending chain from 255 → 254 through
1 → 0, then 257 sampled distinct descending non-chain edges. Eight forced-cycle
streams (seeds 0 through 7) insert one self-loop at 0, then the first 255 pairs
from the sparse generator with each immediate reverse request, then a duplicate
of the last accepted edge. Replay uses Python's seeded random.Random.

Run every stream twice, once with original labels and once with IDs mapped by
x ↦ 255 − x and initial order mapped by the same bijection. Compare cycle
decisions, mapped incremental orders and incremental metrics step by step.
Fresh Kahn breaks ties by ID, so only its validity and cycle decisions are
compared under relabeling. Independently enumerate all loop-free directed
graphs on 1 through 4 vertices, every compatible initial order, and every
ordered request including loops and duplicates. For the empty original graph
start with the supplied order; for nonempty originals load adjacency directly
in that order before the one tested request.

Count distinct touched vertices per request, taking the union of endpoints,
traversal vertices, adjacency entries read (including out-of-interval
neighbors), and vertices read or moved by order repair. Fresh sorting touches
all vertices. Count relabels separately as changed rank positions per vertex.
For primary scoring, sum touched counts per stream, then take the median of
those totals across the 24 original-label sparse streams. Require a candidate
median at most 75% of the forward-only median. Report relabels and per-family
totals as secondary evidence. Use the same fixed-capacity graph and scratch
representation for both incremental methods, with no extra graph-sized
algorithm allocation. Memory equality refers to reserved per-vertex workspace
slots and shared adjacency representation. It excludes measurement and oracle
storage and makes no claim about equality of interpreter heap bytes. Reverse
and forced-cycle families are correctness stress tests.

Any demonstrated incorrect cycle decision, invalid order, or graph mutation
rejects the proposal. On such a failure save a replayable edge-list witness
and greedily remove request or initial-edge entries subject to preserving the
same failure, capped at 64 attempts. If the full denominator is reached but
the primary threshold or the declared equal-memory condition fails, report
an empirical rejection for this candidate. If the run is incomplete without
a decisive correctness failure, report INCONCLUSIVE with counts and error.
A pass is empirical over these streams with an exhaustive finite small-domain
correctness check. Stop within the bead's 25 wall-clock minutes and four GiB
using the command below. There is no optimizer and no retry on the search.

From the checkout root on Linux with Bash:

```bash
(ulimit -v 4194304 && timeout 1500s python -B experiments/cloud50/wkg-10/run.py)
```
