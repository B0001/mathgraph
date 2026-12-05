# Directed edit distance: condensation-poset lower bound

Protocol for mathgraph-wkg.37 at ce786a2691a27967722ff2893dc67dc8aec51177.
Earlier attempts (cloud-M2ZE71n9, local-0uAu7y) are outside this worker's
readable paths, and their notes say they produced no scores. This protocol is
written fresh and frozen before any generator or score is run. `run.py`
records its SHA-256.

## Edit model

A digraph G = (V, A) is finite, with A ⊆ V×V and no loops. Antiparallel
arcs are allowed. The unlabeled edit distance d(G, H) is the minimum number
of unit-cost operations that turn G into a digraph isomorphic to H. The
operations are:

1. insert an absent arc (u, v), u ≠ v;
2. delete an arc;
3. insert a new isolated vertex;
4. delete an isolated vertex.

Deleting a vertex of total degree k therefore costs k + 1.

**Lemma 1 (exact oracle).** Let n = max(n_G, n_H). Let G' and H' be G and H
padded with isolated vertices to n vertices. Then

d(G, H) = |n_G − n_H| + min over bijections π: V(G') → V(H') of |π(A_G) Δ A_H|.

The right side describes a realizable edit sequence, so it bounds d from
above. In the other direction, take an optimal sequence and match each
surviving vertex to its image. Pair inserted with deleted vertices, then match
any remaining ones to padding. Each arc in the symmetric difference requires
an arc operation, and at least |n_G − n_H| vertex operations are required.
The executable oracle enumerates all n! bijections (n ≤ 7). As an independent
check, `test_oracle.py` runs breadth-first search over the four operations on
isomorphism classes with at most 4 vertices. It compares the distances with
Lemma 1 for every ordered pair of classes with at most 3 vertices.

## Bounds

For the padded graphs, let D_out be the L1 distance between their out-degree
sequences, each sorted in descending order. Define D_in the same way for
in-degrees. Sorted matching minimizes L1 over bijections. Each arc operation
changes one out-degree and one in-degree by one.

- **Baseline (degree histogram):** B = |n_G − n_H| + max(D_out, D_in).
- **Reachability motif mismatch:** R = max(|Δw|, |Δs|, |Δt|), computed on the
  padded graphs. Here w counts weakly connected components. In the
  condensation poset (strongly connected components ordered by reachability),
  s counts minimal elements (source SCCs) and t counts maximal elements (sink
  SCCs).
- **Candidate:** C = |n_G − n_H| + max(D_out, D_in, R).

**Lemma 2.** One arc toggle changes w, s and t by at most 1 each. For w, an
insertion merges at most two components. For s, inserting (u, v) merges the
SCCs on paths v ⇝ u into one class. A source SCC on such a path must be
the SCC of v, since nothing outside the path enters it. Before the insertion
the merged set therefore contains at most one source. Afterward it forms one
class, and other components keep their source status. The sink case is dual.
A deletion is the reverse of an insertion. With Lemma 1, this makes C
admissible. The exhaustive check below tests Lemma 2 on every toggle of every
labeled digraph with n ≤ 4.

## Domains

- **Exhaustive:** all 239 isomorphism classes on 0–4 vertices. Score every
  ordered pair (57,121) with the exact oracle, B and C.
- **Generated:** three families, 128 cases each, seeds s = 0..127. Each case
  uses `random.Random(f"{family}:{s}")`:
  - `planted_general`: n0 = randint(4, 7) and p = uniform(0.15, 0.5). Each
    ordered pair is an arc with probability p. Then apply k = randint(1, 8)
    planted operations. For each, draw r = random(). If r < 0.1 and n < 7,
    insert an isolated vertex. Otherwise, if r < 0.2, n > 4 and an isolated
    vertex exists, delete a uniformly chosen isolated vertex. Otherwise,
    toggle a uniformly chosen ordered pair u ≠ v. H is the result after a
    uniformly random relabeling. By construction, d ≤ k.
  - `planted_dag`: the same procedure, except that the base graph contains arc
    i→j for i < j with probability p, in creation order. Toggles choose only
    pairs i < j, and new vertices take the next index, so H stays acyclic.
  - `random_control`: G and H are independent general digraphs with
    n = randint(4, 7) and p = uniform(0.15, 0.5) drawn separately.
- **Relabeling and symmetry:** for every generated pair, recompute d, B and C
  on (G, H relabeled by v ↦ n−1−v) and on (H, G). Any disagreement is an error.

## Decision rule

An eligible pair is a completed generated pair with baseline gap
g_B = d − B > 0. Let g_C = d − C. The primary metric is the pooled
**median gap reduction** 1 − median(g_C) / median(g_B) over the eligible pairs
from all three families.

- **FAIL (kill):** any exhaustive or generated pair with C > d or B > d, any
  Lemma 2 violation, or any planted pair with d > k. Save the smallest
  witness as arc lists.
- **PASS:** no kill, at least 40 eligible pairs, and a reduction of at least 0.10.
- **FAIL:** a complete run with at least 40 eligible pairs and a reduction below 0.10.
- **INCONCLUSIVE:** fewer than 40 eligible pairs, any error, exceeded wall
  time or memory, or an unprocessed case. Report the denominator, skipped
  cases and errors.

Secondary results, which are descriptive and do not affect the verdict:

- per-family medians;
- the per-pair median of (g_B − g_C) / g_B;
- the fraction of eligible pairs with C > B;
- which component of R is active;
- exhaustive-domain gap statistics.

A PASS is empirical evidence on the generated families. Admissibility rests on
Lemmas 1–2, plus the exhaustive check for n ≤ 4.

## Budget

The run is a single process using only the standard library and the uv
Python 3.12 environment. A 1,500-second SIGALRM wall limit applies. The run
attempts a 4 GiB RLIMIT_AS limit and records the ValueError that macOS raises.
It records peak RSS and checks it against 4 GiB at case boundaries. Exact
search tries at most 7! = 5,040 bijections per pair. There is no optimizer and
no retry. The run stops at the first error and records completed,
unprocessed and error counts. `result.json` records the checkout SHA, the
protocol and code hashes, the Python version, the platform and the command.
Per-pair records go to `$MATHGRAPH_ARTIFACT_DIR/pairs.jsonl`.

From the checkout root:

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-37/run.py
```
