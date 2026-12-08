# mathgraph-0zo: no Z-acyclic noncollapsible flag 2-complex on 13 vertices

**Verdict: INCONCLUSIVE (no witness).** This is an exhaustive negative through
n = 13. With bw4 (n ≤ 10), t98 (n = 11) and 3tz (n = 12), no graph on at
most 13 vertices has a clique 2-complex K(G) that is Z-acyclic but not
collapsible. The protocol (`preregistration.md`) was frozen at eb66e3d
before scoring. It reuses the 3tz reduction and the code in `../wkg-28-n12/`
unchanged.

| stage (n = 13) | result |
|---|---|
| residues of `geng-m7 -cq 13 r/1024` | 1024 of 1024, from 4 cloud shards with 256 each |
| `geng-m7` hash across residues | one value, `d9912a91…710c` (pinned) |
| reduced class: GF(2)-independent triangles, every edge in ≥ 2 triangles, χ = 1 | 1 graph |
| Z-acyclic, i.e. witnesses | 0 |

The single graph in the reduced class is `L?qa``{wttym~o`, with V = 13,
E = 40 and T = 28:

```
0-4 0-5 0-9 0-10 0-11 0-12 1-4 1-6 1-8 1-9 1-11 1-12 2-5 2-7 2-8 2-9 2-10 2-12 3-6 3-7 3-8 3-10 3-11 3-12 4-8 4-10 4-12 5-8 5-11 5-12 6-9 6-10 6-12 7-9 7-11 7-12 8-10 8-11 9-10 9-11
```

K(G) has no free edge and is acyclic over Q and GF(2), but H₁ = Z/3
(|det M| = 3). It is therefore not a witness. It is a 13-vertex flag
2-complex with the homology of the mod-3 Moore space M(Z/3, 1), and no
smaller one exists in this class. The reduced class is empty for every
n ≤ 12.

## Provenance

- **Cloud run.** Convoy mathgraph-6kv used shard beads mathgraph-55t, -ozr, -tmk
  and -o08. Each ran in a Docker cloud sandbox with 8 CPUs, 16 GiB and a
  180-minute TTL, driven by the Claude agent (`SBX_AGENT=claude`).
  - Every worker exited 0 with an empty `changes.patch`.
  - Each validated the staged binaries in its sandbox (`validate --max-n 8`,
    PASS) and reached `COMPLETE` with 256 residue files after 130–131 minutes,
    inside the 150-minute limit.
  - All sandboxes were removed, and `sbx --cloud ls` was empty afterwards.
  - Run directories: `.gc/artifacts/mathgraph-{55t,ozr,tmk,o08}/cloud-*/`. The
    residue files are under `x/results/`, extracted from `results.tar.gz`.
- **Cost.** Residue time summed to 195,965 s, or 54.4 sandbox core-hours, within
  the 96 core-hour budget. The longest residue took 342 s. Cloud aarch64 ran
  about 2.4× slower per residue than the host probes, above the planned
  factor of 2. Residues cut off at each 6-minute call boundary were recomputed
  and are not included in that sum.
- **Host spot check.** The independent macOS build of `geng-m7` (3tz,
  `ff61de1d…10ea`) reproduces residue 58, which holds the torsion graph, and
  residue 0, which is empty.
- **Merge.** `dirty: true` in the merge provenance comes from the unrelated
  untracked `experiments/cloud50/wkg-24-bound/lean/` and from this
  uncommitted directory.

```sh
uv run python experiments/cloud50/wkg-28-n12/run.py merge --n 13 --mod 1024 --bead mathgraph-0zo .gc/artifacts/mathgraph-{55t,ozr,tmk,o08}/cloud-*/x --out experiments/cloud50/wkg-28-n13/result.json
```
