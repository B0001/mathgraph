# Smallest Z-acyclic noncollapsible flag 2-complex: n = 11

Protocol for mathgraph-t98, the follow-up to mathgraph-bw4. Frozen before
any 11-vertex graph is scored. Definitions, peel, both homology
implementations and the witness certificate are those of
`experiments/cloud50/wkg-28-minimal/preregistration.md` and are imported
unchanged from that directory's `run.py`. A **witness** is a graph G with
K(G) Z-acyclic and not collapsible. bw4 found none on n ≤ 10.

Question: is there a witness on 11 vertices? If so, how many are there up to
isomorphism?

## Reduction lemma (proof)

Let v be a vertex of G whose neighbourhood graph L = G[N(v)], as a
1-complex, is a tree. A single vertex counts as a tree. In K(G), the
triangles through v are v∗e for the edges e of L, and the edges through v
are v∗u for the vertices u of L. So the closed star of v is the cone v∗L, and
K(G) = K(G − v) ∪ v∗L with intersection L. Collapse L to a vertex w by leaf
pairs (u, uu′), where u is a leaf of the remaining tree. Before each step,
the edge vu lies only in triangles vuy with y a remaining L-neighbour of u.
The only such triangle is vuu′, so (vu, vuu′) is a free pair. After the last
step, v lies only in the edge vw, and (v, vw) is a free pair. The result is
K(G − v). Hence K(G) ↘ K(G − v).

Consequences: K(G) and K(G − v) have equal χ and equal integral homology,
and K(G) is collapsible whenever K(G − v) is. So if G is a witness, so is
G − v. The graph G − v is connected because H̃₀ = 0. Since bw4 excludes
witnesses on 10 vertices, **no witness on 11 vertices has a vertex whose link
is a tree**. In particular, every such witness has minimum degree ≥ 2. The
filter is applied in Python to the full connected stream, not by a reduced
generator. So the A001349 total check remains intact.

## GF(2) prefilter (proof)

G is connected and χ(K) = 1. Over any field F, b̃₀ = 0, so b₁ = b₂ by the
Euler–Poincaré formula. By universal coefficients, Z-acyclic implies
F-acyclic. Let b₂ = T − rank_GF(2) ∂₂. If b₂ > 0 over GF(2), K(G) is not
Z-acyclic. The filter is an exact rejection rule, not a heuristic. Every
GF(2)-acyclic candidate goes to both bw4 homology implementations, with all
bw4 consistency checks, and every witness gets the bw4 certificate.

## Pipeline at n = 11 (stage counts per residue)

1. `graphs`: `geng -cq 11 res/512`, res = 0..511.
2. `chi1`: V − E + T = 1.
3. `core`: the bw4 greedy peel leaves a nonempty core. This is the bw4
   candidate set.
4. `minimal`: core, and no vertex has a tree link.
5. `gf2_acyclic`: minimal, and GF(2) b₂ = 0. A histogram of GF(2) b₂ over
   `minimal` is recorded.
6. `witnesses`: gf2_acyclic, and bw4 `homology()` reports Z-acyclic. Each
   one is certified with bw4 `certify()`.

Cross-check: in each residue, bw4 `homology()` also runs on every 1000th
`minimal` candidate in stream order. Its GF(2) b₂ must equal the prefilter's.

## Validation on n ≤ 10 (host, before dispatch)

`run.py validate --max-n 10` uses 8 residues and must reproduce, for every
n ≤ 10:

- the bw4 totals of `graphs`, `chi1` and `core`, and the bw4 candidate homology
  histogram, from the committed `wkg-28-minimal/result.json`;
- the prefilter's b₂ agrees with bw4's GF(2) b₂ on every core candidate;
- the lemma checks on every χ = 1 graph G with a tree-link vertex v:
  χ(G − v) = 1. If the core of G is empty, so is the core of G − v
  (contrapositive of "K(G − v) collapsible ⇒ K(G) collapsible"). If it is
  nonempty, bw4 homology of G and G − v agree (Betti and torsion);
