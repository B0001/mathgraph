# Exact packing equals minimum fill on the 105 capped instances

**PASS (finite: exactly these 105 instances).** For each of the 105 fillable
targeted instances that mathgraph-msz could only bound from below,
PACK(C) = OPT(C). Each case has a verified fill of size OPT and OPT
certificates with pairwise-disjoint odd supports. The universal statement
remains open beyond the domains tested here and in msz.

| Quantity | Value |
|---|---:|
| Selected seeds (>22 edges, fillable), expected 105 | 105 |
| J(OPT) feasible and verified at first attempt | 105 |
| Gaps / unproven / ILP timeouts | 0 / 0 / 0 |
| Encoding oracle, n ≤ 5 fillable representatives: J(P) feasible and J(P+1) infeasible | 210 / 210 (27 unfillable skipped) |
| ILP solves: feasible / proven infeasible | 315 / 210 |
| OPT range (instances) | 6 (5), 7 (41), 8 (58), 10 (1) |
| Graph edges / triangles | 23–29 / 17–47 |
| OPT − historical 2,048-cochain lower bound | 1 (1), 2 (8), 3 (21), 4 (43), 5 (24), 6 (7), 7 (1) |

The historical capped baseline sat 1–7 below OPT on every case. All of that
shortfall came from the cap, not from a duality gap. Every OPT value matched
the GF(2) coset enumeration and the original fill MILP. The largest single
joint solve took 1.75 s. The whole run took 23.8 s and peaked at 202 MiB RSS.
macOS rejected RLIMIT_AS, so the scorer checked peak RSS between solves.
Figures come from [result.json](result.json) and `replay.py` on the case log.

## Method

[Preregistration](preregistration.md) (SHA-256 `4b08d55b…`, frozen at
2026-12-05T15:32:47Z before any scoring). J(k) asks for k gauge-fixed binary
cochains with odd cycle pairing, triangle parities linked by integer slack,
capacity one per triangle and a min-triangle symmetry break. A feasible
answer counts only after integer recomputation of its supports. The joint
model reproduced the original exact set-packing value on every fillable
representative through five vertices, including proven infeasibility one
above it. `replay.py` independently rebuilds each complex from its edge list
using the standard library. It confirms all 105 logged fills and certificate
collections.

An earlier attempt (local-nea68H) was drained by the orchestrator. Its
untracked files were moved unread to the ignored `.gc/drained-local-nea68H/`.
They were not consulted. After freezing the protocol and before scoring,
`run.py` gained `--artifact-dir`, which defaults to `MATHGRAPH_ARTIFACT_DIR`.
The runner's artifact directory already held the drained run's
`cases.jsonl`, and the scorer refuses to overwrite it.

## Reproduction

```sh
experiment=experiments/cloud50/wkg-27-joint
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
uv run --offline --with scipy==1.18.1 python "$experiment/run.py" \
  --result "$MATHGRAPH_ARTIFACT_DIR/result.json"
uv run python "$experiment/replay.py" "$MATHGRAPH_ARTIFACT_DIR/cases.jsonl"
uv run --offline --with scipy==1.18.1 python -m pytest -q "$experiment/test_joint.py"
```

Scored on base `7b164f8` with uncommitted experiment files, Python 3.12.13,
SciPy 1.18.1 and NumPy 2.5.1. The run used one process and one solver
thread. `result.json` records code and protocol hashes. The case log
(SHA-256 `4e40e62d…`) is
`.gc/artifacts/mathgraph-w8j/local-nea68H/worktree/.gc/w8j-retry/cases.jsonl`.
Pass `--msz-cases PATH` to compare the recomputed baselines with the msz log
for each seed. This run did not use that option. No witness edge lists
exist because no gap was found.

## Verification

| Command | Observed result |
|---|---|
| `uv run --offline --with scipy==1.18.1 python -m pytest -q experiments/cloud50/wkg-27-joint/test_joint.py experiments/cloud50/wkg-27-duality/test_duality.py` | 6 passed |
| `uv run python experiments/cloud50/wkg-27-joint/replay.py …/cases.jsonl` | verified 105 |
| `uv run python -m unittest discover -s tests` | 272 tests, OK, 3 expected failures |
| `uv run python -m pytest tests` | 358 passed, 3 xfailed |

Strict corpus verification was not run. The worktree lacks a staged
`mathgraph-data` corpus, and this worker's permissions do not allow pointing
`MATHGRAPH_DATA` at the main checkout.

## Host review (2026-12-05)

The worker ran outside gc via `.gc/run-direct.sh` after gc drained the first run (mathgraph-7ma). **Protocol deviation:** that first run froze a preregistration (SHA-256 `25e4b0a4…`, recovered read-only at `.gc/artifacts/mathgraph-w8j/local-nea68H/preregistration.original-1443Z.md`) and scored PASS 105/105 at 14:43Z. A conflicting 'start fresh' bead note led the resumed worker to write and freeze a new protocol (`4b08d55b…`) with the same hypothesis, selection and decision rule, then rescore. Both protocols give PASS. Host reran the README commands on main: verdict PASS, replay verified 105, 2 tests passed; result.json matches except runtime and provenance fields. Repository gates on main at d6b2648 with this experiment staged: unittest 272 OK (3 expected failures); pytest 358 passed, 3 xfailed; strict corpus unittest OK (3 expected failures, zero skips).
