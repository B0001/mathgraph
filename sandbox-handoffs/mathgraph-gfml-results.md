# Coronene SQD energies at 48 qubits (mathgraph-gfml)

**Mixed on the registered single-sample grid.** Of 40 absolute gaps from
exact replay P, 35 were at most 0.5 mHa and none reached 1.6 mHa. Both
hardware constructions gave **replay worse than hardware somewhere**.
These are empirical findings on fixed circuits and shots. The Hamiltonian
match in mathgraph-c1lh activated the hardware test.

The [preregistration](mathgraph-gfml-prereg.md) at 979f48d specifies the
three arms, effective-excitation drawing, seeds via p7qx, solver, bounds,
timing probes and decision rules. The shot diagnostic was added at aa869b4.
The [score](../results/mathgraph-gfml.json) contains all 84 Cartesian solves,
12 sets of read-offs, five selected-CI rungs and 32 hardware comparisons.
The [run record](../results/mathgraph-gfml-run.json) stores hashes, revision,
VM operations, cost estimate and completion log separately so the pinned
scorer reproduces the score unchanged.

## Single-sample grid

All five exceptions were at N = 10. The table gives signed gaps in mHa
from `gaps_mha`. The two exceptions at 29,737 and two at four million
are positive. Only the scramble crosses the margin at one million.

| Target D | C − P | P′ − P |
|---:|---:|---:|
| 29,737 | +0.564 | +0.576 |
| 100,000 | +0.015 | −0.006 |
| 1,000,000 | −0.077 | −0.509 |
| 4,000,000 | +0.590 | +0.628 |
| 10,000,000 | −0.009 | −0.022 |

Each solve used the original Hamiltonian. We ranked pooled spin strings
by combined frequency and took the same top m for both spins. The target
dimensions map to m² = 29,584, 99,856, 1,000,000, 4,000,000 and 9,998,244.
At the largest target the energy errors relative to DMRG
(−916.2904252842688 Ha) and the ranges of replay minus hardware are as
follows, all in mHa. The FCIQMC reference (−916.290 Ha) reduces each DMRG
error by 0.425284 mHa.

| N | P | C | P′ | Read-off − hardware | Cartesian − hardware |
|---:|---:|---:|---:|---:|---:|
| 5 | 51.258 | 51.217 | 51.265 | 1.806–18.338 | 18.338–131.837 |
| 10 | 52.219 | 52.211 | 52.198 | 2.247–30.343 | 29.976–124.629 |
| 15 | 46.720 | 46.889 | 46.871 | 2.253–26.710 | 26.177–120.938 |
| 20 | 41.434 | 41.540 | 41.678 | 1.584–9.456 | 9.456–118.724 |

## Hardware comparison

Figure 5a of [SqDRIFT v3](https://arxiv.org/pdf/2508.02578v3#page=13)
uses nested subspaces of a single solution. The registered primary
analogue retains the D largest coefficients by magnitude and evaluates
the normalized truncated vector. Reoptimization could lower that energy.
We excluded 10³ per registration. Of 32 read-offs, 31 exceeded the
1.6 mHa allowance. The exception was N = 20, D = 10⁴. Even shifting each
digitized hardware energy up by the full 1 mHa allowance leaves 25
exceedances. The second construction solves the Cartesian problem afresh
at the plotted target sizes and exceeds the margin at all 32 points.
The result key `hardware_verdict_equal_cost` names that registered
construction. A plotted D does not establish equal diagonalization cost.

The paper describes configuration recovery with up to five iterations,
ten batches and carry-over from the best batch above a CI-amplitude
threshold of 10⁻⁴. It reports substantial noise at N = 20. Plain
noiseless replay omits this recovery. These data do not quantify how
much of the difference comes from recovery, noise or sampling.

For a descriptive baseline, PySCF selected CI from Hartree–Fock at
cutoffs 0.005, 0.002, 0.001, 0.0005 and 0.0002 gave DMRG errors
110.733, 66.461, 57.668, 48.583 and 18.100 mHa at 23,104, 368,449,
923,521, 2,169,729 and 75,742,209 determinants. The final rung crossed
the 20 million stopping dimension. These are different budgets.

## Shot diagnostic and follow-up

The [registered addendum](../results/mathgraph-gfml-replicates.json)
used 100 P-law solves, ten per cell at the two smallest sizes and five
at D = 10⁶. Its verdict remains **exceeds shot noise**. Only two gaps
exceeded three units of √2 times the estimated standard deviation, both
at D = 10⁶. They were C at N = 5 (−3.48) and P′ at N = 10 (−6.62).
The [separately registered comparison](mathgraph-uzf4-results.md) found
equivalence of means for N = 5 and 10 through D = 10⁶. It reused the
initial P replicates and extended their count to ten. The two larger
dimensions have no replicate comparison.

## Execution and cost

The host verified all pinned input hashes, the VM solver source and
the original addendum at aa869b4. The later uzf4 extension leaves the
score function unchanged. All 84 SQD rows report convergence, with one
row per registered key. The largest absolute untruncated read-off
residual is 6.83 × 10⁻¹³ Ha or less. The maximum recorded per-process
RSS was 5.57 GiB. The snapshot contains all five baseline rungs and
every process exited successfully. As disclosed before scoring, the VM
also ran the small primary solves. The shot replicates ran locally.

The GCP operations log records insertion at 2026-12-13 15:36:45 UTC and
automatic deletion at 2026-12-14 15:36:57 UTC. The last process exited at
15:09:02 UTC. At the catalog rates recorded in mathgraph-b7b5, 24.00332
hours × (32 × $0.01415 + 128 × $0.001895 + 50 × $0.10 / 730) gives
**$16.86 estimated**, or about $18.79 including b7b5. Actual invoice
charges were unavailable. No further cloud work was started.

## Reproduce

From the repository root with the staged inputs, use Bash. The original
[worker script](../mathgraph/discovery/coronene_sqd_vm.sh) documents the
Linux run under ~/repo with a precreated logs directory. It does not
provision a VM. The primary registration gives the solver commands.
After transferring its output into mathgraph-data/gfml, merge the four
files in the following order. To score the existing merged file, omit
the cat command.

```bash
G=mathgraph-data/gfml
cat "$G"/sqd-N{5,10,15,20}.jsonl > "$G/sqd.jsonl"
uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7 python -m mathgraph.discovery.coronene_sqd score
uv run python -m mathgraph.discovery.coronene_replicates score main="$G/sqd.jsonl" reps="$G/replicates/sqd.jsonl"
uv run python -m pytest tests/test_coronene_sqd.py tests/test_cascade_regime.py tests/test_cascade.py
uv run -q --no-project --python 3.13 --with matplotlib==3.10.7 --with numpy==2.4.6 python paper/make_figures.py
```

The following checks use the saved score alone.

```bash
uv run python - <<'PY'
import json
r = json.load(open("results/mathgraph-gfml.json"))
gaps = list(map(abs, r["gaps_mha"].values()))
assert len(gaps) == 40 and sum(x > .5 for x in gaps) == 5 and max(gaps) < 1.6
assert len(r["sqd"]) == 84 and all(x["converged"] for x in r["sqd"])
for n in (5, 10, 15, 20):
    print(n, [round(1000*(x["energy"]-r["references"]["dmrg"]), 3)
              for x in r["sqd"] if x["N"] == n and x["D_target"] == 10**7])
for k in ("readoff_minus_hw_mha", "cartesian_minus_hw_mha"):
    data = [v[k] for v in r["hardware"].values()]
    print(k, len(data), min(data), max(data), sum(x > 1.6 for x in data), sum(x > 2.6 for x in data))
PY
```
