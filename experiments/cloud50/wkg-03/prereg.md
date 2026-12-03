# mathgraph-wkg.3 protocol

Before scoring, fix the following design. The graph is the transitive closure
poset of a directed graph with edges only from each layer to the next. Each
sampled edge is therefore a cover. Use seeds 0 through 79 of CPython
random.Random, one graph per seed. Draw the number of layers uniformly from
3 through 6, each layer size independently and uniformly from 2 through 5,
then draw an edge with probability 0.30 for each adjacent-layer pair in
layer/source/target order. Label vertices consecutively in layer order.
Keep isolated vertices and empty graphs. This is generator v1.

For the tested cover u→v from layer i to i+1, keep u fixed and relax the
target to any immediate successor of v in layer i+2. Delete the tested edge
for defining detours. Count the maximum number of two-step paths from u
through distinct other successors of u to distinct allowed targets. This
is the maximum matching between those other successors and the successors
of v along original graph edges. The distinct-target condition prevents
counting branches that all end at a single vertex. High detour means count
at least two. If v has no successors the count is zero.

Compute exact width by Dilworth's theorem using maximum bipartite matching
on strict reachability, recomputed from scratch after each individual cover
removal. A positive label is a strict width increase. Pool all edges of
all 80 graphs. Rank by negative detour count, and compare to negative
outdegree(u) times indegree(v), using degrees in the original cover graph.
For AP, use the sum of precision at each distinct score threshold times
the recall increment, with all edges sharing a score included together.
Pass if detour AP minus degree AP is at least 0.05. Report class counts,
high-detour counts and widths before and after for the smallest sampled
high-detour positive, ordered by (vertex count, edge count, seed, edge).
Also greedily delete vertices, then edges, in increasing label order,
restarting after each accepted deletion, preserving the tested edge,
its width increase and its high detour count. Report the resulting
deletion-minimal subgraph and retain original layer labels. Each successful
step reduces the number of vertices or edges, so the number of such steps
is bounded by the size of the input witness.

Verify exact widths and detour scores independently on all edge subsets of
a three-layer graph with two vertices per layer. Enumerate antichains for
width and enumerate compatible detour path subsets for the detour count.
Check invariance under a bijection that reverses vertex labels, on each
sampled graph. Any failed prerequisite, incomplete search, or absent label
class means INCONCLUSIVE, with counts and errors. Record negative findings
even when the AP threshold is met. The verdict concerns this generated
domain empirically. No optimizer retries, resampling, or threshold tuning.
Maximum graph size is 30 vertices and 125 edges. Apply a 1500-second wall
limit covering the oracle check and search, with a 4 GiB address-space limit
for the serial Python worker. Save per-edge evidence outside the patch.
