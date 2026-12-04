# Can short paths identify critical edges in a DAG?

**Empirical fail.** To pass, the interval score had to improve mean top-decile
recall by at least 10 percentage points over the strongest baseline on each
family. It gained 4.29 points on small-world DAGs and lost 6.26 points on
random recursive DAGs. The result covers 128 held-out seeds per family,
with 32 graphs at each of 40, 80, 120 and 160 vertices. All 256 graphs were
scored. [Preregistration](prereg.md) · [Exact results and edge lists](result.json)

| DAG family | Edges scored | Interval recall | Tail outdegree | Endpoint depth | Edge betweenness | Gain over best |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Small-world | 38,400 | 16.27% | 4.57% | 11.98% | 10.48% | +4.29 pp |
| Random recursive | 37,632 | 63.56% | 0.13% | 22.06% | 69.82% | −6.26 pp |

The target counts ordered vertex pairs that lose reachability when an edge
is deleted. The interval score counts pairs that lose all paths of at most
three edges. Each graph contributes equally to the mean recall. Boundary
ties receive fractional credit in both the target and the prediction.

On small-world seed 91, deleting edge 105 → 107 destroyed reachability
for 212 pairs. Its interval score was 13, below the predicted top decile.
On random recursive seed 19, edge 104 → 120 cost 146 pairs and scored 16.
Both edges were guaranteed members of the true top decile. Across seeds,
1,906 small-world edges and 1,346 random recursive edges met the
preregistered severe-miss criterion. The first witness in each family
still exhibits a miss after reduction to 57 and 11 edges, respectively.
Deleting any additional edge other than the target breaks the criterion in
each reduced graph. [Witness verifier](verify_witnesses.py)

## Reproduction

The archived worker ran CPython 3.14.10 on checkout
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. Its log records the
preregistration digest before scoring. The worker was interrupted after
scoring and verifying the saved evidence. Its repository corpus checks lacked
the staged indices. The host recovered the experiment from
`.gc/artifacts/mathgraph-wkg.7/cloud-XyiFdbdX/`.

From the repository root, replay the Linux runner with a writable copy of
the experiment directory. This retains the archived result alongside the
replay. The runner enforces the 25-minute deadline and four-GiB address-space
limit, runs the exact oracles, and writes one JSONL row per graph.

```sh
d=experiments/cloud50/wkg-07
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
cp -R "$d" "$MATHGRAPH_ARTIFACT_DIR/work"
docker run --rm --network none --memory=4g --memory-swap=4g \
  -v "$PWD:/repo:ro" -v "$MATHGRAPH_ARTIFACT_DIR:/artifacts" \
  -v "$MATHGRAPH_ARTIFACT_DIR/work:/repo/$d" -w /repo \
  -e MATHGRAPH_ARTIFACT_DIR=/artifacts -e GIT_CONFIG_COUNT=1 \
  -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  python:3.11-bookworm bash "$d/reproduce.sh"
shasum -a 256 "$MATHGRAPH_ARTIFACT_DIR/wkg-07-instances.jsonl"
uv run python -B "$d/verify_witnesses.py"
```

Host replay on the original base with CPython 3.11.16 reproduced the cloud
JSONL byte for byte (SHA-256
`eb70e8dcd23e39db773a724116f0c1dfaeb804933b9b32fc48953ca06dca2479`).
The interpreter version was the only difference in the summary JSON. The
independent verifier uses breadth-first distances after edge deletion to
check the ranks and losses of all six original and both reduced witnesses.
