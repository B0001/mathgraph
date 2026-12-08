# Does testing t(e) ≥ 2 and χ = 1 before geng's canonicity test make n = 14 affordable?

Protocol for mathgraph-gdi4 option 1, a follow-up to mathgraph-kivn. It was
frozen before any timing of the new build. A **witness** is a graph G whose
clique 2-complex K(G) is Z-acyclic and not collapsible. 3tz's reduction
shows that a 14-vertex witness exists only if `geng-m7 -c 14` emits a
Z-acyclic graph. Here `geng-m7` is geng with the frozen hook
`../wkg-28-n12/prune.c` as PRUNE. kivn measured about 5,800 host core-hours
for n = 14, from 8 residues, so the figure is indicative.

## Where the cost is

kivn's counting build on n = 13 residue 58 recorded 180.3 M final-level hook
calls for 344,641 level-12 survivors. In nauty 2.9.3 `geng.c`, the
final-level PRUNE runs inside `genextend`/`spaextend`. It runs only after
`accept2` has decided canonicity and after the connectivity test. So every
one of those 180 M calls follows a nauty canonicity decision, and many more
candidate children are tested by `accept2` without reaching PRUNE. geng
also offers `PREPRUNE(gx, n, maxn)`. `accept2` calls it on each candidate
child before refinement, nauty and the connectivity test (`geng.c` lines
1976–1980). All final-level candidates go through `accept2`.

## The change (proof of equal output)

`prune_pre.c` includes the frozen `prune.c` unchanged and adds `mgpre` as
PREPRUNE. At n = maxn only, `mgpre` rejects a graph if some edge lies in
fewer than 2 triangles (`MG_PRE & 2`), or if χ = V − E + T ≠ 1
(`MG_PRE & 4`). At other levels it returns 0. These are exactly the frozen
hook's bits 2 and 4 at maxn. Both are isomorphism invariants of the final
graph gx. geng emits a final graph iff it is accepted as canonical, passes
the connectivity test and is not pruned. Rejecting an invariant property
before or after the canonicity test therefore gives the same output set.
The production candidate `geng-m7p6` (MG_MODE = 7, MG_PRE = 6) must emit
exactly what `geng-m7` emits. It also runs the frozen hook afterwards,
which repeats bits 2 and 4. That cost is small, because few candidates survive to that point.

`mgpre` uses only setword operations and no 128-bit edge indices. The
frozen hook's index range (EIDX > 63) is unaffected.

## Validation (host, before measuring; any failure blocks the verdict)

`run.py validate --max-n 10`, with builds from the pinned nauty 2.9.3
tarball (`9fc4edae…1b5b`):

- For (MG_MODE, MG_PRE) ∈ {(0,2), (0,4), (0,6), (1,4), (2,2), (7,6)}, at
  every n ≤ 10, `geng-mMpQ -cq n` must equal the Python oracle filter, mask
  M|Q, of plain pinned `geng -cq n` (n12's `predicates`). Its r/8 splits
  must partition it, and the plain-geng total must match OEIS A001349.
  Masks 2, 4 and 5 have nonempty outputs, so the test is not vacuous.
- `geng-m2p2 -cq 12 22:24` must equal `geng-m2 -cq 12 22:24` line for line.
  3tz recorded 49 outputs.

Disclosed pre-freeze result: a development build passed this validation
through n = 8, and also passed the n = 12 check with 49 outputs. Neither
`geng-m7p6` nor `geng-m7` has been timed under this protocol.

## Measurement

`run.py measure --procs 4` runs on the host's 4 performance cores. It uses
kivn's preregistered sample: n = 13 mod 1024 with 16 residues, and n = 14
mod 65536 with 8 residues (`z3.N13`, `z3.N14`). For each residue it runs
`geng-m7` and `geng-m7p6` back to back in the same worker. The order
alternates by residue parity. It records child CPU time (user + sys) and
wall time. Each residue must give **output(m7p6) = output(m7)**, line for
line. Residue 58 at n = 13 must yield 0zo's torsion graph `L?qa``{wttym~o`,
which makes the check nonvacuous.

The ratio r_n is ΣCPU(m7p6)/ΣCPU(m7). The projected n = 14 cost is the mean
CPU per residue of m7p6 × 65536 / 3600 core-hours. This figure is
indicative, as in kivn.

Budget: 3 core-hours and 1 hour of wall time for measurement. If the run
goes over budget, it is reported as INCONCLUSIVE and not resampled.

## Decision (the bead's pass rule)

- **PASS**: the projected n = 14 cost for m7p6 is ≤ 300 host core-hours,
  with every output equal. Open an n = 14 bead using `geng-m7p6`.
- **FAIL**: the projection is above 300 core-hours. Record r13, r14 and the
  projection. The speedup composes with any level-(n−1) prune, such as
  mathgraph-wrh1, so report it as a factor for that bead.
- **INCONCLUSIVE (invalid)**: a validation failure, an output mismatch, or
  the budget being exceeded.

This is empirical cost evidence, not a mathematical verdict. Output equality
rests on the argument above and the validation.

## Reproduction

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-pre/test_pre.py
A=.gc/artifacts/mathgraph-gdi4/host-run
uv run python experiments/cloud50/wkg-28-pre/run.py build --bins $A/bins --out $A/build.json
uv run python experiments/cloud50/wkg-28-pre/run.py validate --bins $A/bins --max-n 10 --out experiments/cloud50/wkg-28-pre/validate.json
uv run python experiments/cloud50/wkg-28-pre/run.py measure --bins $A/bins --procs 4 --out experiments/cloud50/wkg-28-pre/result.json
```
