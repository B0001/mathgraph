# mathgraph-wkg.6 research report

**INCONCLUSIVE under the preregistered decision rule.** All classification
and scoring cases completed, with zero skipped or duplicate draws. The
minimum-edge 5+5 collision reached the 10,000-call cap in the
three-extension cover search (mask 2463789). Its dimension is certified
to exceed two. Its exact dimension remains unresolved by this run.
Follow-up bead `mathgraph-q8f` tracks that single witness.

| Domain | Cases | Dimension > 2 | Cycle AP | Crown AP | AP difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exhaustive labeled 4+4 | 65,536 | 18,120 | 0.392257 | 0.584101 | -0.191844 |
| Seeded 5+5 | 128 | 97 | 0.883342 | 0.897632 | -0.014290 |
| Pooled | 65,664 | 18,217 | 0.395903 | 0.585226 | -0.189323 |

The stratum measurements come from `search.py` and the pooled row comes
from `replay.py` using the saved cases. The observed difference falls below
the preregistered +0.08 threshold. This comparison concerns the specified
score, induced-cycle crown baseline, and labeled input distribution.

The two directed cycle counts coincide across 15 mixed-label signatures in
4+4 and 12 in the 5+5 sample. The minimum-total-edge pair in 4+4 is masks
18 and 379, both with signature (1,0). Mask 18 has dimension two (its
realizer uses two orders and it has incomparable elements). Mask 379 has
dimension three, certified by exhaustive rejection of all 24 possible
bottom orders for a two-extension realizer and an explicit three-extension
realizer. In 5+5 the selected masks are 2375953 and 2463789, both with
signature (11,15), with dimension two and greater than two respectively.
Both pairs pass the preregistered relabeling check. Exact relations,
realizers, and infeasibility tallies are in `results.json`.

## Why the two-extension oracle is exact

In any two-extension realizer the orders on the bottom antichain must be
reverses. Fix its order in the first extension. The bottom predecessors
of a given top vertex in the two extensions are a prefix and a suffix of
this order. Their intersection is exactly its poset neighborhood. If the
neighborhood is nonempty, it must be an interval and its two endpoints
force the predecessor cutoffs. The first top order must therefore be
nondecreasing in right endpoints. Because the top antichain must also
reverse, the first top order must be nondecreasing in left endpoints.
Sorting by right endpoint and then by left endpoint tests whether both
conditions can hold. When they do, inserting the tops at the two cutoffs
and reversing their tie order gives the required realizer. A top vertex
with an empty neighborhood is isolated. Put all such vertices first in
the first extension and last in the second, in reversed order. Finally,
for each constructed realizer the executable checks the intersection of
the full strict orders against the original relation.

The 4+4 collision also has a short direct check. Mask 18 has just the two
relations `a0 < b1` and `a1 < b0`. For mask 379, the four top
neighborhoods are `{a0,a1,a2}`, `{a0,a1}`, `{a1}`, and `{a0}`.
In a two-extension realizer, the triple must occupy three consecutive
bottom positions, with `a0` and `a1` adjacent. One of those two vertices
must occupy the middle position. Its singleton neighborhood then has a
larger left endpoint and a smaller right endpoint than the triple. This
violates the common endpoint ordering. Thus mask 379 requires at least
three extensions even though its cycle counts agree with mask 18.

## Reproduction

The original Linux worker ran CPython 3.14.10 on base
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. Its log records the
preregistration before scoring. The complete archive is
`.gc/artifacts/mathgraph-wkg.6/cloud-MUYpsBV8/results.tar.gz`.
The worker recorded 7.383 seconds and 201,632 KiB peak RSS with a
4 GiB address-space limit. [Preregistration](PREREG.md) · [Worker results](results.json)

Run from the repository root. The following reproduces the bounded Linux
search on a Docker host, including macOS. Exit 1 with the witness-specific
error below is the expected outcome. The native search records a prerequisite
shortfall if the operating system rejects the required memory limit.

```sh
export MATHGRAPH_ARTIFACT_DIR="${MATHGRAPH_ARTIFACT_DIR:-$PWD/.gc/artifacts/mathgraph-wkg.6/host-review}"
mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
d=experiments/cloud50/wkg-06
docker run --rm --network none --memory 4g --memory-swap 4g --read-only \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/evidence" -w /repo \
  -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  python:3.11-bookworm python -B "$d/search.py" \
  --output /evidence/linux-result.json --evidence /evidence/linux-cases.jsonl.gz \
  > "$MATHGRAPH_ARTIFACT_DIR/linux-search.log" 2>&1
```

Host review on base `9cc8fb828416067facb78151331e7da8f7106456` used
CPython 3.11.16 in the Linux container. It reproduced the worker's full
case stream byte for byte, both strata's metrics, the collision witnesses,
and `Dimension-three cover limit for n=5 mask=2463789`. The SHA-256 of the
uncompressed JSONL is `df3da22c75af12f88dc9a0868a206c932feb49bad481114c8ae8f2c214b6b8d9`.

```sh
gzip -dc "$MATHGRAPH_ARTIFACT_DIR/linux-cases.jsonl.gz" | shasum -a 256
uv run python -B "$d/replay.py" "$MATHGRAPH_ARTIFACT_DIR/linux-cases.jsonl.gz" \
  > "$MATHGRAPH_ARTIFACT_DIR/host-replay.json"
diff -u "$d/replay.json" "$MATHGRAPH_ARTIFACT_DIR/host-replay.json"
uv run python -B -m unittest discover -s "$d" -v
```

Replay verified every saved certificate and recovered the pooled AP. A
second oracle agreed on all 65,664 labels. It names each side in the
order in which it occurs in the first extension, then interleaves the two
sides in all possible ways in each extension, reversing each side in the
second. It discards intersections with a top below a bottom and compares
the remaining relations with each input up to independent renaming of the
two sides. This enumeration uses no interval or endpoint test.

All five experiment tests passed, including comparison with unrestricted
extension-pair enumeration on all 2+2 cases and selected 3+3 cases, plus
direct checks of both saved collisions. [Pooled replay](replay.json)

Both repository unittest runs completed 268 tests with three expected
failures and zero skips. Pytest reported 354 passed and three expected
failures. The host had all required corpus inputs.

```sh
uv run python -m unittest discover -s tests
uv run python -m pytest tests
(
  set -o pipefail
  MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" uv run python -m unittest discover -s tests 2>&1 |
    grep -xE 'OK( \(expected failures=[0-9]+\))?'
)
```
