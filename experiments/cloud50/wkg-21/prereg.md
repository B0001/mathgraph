# Preregistration for mathgraph-wkg.21

Input is the six statement-collapsed authored uses DAGs in
`MATHGRAPH_DATA/cloud50-wkg/blueprints.json`, pinned by the bead's SHA-256.
Use the orientation, node inclusion and project size checks of
`mathgraph.discovery.ablation_bench`. Before this protocol was written,
only the input schema, provenance, and node and edge counts were inspected.

Count each `(u, {a,b}, w)` with edges `u→a, u→b, a→w, b→w` once. Following
the structural closure exclusions in `homology_holes.py`, exclude a motif
if either intermediate reaches the other in one or two directed steps.
The orientation and presence of an edge between the endpoints do not enter
the closure check. Use no semantic distance filter.

The directed wedge totals are the counts of unordered out-stars, unordered
in-stars, and directed two-edge paths. These equal
`sum choose(out,2)`, `sum choose(in,2)`, and `sum in*out`, respectively.
DAGs make every directed two-edge walk a path. Both nulls match these
totals exactly by preserving each vertex's in- and out-degree. The primary
null additionally requires the undirected triangle count to lie within
`max(2, floor(T/20))` of the observed count `T`. The degree-only control has
no triangle constraint and is evaluated with the same observable.

For each project and model, run 64 chains from the observed graph, using
separate PRNG streams seeded by the string `project:model:index` for indices
0 through 63. At each of 50E proposals, where E is the observed edge count,
draw a uniform pair of distinct edge slots and propose exchanging targets.
Reject identity, loop, duplicate, cyclic or out-of-band moves. Rejections
consume proposals. Keep one terminal graph per chain. Report a checkpoint
at 25E proposals. This symmetric swap kernel targets the uniform law
within a connected component of its allowed edge sets. Connectivity and
convergence are unknown.

A chain qualifies if it accepted at least 2E swaps and retains at most
60% of the authored edges at both checkpoint and endpoint. Among such
chains, require absolute median paired retention change from checkpoint
to endpoint at most 5 percentage points, and require at least 32 distinct
terminal graphs. Deduplicate qualified endpoints by first seed. These
diagnostics screen for movement away from the starting graph and late
retention drift, without certifying convergence in triangle or diamond
space. Also report checkpoint and endpoint scores and triangle counts.
Require a valid primary and control for a valid project.

The empirical 95th percentile is the nearest-rank order statistic at rank
`ceil(0.95*n)` of qualifying distinct scores. A valid project supports the
hypothesis only when its observed count strictly exceeds the primary null
percentile. PASS for at least four supporting valid projects, FAIL if at
least four projects are valid but fewer than four support, and INCONCLUSIVE
if fewer than four are valid or any prerequisite or run budget is missed.
The control is descriptive. The verdict applies to the tested snapshots
under this sampling protocol. For projects below the decision threshold,
retain an exact null endpoint at the percentile as evidence. Do not
minimize empirical witnesses because removing edges changes the null
constraints and project-level comparison.

Run serially with no retry or parameter adaptation. Set a 4 GiB address
space ceiling and a 1,500-second deadline. Record full samples separately
from compact evidence. Exhaustively verify counting and swap invariants on
four vertices in the supplied oracle and include a relabeling check.
