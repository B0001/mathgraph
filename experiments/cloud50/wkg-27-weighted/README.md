# Weighted fill packing fails on seven vertices

**FALSIFIED.** A seven-vertex graph with binary triangle weights has minimum
fill cost 2 and maximum odd-certificate packing size 1. Exact integer
programs found the gap, and a separate standard-library verifier recomputed
both optima from the edge list. The first gap was on `K7`, atlas entry 1252,
for the cycle `0–1–2–3–4–5–6–0` and binary draw 35. The same gap survived
minimization to a graph with 14 edges and 12 triangles.

## A locally minimal witness

Use the complete graph on vertices 2 through 6, with the four extra edges
`01`, `06`, `12`, and `16`. Keep the same seven-cycle. Give weight 1
to triangles `234, 236, 245, 256, 345, 346, 456`, and weight 0 to the
other five. Here the digits of a triangle are its vertex labels.

The fill `{016, 126, 236, 345, 356}` has the required boundary and costs 2.
The four possible certificate supports that can fit within the capacities
are listed below. The cochain `{36, 56}` realizes the fourth support.

| Admissible support |
|---|
| `{234, 236, 245, 256}` |
| `{234, 345, 346}` |
| `{245, 345, 456}` |
| `{236, 256, 346, 456}` |

Every pair intersects on a unit-capacity triangle, so at most one support
fits in a packing. The four supports have empty common intersection, so a
fill of cost at most one could not meet each of them. This gives an exact
certificate of the gap on the minimized graph. The verifier enumerates
the supports directly from the edge cochains, then checks the fill and
packing optima independently. An additional test checks local minimality.
Two noncycle edge deletions make the cycle unfillable and five give equality
at 2. Each of the seven possible unit weight reductions gives equality at 1.

Deleting the five zero-capacity coordinates from the certificate clutter and
contracting coordinate `236` leaves the four triangles of an abstract
`K4` on its six edge coordinates. The independent verifier replays these
minor operations. The precise obstruction and its application to the
certificate clutter are described in the [preregistration](preregistration.md).
The [result](result.json) gives the minor's coordinate relabeling and the
exact minimized graph, weights, fill mask and packing cochain.

## Scored domain and provenance

| Arm | Scored | Scheduled |
|---|---:|---:|
| Unit control through six vertices | 2,151 | 2,151 |
| Exhaustive binary weights for at most ten triangles | 0 | 4,896,886 |
| Seeded binary weights for more than ten triangles | 292 | 1,201,920 |
| Seeded ternary weights | 256 | 2,194,304 |

The 2,151 unit controls matched the msz fixed-cycle records case by case,
including 1,865 exact equalities and 286 unfillable cycles. The remaining
548 scores comprise 547 equalities and the first strict gap. The stop rule
ended the weighted search after four completed cycles and part of the fifth,
all on `K7`. The catalog contained 1,253 graphs, 41,839 graph–cycle pairs
and 34,286 fillable pairs. Those catalog totals describe the planned domain.

The run used base revision `7b164f8f2157adb1f5efac8b12336dfed92e4c39`
with the new experiment in the worktree. Python 3.12.13, SciPy 1.18.1,
NetworkX 3.7 and their input and source hashes are recorded in the result.
It took 17.824 seconds, with zero solver timeouts and a peak RSS of 157 MiB.
macOS rejected the requested address-space limit, so the run enforced the
memory budget by checking peak RSS. The measured counts and resource figures
come from the command below.

## Reproduction

Run from the repository root with Python 3.12 and the specified packages
available in the `uv` cache. The first command can be omitted if
`msz_cases` points to the original msz case log.

```sh
experiment=experiments/cloud50/wkg-27-weighted
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
msz_cases="$MATHGRAPH_ARTIFACT_DIR/msz/cases.jsonl"
MATHGRAPH_ARTIFACT_DIR="$MATHGRAPH_ARTIFACT_DIR/msz" \
  uv run --offline --with scipy==1.18.1 --with networkx==3.7 python \
  experiments/cloud50/wkg-27-duality/run.py \
  --result "$MATHGRAPH_ARTIFACT_DIR/msz/result.json"
uv run --offline --with scipy==1.18.1 --with networkx==3.7 python "$experiment/run.py" \
  --msz-cases "$msz_cases" --result "$MATHGRAPH_ARTIFACT_DIR/result.json"
uv run --offline --no-sync python "$experiment/verify.py" "$MATHGRAPH_ARTIFACT_DIR/witness.json"
uv run --offline --with scipy==1.18.1 --with networkx==3.7 python -m pytest -q "$experiment/test_weighted.py"
```

This worktree used the original msz `host-B7rCysHq/cases.jsonl`. The
default `uv` cache was read-only in the worker sandbox, so scoring and
the focused tests used `.venv/bin/python` with the existing cached
SciPy 1.18.1 and NetworkX 3.7 site-packages on `PYTHONPATH`. The original
case log, input hashes, witness and console log are under the ignored
`.gc/artifacts/mathgraph-0ud/` inside this checkout. The supplied runner
results directory was outside the writable sandbox. The two runs used
identical source files and inputs and produced byte-identical
`cases.jsonl`, `protocol.json`, and `witness.json`.

## Verification results

The repository checks used the staged `MATHGRAPH_DATA` from the runner
and a writable `UV_CACHE_DIR` inside the checkout. Logs are in
`.gc/artifacts/mathgraph-0ud/checks/`.

| Command | Observed result |
|---|---|
| `.venv/bin/python -m pytest -q experiments/cloud50/wkg-27-weighted/test_weighted.py` with cached SciPy on `PYTHONPATH` | 6 passed |
| `.venv/bin/python experiments/cloud50/wkg-27-weighted/verify.py "$MATHGRAPH_ARTIFACT_DIR/witness.json"` | Both optima reproduced on both witnesses. The Q6 minor replayed. |
| `uv run --offline --no-sync python -m unittest discover -s tests` | 272 tests, 3 expected failures |
| `uv run --offline --no-sync python -m pytest tests` | 358 passed, 3 xfailed |
| `MATHGRAPH_DATA="$MATHGRAPH_DATA" uv run --offline --no-sync python -m unittest discover -s tests` with the project's strict output filter | 272 tests, 3 expected failures |

All tests ran with zero skips. A separate prefix audit in the same artifact
directory reconstructed the scored seed order and replayed the fill and
packing witnesses for all 547 weighted equalities.

## Host review (2026-12-05)

Run on Codex via `.gc/run-direct.sh`. Host rerun on main of the README block (including msz regeneration): FALSIFIED, verify.py OK, 6 tests passed; result.json matches except runtime fields. Independent host brute force (written separately, triangles recomputed from the edge list; all 2^12 fills, all 2^14 certificates) on the minimized 14-edge witness: OPT_w = 2, PACK_w = 1 with 0/1 weights. Repository gates on main at d6b2648 with this experiment staged: unittest 272 OK (3 expected failures); pytest 358 passed, 3 xfailed; strict corpus unittest OK (3 expected failures, zero skips).
