# mathgraph-gdi4 option 1: PREPRUNE makes the search 2.8× faster, but n = 14 stays over budget

**Verdict: FAIL** under the pass rule frozen at 2899201. The rule required
a projected n = 14 cost of at most 300 host core-hours. The projection is
**2,132 core-hours**.

The change itself works. Final-level calls to the frozen 3tz hook happen
only after geng's canonicity test. Running the same two cheap tests, t(e) ≥ 2
and χ = 1, as geng's `PREPRUNE` lets geng skip that test for most final-level
children. geng emits exactly the same output and needs about 2.8× less CPU
at n = 14. This is empirical cost evidence.

| check | result |
|---|---|
| `validate.json`: 6 (MG_MODE, MG_PRE) builds vs the Python oracle, n ≤ 10, with r/8 partitions | PASS. Counts equal 3tz's masks 2, 4 and 5 (209,840, 1,243,074 and 117,556 at n = 10) |
| `geng-m2p2` = `geng-m2` at n = 12 with 22–24 edges | PASS, 49 graphs |
| output(m7p6) = output(m7) on each of 24 residues | holds on all 24. n = 13 residue 58 keeps `L?qa``{wttym~o` |
| r₁₃ = ΣCPU(m7p6)/ΣCPU(m7), 16 residues mod 1024 | **0.453**. Projected n = 13 cost is 14.0 core-hours, down from 30.9 |
| r₁₄, 8 residues mod 65536 | **0.354**, per-residue range 0.28–0.48. Projected n = 14 cost is 2,132 core-hours, down from 6,024. With 8 residues this is indicative only |

The control's n = 14 estimate of 6,024 core-hours reproduces kivn's 5,800
within residue noise. The run took 1,660 s of wall time and 1.70 core-hours,
inside the 3 core-hour budget.

**Context.** The question this speedup served is now settled without any
n = 14 search. `../wkg-28-g14/` (0fc20df) certifies three 14-vertex
witnesses from arXiv:2611.37649, so the least n is 14. geng-m7p6 is still
the cheapest validated generator for the reduced class. Its outputs equal
geng-m7's, and it would cut a replication of that paper's Theorem 5.2 by
about 2.8×.

## Provenance

- Host: macOS arm64, `--procs 4` on performance cores. Builds came from the
  pinned nauty 2.9.3 tarball (`9fc4edae…1b5b`). Binary hashes are in
  `result.json` → `bins`.
- Checkout 2899201. The tree was clean at run start
  (`git-status-at-run.txt` is empty). `dirty: true` comes from the then
  uncommitted `validate.json`.
- Binaries and the log are in `.gc/artifacts/mathgraph-gdi4/host-run/` and
  are not committed.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-pre/test_pre.py
A=.gc/artifacts/mathgraph-gdi4/host-run
uv run python experiments/cloud50/wkg-28-pre/run.py build --bins $A/bins --out $A/build.json
uv run python experiments/cloud50/wkg-28-pre/run.py validate --bins $A/bins --max-n 10 --out experiments/cloud50/wkg-28-pre/validate.json
uv run python experiments/cloud50/wkg-28-pre/run.py measure --bins $A/bins --procs 4 --out experiments/cloud50/wkg-28-pre/result.json
```
