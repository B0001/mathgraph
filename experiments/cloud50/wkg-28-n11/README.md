# mathgraph-t98: no Z-acyclic noncollapsible flag 2-complex on 11 vertices

**Verdict: INCONCLUSIVE (no witness).** This is an exhaustive negative
through n = 11. No connected graph G on at most 11 vertices has a clique
2-complex K(G) that is Z-acyclic but not collapsible. bw4
(`../wkg-28-minimal`) covered n ≤ 10. This run covers n = 11 under the protocol
in `preregistration.md`. The protocol was frozen at 80ce3b6 before any
11-vertex graph was scored.

| stage (n = 11) | count |
|---|---|
| connected graphs (`geng -cq 11 r/512`, all 512 residues) | 1,006,700,565 (= A001349(11)) |
| χ = 1 | 81,681,478 |
| nonempty peel core (bw4 candidates) | 79,037,980 |
| minimal: no vertex with a tree link | 9,719,001 |
| GF(2)-acyclic | 0 |
| witnesses | 0 |

The GF(2) b₂ histogram over minimal candidates is
1: 22,572; 2: 1,200,002; 3: 5,410,551; 4: 2,669,629; 5: 389,541;
6: 25,546; 7: 1,095; 8: 63; 9: 2. Every minimal candidate therefore has
b₁ = b₂ ≥ 1 over GF(2), which rules out Z-acyclicity. Both bw4 homology
implementations ran on 9,450 sampled minimal candidates (every 1000th per
residue). Their GF(2) b₂ agreed with the prefilter on every one. The
preregistration proves the tree-link reduction and the prefilter.

## Validation (n ≤ 10)

`validate.json`, clean checkout 80ce3b6, 967.6 s: PASS. The run reproduces
bw4's `graphs`, `chi1` and `core` totals and its candidate homology
histogram for every n ≤ 10. The prefilter matched bw4's GF(2) b₂ on all
1,125,518 n = 10 core candidates. The lemma checks held on every χ = 1 graph
with a tree-link vertex (1,118,568 at n = 10). For n = 10, the reduction
shrinks the candidate set from 1,125,518 to 124,506.

## Provenance and deviations

- Planned cloud run. Eight shard beads (mathgraph-9zy, -vy5, -93m, -0tk, -aek,
  -jx2, -tlu, -z0c; convoy mathgraph-ttb) were dispatched twice to
  cloud-polecat, and neither attempt scored anything. The first attempt hit a
  runner bug that ecfe1a4 fixes. In the second, every Codex worker stopped at
  the subscription usage limit. All sandboxes were removed.
- Actual run. The same eight `shard` commands ran on the host (macOS arm64,
  8 cores) at ecfe1a4 with `--procs 8` instead of 2. They used the Homebrew
  `geng`, whose SHA-256 `d101c89e…7f84` is pinned. Shards took 353–463 s each,
  6.6 core-hours in all (sum of per-residue times), and every shard was
  `COMPLETE`. Per-residue results do not depend on process count or machine.
  A Linux aarch64 container (`python:3.12-slim`) with the staged static
  `geng` (`39d9242b…9f6d`) reproduced residues 137 and 400 byte-for-byte in
  `counts`, `gf2_b2` and `gf2_acyclic`.
- `dirty: true` in the shard and merge provenance. The check covers
  `experiments/cloud50/`. At run time, its only entry was the untracked
  `experiments/cloud50/wkg-24-bound/lean/`, which belongs to unrelated work
  (`git status --porcelain` saved beside the residue files). The t98 files
  matched the commit.
- The residue files (`n11-rRRRof512.json`), shard summaries and logs are in
  `.gc/artifacts/mathgraph-t98/host-run/` and are not committed.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-n11/test_n11.py
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-28-n11/run.py validate --max-n 10 --out experiments/cloud50/wkg-28-n11/validate.json
A=.gc/artifacts/mathgraph-t98/host-run
for k in 0 1 2 3 4 5 6 7; do
  MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n11/run.py shard --shard $k --shards 8 --procs 8 --wall-minutes 25 --out $A/shard-$k.json
done
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n11/run.py merge $A --out experiments/cloud50/wkg-28-n11/result.json
```
