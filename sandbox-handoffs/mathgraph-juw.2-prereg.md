# mathgraph-juw.2 pre-registration: edge-ablation benchmark of the discovery gap detector on six blueprint graphs

This was written before any method in this protocol was run on any blueprint
graph. No score for these graphs exists, from me or from anyone else.

**What had been seen when this was written:**
- Structural counts only, for the six graphs defined below: nodes, edges,
  acyclicity, weak components and duplicate ids (table below). No masking was
  done and no ranking was computed.
- On the unit-test fixture DAGs (Judson, Virginia SOL; mathgraph-juw.1),
  `gap_detector`'s old default prior *was* the fixture edge list. So its
  Recall@2N there (Judson 1.0, SOL 0.95) measured a leak. With an empty prior
  it gets Judson 0.05 and SOL 0.25 (n=20, seed 42). Those graphs are not part
  of this benchmark. The numbers are stated here because they are the only
  outcome numbers anyone has seen for this method.

**Commit note.** The bead asks for this file to be committed before scoring.
The worker was told not to commit, so it is left in the working tree for the
host to commit. `python -m mathgraph.discovery.ablation_bench` refuses to run
if this file is missing or its sha256 differs from the one pinned in the code.
It records that sha256, the file's mtime and the scoring start time in the
results file.

## Question

Does `mathgraph.discovery.gap_detector` find authored `\uses` edges that have
been hidden from a blueprint's statement graph? And does it find them better
than standard neighbourhood link-prediction baselines do?

## Graphs (read-only inputs)

These are the six blueprints under `$MATHGRAPH_DATA/blueprints/`, at these
checkouts:

| project | commit | .tex files | nodes | edges | DAG | weak components | duplicate ids |
|---|---|---|---|---|---|---|---|
| pfr | 68730da | 19 | 217 | 497 | yes | 1 | 0 |
| carleson | 020d6e5 | 6 | 178 | 220 | yes | 1 | 0 |
| FLT | 4025558 | 23 | 256 | 320 | yes | 11 | 1 |
| con-nf | 55b939a | 16 | 145 | 293 | yes | 2 | 0 |
| LeanAPAP | afafc42 | 13 | 49 | 74 | yes | 1 | 0 |
| equational_theories | 7e276a2 | 33 | 150 | 195 | yes | 6 | 0 |

**Construction, per project:**
- Files: every `*.tex` under `<project>/blueprint/src/`, recursively, in sorted
  order (`mathgraph.recall.tex_files`). The paper sources under `paper/` and
  `latex/` are not used.
- `mathgraph.latex.read_project`, then `mathgraph.graph.build_graph` with no
  aligner.
- Collapse with `mathgraph.recall.collapse(g, {"uses"})`. This is the same
  collapse `recall.statement_graph` uses for cxh.5:
  - proofs are credited to the statement they prove;
  - only `depends_on` edges whose source is `uses`, between two distinct
    theorem/definition statements, are kept.
- Orient prerequisite → dependent (`mathgraph.discovery.publish_hypotheses.graph_from_json`).
  The nodes are the statements that touch at least one kept edge. Statements
  with no `\uses` edge are not nodes.
- FLT's one duplicate `\label` merges into one node, as `collapse` keys by id.

**Count check.** The node and edge counts in the table are pinned in the code.
If a graph does not match them, the run aborts before masking.

## Masking

- Per project, `N = (E + 5) // 10` in integer arithmetic, which is 10% of
  the edges rounded half up. That gives pfr 50, carleson 22, FLT 32, con-nf 29, LeanAPAP 7,
  equational_theories 20.
- **Seeds: 0..19 (20 seeds).** For seed `s` in project `p`:
  - `rng = random.Random(s)`;
  - `masked = rng.sample(sorted(edges), N)`. The draw is uniform, with no
    connectivity constraint (two graphs are not connected to begin with).
  - Then `order = sorted(nodes)` and `rng.shuffle(order)`.
- **Residual graph.** It holds every node, in `order`, and the unmasked edges,
  sorted by their endpoints' positions in `order`. Nodes that lose all their
  edges stay in.
- **Tie-break keys.** After the shuffle, the same `rng` draws one `rng.random()`
  per candidate pair, in the order the candidates are enumerated (`u` over
  `order`, then `v` over `order`). That draw is the tie-break key for every
  method. Each method's ranking is a stable sort of the candidates by
  (score descending, key ascending).

## Candidate sets

- **Acyclic set A** (all baselines): every ordered pair `(u, v)` with `u != v`
  such that:
  - `(u, v)` is not a residual edge;
  - `v` does not reach `u` in the residual graph, so adding `u → v` keeps the
    graph a DAG.

  Pairs where `u` already reaches `v` are included.
