# mathgraph-juw.6 cohort audit pre-registration

This stage counts the denominator for juw.6 before anyone trains or scores
a model. It computes no features against outcomes and no ranking metric.

**What had been seen when this was written.** These are juw.5's monthly-origin
counts (`results/discovery-temporal.json`): 128 distinct at-risk events
(pfr 39, FLT 60, carleson 14, equational_theories 10, con-nf 4, LeanAPAP 1).
Clone shape and pins also had been inspected: seven of the nine
`r3/fresh-clones` have `blueprint/src/**/*.tex`. No per-commit event counts or
Lean-tag coverage had been seen.

**Lean signal disclosure.** No blueprint project has been elaborated. The README
documents the mathlib-only `idx_elaborated` and estimates hours and about
15 GB to build each project. So the only project-level Lean signal available
at snapshot time is `Repo.decls(commit)`. It line-scans `.lean` blobs at that
commit and returns declaration heads, which are source signatures, not
elaborated types. juw.6 must describe its Lean features in these terms. If it
wants elaborated types, it needs a separate bead with an elaboration budget.

## Histories

Primary: the six juw.5 clones under `mathgraph-data/r2/clones/` at the tips
pinned in `mathgraph/discovery/temporal_voids.py`. Expansion: the
`r3/fresh-clones` bare repos at the `head` recorded in
`mathgraph-data/r3/fresh-census.json`, in that file's walk order, skipping any
repo without `.tex` under `blueprint/src` at its pin. Read each history along
the first-parent chain, restricted to commits touching `blueprint/src`.
Parse with the juw.5 reader: the existing parser, proof collapse, the authored
`uses` filter, and only uniquely labeled statements.

## Event definition

The origin for commit c is the graph G_p at the previous commit in the
replay (p), or the empty graph for the first commit. An eligible event is
an unordered pair {a, b} that meets all of these conditions:

- An edge between a and b is present in G_c.
- No edge between a and b was present at any earlier replayed commit.
- Both a and b are nodes of G_p.

The audit counts each pair at most once, at its first edge.
It also records the counts below; they describe the data and do not gate it:

- `lean_tagged`: both endpoints carry a `\lean{}` name in p's blueprint.
- `lean_resolved`: for both endpoints, at least one tagged name resolves in
  `Repo.decls(p)`. The match is on the full name or its unique last
  component.
- Per project: commits with events, the maximum number of events in one
  commit, and the median candidate-set size (non-adjacent labeled pairs in
  G_p) over event commits.

## Sufficiency rule

A project qualifies if it has at least 10 eligible events. The cohort is
SUFFICIENT when qualifying projects together contain at least 100 events
and there are at least four qualifying projects. Evaluate the six primary
projects first. If they are not sufficient, add expansion repos one at a
time in walk order. Stop as soon as the rule holds, or report INSUFFICIENT
when the list is exhausted. In either case, the audit counts every repo in
the list so that the stopping point is auditable. Only the stopped prefix
forms the juw.6 cohort. Also report the same rule restricted to
`lean_resolved` events. That restricted result decides whether juw.6 can
test the Lean signal at all, or only the text signal.

If the replay errors, runs out of budget, or finds a shallow history, it
reports the project as an error. Errors never count as events. The total
budget is 60 wall-clock minutes locally.

## Outputs

`results/juw6-cohort.json` contains the pins, per-project counts, errors,
the stopped prefix and both sufficiency verdicts. `results/juw6-events.jsonl`
holds one row per event with project, commit, parent, time, pair, and the
`lean_tagged` and `lean_resolved` flags. The juw.6 scoring stage freezes
labels from this file. The harness refuses to run if this file's sha256
differs from the digest pinned in the code.

```bash
uv run python -m mathgraph.discovery.temporal_cohort --out results/juw6-cohort.json
```
