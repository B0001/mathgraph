# mathgraph-juw.4 pre-registration: homology voids and WL analogies against a degree-preserving null

This was written and committed before either detector was run on any
blueprint graph or on any rewiring of one. No count for these graphs exists.

**What had been seen when this was written:**
- Node and edge counts of the six graphs (table below; identical to
  mathgraph-juw.2) and the blueprint commits.
- Timing of both detectors on synthetic random DAGs with 217 nodes / 497
  edges and invented node names: `detect_topological_voids` ~0.02 s;
  `map_structural_analogies` 0.5 s with few domain-keyword names, 17 s when
  every name carries a domain keyword. Those graphs are not part of this test.

## Question

Do `mathgraph.discovery.homology_holes` and `mathgraph.discovery.analogy_mapper`
emit more (or fewer) structures on the authored blueprint graphs than on
degree-preserving random rewirings of the same graphs? If the observed count
sits inside the null's spread, the detector reports graph density, not
mathematics.

## Graphs (read-only inputs)

Exactly the mathgraph-juw.2 graphs, built by
`mathgraph.discovery.ablation_bench.load_blueprints` (statement-collapsed
`\uses` graphs, prerequisite -> dependent, `$MATHGRAPH_DATA/blueprints/<p>/blueprint/src`).
The run aborts if any count differs.

| project | commit | nodes | edges |
|---|---|---|---|
| pfr | 68730da | 217 | 497 |
| carleson | 020d6e5 | 178 | 220 |
| FLT | 4025558 | 256 | 320 |
| con-nf | 55b939a | 145 | 293 |
| LeanAPAP | afafc42 | 49 | 74 |
| equational_theories | 7e276a2 | 150 | 195 |

All six are DAGs. Both detectors refuse non-DAG input, so the null must stay
acyclic.

## Null: DAG-preserving directed double-edge swaps

Per project `p` with `E` edges, replicate `r` in `0..R-1` (R = 200 by default,
see the runtime rule) uses `rng = random.Random(r)` and:

- `edges = sorted(G.edges())`; `H` is a copy of G (nodes and node names kept).
- Repeat while `done < 10*E` and `tries < 100*E`:
  - `tries += 1`; `i, j = rng.sample(range(E), 2)`; `(a, b), (c, d) = edges[i], edges[j]`.
  - Reject (no change) if `a == c`, `b == d`, `a == d`, `c == b`, or
    `H` already has `a -> d` or `c -> b`.
  - Otherwise replace `a -> b, c -> d` with `a -> d, c -> b`. If `H` now has a
    path `d ~> a` or `b ~> c` (a cycle), undo and reject.
  - Else `edges[i], edges[j] = (a, d), (c, b)`; `done += 1`.
- Every node keeps its in-degree and out-degree and its name; the graph stays
  a simple DAG. The achieved `done` per replicate is recorded; a replicate
  that stops at the try cap is still used, and the minimum `done / E` over all
  replicates is reported.

The same R null graphs serve both detectors.

## Counts (each detector at its own defaults, no parameter touched)

- **homology_holes**: `V(G) = len(detect_topological_voids(G))`
  (`distance_threshold=0.5`, `top_k=None`). This is the number of distinct
  `(u, {a, b}, w)` diamonds `u->a->w, u->b->w` with no `a`-`b` edge and no
  length-2 mediator that pass the detector's own distance threshold.
- **analogy_mapper**: `A(G) = len(map_structural_analogies(G))`
  (`k_hop=1, wl_iterations=2, w_wl=0.4, w_meta=0.6`, `top_k=None`). The mapper
  has no score threshold: every emitted pair (two intra-domain edges in
  different keyword domains with metadata similarity > 0) counts.

Secondary, reported, not in the verdict: for analogy_mapper, the mean
`metadata["wl_similarity"]` over emitted pairs (the only structural
ingredient of its score; undefined, reported as null, when no pair is
emitted), with the same percentile comparison over replicates where it is
defined.

## Per-blueprint test

For detector `X` and project `p`: observed `x = X(G_p)`; null values
`X(H_p,0..R-1)`; `lo, hi = numpy.percentile(null, [2.5, 97.5])` (default
linear interpolation). **Inside** iff `lo <= x <= hi` (inclusive). Outside is
reported with its direction (`above` / `below`) and the two-sided empirical
p = `min(1, 2*min(#(null>=x)+1, #(null<=x)+1)/(R+1))`, for information only.

A degenerate null (lo == hi) with x equal to it is inside: a detector that
returns the same count (e.g. 0) on real and rewired graphs has not
distinguished them.

## Verdict (kill rule fixed by the bead), per detector separately

**KILL** if the observed count is inside the null's central 95% for **>= 4 of
the 6** blueprints. Otherwise **SURVIVE**. Direction does not rescue or
condemn: outside-below counts as outside, as the bead's rule is written, and
the direction is reported.

## Runtime rule (fixed before the run)

- For each (project, detector) the first 5 null replicates are timed. If
  `200 * mean_time > 1800 s`, that cell uses **R = 50** (replicates 0..49)
  instead of 200; otherwise R = 200. The rule is applied mechanically and the
  timing and R used are recorded per cell. Replicates already computed
  beyond 50 are not used in a reduced cell.
- No other early stop. The whole run is expected to finish within 3 h; if it
  has not, it is reported as not finished and nothing is scored from it.

No other analysis, threshold, parameter setting or null model is part of this
test. Anything run after the counts are seen is exploratory and labelled so.

## Output

`results/discovery-null.json`: prereg sha256 / mtime, run start time,
blueprint commits, per project and detector: observed, R, null quantiles
(2.5, 50, 97.5), null min/max/mean, inside, direction, p, timings, swap
statistics; per detector the number inside and the verdict.

## Exact command

```bash
MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run python -m mathgraph.discovery.null_bench --out results/discovery-null.json
```
