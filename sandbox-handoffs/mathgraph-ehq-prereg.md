# mathgraph-ehq pre-registration

**Hypothesis (Lean anticipates authors).** At past blueprint parents, ordered
statement pairs `(a, b)` with a certified Lean reference from `b`'s elaborated
value to `a`'s declaration (allowing auxiliary declarations as in
[mathgraph-juw.24-prereg.md](mathgraph-juw.24-prereg.md)), but with no authored
`\uses` edge `a -> b` at the parent, become authored `\uses` edges `a -> b`
within 180 days at a higher rate than matched ordered non-edges `(a', b)`
without a Lean reference.

## What had been seen before registration

- All committed outputs and notes of `juw.5` through `juw.34`, including
  `results/mathgraph-juw.28.json` (build statuses, toolchains, and declaration
  counts of per-parent `DumpDecls` runs) and `juw.24` / `juw.32` (tip-only
  `DumpUses` and axiom audits).
- Metadata-only checks on the frozen `mathgraph-data` histories without running
  `DumpUses` at any past parent and without computing or inspecting any future
  blueprint edges or labels:
  - Across `pfr`, `FLT`, and `RemyDegenne/brownian-motion`, `results/mathgraph-juw.28.json`
    records `67` Lean 4 parents (`60` `OK`), of which `64` have at least
    `180` days (`15,552,000` seconds) of later history before each project's
    pinned tip: `35` in `pfr` (`32` `juw.28`-`OK`, `3` `FAILED`), `14` in `FLT`
    (`12` `OK`, `2` `FAILED`), and `15` in `RemyDegenne/brownian-motion` (`14`
    `OK`, `1` `FAILED`), giving `58 / 64` `juw.28`-built parents.
  - All `67` parents lie on `--first-parent` of their pinned tips with
    monotone committer timestamps `%ct`; all `58` built `>= 180 d` parent
    `\uses` graphs `G_p` are strict DAGs; all `11,823` parent statement texts
    hit `mathgraph-data/emb/bge-small-statements.npz` with `0` cache misses;
    source-scanned Lean-resolved endpoints on `juw.28`-`OK` vs all `64`
    `>= 180 d` parents total `6,913 / 7,681` (`90.0%`); early `FLT` parents
    have high fractions of `in_degree == 0` nodes, motivating tie-preserving
    quantile threshold binning.
  - Toolchain compatibility check on synthetic 5-line Lean test files inside
    `mathgraph-elab`: `ConstantInfo.value?` lacks `(allowOpaque := true)` and
    `Lean.collectAxioms` is absent on `v4.3`/`v4.8`, whereas explicit
    `ConstantInfo` value pattern matching (`.thmInfo` / `.defnInfo` /
    `.opaqueInfo`) and memoized DAG post-order axiom traversal over
    `Environment` compile and agree identically across `v4.3.0-rc2`,
    `v4.8.0-rc1`, `v4.34.0-rc2`, `v4.35.0`, and `v4.36.0-rc2`.

No `DumpUses` build has been run at any past parent, no parent constant-reference
pair exists, and no 180-day label has been computed or inspected.

## Domain and frozen inputs

**Projects and pinned tips** (`temporal_elab.PROJECTS` / `temporal_cohort.histories`):
- `pfr`: `1ef23c3c5a83db690fe3b3b5c2e8299fae17b81a`
- `FLT`: `019805815d7da565ed1e9f427b6fbd0cbc9d00d3`
- `RemyDegenne/brownian-motion`: `8fd8dc52830cdd07cf9cc8eadd533e284425fa6f`

**Frozen input SHA-256 digests (asserted at scoring):**
- `results/mathgraph-juw.28.json`: `d5ff2dc7194a0e7e81b18e4b67c3da45eb45c801d48b15683322ac9db7021851`
- `results/juw6-rows.jsonl`: `2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc`
- `results/juw7-mentions.jsonl`: `a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5`
- `mathgraph-data/emb/bge-small-statements.npz`: `5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1`
- `mathgraph-data/r3/fresh-census.json`: `8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34`

**Eligible parent domain.** Let `DAY = 86400` and `HORIZON = 180 * DAY`
(`15,552,000` s). For each project `P` above, let `(t_0, c_0), ..., (t_K, c_K)`
with `c_K = tip_P` be the `--first-parent` commit sequence from
`git log --first-parent --reverse --format="%ct %H" <tip_P>`. A Lean 4 parent
`p` of project `P` recorded in `results/mathgraph-juw.28.json` is in the
**180-day parent cohort** `D_P` iff `t_K - t(p) >= HORIZON` (`64` parents
total: `35` `pfr`, `14` `FLT`, `15` `RemyDegenne/brownian-motion`).