- **gap_detector's own set**: as implemented. It is `A` minus the pairs where
  `u` already reaches `v` in the residual graph. It also drops pairs with raw
  score < 0 (`min_score=0.0`). These exclusions are part of the method under
  test. Masked edges that the exclusion makes unreachable count as misses.

## Methods (each ranks its candidates; higher score = more likely)

The undirected residual graph `U` is the residual edges with direction
dropped. `N(x)` is x's neighbours in U and `deg(x) = |N(x)|`.

1. **gap_detector** (the method under test):
   - `GapDetector(residual, canonical_prior=())` with every other parameter at
     its default (`w_overlap=2.0, w_jaccard=3.0, w_spectral=1.5,
     spectral_dims=10`).
   - `.detect_missing_prerequisite_bridges(top_k=None)`.
   - The score is `metadata["raw_score"]`. This is the unrounded score that
     its confidence is a monotone sigmoid of. It was added to the metadata in
     this bead only so that ties break by the shared key. No ranking between
     unequal scores changes.
   - No hypothesis verifier, no voids, no analogies.
2. **common neighbours (CN)**: `|N(u) ∩ N(v)|`.
3. **Adamic–Adar (AA)**: `Σ_{w ∈ N(u) ∩ N(v)} 1 / ln deg(w)`. Every common
   neighbour has `deg ≥ 2`, so the sum is defined.
4. **preferential attachment (PA)**: `deg(u) · deg(v)`.
5. **random**: score 0 for every pair, so the ranking is the tie-break key
   order. That is a uniform random permutation of A.

CN, AA and PA are symmetric. Both orientations of a pair get the same score.
gap_detector's features are symmetric too. Nothing orients the baselines.

## Metric: Recall@2N

For one (project, seed, method):
- `K = 2N`;
- `hits` = the number of masked edges, as ordered pairs `(prerequisite,
  dependent)`, among the method's first `K` ranked pairs;
- `Recall@2N = hits / N`.

The code is `mathgraph.discovery.ablation_harness.compute_recall_at_k(masked,
ranking, K)`. If a method ranks fewer than `K` pairs, the missing slots are
misses.

- **Per project:** mean over the 20 seeds.
- **Pooled:** the unweighted mean of the six per-project means. Each project
  weighs 1, whatever its size.

## Primary contrast, bootstrap, verdict

**Contrast.**
- `Δ_p = mean over seeds of (Recall_gap − Recall_AA)` in project p.
- `Δ = mean_p Δ_p`, which is pooled gap_detector minus pooled AA.

**Project-clustered bootstrap.**
- `B = 10000` replicates, `rng = random.Random(20261130)`.
- Each replicate draws 6 projects with replacement, with
  `rng.choices(projects, k=6)` over the projects in table order, and computes
  the mean of the drawn `Δ_p`.
- The 95% CI is the 2.5th and 97.5th percentiles of the replicates, by linear
  interpolation (`numpy.percentile`, default method).
- Seeds are nested inside projects and are not resampled.

**Verdict (the kill rule, fixed by the bead).** **SURVIVE** if and only if
`Δ ≥ 0.05` **and** the CI's lower bound is `> 0`. Otherwise **KILL**.

**Caveat, stated now.** Six clusters make the percentile bootstrap coarse.
There are at most 462 distinct resamples and the interval undercovers. The
rule is applied as written anyway; it is not re-argued after the result.

## Secondary (reported, not part of the verdict)

- Pooled Recall@2N and its clustered CI for every method. Δ and its CI for
  gap_detector against CN, PA and random.
- **Ceiling.** The fraction of masked edges in gap_detector's own candidate
  set, per project. It measures how much the reachability exclusion costs
  before any scoring.
- **AA-nr.** Adamic–Adar ranked over gap_detector's own candidate set instead
  of A. It separates the exclusion rule from the scoring.
- Per-seed recalls for every method, so any reader can recompute the above.

No other analysis, threshold, method variant or parameter setting is part of
this benchmark. Anything else run after the scores are seen is exploratory and
will be labelled that way.

## Output

`results/discovery-ablation.json` holds:
- the prereg sha256, its mtime and the scoring start time;
- the blueprint commits read with `git -C <project> rev-parse --short HEAD`;
- the graph counts and N per project;
- per-project and per-seed recalls for every method;
- the pooled numbers, Δ and its CI, the secondary numbers;
- `"verdict": "KILL"` or `"SURVIVE"`.

## Exact command

```bash
MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run python -m mathgraph.discovery.ablation_bench --out results/discovery-ablation.json
```
