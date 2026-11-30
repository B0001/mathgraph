# mathgraph-juw.2: edge-ablation benchmark for the discovery gap detector

**Verdict: KILL** (`results/discovery-ablation.json`). Prereg
`sandbox-handoffs/mathgraph-juw.2-prereg.md` (sha256 `3ddd65ae…3c9f`) was
committed unchanged before the first blueprint score; the bench refuses to
run on any other hash. Six blueprints, 10% of statement-level `\uses` edges
hidden, seeds 0–19, project-clustered bootstrap (B = 10,000).

| Method | pooled Recall@2N | 95% CI |
|---|---|---|
| gap_detector | 0.008 | [0.002, 0.015] |
| Adamic–Adar | **0.035** | [0.016, 0.058] |
| common neighbours | 0.029 | [0.011, 0.047] |
| preferential attachment | 0.014 | [0.004, 0.027] |
| random | 0.002 | [0.000, 0.004] |

- **Primary contrast** gap_detector − Adamic–Adar: Δ = −0.028, CI
  [−0.047, −0.012]. The rule needed Δ ≥ +0.05 with the CI above 0; the
  detector is reliably *worse* than the simplest neighbourhood baseline, and
  only modestly above random.
- **Per project**, gap_detector is below Adamic–Adar in all six.
- **Ceiling 0.66** [0.55, 0.73]: a third of hidden edges never enter
  gap_detector's candidate set (still reachable through another path, or
  missed outright). Even within its reach it ranks poorly.
- **Order dependence (found while testing):** gap_detector's proposals depend
  on node insertion order. On a 5-node example, one shuffle drops a
  component-bridge edge from its output entirely. The bench shuffles order
  per seed as registered, so this is part of the measured method.

Consequence: mathgraph-juw.3 (temporal holdout) was gated on this bead
surviving and is closed unrun. Every recall here is tiny for every method:
statement-level `\uses` structure is hard to recover from neighbourhoods
alone.

Scored on the Mac, 2026-11-30, in 15 s.