- Parents in `D_P` with `juw.28` status `FAILED` (`6` parents) stay excluded
  from building and scoring and are recorded explicitly under `excluded_parents`.
- Each of the `58` parents in `D_P` with `juw.28` status `OK` is built in the
  `mathgraph-elab` Linux container against the local Mathlib mirror from
  `juw.28` (`JUW28_MIRROR=/work/mathlib4.git`), keeping `mathgraph-data`
  strictly read-only, and dumped with `lean/DumpUses.lean` into
  `build/ehq-uses/<project>/<parent>-uses.jsonl` alongside
  `<parent>-build.json` (recording status, toolchain, module counts,
  constant count, wall seconds, and SHA-256). Any parent whose `DumpUses` build
  fails is also recorded under `excluded_parents`, excluded from scoring, and
  counted as uncovered (`0` covered endpoints) in `endpoint_coverage`.

## Definitions, references, matching, and labels

Fix a project `P` and a `DumpUses`-`OK` parent `p = c_i` in `D_P`.

1. **Parent blueprint graph `G_p` and mapped endpoints `M_p`.**
   - Extract `.tex` blobs under `blueprint/src` at commit `p` and construct
     `(G_p, blocks)` via `temporal_score.snapshot`. `V(G_p)` is the set of
     uniquely labeled non-proof statement blocks at `p`, and directed edges
     `(u, v) in E(G_p)` point **prerequisite `u -> dependent v`** (an authored
     `\uses` citation by `v` or a proof of `v` resolving to `u`).
   - Source-scan Lean declarations at `p` via `decls_p = repo.decls(p)` and
     `resolve = temporal_score.lean_index(decls_p)`. Let
     `S_resolved(p) = {x in V(G_p) : temporal_score.signature(blocks[x], decls_p, resolve) is not None}`.
   - Read `<parent>-uses.jsonl` (verifying its SHA-256 against
     `<parent>-build.json`). Let `uses = {r["name"]: r["uses"] for r in recs}`
     and `dump = {r["name"]: r for r in recs if not lean_certified.is_aux(r["name"])}`.
     Build `by_last` over `dump` and map each scanned name `nm` of `x in S_resolved(p)`
     via `temporal_elab.map_name(nm, dump, by_last)`. Define
     `mapped[x] = {d for d, _ in (map_name(nm, dump, by_last) for nm in sigs[x][0]) if d}`.
     The Lean-mapped statements at `p` are `M_p = {x in S_resolved(p) : len(mapped[x]) > 0}`.

