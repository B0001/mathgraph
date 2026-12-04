# mathgraph-q8f: exact dimension of the wkg.6 5+5 witness

Protocol fixed before any solver call on the inputs below. Base revision
`81dcf50d299ab1d881ffabc7a63258e9fe3cea67`. The verdict concerns one fixed
finite poset and is a proof either way. A SAT answer gives an explicit
certificate. An UNSAT answer is accepted only with a checked refutation.

## Statement

Let P be the height-two poset on bottoms `a0..a4` (elements 0..4) and
tops `b0..b4` (elements 5..9), with `ai < bj` exactly when row-major bit
`5i+j` of mask 2463789 is set. Its relations are a0<b0, a0<b2, a0<b3,
a1<b0, a2<b1, a2<b2, a3<b0, a3<b1, a3<b3 and a4<b1. Hypothesis: dim(P) = 3.

## Procedure

- Lower bound. Rerun the original wkg.6 interval oracle
  (`experiments/cloud50/wkg-06/search.py`, `Family(n).oracle`) on every
  input. It must report dimension greater than two.
- Upper bound. Encode k=3 linear extensions with one Boolean per order
  and unordered pair `i<j` meaning `i` precedes `j`. Add transitivity
  over every ordered triple, the relations as unit clauses in every
  order and, for each incomparable pair `{u,v}` including same-side
  pairs, one clause requiring `u` before `v` in some order and one
  requiring `v` before `u`. Models correspond exactly to realizers of size
  three.
- Solver. Use python-sat 1.9.dev25 Glucose4 with default options and
  `with_proof=True`, one call per input with no retries. Glucose4 in
  python-sat exposes no seed parameter, and its default configuration
  makes no random decisions. This protocol records seed 0 as that default.
- SAT check. Decode the three orders and require the intersection of
  their strict orders to equal the input relation (`search.verify`).
- UNSAT check. Check the DRUP proof forward in `check_drup`, which
  implements unit propagation independently of the solver. Every lemma
  must be RUP, and the final database must yield the empty clause by unit
  propagation.

## Controls

| Input | n | Mask | Expected |
| --- | ---: | ---: | --- |
| wkg.6 4+4 dimension-three witness | 4 | 379 | SAT, verified realizer |
| Standard example S3 | 3 | `a≠b` | SAT, verified realizer |
| Standard example S4 | 4 | `a≠b` | UNSAT, checked proof |

Every control must also pass the lower-bound oracle.

## Decision rule

- **PASS.** All controls behave as expected, the witness passes the
  lower-bound oracle and it returns SAT with a verified realizer.
  Conclusion: dim(P) = 3.
- **FALSIFIED.** All controls behave as expected and the witness returns
  UNSAT with a proof accepted by `check_drup`. Conclusion: dim(P) ≥ 4.
- **INCONCLUSIVE.** A control misbehaves, a check fails, the solver is
  missing or a budget is exceeded.

## Budget and environment

The process runs once with no retries. Its wall-clock limit is 600
seconds for the whole run, enforced by `SIGALRM`. Address space is capped
at 4 GiB through `RLIMIT_AS` and Docker `--memory 4g --memory-swap 4g`.
The container uses `--network none` and image `python:3.11-bookworm`
(`sha256:b99029c95d3d37fb1e4e76d287f7984373dca77c665885986e31b2c95260c13c`).
It installs offline from these pinned wheels:

- `python_sat-1.9.dev25-cp311-cp311-manylinux_2_24_aarch64.manylinux_2_28_aarch64.whl`
  `29f209f4c5489b646098cd93cf97be387742de828b122a8841ad2014ad517d15`
- `six-1.17.0-py2.py3-none-any.whl`
  `4721f391ed90541fddacab5acf947aa0d3dc7d27b2e1e8eda2be8970586c3274`

Script hashes at freeze:
`dimension3.py` `9e835bfcb099dcd91eca5b2712da8ca75a4eb50fb7bb70ae47fd70258cb86a4e`
and `wkg-06/search.py`
`b8b1259e5601d245790887674ed79469f93bb5a583142109f9934a0141bbca39`.

## Outputs and command

Compact results go to `results.json` in this directory. CNF files, any DRUP
proofs and the run log go to
`$MATHGRAPH_ARTIFACT_DIR` (default `.gc/artifacts/mathgraph-q8f/host`).
The wkg.6 verdict, INCONCLUSIVE with AP difference -0.189323, stays
unchanged whatever this run finds.

```sh
export MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-q8f/host}"
d=experiments/cloud50/wkg-06-followup
docker run --rm --network none --memory 4g --memory-swap 4g \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/evidence" -w /repo \
  -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  python:3.11-bookworm sh -c \
  "pip install -q --no-index --no-deps /evidence/wheels/*.whl --root-user-action=ignore &&
   python -B $d/dimension3.py --output /evidence/results.json --evidence /evidence/run" \
  > "$MATHGRAPH_ARTIFACT_DIR/run.log" 2>&1
```