- zero witnesses.

Any failure blocks dispatch.

## Generator

nauty 2.9.3 source `nauty2_9_3.tar.gz`, SHA-256
`9fc4edae04f88a0f5883985be3b39cf7f898fd6cc96e96b9ee25452743cc1b5b`, as in
bw4. Cloud shards use a static linux-aarch64 `geng` built from that tarball
in `debian:bookworm-slim` (gcc 12.2.0). It was configured with
`--enable-generic --disable-popcnt --disable-clz` and linked with
`make geng LDFLAGS=-all-static`. Its SHA-256 is
`39d9242bf5771fd05dfc359a7e0f6ea276c3867db70a52228a5791ed4f9b9f6d`. It is
staged as `mathgraph-data/nauty/geng-linux-aarch64`. Its `geng -cq 10 3/8`
stream is byte-identical to the Homebrew bw4 binary (stream SHA-256
`d1396b7a…dbf`). Each shard refuses a `geng` whose hash is not one of the two
pinned values. Before scoring, each shard also checks `geng -cu n` against
OEIS A001349 for n = 1..10.

## Sharding and budget

`MOD` = 512 geng residues. S = 8 shards. Shard k scores residues
r ≡ k (mod 8) with 2 worker processes and `--wall-minutes 25`, inside the
45-minute cloud-polecat TTL. Sizing comes from shard-mode throughput on
the already validated n = 10 domain. On the host, `work((10, 3, 64, False))`
scored 144,534 graphs in 1.5 s (10.2 µs per graph). That puts n = 11 at about
3 host core-hours, and the plan allows a factor of 2 on cloud aarch64. No
11-vertex graph was scored before this freeze. After each residue finishes, it writes
`n11-rRRRof512.json` to `MATHGRAPH_ARTIFACT_DIR`. A shard stops taking new
residues at its wall limit. Residues already written count, and missing
residues are reported. Missing residues may be scored by a later shard bead
with the same code and parameters. This is not a retry of scored work, and
nothing else may be tuned after scoring starts. `merge` rejects a residue
scored twice with different results. Total budget: 60 core-hours over all
shards, 4 GiB per sandbox. Python standard library only.

## Decision (after merge)

- **EXHAUSTIVE PASS**: all 512 residues are present, their `graphs` sum to
  A001349(11) = 1,006,700,565, and at least one witness is certified. Then the
  least n with a witness is 11. Report the number of witnesses up to
  isomorphism (geng emits one per class) as graph6 with explicit edges. By the
  lemma, the `minimal` stage drops no witness on 11 vertices.
- **INCONCLUSIVE (no witness)**: complete and valid coverage with zero
  witnesses. This is an exhaustive negative through n = 11. Open a linked
  bead.
- **INCONCLUSIVE (invalid run)**: missing residues once the budget is spent,
  an OEIS total mismatch, any homology or prefilter disagreement, a failed
  certificate or a geng hash or count failure.

## Outputs and reproduction

`result.json` (merge) holds per-stage totals, the GF(2) b₂ histogram, all
gf2_acyclic graphs with bw4 homology, witnesses, provenance and the verdict.
`validate.json` is the n ≤ 10 validation. Per-residue files stay in each
run's artifact directory under `.gc/artifacts/mathgraph-t98*/`.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-28-n11/run.py validate --max-n 10 --out experiments/cloud50/wkg-28-n11/validate.json
# per shard k = 0..7 (cloud): MATHGRAPH_GENG=mathgraph-data/nauty/geng-linux-aarch64
MATHGRAPH_ARTIFACT_DIR=... uv run python experiments/cloud50/wkg-28-n11/run.py shard --shard k --shards 8 --procs 2 --wall-minutes 25 --out "$MATHGRAPH_ARTIFACT_DIR/shard-k.json"
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-28-n11/run.py merge DIR... --out experiments/cloud50/wkg-28-n11/result.json
```
