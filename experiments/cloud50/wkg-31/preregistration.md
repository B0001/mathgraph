# mathgraph-wkg.31 preregistration

Given a simple DAG, the output is the subset of input edges preserving all
ordered reachability pairs for which every retained edge is indispensable.
The candidate computes longest-path layers, then batches all possible shortcuts
from a source in one bounded traversal. It tracks later direct targets in a
local bitset. The comparison baseline performs reverse-topological integer
bitset closure and greedily removes covered successors in topological order.
Both methods receive the same sorted adjacency in topological coordinates.
Layer construction is charged to the candidate. NetworkX 3.4.2 supplies the
independent reduction oracle.

Use every upper-triangular DAG on 0 through 5 vertices and all the generated
cases below. The verifier checks that the reduction is an edge subset, each
original edge has a path in the reduction, and removing any retained edge
destroys reachability between its endpoints. Run this on all exact cases and
all generated cases. Also reindex each generated case via a seeded relabeling
and fresh topological sort and check the mapped-back edge set.

Generator version 1 uses Python Random and seeds 0 through 7 for each size.

- Wide layered DAGs at 512, 1024, 2048 and 4096 vertices use layers of width
  n/8. Each vertex selects three distinct successors uniformly from the next
  layer when present. Independently with probability 1/8 it selects one
  uniform successor two layers ahead when present.
- Chain-like DAGs at 64 and 512 vertices have a backbone path. Each eligible
  vertex adds one forward edge with probability 1/4, uniformly at offsets
  2 through min(8, distance to the end).
- Preferential DAGs at 64 and 512 vertices attach each new vertex to up to
  three distinct earlier vertices by sampling from a list with multiplicity
  one plus outdegree. Edges point from the earlier vertices to the new one.

On each wide case take the median of seven in-process timings per method,
after the untimed correctness call, alternating which method runs first.
Use the median of the 32 paired baseline/candidate ratios as the primary
metric and report per-size medians. Time includes production of the reduction
but excludes input normalization, verification and allocation measurement.
In separate calls measure peak traced Python allocation (including output)
using tracemalloc, and require candidate peak at most baseline peak on each
wide case. Also report process high-water RSS. The Linux run caps process
address space at four GiB and sets a 24-minute deadline with a 10-second
hard-kill grace. There is no optimizer or retry loop.

A verified disagreement rejects the hypothesis. Preserve the exact adjacency
and attempt greedy edge-deletion minimization with at most 64 oracle calls
and five seconds between calls, within the overall run deadline. Any incomplete
required correctness, timing, or memory measurement yields INCONCLUSIVE unless
a disagreement already rejects the hypothesis. Otherwise a pooled median
speedup of at least 2x and all memory comparisons passing yields an empirical
PASS. Missing either threshold yields an empirical FAIL. The exhaustive
correctness statement is restricted to the enumerated finite domain.
