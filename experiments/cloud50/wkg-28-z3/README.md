# mathgraph-kivn: a Z/3 prune does not make n = 14 cheaper

**Verdict: NEGLIGIBLE.** The protocol was frozen at ceb6573 before timing. A
Z/3 prune added to the 3tz hook rejects GF(3)-dependent triangle boundaries
at every geng level. It leaves the cost of the n = 13 and n = 14 searches
unchanged. The cost ratio r = ΣCPU(geng-m15)/ΣCPU(geng-m7) is 1.013 at
n = 13 (16 residues) and 1.035 at n = 14 (8 residues). This is empirical cost
evidence, not a mathematical result.

The preregistration predicted this. GF(2) independence (mask 1) already rules
out integral 2-cycles. Given mask 1, Z/3 can only reject intermediate graphs
with 3-torsion in H₁. The counting builds on n = 13 residue 58 found **none
at any level ≤ 12**. Z/3 rejected exactly one of 230 million hook calls: the
final graph `L?qa``{wttym~o`, 0zo's H₁ = Z/3 graph. That graph was already
not a witness. Since bit 8 runs only on graphs that the frozen bits accept,
its cost is negligible. The n = 14 ratio of 1.035 comes from two residues
(58915, 64937) that ran about 12% slower under m15. The hook counts give no
reason for that cost, so it is attributed to timing noise.

| check | result |
|---|---|
| `validate.json`: masks 7, 8, 9, 15 vs the Python oracle, n ≤ 9; m9 at n = 12 with 12–15 edges | PASS. Masks 8 and 9 agree at every n ≤ 9 (93,410 at n = 9): GF(2) and GF(3) independence coincide there |
| `check-m8` on 2,200 graphs, n = 11–14 (200 relabellings of the torsion graph) | PASS, 734 GF(3)-dependent |
| per residue: output(m15) = GF(3)-filtered output(m7) | holds on all 24. Residue 58 loses the torsion graph |
| n = 13 sample, mean CPU per residue (m7) | 105 s, so the full n = 13 run is about **30 host core-hours** (0zo's probe estimate: 22) |
| n = 14 sample, mean CPU per residue at mod 65536 (m7) | 319 s (155–518 s), so n = 14 is about **5,800 host core-hours**. With 8 residues this is indicative only |

**Where the cost is (n = 13, residue 58, `result.json` → `counts`).** Most
calls come at the last level:

| level | calls | accepted |
|---|---|---|
| 12 | 48.9 M | 344,641 |
| 13 | 180.3 M | 1 |

At n = 13, 78% of hook calls are final-level children of those
344,641 survivors, about 523 per survivor. The frozen hook runs the full
GF(2) elimination before the cheap t(e) ≥ 2 and χ tests. So a hook that
rejects more at level n − 1, or one that tests in a cheaper order at level n,
is the lever. A stronger homological field test is not. The linked bead
records this.

## Provenance

- Host macOS arm64, 4 performance cores (`--procs 4`), at ceb6573. The build
  came from the pinned nauty 2.9.3 tarball (`9fc4edae…1b5b`) and
  `prune_z3.c`, with `geng-m7` `fa3789be…daf6` and `geng-m15` `4a15835f…0d25`.
  The measurement took 2,559 s wall and about 2.4 core-hours, inside the
  3 core-hour budget.
- `dirty: true` reflects the uncommitted `validate.json` at measurement time.
  The tree was clean at run start (`git-status-at-run.txt` is empty).
- Binaries and the log are in `.gc/artifacts/mathgraph-kivn/host-run/` and
  are not committed.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-z3/test_z3.py
A=.gc/artifacts/mathgraph-kivn/host-run
uv run python experiments/cloud50/wkg-28-z3/run.py build --bins $A/bins --out $A/build.json
uv run python experiments/cloud50/wkg-28-z3/run.py validate --bins $A/bins --max-n 9 --out experiments/cloud50/wkg-28-z3/validate.json
uv run python experiments/cloud50/wkg-28-z3/run.py measure --bins $A/bins --procs 4 --out experiments/cloud50/wkg-28-z3/result.json
```
