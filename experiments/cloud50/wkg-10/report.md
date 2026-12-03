# Bidirectional interval repair under streaming edge insertion

**Verdict: rejected on the preregistered efficiency criterion.** Across 24
sparse streams, bidirectional repair touched a median of 1,207.5 vertices
per stream, compared with 1,571 for forward-only repair and 131,072 for
fresh Kahn sorting. The primary statistic sums distinct vertices touched
on each request, then takes the median across streams. The reduction against
forward-only repair was 23.14%. The protocol required at least 25%.

Both incremental implementations reserved six scratch slots per vertex
(1,536 total) and used the same graph representation. Equality here concerns
reserved algorithm workspace. Interpreter and measurement overhead are
outside the comparison. Across all sparse requests the candidate changed
5,772 ranks and forward repair changed 16,728. On reverse streams both
changed 263,160 ranks and touched 267,272 vertices in total.

## Correctness and scope

The permutation oracle checked every labeled DAG on one through four vertices,
every compatible starting order and every possible single insertion, including
loops and duplicates. This gives 25,025 checks. For each size $n$, there are
$n!$ vertex orders, $2^{n(n-1)/2}$ subsets of forward edges per order and
$n^2$ requests per subset.

All 40 streams of 512 requests completed, including eight reverse-chain
streams and eight forced-cycle streams. Every decision agreed with fresh
Kahn sorting on both the original and reversed vertex labels. Order validity,
adjacency, relabel counts and mapped incremental orders all passed. No cases
were skipped or left unverified. The small-domain result is exhaustive.
The efficiency result is empirical for these generators and seeds. Its
witness is the aggregate of the 24 sparse streams in `verdict.json`.

## Reproduction

The worker froze `preregistration.md` before scoring on checkout
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1` with the accompanying
`run.py` and CPython 3.14.10 (standard library only). The worker was
interrupted after writing the result and request log. The checked-in
`verdict.json` preserves that run.

From the repository root in Bash on Linux, replay into a fresh artifact
directory to preserve the recorded verdict.

```bash
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
cp experiments/cloud50/wkg-10/run.py "$MATHGRAPH_ARTIFACT_DIR/run.py"
(ulimit -v 4194304 && timeout 1500s python -B "$MATHGRAPH_ARTIFACT_DIR/run.py") \
  > "$MATHGRAPH_ARTIFACT_DIR/wkg-10-search.log" 2>&1
sha256sum "$MATHGRAPH_ARTIFACT_DIR/wkg-10-requests.jsonl"
python -B -m unittest discover -s experiments/cloud50/wkg-10 -v
```

A macOS replay at `52ee0c0cddd3a7cf3bde896c0db895acddfb6c02` used
CPython 3.12.13 and the same driver. With the artifact directory prepared
as above, the host command was
`/usr/bin/time -l .venv/bin/python -B "$MATHGRAPH_ARTIFACT_DIR/run.py"`.
It took 12.09 seconds with a peak resident set of 23,298,048 bytes. Every
result field agreed except for the checkout and Python version. The full
20,480-line request logs matched byte for byte, and summing their metrics
by stream reproduced the primary medians. The SHA-256 of either log is
`99cffe9212c0d8458bc67a11f026fd93bfe1dd9942c01cf6a13f1c62dc3ad971`.
