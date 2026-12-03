# Bead triage, 2026-12-03

The backlog review retained all mathgraph research beads. Use `bd show ID` for each bead’s live status.

| Bead | Decision and rationale |
| --- | --- |
| `mathgraph-juw` and `mathgraph-juw.26` | Defer the parent to **2027-03-02**, when its remaining child can score the frozen December 2 queue against subsequently authored edges. The other planned tracks are complete. [Discovery plan](discovery-week-plan-2026-12-03.md) |
| `mathgraph-dr1.3` | Keep the CLI benchmark, recall intervals and status counts. Preserve 27 as the historical cohort. The expanded Arm M contains 283 queries, including 180 from Brownian motion. Identify the cohort behind each reported figure. [Arm M manifest](../results/arm-m.json) |
| `mathgraph-0fz` | Route the label audit to two human reviewers. Regenerate the candidates at the shipped thresholds and preserve the original list for comparison. The coverage change moved the PFR absent arm from five ambiguous cases to four. [Coverage decision](mathgraph-ec7.md) |
| `mathgraph-wkg.15` and `mathgraph-wkg.16` | Retain both. The heat diagonal and four local moments distinguished the same 37 of 91 pairs in `wkg.11`. Signed girth and diameter are separate targets whose tests are still outstanding. [Heat experiment](../experiments/cloud50/wkg-11/report.md) |

**Portfolio follow-up.** If `portfolio-r3m` and `portfolio-dk6` are still pending, close them as superseded by `portfolio-2rv`. That assessment rejected certkit integration for mathgraph abstention. The portfolio tracker was unavailable during the review. Confirm each live status before acting. The decision and affected IDs are recorded in the portfolio repository under `notes/certkit-integration.md` and `notes/freeze-ledger.md`.
