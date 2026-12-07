# mathgraph-3tz: no Z-acyclic noncollapsible flag 2-complex on 12 vertices

**Verdict: INCONCLUSIVE (no witness).** This is an exhaustive negative through
n = 12. No graph G on at most 12 vertices has a clique 2-complex K(G) that is
Z-acyclic but not collapsible. bw4 (`../wkg-28-minimal`, n ≤ 10) and t98
(`../wkg-28-n11`, n = 11) cover the smaller cases. The n = 12 case follows
from the reduction in `preregistration.md` and an exhaustive pruned search.
The protocol was frozen at 5b5a0e1 before the scored run.

**Reduction.** If a 12-vertex witness exists, then so does a connected
12-vertex graph G* with these properties:

- every edge lies in at least two triangles;
- the triangle boundaries are linearly independent over GF(2), a hereditary
  property, so G* is K₄-free;
- χ(K(G*)) = 1.

Deleting an edge that lies in exactly one triangle is a collapse, so the
result is still a witness. An edge in no triangle would split off a smaller
witness. `prune.c` enforces these conditions as a geng `PRUNE` hook. The
domain drops from A001349(12) = 164,059,830,476 connected graphs to a pruned
tree that takes 0.31 core-hours.

| run | result |
|---|---|
| validation, masks 1..7 against a Python oracle, n ≤ 10 (`validate.json`) | PASS, 218 s. The n = 10 counts include 2,674,789 for mask 1, 209,840 for mask 2 and 1,243,074 for mask 4 (= bw4 `chi1`). |
| n = 12 edge-limited checks | Mask 1 with 12–15 edges: 654,640 graphs, equal to the oracle. Masks 2 and 3 with 22–24 edges: 49 and 0 graphs, and the mod-64 splits partition the output. |
| scored n = 12, `geng-m7 -cq 12 r/64`, all 64 residues (`result.json`) | 0 graphs in the reduced class, 0 witnesses. 1,101 s of residue time, 8 processes. |

The reduced class is already empty at n ≤ 11. Its intermediate
pre-freeze counts are listed under "Disclosed pre-freeze probes" in the
preregistration. Before the freeze, an independent review checked the proof
and `prune.c`, including a 25,000-graph random harness at n = 11–13. It found
no gap. Its recommendations are in the frozen protocol: binary hashes per
residue, validation of all mask combinations, and the n = 12 checks of the
high word and split level.

## Provenance

- The run used host macOS arm64 at 5b5a0e1. `geng-m7` was built from the
  pinned nauty 2.9.3 tarball (`9fc4edae…1b5b`) with `run.py build`, and its
  SHA-256 is `ff61de1d…10ea`. Plain `geng` is the bw4 Homebrew binary.
- `dirty: true` comes from the untracked `experiments/cloud50/wkg-24-bound/lean/`
  (unrelated work) and from the uncommitted `validate.json` at scoring time
  (`git-status-at-run.txt`).
- Residue files, binaries and the shard summary are in
  `.gc/artifacts/mathgraph-3tz/host-run/` and are not committed.
- The cloud was not used. The bead budgeted for ~1,100 core-hours of brute
  force, but the reduced search took 18 core-minutes on the laptop.
  n = 13 costs about 22 core-hours: two pre-freeze residues took about 80 s
  per 1/1024.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-n12/test_n12.py
A=.gc/artifacts/mathgraph-3tz/host-run
uv run python experiments/cloud50/wkg-28-n12/run.py build --bins $A/bins --out $A/build.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py validate --bins $A/bins --max-n 10 --out experiments/cloud50/wkg-28-n12/validate.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py shard --bins $A/bins --n 12 --mod 64 --shard 0 --shards 1 --procs 8 --out $A/shard-0.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py merge --n 12 --mod 64 $A --out experiments/cloud50/wkg-28-n12/result.json
```
