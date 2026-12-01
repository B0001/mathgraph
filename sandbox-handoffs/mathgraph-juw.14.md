# mathgraph-juw.14 horizon test on the text cohort

**SURVIVE.** At the frozen snapshot before an event commit, text similarity
ranks pairs that are first linked later than that commit, but within 180
days, above matched pairs that stay unlinked through that window. MT = S+T
beats M0 = S by **ΔAP\* = +0.153, with a 95% project-cluster interval of
[0.076, 0.234]**. The registered bar was Δ ≥ 0.05 with a lower bound above
0 ([preregistration](mathgraph-juw.14-prereg.md)). The coverage gates were
met: 375 positives across 7 evaluation projects, against required minimums
of 150 and 5.

| Evaluation project | Positives | Origins scored | AP\* M0 | AP\* MT | Δ |
|---|---:|---:|---:|---:|---:|
| pfr | 98 | 16 | 0.194 | 0.232 | +0.038 |
| carleson | 31 | 8 | 0.410 | 0.634 | +0.223 |
| FLT | 54 | 12 | 0.179 | 0.373 | +0.194 |
| con-nf | 22 | 8 | 0.329 | 0.496 | +0.167 |
| sphere-eversion | 21 | 8 | 0.334 | 0.341 | +0.007 |
| brownian-motion | 113 | 24 | 0.247 | 0.352 | +0.105 |
| infinity-cosmos | 36 | 4 | 0.189 | 0.528 | +0.339 |

Five other projects had fewer than 10 positives each, so they contributed
training rows only: LeanAPAP 3, equational_theories 2, unit-fractions 5,
BonnAnalysis 3 and GibbsMeasure 3. That rule was fixed from label counts
before any fit.

## Reported, not used for the verdict

- **Without the largest project.** Dropping brownian-motion, which has 113
  positives, gives Δ = +0.161.
- **Permutation null.** The within-origin label permutation (1,000 draws)
  has median −0.003 and a 2.5–97.5% range of [−0.038, 0.049]. No draw
  reached the observed value.
- **Lag split.** MT against M0, with each lag group scored against all of
  its origin's controls:
  - 0–30 days: +0.130 (295 positives across all projects);
  - 30–180 days: +0.134 (96 positives).

  The longer-lag signal is as large as the short one. Its per-project
  values rest on few positives: con-nf has 1, giving 0.000; brownian-motion
  gives +0.015 and pfr −0.010.
- **Lean arm.** On Lean-resolved rows only, three projects qualified:
  - FLT, 20 positives;
  - brownian-motion, 22;
  - pfr, 14.

  sphere-eversion had 9 and did not qualify. M1 against M0 gives
  +0.098 (pfr +0.005, FLT +0.147, brownian-motion +0.143). ML against M0
  gives +0.042, with pfr at −0.026. That is weaker than juw.7's next-commit
  ML gain of +0.179. Lean-resolved horizon positives are scarce, so treat
  this as a pointer, not a result.

## Counts

Per project, the JSON `counts` field gives origins, origins past the tip,
eligible and dropped positives, controls, the lag split and Lean-resolved
positives. Over all 12 projects:
- 9 origins had horizons past the pinned tip: 1 in pfr, 7 in
  brownian-motion and 1 in GibbsMeasure;
- 18 positives were dropped for lack of a control, 15 of them in pfr.

## Caveats

- **Two projects barely move.** pfr (+0.038) and sphere-eversion (+0.007)
  are near zero. pfr is the project where juw.13's next-commit queue gain
  was largest, so at this horizon its text signal is mostly a next-commit
  effect. Every per-project Δ is positive, but those two would not clear
  the bar on their own.
- **Prior exposure.** infinity-cosmos, which has the largest Δ here, was
  also juw.9's strongest held-out project at the next commit. This test is
  its first horizon look, not its first text look.
- **What the evidence is.** The verdict is empirical evidence about
  authored-edge prediction on these 12 histories. It is not a proof.
  Matched controls answer a ranking question within strata, not the
  full-candidate review-queue question. For that, see juw.13, which is at
  the next commit only.

## Reproduction

The source revision is `66a57f1`. The harness pins the prereg sha256
`845e4822…428712`, the juw.6 and juw.7 frozen inputs, the census and the
bge-small cache. The rows file is `results/mathgraph-juw.14-rows.jsonl`,
with sha256 `62531595…d498633a`, written before scoring. The harness
enforced the 90-minute budget, but the elapsed time was not recorded.

```bash
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run python -m mathgraph.discovery.temporal_horizon \
  --cohort text --data "$PWD/mathgraph-data" --out results/mathgraph-juw.14.json
```
