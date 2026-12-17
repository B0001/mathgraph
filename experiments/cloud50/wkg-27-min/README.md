# Unit-weight fill packing is exact on all nine-vertex graphs

**Update.** [mathgraph-iixy](../../../sandbox-handoffs/mathgraph-iixy.md)
found a K₄-free gap on ten vertices, settling **n_min = 10**. Its note also
gives an elementary unit-weight proof of the T1 shortcut. The bounds and
order-ten runtime projection below describe the original order-nine study.

**EXHAUSTIVE PASS (mathgraph-ab9z).** This run checked every fillable simple
cycle of every simple graph on nine vertices. In each case a minimum triangle
fill has the same size as the largest set of odd certificates with pairwise
disjoint supports. Together with gx8 and b6a (n ≤ 8), this gives
**10 ≤ n_min ≤ 16**. The upper bound is the mathgraph-wktq Fano book. For the
191,419 graphs with dim ker ∂₂ ≤ 2, equality follows from mathgraph-lpo5
Theorem 1, which relies on Seymour (1977). Every other case has an explicit
fill and a matching packing, and both were replayed.
[Preregistration](../../../sandbox-handoffs/mathgraph-ab9z-prereg.md) ·
[Result](result.json)

| | Count |
|---|---:|
| Graph classes (`geng -q 9`) | 274,668 |
| Labeled graphs covered, Σ 9!/\|Aut\| | 2^36 = 68,719,476,736 |
| Simple cycles | 117,971,920 |
| Cycles in T1 graphs (d ≤ 2), settled by lpo5 T1 | 36,553,636 |
| Polygon triangulation (OPT = PACK = L − 2) | 63,216,179 |
| Unfillable | 12,997,310 |
| Region ILP reached OPT | 4,878,961 |
| Joint w8j model feasible at k = OPT | 325,834 |
| Fan (OPT = L − 2, no polygon) | 0 |
| Strict gaps / solver timeouts | 0 / 0 |

## Method

The scorer is `run.py`. It reuses the b6a geometry. Graphs whose flag
2-complex has d = dim ker ∂₂ ≤ 2 are counted but not scored, under lpo5 T1. For
the remaining cycles the scorer goes through these steps in order:

1. GF(2) fillability.
2. A chord triangulation of the cycle polygon. Together with the b6a fan
   cochains, this gives equality at L − 2.
3. An exact OPT, by enumerating the 2^d coset elements when d ≤ 10 or by the
   gx8 fill MILP otherwise.
4. A packing lower bound from an ILP over region labels
   u(t) = (z₁(t), …, z_d(t), F₀(t)). By lpo5 Lemma 0, any set of labels
   summing to e_{d+1} gives a support.
5. When step 4 falls short of OPT, w8j's exact joint model J(k), descending
   from OPT.

In every joint case J(OPT) was feasible on the first solve. A case counts as
equal only when the recorded fill and the recorded certificate collection have
the same size and pass the scorer's checks.

## Independent replay

`test_min.py` uses only the standard library and never imports the scorer. For
each shard log it does the following:

- Decodes each graph6 string.
- Recomputes d and enumerates the cycles with its own DFS, matching each
  graph's cycle count.
- Recomputes the polygon test and fillability.
- For every other cycle, requires a record and checks the fill boundary, odd
  certificates, nonempty disjoint supports and |phis| = PACK = OPT.

`summarize` adds the nauty coverage check, in which `labelg` canonical forms are
pairwise distinct and `countg --a` gives Σ 9!/|Aut| = 2^36. It also requires
every shard to be PASS with zero timeouts, identical source hashes, and log
hashes and route totals that match the replay.

Before freezing, the same scorer was compared with the b6a log on the b6a
order-8 list. It agreed on all 1,484,397 cycles, and the replay reproduced
every count. A gap candidate would have been confirmed by `verify.py`, a
standard-library exact OPT/PACK by region-label search. It reproduces the lpo5
book values 18/14, 24/16 and 24/20. `test_run.py` checks that the scorer does
not certify equality on the Fano book: OPT is 18 and the region bound is 14.

## Run

- Frozen at 6006939. The scored files are byte-identical to that commit.
- `dirty: true` comes only from unrelated uncommitted ehq files in the working
  tree.
- 8 local shards under `nice`, one solver thread each.
- 15,014–16,538 s per shard, about 35 CPU-hours in total. The pilot estimated
  12 CPU-hours; the shards shared the laptop's performance and efficiency
  cores.
- Peak RSS ≤ 402 MiB per shard. All solver statuses were optimal.
- HiGHS printed 266 internal `transformNewIntegerFeasibleSolution` diagnostics
  to stderr. They do not affect the verdict, because every returned solution
  was checked.
- The replay took 4.3 min on 8 processes.
- Logs (80 MB) are in `.gc/artifacts/mathgraph-ab9z/host-20261208-1438/`.

```sh
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
G=mathgraph-data/wkg-27-min/order9.g6   # geng -q 9, SHA-256 ce9c5d4d…cfcf9
for s in 0 1 2 3 4 5 6 7; do
  nice uv run --offline --with scipy==1.18.1 --with networkx==3.7 python \
    experiments/cloud50/wkg-27-min/run.py --graphs "$G" --shard $s --shards 8 \
    --wall 28800 --out "$MATHGRAPH_ARTIFACT_DIR/shard-$s.json" &
done; wait
for s in 0 1 2 3 4 5 6 7; do
  python3 experiments/cloud50/wkg-27-min/test_min.py replay "$MATHGRAPH_ARTIFACT_DIR" $s
done
python3 experiments/cloud50/wkg-27-min/test_min.py summarize "$MATHGRAPH_ARTIFACT_DIR" "$G" result.json
uv run --offline --with scipy==1.18.1 --with networkx==3.7 --with pytest \
  python -m pytest -q experiments/cloud50/wkg-27-min
```

Order 10 has 12,005,168 graphs, 2,894,632 of them K4-free. At this rate it would
take about 1,500 CPU-hours, which is beyond the laptop.
