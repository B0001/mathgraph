# Keyword-free retrieval of rooted dependency neighborhoods

Freeze before inspecting outcomes. Use the six statement-collapsed authored uses
graphs in ablation_bench.PROJECTS, in listed order, retaining isolates and
prerequisite → dependent orientation. The exporter calls blueprint_graph.
Require the documented node and edge counts, unique nodes/edges, acyclicity,
and SHA-256 56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4
for cloud50-wkg/blueprints.json. Neither matcher reads names, project topics,
text, Lean declarations, planted identities, or validation features.

## Fixed distances and controls

Compare rooted vertices. Degree distance is the L1 distance between the two
(log(1 + in-degree), log(1 + out-degree)) vectors. For each root make two
unit-mass histograms, one over immediate prerequisites and one over immediate
dependents. Classify each neighbor by its (in-degree, out-degree), capping each
coordinate at three. An empty neighborhood has unit mass on a separate empty
symbol. Role distance adds the total variation distance of each of these two
histograms to degree distance. Smaller is better. Round final distances to
12 decimal places for ties. There is no training, tuning, optimizer or retry.

In each of the six **target** projects, use the next project cyclically for
queries. Seeds 0 through 15 give 96 held-out trials, one independently drawn
gadget per trial. Use Python random.Random with string seed
'wkg43/{target}/{seed}' and this draw order. Draw k uniformly from 1..3 and
k independent branch fan-ins uniformly from 0..2. The abstract gadget is a
root with k incoming parents, that many private upstream leaves for each parent,
and a single outgoing private sink. Attach a fresh copy to each of the two
intact graphs. Independently for query then target, draw one original host
vertex uniformly in opaque ID order and one parent uniformly, and add the
edge host → parent. This introduces background variation at the scoring radius.
Graphs reset every trial. Rank all vertices of the augmented target graph
(including every new vertex) for the single query root. The copied root is
the sole designated positive. No generator information enters the distance.
Both methods return one candidate, with ties broken by the same shuffled
candidate order (same RNG after attachments). Report precision@1 as hits/16
by target project, paired hit counts, ties and the hit difference. Imposters
with identical graph signatures still count as misses of the planted identity.

## Frozen real candidates and independent witness

Before scoring, anonymize each project's sorted frozen node list by assigning
a permutation of integer IDs 0..n-1 (Python Random('wkg43/ids/'+project),
shuffle). Original IDs never enter matching. Write the roster of opaque IDs
with in-degree at least two for each project. Freeze its SHA-256. Its full
Cartesian products across all 15 unordered project pairs define the candidate
set. This filter permits the held-out witness but does not require one.
Rank pairs by distance, then SHA-256 of the ASCII key 'i/u/j/v' (project
indices i<j and opaque IDs u,v), then the four integers. Freeze the global
top two of each method to disk before testing witnesses or decoding their
labels. Also give the best role pair and candidate count incident to each
project. No substitution or exclusion for a shared endpoint.

For each of the two role nominees, require that **both** roots admit an
induced directed diamond ending at the root. There must be a common upstream
a and distinct parents b,c of root r with exactly a→b, a→c, b→r, c→r on
those four vertices. Enumerate unordered parent pairs and their common parents
in opaque ID order, checking the six possible additional DAG adjacencies by
exact induced edge-set equality. Save an explicit four-vertex edge list for
each success and the number of parent pairs examined for each absence.
The matcher cannot inspect shared ancestry or edges among these four vertices
as a joint configuration. This certificate verifies a shared structural
relationship independently of the distance. It cannot verify semantic analogy.

## Decision, limits and outputs

PASS empirically if role P@1 minus degree P@1 is at least 0.10 in at least
four target projects (with 16 trials this takes two extra hits) and both of
the frozen top two role pairs have both certificates. A complete comparison
missing either threshold is KILL for this operational hypothesis. Any missing
prerequisite, undefined denominator, oracle failure or budget shortfall is
INCONCLUSIVE. Record completed/planned denominators and errors. Preserve a
first planted miss if available, with seed and positive/predicted IDs, and
minimal four-vertex positive certificates when available. Never search for a
replacement pair. This is a finite empirical retrieval benchmark.

Use one process, at most 1,500 seconds and 4 GiB, with peak RSS checks on
macOS if the address-space limit is unavailable. Before scoring, verify a
hand-calculated normalized role distance, rooted relabeling, an equal-score
diamond/non-diamond control and diamond detection against a brute-force
four-vertex oracle. Store compact scores, provenance, settings, witnesses
and verdict in result.json beside the executable. Save the frozen candidate
roster, nominations, per-trial evidence and run.log under MATHGRAPH_ARTIFACT_DIR.
From the repository root run

```bash
MATHGRAPH_DATA="$PWD/mathgraph-data" MATHGRAPH_ARTIFACT_DIR="$PWD/.gc/artifacts/mathgraph-wkg.43/local" uv run python experiments/cloud50/wkg-43/run.py
```
