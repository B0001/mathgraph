# mathgraph-wkg.5 preregistration

The supplied bead sets the decision rule and budget. Source checkout
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. Generator version 1 is defined
below and implemented in `experiment.py`. This protocol precedes outcome
inspection.

Use one labeled DAG per seed 0 through 127 in each family. Set
`n = 8 + seed % 10` and start a fresh Python `random.Random(seed)`.
Retain repeats. Generate the following edge sets.

- Layered DAG. Draw the layer count uniformly from 2 through 5. Place the
  first vertices one per layer and place each other vertex uniformly.
  Draw an edge probability uniformly from 0.2 to 0.8 once per DAG.
  Sample each possible edge from a lower to any higher layer independently.
- Interval order. Draw two independent integer endpoints from 0 through
  2n inclusive for each vertex, sorting them into a closed interval.
  Put an edge from i to j when i's right endpoint is strictly below j's
  left endpoint.
- Precedence tree. For each vertex j from 1 through n-1, attach it to
  a uniformly chosen earlier parent. Direct edges away from the root.

The baseline uses exact width (maximum antichain cardinality via maximum
bipartite matching on strict comparabilities) and input edge density
`|E| / binom(n, 2)`. Input edge density uses the emitted arcs, so it
depends on the graph representation. Both models also control for n.
The augmented model adds one feature. Let h be the number of vertices on
a longest path. Each vertex contributes one unit of occupancy to every
integer rank in its feasible longest-path interval from 1 plus its longest
incoming path length in edges through h minus its longest outgoing path
length in edges. Normalize the total occupancy across ranks to probabilities
p(r). Use normalized Shannon entropy `-sum(p(r)*log(p(r)))/log(h)`, assigning
zero at h=1.

Count linear extensions by exact subset DP with integer counts. Predict the
natural logarithm of the count using ridge with unpenalized intercept and
penalty 1 on standardized slopes (sum of squared errors plus sum of
squared slopes). Fit feature means and population standard deviations on
training folds only. Use scale 1 for constant columns. Solve the normal
equations by elimination with partial pivoting. Fit each model once per
held-out family with the other two families pooled. Do not tune or clip.
Calculate median absolute log-count error over the entire held-out family.
A fold qualifies if the baseline median is positive and the augmented
median is at most 0.9 times the baseline median. At least two qualifying
folds yield an empirical PASS. Fewer yield FAIL on this domain. Missing
cases, oracle failures or budget shortfalls yield INCONCLUSIVE and require
recording denominators, skipped cases and errors.

Before the search, compare count and width with permutation and antichain
oracles for all forward-edge DAGs through 5 vertices. Also check hand
cases for entropy. During the search, check count, width, density and
entropy under reversed labels once per family (seed 0). Save the original
edges of the largest augmented absolute held-out residual globally, with
ties resolved by family order above and then increasing seed. Export
all held-out residuals. A failed aggregate threshold has no single-DAG
falsifier. If an exact oracle fails, the exhaustive enumeration visits
smaller vertex counts first and supplies the first discrepancy.

Run from the repository root on Linux, once, without optimizer retries.
The cap covers the oracle and search together. The memory limit is a
single-process 4 GiB address-space cap for each sequential Python process.

```sh
d=experiments/cloud50/wkg-05
export PYTHONDONTWRITEBYTECODE=1
timeout -s KILL 1500 sh -ec '
  prlimit --as=4294967296 python3 -m unittest discover -s "$1" -vf
  prlimit --as=4294967296 python3 "$1/experiment.py" --output "$1/verdict.json" --residuals "$MATHGRAPH_ARTIFACT_DIR/wkg-05-residuals.jsonl"
' sh "$d"
```

Pre-search amendment. The initial oracle gate stopped before generating any
cases because the chain entropy hand test compared floating-point values
with exact equality. Use a tolerance for that assertion and allow one
corrected invocation. Search settings and the verdict rule are unchanged.
