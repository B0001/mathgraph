# Smallest Z-acyclic noncollapsible flag 2-complex: n = 13

Protocol for mathgraph-0zo, the follow-up to mathgraph-3tz. Frozen before
any scored n = 13 run. Definitions, the reduction, the hook, the driver and
the pass rule are the ones in `../wkg-28-n12/` (`preregistration.md`,
`prune.c`, `run.py`, frozen at 5b5a0e1 and unchanged since). They are reused
here without edits.

**Reduction at n = 13.** The proof in `../wkg-28-n12/preregistration.md`
applies with 13 in place of 12. Lemma B now needs no witness on at most 12
vertices. bw4, t98 and 3tz (5deab97) establish that. So a 13-vertex witness
exists only if `geng-m7 -c 13` emits a Z-acyclic graph. In `prune.c` the edge
index is at most 77, which fits the 128-bit vectors.

## Binaries

Static linux-aarch64 builds of masks 1..7 come from the pinned nauty 2.9.3
tarball (`9fc4edae…1b5b`) and `prune.c` at 5deab97. They were built with
`run.py build --configure="--enable-generic --disable-popcnt --disable-clz"
--ldflags=-static` in `python:3.12-slim-bookworm` (gcc 12.2.0) on the
host. They are staged as `mathgraph-data/nauty/n12-linux-aarch64/geng-m{1..7}`.
The `geng-m7` SHA-256 is `d9912a913e76a61073af28d9b38d8a8fd67fa3589b84733f1839ad9451cd710c`. Before dispatch, these binaries
passed the following in the same container, with the staged plain
`geng-linux-aarch64` (t98 pin `39d9242b…9f6d`):

- `run.py validate --max-n 10`, including the n = 12 edge-limited checks;
- the full n = 12 run, all 64 residues. Its result is identical to 3tz's:
  0 graphs in the reduced class, in 1,269.8 s of residue time (3tz host: 1,101.4 s).

The evidence is in `.gc/artifacts/mathgraph-0zo/linux-build/`.

## Sharding and budget

`MOD` = 1024 geng residues and S = 4 shard beads. Shard k scores residues
r ≡ k (mod 4) in one cloud sandbox with 8 CPUs, 16 GiB and a 180-minute TTL,
using the Claude worker (`SBX_AGENT=claude`). Each worker:

1. checks that `sha256sum` of the staged `geng-m7` equals `d9912a913e76a61073af28d9b38d8a8fd67fa3589b84733f1839ad9451cd710c`;
2. runs `run.py validate --max-n 8` on the staged binaries, which takes
   seconds;
3. repeats `run.py shard --n 13 --mod 1024 --shard k --shards 4 --procs 8
   --wall-minutes 6` in the foreground until its verdict is `COMPLETE` or
   150 minutes have passed since the worker started. Each call stays under
   Claude's 10-minute tool limit. Finished residues are skipped on the next
   call.

The sizing comes from pre-freeze probes on the host, where residues 0 and
511 of 1024 took about 80 s each. That is about 22 host core-hours in all,
or about 43 minutes per shard on 8 host cores. The plan allows a factor of 2
on cloud aarch64. Total budget: 4 sandboxes × 8 CPUs × 3 h = 96 core-hours.
A shard that ends without finishing leaves its missing residues to a later
shard bead with the same binary and parameters. This is not a retry of
scored work.

## Decision (host, after merge)

`run.py merge --n 13 --mod 1024` reads the residue files exported by every
shard run. The host also requires the merged `geng_m7` to equal
`["d9912a913e76a61073af28d9b38d8a8fd67fa3589b84733f1839ad9451cd710c"]`.

- **EXHAUSTIVE PASS**: all 1024 residues are present and at least one witness
  is certified. The least n with a witness is then 13. List the witnesses
  of the reduced class with graph6 and explicit edges.
- **INCONCLUSIVE (no witness)**: all residues are present and no output is
  Z-acyclic. This is an exhaustive negative through n = 13.
- **INCONCLUSIVE (invalid run)**: missing residues once the budget is spent,
  a hash mismatch, a residue scored twice with different results, a failed
  in-sandbox validation, or a homology or certificate failure.

## Reproduction

```sh
# inside each sandbox (k = 0..3), from the repo root:
B=mathgraph-data/nauty/n12-linux-aarch64
export MATHGRAPH_GENG=$PWD/mathgraph-data/nauty/geng-linux-aarch64
python3 experiments/cloud50/wkg-28-n12/run.py validate --bins $B --max-n 8 --procs 8 --bead mathgraph-0zo --out "$MATHGRAPH_ARTIFACT_DIR/validate-k.json"
python3 experiments/cloud50/wkg-28-n12/run.py shard --bins $B --n 13 --mod 1024 --shard k --shards 4 --procs 8 --wall-minutes 6 --bead mathgraph-0zo --out "$MATHGRAPH_ARTIFACT_DIR/shard-k.json"   # repeat
# host, after extracting every results.tar.gz:
uv run python experiments/cloud50/wkg-28-n12/run.py merge --n 13 --mod 1024 --bead mathgraph-0zo DIR... --out experiments/cloud50/wkg-28-n13/result.json
```
