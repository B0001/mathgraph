# juw.8: tip-elaborated project types — INCONCLUSIVE on coverage

**Registered verdict: INCONCLUSIVE.** All four projects built and dumped, and every input check
passed: the frozen rows digest, the juw.7 mention digest, and a recomputation of juw.6's scanned L
features, which matched exactly for every row. However, only **18.75%** of mention-free positive
endpoints (54 of 288) received an elaborated type. The [protocol](mathgraph-juw.8-prereg.md)
(committed 8f1d053 before any build) requires at least 50%. No model comparison was run, as the
protocol requires.

| Project | Toolchain | Project decls dumped | Build + dump | Peak disk | Positive endpoints covered | Name fallback rate |
|---|---|---:|---:|---:|---:|---:|
| pfr | v4.36.0-rc2 | 1,275 | 192 s | 7.5 GB | 5 / 106 | 77% |
| FLT | v4.35.0 | 4,448 | 435 s | 8.0 GB | 30 / 86 | 56% |
| brownian-motion | v4.36.0-rc2 | 2,148 | 190 s | 7.6 GB | 13 / 68 | 76% |
| sphere-eversion | v4.35.0 | 1,633 | 192 s | 7.4 GB | 6 / 28 | 76% |

The dump digests are in `results/juw8-elab.json`, and the dumps themselves are in
`mathgraph-data/elab/`. Total build time was 1,009 s, plus 725 s of failed first attempts; the
budget was 10 h. Each `.lake` was deleted after its dump was verified.

## Why coverage failed (post hoc diagnosis)

The table counts the resolved names behind mention-free positive endpoints:

| | elaborated | name not in tip dump | head changed between p and tip | not in tip scan |
|---|---:|---:|---:|---:|
| pfr | 7 | 55 | 63 | 0 |
| FLT | 30 | 35 | 14 | 7 |
| brownian-motion | 13 | 29 | 28 | 0 |
| sphere-eversion | 6 | 24 | 6 | 0 |

Projects rename declarations, move them upstream to Mathlib (pfr's `entropy` family), and edit
statements between the parent commit and the tip. The snapshot rule correctly refuses all of these.
A few misses look like scanner artifacts, such as a doubled namespace in
`IsDedekindDomain.IsDedekindDomain.…`.

Tip elaboration therefore cannot cover the events that matter. They are concentrated where the
blueprint and the formalization were actively changing.

**The useful finding is cost.** With the mathlib cache, a build plus dump at one commit takes 3–7
minutes and about 8 GB of temporary disk. Elaborating at each parent commit is feasible, which
removes the snapshot rule and the residual leak. Follow-up: mathgraph-juw.12.

## Sanity sample

`results/juw8-elab.json` holds 20 declarations per project. The elaborated types are correct:
- notation is resolved, so `=` becomes `Eq`, `∈` becomes `Membership.mem` and `>` becomes `GT.gt`;
- names are fully qualified, for example `MeasureTheory.MeasureSpace`;
- implicit arguments and instance binders are bound explicitly.

The registered check, "the head constant appears in the scanned head", passes for 9–12 of 20 per
project. The misses come from two sources:
- the expected notation difference, `Eq` against `=`;
- the crude conclusion-splitting heuristic, which fails on `→`-chained and `def` types.

Neither indicates an elaboration error.

## Deviations from the protocol (mechanics only)

- **pfr imports.** `PFRPalomar` is a Lake library, not a module, so pfr imports
  `PFR`, `PFRPalomar.Challenge` and `PFRPalomar.Solution`. The module-prefix filter is unchanged.
- **Unbalanced options line.** The first dump attempts failed on an unbalanced parenthesis in the
  options rewrite. That was fixed, and an assertion was added.

Neither change affects the comparison.

```bash
uv run python -m mathgraph.discovery.temporal_elab build
uv run python -m mathgraph.discovery.temporal_elab score --out results/juw8-elab.json
uv run python -m pytest -q tests/test_temporal_elab.py
```
