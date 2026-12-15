# Fill-packing gap ratio search (mathgraph-3e9z)

The searches in `sandbox-handoffs/mathgraph-3e9z-prereg.md` look for a book
G(P) with OPT/PACK ≥ 2.

**Verdicts.**
- Q1 is INCONCLUSIVE: there are no hits.
- Q2 is a KILL by proof (Theorem 5 in `sandbox-handoffs/mathgraph-3e9z.md`):
  books can have OPT/PACK ≥ n/250.

**Files.**
- `run.py`: stages A–D. It writes `result.json`, and writes `witness.json`
  only if there is a hit.
- `posthoc.py` and `posthoc.json`: an exact, standard-library check that the
  UNRESOLVED cells are not hits.
- `test_gap.py`: controls on the lpo5 values 18/14, 24/16 and 24/20, and the
  Fano triangle-level verification.

**Reproduction.**

```bash
uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/run.py      # ~90 min
python3 experiments/cloud50/wkg-27-gap/posthoc.py
uv run --offline --with scipy==1.18.1 --with pytest python -m pytest -q experiments/cloud50/wkg-27-gap/test_gap.py
```

## Follow-up (mathgraph-wens)

The separate [cyclic book](../../../sandbox-handoffs/mathgraph-wens.md)
attains 154/72 on 56 vertices. Run
`uv run python experiments/cloud50/wkg-27-gap/replay_wens.py` from the
repository root to verify the graph, packing and sampled exclusions.

## Cyclic deletions and quotients (mathgraph-bizi)

[All 48,829 distinct cases](../../../sandbox-handoffs/mathgraph-bizi.md)
have OPT/PACK < 2. Replay the saved integer packings and exact coverage
with `uv run python experiments/cloud50/wkg-27-gap/replay_bizi.py`.