2. **Ordered non-edges and certified Lean references.**
   - The candidate ordered non-edges at `p` are
     `Cand(p) = {(a, b) in M_p x M_p : a != b, mapped[a].isdisjoint(mapped[b]), not G_p.has_edge(a, b)}`.
   - Using `lean_certified.closure(d, uses, memo)` (which expands `uses`
     recursively through auxiliary project constants `lean_certified.is_aux`
     and drops auxiliary constants and `d` itself), an ordered non-edge
     `(a, b) in Cand(p)` is **Lean-referenced** (`referenced(a, b) = 1`) iff
     there exist `d_b in mapped[b]` and `d_a in mapped[a]` such that
     `d_a in closure(d_b, uses, memo)` (i.e., `b`'s elaborated value references
     `a`'s declaration, directly or via project auxiliary declarations).
   - Otherwise `referenced(a, b) = 0`. For each `b in M_p`, let
     `Ref(p, b) = [(a, b) in Cand(p) : referenced(a, b) == 1]` sorted by `a`,
     and `Pool(p, b) = [(a', b) in Cand(p) : referenced(a', b) == 0]` sorted by `a'`.

3. **Covariates and up-to-5 control matching.**
   - **Longest-path depth `depth_p(u)` on `G_p`:** for DAG `G_p`,
     `depth_p(u) = 0` if `G_p.in_degree(u) == 0`, and
     `depth_p(u) = 1 + max(depth_p(w) for w in G_p.predecessors(u))` otherwise
     (topological generation index, longest directed prerequisite path ending
     at `u`). Match rule: `abs(depth_p(a') - depth_p(a)) <= 1`.
   - **In-degree tercile `tercile_p(u) in {0, 1, 2}`:** compute
     `[q_1, q_2] = np.quantile([G_p.in_degree(w) for w in sorted(M_p)], [1/3, 2/3])`
     and set `tercile_p(u) = int(G_p.in_degree(u) > q_1) + int(G_p.in_degree(u) > q_2)`.
     Equal in-degrees never split across bins. Match rule:
     `tercile_p(a') == tercile_p(a)`.
   - **Statement-cosine decile `decile_p(u, v) in {0, ..., 9}`:** using frozen
     `BAAI/bge-small-en-v1.5` unit vectors from
     `mathgraph-data/emb/bge-small-statements.npz` on
     `f"{blocks[u].title} {blocks[u].text}"` (as in `juw.13`; any cache miss
     raises an error), set `cos(u, v) = float(vec[u] @ vec[v])`. Over non-empty
     `Cand(p)`, compute
     `cuts = np.quantile([cos(u, v) for (u, v) in Cand(p)], [k / 10 for k in range(1, 10)])`
     and set `decile_p(u, v) = sum(int(cos(u, v) > q) for q in cuts)`. Match
     rule: `decile_p(a', b) == decile_p(a, b)`.
   - **Deterministic control sampling without replacement within `(p, b)`:**
     Initialize `rng_match = random.Random(0)` once across the run. Iterate
     projects in `("pfr", "FLT", "RemyDegenne/brownian-motion")`, built
     parents `p in D_P` in chronological `--first-parent` order, targets
     `b in sorted(M_p)`, and `(a, b) in Ref(p, b)` (sorted by `a`). Maintain
     `avail = list(Pool(p, b))`. Filter
     `elig = [(a', b) for (a', b) in avail if abs(depth_p(a') - depth_p(a)) <= 1 and tercile_p(a') == tercile_p(a) and decile_p(a', b) == decile_p(a, b)]`.
     If `elig` is empty, count `(a, b)` in `unmatched_referenced` and exclude
     it from the matched comparison. Otherwise draw
     `chosen = rng_match.sample(elig, min(5, len(elig)))`, remove each drawn
     pair from `avail`, add `(a, b)` to the cluster's matched referenced list
     `R_{P,p}`, and add `chosen` to the cluster's matched control list `C_{P,p}`.

4. **180-day authored-edge label.**
   - Along project `P`'s `--first-parent` commit sequence `(t_0, c_0), ..., (t_K, c_K = tip_P)`
     where `p = c_i`, define `label(u, v; p) = 1` iff there exists at least one
     commit `c_j` with `j > i` and `t_j <= t_i + HORIZON` whose blueprint
     `\uses` graph `G_{c_j}` satisfies `G_{c_j}.has_edge(u, v)`; otherwise `0`.
     (Because `G_{c_j}` depends only on the `.tex` tree under `blueprint/src`,
     evaluating all distinct `blueprint/src` snapshots in `{c_j : j > i, t_j <= t_i + HORIZON}`
     is exact.)

## Pass rule, estimator, and stopping gates

- **Endpoint coverage (`>= 80%` gate):** across **all `64`** parents `p in D_P`
  of the three projects (counting both `juw.28`-`FAILED` and `DumpUses`-`FAILED`
  parents in the denominator with `0` covered endpoints),
  `endpoint_coverage = (sum_{p OK} len(M_p)) / (sum_{all p in D} len(S_resolved(p)))`.
- **Enrichment ratio:** for a list of non-empty `(project, parent)` clusters
  `S` (`len(R_c) > 0`, ordered by `(project, first_parent_pos(parent), parent)`),
  with cluster counts `(y_ref(c), n_ref(c), y_ctrl(c), n_ctrl(c))`:
  `P_ref(S) = sum(y_ref) / sum(n_ref)`, `P_ctrl(S) = sum(y_ctrl) / sum(n_ctrl)`,
  and `ER(S) = P_ref(S) / P_ctrl(S)` (`+inf` if `y_ref > 0` and `y_ctrl == 0`;
  `0.0` if `y_ref == 0` and `y_ctrl > 0`; undefined `NaN` if `y_ref == 0` and
  `y_ctrl == 0`).
- **95% cluster bootstrap (`10,000` resamples, `seed = 0`):**
  For pooled `S_all` and independently for each project `S_P` (`P` in the three
  projects), initialize `rng = random.Random(0)` and draw
  `sample = rng.choices(S, k=len(S))` `10,000` times. To prevent undefined
  `0 / 0` draws from either inflating a lower bound or deflating an upper bound,
  any `NaN` draw is mapped to `0.0` for the `2.5`th-percentile lower bound and
  to `+inf` for the `97.5`th-percentile upper bound (`np.percentile(..., 2.5)`
  and `np.percentile(..., 97.5)`).
- **Verdict (empirical evidence on the frozen snapshot histories):**
  1. **`INCONCLUSIVE`** if any pinned digest or embedding lookup fails, wall/RAM
     bounds are exceeded, `endpoint_coverage < 0.80`, or pooled matched
     referenced positives `sum_{c in S_all} y_ref(c) < 20`.
  2. **`PASS`** if the per-project 95% cluster-bootstrap lower bound exceeds
     `1.5` (`ci_low[P] > 1.5`) on **at least 2 of the 3 projects**.
  3. **`KILL`** if not `PASS` and the pooled 95% cluster-bootstrap upper bound
     is below `1.5` (`ci_high_pooled < 1.5`).
  4. **`INCONCLUSIVE`** otherwise.

## Axiom audit (`sorryAx`, `juw.32` rule) and reported diagnostics

`lean/DumpUses.lean` records `type_has_sorry`, `value_has_sorry`, and memoized
transitive `axioms` for every project constant. For every referenced pair
`(a, b)`, we select the canonical witness `(d_b, d_a)` (lexicographically first
in `sorted(mapped[b]) x sorted(mapped[a])` with `d_a in closure(d_b, uses)`),
trace its shortest auxiliary path `lean_path = witness_path(d_b, d_a, uses)`,
and classify the union of transitive axioms on `lean_path` per `juw.32`
(`uses_sorry` if `"sorryAx"` is present, `uses_other_axiom` if an axiom outside
`{"propext", "Quot.sound", "Classical.choice"}` is present, else
`standard_axioms_only`), also checking whether any alternative witness between
`mapped[b]` and `mapped[a]` avoids `sorryAx`.

Reported separately without altering the primary verdict rule:
- Per-project and pooled counts of referenced pairs and **referenced positives**
  using `sorryAx` vs `standard_axioms_only`, plus `sorryAx`-free enrichment
  ratios and 95% cluster-bootstrap intervals.
- Unmatched referenced counts and all-referenced positive rates (including
  unmatched referenced pairs).
- Equal-case (`1 / k_i`-weighted per matched set) enrichment ratios.
- Sensitivity replacing `G_p.in_degree` terciles with `G_p.out_degree`
  (dependent-citation) terciles.
- Sensitivity restricting to strictly novel, mention-free, one-way candidates
  (excluding `(b, a) in E(G_p)`, edges `a -> b` authored at or before `p`,
  reverse Lean references `a` uses `b`, and `juw.7` mention-flagged pairs at `p`).
- Distinct `(project, a, b)` pair counts deduplicated across parents.

## Bounds, outputs, and reproduction

- **Bounds:** `16 GiB` RAM, `12 h` wall time for parent `DumpUses` builds
  (`20 min` per parent), `1 h` wall time for scoring. `mathgraph-data` remains
  strictly read-only throughout.
- **Outputs:**
  - `sandbox-handoffs/mathgraph-ehq-prereg.md` (this file, SHA-256 pinned in
    `mathgraph/discovery/temporal_elab.py`);
  - `sandbox-handoffs/mathgraph-ehq.md`;
  - `results/mathgraph-ehq.json` (source revision, data snapshot digests,
    toolchains, build and endpoint coverage, excluded parents, per-project and
    pooled ratios and intervals, `sorryAx` breakdown, sensitivities, verdict);
  - `anticipate` (and `build-uses-parents`) entry points in
    `mathgraph/discovery/temporal_elab.py` with tests in
    `tests/test_temporal_elab.py`.

```bash
# Parent DumpUses extraction (Linux container, mathgraph-data mounted read-only):
caffeinate -i docker run --rm \
  -v "$PWD":/repo \
  -v "$PWD/mathgraph-data":/repo/mathgraph-data:ro \
  -v mathgraph-elan:/root/.elan \
  -v mathgraph-elab-work:/work \
  -e JUW12_WORK=/work -e JUW12_CACHE_CAP_GB=5 -e JUW28_MIRROR=/work/mathlib4.git \
  mathgraph-elab \
  uv run python -m mathgraph.discovery.temporal_elab build-uses-parents \
    --data /repo/mathgraph-data --uses-dir /repo/build/ehq-uses

# Offline scoring reproduction:
MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --offline python -m \
  mathgraph.discovery.temporal_elab anticipate \
  --data "$PWD/mathgraph-data" --out results/mathgraph-ehq.json
```
