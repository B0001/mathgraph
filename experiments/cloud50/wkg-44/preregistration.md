# Layer entropy and reachability loss

On the six frozen authored prerequisite → dependent graphs, test whether higher
entropy of the longest-path layers predicts greater reachability loss under
uniform edge deletion, conditional on size and degree. A chain spreads its
vertices over many layers and deleting one edge can sever many ordered pairs.
Parallel paths can preserve reachability. This motivates a direction, not a
universal inequality. The estimand concerns induced neighborhoods and uniform
deletion, not missing-edge retrieval or future authored uses.

## Sampling and controls

Use the SHA-256 and project counts from the bead and ablation_bench.PROJECTS.
Require unique nodes and arcs, valid endpoints and acyclicity. Keep isolates
in the input. In each project visit roots in sorted label order shuffled by
Python Random('wkg44/roots/'+project). For each, take the first 12 vertices
(including the root) in weak BFS order, sorting neighbors by label within
each expansion. Skip short or duplicate vertex sets. Stop after 20 distinct
units or exhausting roots. Use induced directed arcs. Record skips and roots
visited. At most 120 observed units and 120 matched controls. Overlapping units
are descriptive observations; the held-out unit for prediction is a project.

For each unit make one control from the same labeled DAG by 20m double-edge
swap proposals (m arcs), using Random('wkg44/null/'+project+'/'+root). Fix
lexicographic topological order of the original. Draw two distinct arcs from
the sorted current list; exchange heads only for distinct tails and heads,
both new arcs forward and absent, and a weakly connected result. Accept all
such proposals. Retain the terminal state even if unchanged and report swaps
and changed controls. This finite null preserves every in/out-degree and
conditions on a compatible order and connectivity. No mixing claim.

## Measurements

For n vertices, layer j is the set whose longest path ending there has j arcs.
With p_j its fraction of vertices, H = -sum(p_j log p_j)/log n. R counts
distinct reachable ordered pairs of different vertices. For each unit and
its control, for each seed 0..19, shuffle the indices of sorted arcs with
Random(seed), shared by the pair. Delete nested prefixes of lengths
floor((m*q+50)/100) for integer percentages q in {5,10,20}. Measure
F = 1 - R_after/R_before. Score the arithmetic mean of F over all 60 masks.
Keep separate means by rate, and observed-minus-null means for H and F by
project. The primary test uses the authored neighborhoods.

The size/degree OLS design has an intercept, node and arc counts, population
standard deviations of in- and out-degree, and fractions of sources and sinks.
Use numpy.linalg.lstsq with rcond=None for the minimum-norm fit, including
constant/redundant columns. Within each project compute partial Pearson r as
the correlation of H and mean F after separately regressing both on this
design. Eligible projects need at least rank(design)+3 observations and both
residual vectors of Euclidean norm above 1e-10. Report r also on controls by
the same rule as a descriptive comparison.

Hold out each eligible project in turn; train on all observed units in the
other eligible projects with equal weight per row. Predict raw mean F using
the baseline design and again with H appended, without clipping or tuning.
Compute MAE per project, then give equal weight to eligible projects in each
macro MAE. Improvement = 1 - macro augmented MAE / macro baseline MAE.
PASS requires strictly positive partial r in at least four projects and
improvement >= 0.10. A completed comparison missing either threshold is KILL.
Fewer than four eligible projects, a zero baseline MAE, a missing prerequisite,
oracle or budget failure means INCONCLUSIVE; record skips, errors and completed
denominators. A verdict is empirical on this frozen domain.

## Evidence and bounds

Run one scoring process with a 1,500 s alarm, 4 GiB memory budget (RSS checks
where address-space limits are unavailable), and no retries or hyperparameter
search. Verify reachability and layers against direct path enumeration for
all 64 forward-arc subsets on four ordered vertices, analytic chain and
diamond loss, relabeling of metrics under transported masks, and null invariants.
Keep settings, versions, source revisions, denominators, project metrics and
decision in result.json. For a failed sign gate retain the weakest project's
sufficient replay data in the exported unit records; for a failed MAE gate
retain all held-out error totals. A single unit cannot falsify either aggregate
claim. Also retain the smallest available exact *illustration* of a reversed
entropy/loss ordering, if found among an observed/control pair with identical
degrees. For this illustration only, use expected F under one uniformly
deleted edge by enumerating every arc. Start with the first reversing pair
in sampling order, repeatedly drop the first common vertex (label order)
preserving connected graphs, identical labeled in/out-degrees and strict
reversal, stopping at a one-vertex-deletion-minimal pair. Export unit edge
lists, nulls, per-mask counts, model predictions and a run log to
MATHGRAPH_ARTIFACT_DIR. Run from the repository root:

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.44/local" uv run python experiments/cloud50/wkg-44/run.py
```
