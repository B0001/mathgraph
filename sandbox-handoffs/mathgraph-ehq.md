# Lean references and later blueprint citations

**Empirical PASS on the three frozen histories.** Within 180 days, authors
added a citation for 3.05% of matched pairs with a Lean reference and 0.070%
of controls. That gives a 43.60× rate ratio. A Lean reference identified a
higher-yield group, though most referenced pairs never received a citation
during the window.

The [registration](mathgraph-ehq-prereg.md) fixes the inputs, sampling order,
decision rule and budgets. The [report](../results/mathgraph-ehq.json) records
the measurements, including all six excluded parents and per-parent counts.

## Primary comparison

At each historical parent, a pair goes from prerequisite to dependent. The
dependent's elaborated Lean value uses a declaration of the prerequisite
directly or through auxiliary declarations. Both statements map to Lean,
their declaration sets are disjoint, and the blueprint lacks that directed
edge. Each matched reference has one to five controls with the same dependent,
similar prerequisite depth, the same in-degree tercile and the same statement
cosine decile. The label records any appearance of the edge at a later
first-parent commit through day 180, even if subsequently removed.

| History | Built / eligible | Added / referenced | Added / controls | Ratio | 95% parent bootstrap |
|---|---:|---:|---:|---:|---:|
| PFR | 32 / 35 | 68 / 3,388 | 11 / 9,319 | 17.00 | 10.31–32.73 |
| FLT | 12 / 14 | 38 / 553 | 0 / 1,992 | ∞ | ∞–∞ |
| Brownian motion | 14 / 15 | 62 / 1,559 | 1 / 5,818 | 231.38 | 80.05–∞ |
| Pooled | 58 / 64 | 168 / 5,500 | 12 / 17,129 | 43.60 | 25.11–93.74 |

The endpoint gate passed with 6,902 of 7,681 resolved statement occurrences
mapped (89.86%, minimum 80%). Failed parents contribute zero mapped endpoints.
There were 168 matched referenced positives (minimum 20). All three lower
bounds exceeded 1.5, with two required. FLT had no control positives in any
of the 10,000 resamples. Infinity reflects that zero denominator. PFR and
Brownian motion alone clear the decision rule.

For example, PFR's `ProbabilityTheory.mutualInformation` already used
`ProbabilityTheory.entropy` at `42aa575e`. The citation from
`information-def` to `entropy-def` appeared at `0a4b141c`. The report's
`sample_anticipated_positives` lists the full commit IDs and Lean path.

## Limits and sensitivity checks

- Parent windows overlap. A single edit can label the same pair at many
  parents, and resampling parents does not remove this dependence. Across
  **all** references, including 1,281 unmatched observations, 200 of 6,781
  were positive. Counting each project and directed pair once, 68 of 878
  were ever positive (23 PFR, 27 FLT, 18 Brownian motion). This descriptive
  count uses a different denominator from the matched comparison.
- Of the 168 matched positives, 111 had a canonical witness depending on
  `sorryAx` and 57 used only standard axioms. Restricting to standard-axiom
  witnesses and their original controls gave 57/4,166 versus 3/12,987
  (59.23×, interval 20.21–∞). A reference can occur while a proof is
  incomplete. These results concern later citations, not proof necessity.
- Giving each matched set equal weight gave 45.61×. Matching on out-degree
  instead gave 21.21× (13.33–42.34). Excluding prior citations, reverse
  edges, reverse Lean references and statement or proof mentions gave
  129/4,828 versus 4/15,343 (102.49×, 39.50–∞). With so few control events,
  the effect size is sensitive to the matching rule.
- The histories are conditional on the earlier juw.28 parent selection,
  successful builds and mapping. This retrospective comparison cannot
  establish causality or prospective accuracy on arbitrary commits.

## Replay and audit

The original scored file is available with
`git show 9614ed3:results/mathgraph-ehq.json`. Replaying at `fed5e43`
reproduced every statistic. Review found that the strict check excluded
reverse references only from the control pool. Revision `27ffe05` applies
the exclusion before computing deciles and assigning either arm. The former
strict result (130/4,828 versus 6/15,307) is superseded. The same revision
orders pooled bootstrap clusters lexicographically by project and then by
first-parent position, retaining the separately specified matching order.
The previous pooled interval was 25.29–92.75. All primary parent counts,
project intervals and the verdict stayed identical.

Run from the repository root with the pinned corpus and retained
`build/ehq-uses` directory. To regenerate dumps separately, see the Linux
container command in the registration and use a fresh output directory.

```bash
export MATHGRAPH_DATA="$PWD/mathgraph-data"
out=$(mktemp -d)
uv run --offline python -m mathgraph.discovery.temporal_elab anticipate \
  --data "$MATHGRAPH_DATA" --out "$out/replay.json"
uv run --offline python -m mathgraph.discovery.verify_ehq --replay "$out/replay.json"
uv run --offline python -m pytest -q tests/test_temporal_elab.py
```

The verifier compares the replay with the saved result except for scorer
revision, elapsed time and peak RSS. It checks all 2,355 first-parent trees
for missed changes, verifies the 58 dump hashes, walks from mapped
declarations to recover the 6,781 references, checks all 151 reported
witness paths and independently recomputes the primary bootstrap from the
parent counts. It also checks direct sorry flags and axiom inclusion on
220,140 recorded value dependencies with both endpoints present. Across the
211,942 declarations, another 132,890 dependency occurrences had targets
absent from the dumps. **Zero** of those were encountered on the registered
walk from mapped declarations through auxiliary constants.

The original report gives the scoring checkout's Lean template hash as
`6c2f0e3f…`. The committed template at replay hashes to `9bebdaa3…`.
The legacy manifests identify individual dump bytes but lack build-time
template hashes. This audit reused those bytes. It cannot attest to a
fresh Lean build or independently reconstruct the transitive axiom sets
of imports. New builds record the template hash per parent.

The retained build manifests sum to 8,304 seconds. Replay at `27ffe05`
took 62.936 seconds with 185,876,480 bytes peak scorer RSS. The original
build logs do not establish peak builder RAM. The registered scorer's
resource check uses recorded build times and scorer RSS.
