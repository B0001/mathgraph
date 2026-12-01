# juw.6 cohort audit: per-commit first authored edges

**Registered verdict: SUFFICIENT for both the text cohort and the Lean-resolved cohort.**
The [protocol](mathgraph-juw.6-cohort-prereg.md) was committed (2f1ee02) and
its digest was recorded in `mathgraph-juw.6` before counting. No feature was
scored against outcomes. Run time was 121 s wall time with 0.59 GB peak RSS,
within the 60-minute budget.

| Project | Replayed commits | Events | `\lean` tagged | Lean resolved | Max events / commit |
|---|---:|---:|---:|---:|---:|
| pfr | 374 | 302 | 102 | 78 | 125 |
| carleson | 271 | 241 | 8 | 7 | 154 |
| FLT | 240 | 124 | 64 | 52 | 34 |
| con-nf | 192 | 127 | 3 | 3 | 48 |
| LeanAPAP | 77 | 9 | 1 | 1 | 2 |
| equational_theories | 319 | 75 | 6 | 5 | 40 |
| PrimeNumberTheoremAnd | 38 | 0 | 0 | 0 | 0 |
| sphere-eversion | 160 | 31 | 19 | 16 | 6 |
| brownian-motion | 223 | 154 | 47 | 38 | 30 |
| unit-fractions | 45 | 10 | 2 | 2 | 3 |
| infinity-cosmos | 69 | 61 | 1 | 1 | 34 |
| BonnAnalysis | 25 | 8 | 0 | 0 | 4 |
| GibbsMeasure | 75 | 14 | 7 | 7 | 5 |

The audit skipped flt-regular and exponential-ramsey because neither has
`.tex` under `blueprint/src` at its pin.

- **Text cohort.** The six primary projects suffice. Five of them qualify,
  with 869 events among the qualifying projects.
- **Lean-resolved cohort.** The six primary projects do not suffice; only pfr
  and FLT qualify. The rule stops after adding brownian-motion, giving four
  qualifying projects (pfr, FLT, sphere-eversion and brownian-motion) and
  184 events.

## What this means for the scoring prereg

1. **Effective sample size is far below the event count.** Events cluster
   in bulk commits: 125 of pfr's 302 events and 154 of carleson's 241 come
   from a single commit. The scoring stage should weight or resample by
   commit within project, beyond project clustering. Otherwise one chapter
   rewrite will dominate AP.
2. **The two cohorts differ.** Only the Lean-resolved prefix contains the
   four projects with usable Lean coverage. Within it, carleson, con-nf,
   equational_theories, LeanAPAP and PNT contribute almost no Lean-resolved
   events. A fair comparison of text-only and text-plus-Lean models should
   use the Lean-resolved event set for both. The full text cohort can serve
   as a secondary arm.
3. **"Lean" means snapshot line-scanned declaration heads.** No blueprint
   project is elaborated, so juw.6 cannot test elaborated types without a
   separate elaboration bead.
4. **Candidate sets are large.** The median count of non-adjacent labeled
   pairs per event commit ranges from about 270 to 80,000. AP is therefore
   sensitive to how controls are sampled, so the scoring prereg must fix the
   control ratio and matching strata.

Outputs: `results/juw6-cohort.json` (pins, per-project counts, verdicts),
`results/juw6-events.jsonl` (1,156 events: project, commit, parent, time,
pair, Lean flags, candidate count).

```bash
uv run python -m mathgraph.discovery.temporal_cohort --out results/juw6-cohort.json
uv run python -m pytest -q tests/test_temporal_cohort.py
```
