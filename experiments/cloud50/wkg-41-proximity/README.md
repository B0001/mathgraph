# Undirected residual distance against the wkg.41 matched-set gain

**Empirical verdict: SUPPORTED, by the minimum count.**

- **The rule:** the pinned wkg.41 diffusion residual must beat undirected
  residual proximity, $1/d_U$, by a paired mean AP of at least 0.05 in at
  least 4 of the 5 evaluable projects.
  - It is preregistered in [preregistration.md](preregistration.md), SHA-256
    `4d3d8a2f...`.
  - It was committed in `9afe2b0` before any distance or proximity score had
    been computed on a blueprint graph.
- **Four projects cleared it:** pfr +0.140, FLT +0.126, con-nf +0.135 and
  equational_theories +0.173.
- **Carleson did not.** Proximity's mean AP was 0.007 higher than the
  diffusion residual's, and diffusion was lower in 14 of 20 seeds.
- **The margin of the verdict:** one more failing project would have made it
  NOT SUPPORTED.

A second implementation, [independent.py](independent.py), confirms the
verdict and every number behind it. A separate agent wrote it from the
preregistration without reading this harness. It agrees on all 480 per-seed
AP values to within 1.1e-16.

| Project | AP, diffusion | AP, proximity | AP, Adamic-Adar | Δ vs proximity | Δ vs Adamic-Adar (wkg.41) | Recovery share | Seeds with diffusion < proximity |
|---|---:|---:|---:|---:|---:|---:|---:|
| pfr | 0.421 | 0.281 | 0.232 | +0.140 | +0.189 | 0.26 | 0 |
| carleson | 0.333 | 0.341 | 0.256 | −0.007 | +0.078 | 1.09 | 14 |
| FLT | 0.539 | 0.413 | 0.324 | +0.126 | +0.215 | 0.41 | 1 |
| con-nf | 0.586 | 0.451 | 0.380 | +0.135 | +0.205 | 0.34 | 0 |
| LeanAPAP *(inconclusive)* | 0.516 | 0.402 | 0.416 | +0.114 | +0.100 | −0.14 | 2 |
| equational_theories | 0.473 | 0.300 | 0.243 | +0.173 | +0.230 | 0.25 | 0 |

How to read the table:

- **AP:** the exact tie-aware AP on wkg.41's own matched sets, averaged over
  seeds 0-19. Each masked edge is pooled with five true nonedges from its
  own reachability stratum, matched on endpoint degrees.
- **Δ columns:** computed from unrounded values, so they can differ by 0.001
  from differences of the rounded APs.
- **Recovery share:** proximity's AP gain over Adamic-Adar divided by the
  diffusion residual's AP gain over Adamic-Adar.
- **LeanAPAP:** it masks only 7 edges per seed, so the wkg.41 gate classes it
  as inconclusive.
- **Constant scorer:** it scores 0.18-0.23, as in wkg.41.
- **The command** below prints the table from [result.json](result.json):

  ```sh
  python3 -c "
  import json; r = json.load(open('experiments/cloud50/wkg-41-proximity/result.json'))
  for p, x in r['projects'].items():
      m = x['mean_matched_ap']; print(p, x['status'], *(round(m[k], 3) for k in ('directed_diffusion_residual', 'undirected_proximity', 'adamic_adar')),
            round(x['delta_ap_vs_proximity'], 3), round(x['delta_ap_vs_adamic_adar'], 3), round(x['recovery_share'], 2), x['seeds_with_negative_lift'])"
  ```

## What the verdict covers

The preregistration fixed the interpretation before any outcome.

- **The four supporting projects:** undirected distance does not account for
  the whole wkg.41 gain over Adamic-Adar. A ranking by $d_U$ alone reaches
  25-41% of that AP gain. This does not show that it ranks the same pairs as
  the diffusion residual.
- **Carleson:** a ranking by $d_U$ alone reaches all of the AP gain, with a
  recovery share of 1.09.
- **LeanAPAP** (inconclusive by the gate): proximity falls below
  Adamic-Adar, with a share of −0.14.
- **Which scorers the result covers:** every strictly decreasing function of
  $d_U$ whose values stay distinct after rounding to 12 decimals. Such a
  function gives the same ranking and ties, and so the same tie-aware AP.
  - The preregistration's sentence omits that rounding qualifier.
    `1e-13 / d`, for example, collapses to a constant.
  - The result says nothing about scorers that are non-monotone in $d_U$,
    scorers that combine it with degree, or scorers that use other path
    statistics, directed or undirected. $Z_{\text{diff}}$ is itself built
    from residual walks.
- **Not covered:** the verdict is a matched-set contrast under random 10%
  masking of frozen snapshots. It is not a prediction of later authored
  proof dependencies. It runs no semantic or Lean comparator, and it does not
  concern the full candidate set or unauthored dependencies.

## The 2026-12-03 review's three points

The review raised these points against the superseded gravity scorer
(`7afddd1`). Point 1 depends only on `split`, `match` and Adamic-Adar, so it
carries over unchanged. Points 2 and 3 are described here for the pinned
scorer.

1. **Adamic-Adar is constant on most matched positives: confirmed.**
   - On the candidate set, Adamic-Adar is positive exactly when $d_U = 2$.
     The preregistration proves this, and `run.py` checks it on every matched
     pair.
   - Pooled over seeds, Adamic-Adar is zero on 60.7% (LeanAPAP) to 92.7%
     (carleson) of matched positives, and on 86.9-99.1% of their controls.
     The review's 61-93% matches.
   - In every project, positives are more often at distance 2 than their
     controls: 7.3-39.3% of positives against 0.9-13.1% of controls.
   - In FLT, 47% of positives are disconnected from their partner in $U$,
     against 85% of controls.
   - These figures come from the distance histograms, and this command
     prints them:

     ```sh
     python3 -c "
     import json; r = json.load(open('experiments/cloud50/wkg-41-proximity/result.json'))
     for p, x in r['projects'].items():
         h = x['distance_histogram']; n = lambda lab, b=None: sum(h[s][lab][b] if b else sum(h[s][lab].values()) for s in '01')
         print(p, *(f'{lab}: AA=0 {1 - n(lab, \"2\") / n(lab):.3f} disconnected {n(lab, \"disconnected\") / n(lab):.3f}' for lab in ('positive', 'control')))"
     ```

2. **The gain sits mostly in the unreachable stratum: described, not
   settled.**
   - 79-97% of matched positives lie in the unreachable stratum.
   - There, the diffusion residual's mean lift over Adamic-Adar is +0.09 to
     +0.25.
   - In the reachable stratum, the lift is −0.14 to +0.14. It is smaller than
     the unreachable-stratum lift in every project.
   - The reachable stratum is small in carleson (14 positives in 9 seeds),
     equational_theories (18 in 11) and LeanAPAP (22 in 12).
3. **Path length is not matched: tested here.**
   - Ranking by closeness alone reaches part of the AP gain in every evaluable
     project, and all of it in carleson.
   - Unreachable stratum, mean lift of the diffusion residual over proximity:
     - +0.080 to +0.173 in pfr, con-nf and equational_theories;
     - −0.006 in FLT and −0.016 in carleson.
   - Reachable stratum: +0.006 to +0.210 across the five evaluable projects.
     FLT's +0.149 rests on 59 of its 640 positives.

Pooled AP also depends on how the two strata interleave. The within-stratum
numbers in points 2 and 3 therefore describe separation inside each stratum
only. They do not decompose any pooled Δ, and the preregistration rules out
using them to settle point 2. This command prints them:

```sh
python3 -c "
import json; r = json.load(open('experiments/cloud50/wkg-41-proximity/result.json'))
for p, x in r['projects'].items():
    for s, t in x['strata'].items():
        print(p, 'reachable' if s == '1' else 'unreachable', t['seeds'], 'seeds', t['positives'], 'positives',
              'lift vs AA', round(t['mean_lift_vs_adamic_adar'], 3), 'vs proximity', round(t['mean_lift_vs_proximity'], 3))"
```

## Witness

The worst project-seed is carleson seed 3. There, the diffusion residual has
AP 0.299 and proximity 0.392, a lift of −0.094. Its 22 masked edges are in
`worst_instance`. This command regenerates it from the project and seed:

```sh
PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data uv run --locked python -c "
import json, os, sys; sys.path.insert(0, 'experiments/cloud50/wkg-41-proximity'); import run
G = run.w41.load(json.load(open(os.path.join(os.environ['MATHGRAPH_DATA'], run.w41.INPUT)))['projects'])['carleson']
m = run.matched_set(G, 3); run.add_proximity(m); w = json.load(open('experiments/cloud50/wkg-41-proximity/result.json'))['worst_instance']
print(m['row']['ap']); print('matches worst_instance:', m['row']['ap'] == w['ap'] and sorted(map(list, m['masked'])) == w['masked_edges'])"
```

## Attempts

Both attempts were complete and gave SUPPORTED. Their logs are in
`.gc/artifacts/mathgraph-4jn/attempt-N/`.

- **Attempt 1** ran at checkout `9afe2b0`.
- **Two defects in `run.py`,** found by the adversarial review after
  attempt 1:
  - `git()` ignored git's exit status. A failed git call would have let
    gate 2 and the stop sign pass vacuously.
  - The BLAS thread variables used `setdefault`, while the preregistration
    says `run.py` sets them to 1.
- **Neither defect affected attempt 1.** Git ran: the result records the
  checkout and an empty status. All four thread variables were `1`.
- **The fix** is commit `59c54ec`. The same commit strengthened the tests.
  The defect note and diff are in `attempt-2/defect.txt` and
  `attempt-2/defect.diff`.
- **Attempt 2,** at `59c54ec`, followed the preregistered repeat rule.
  Attempt 1's `result.json` was archived as `attempt-1/result.json` first.
- **Attempt 2 is bit-identical to attempt 1** in every metric, gate and
  verdict. Only the checkout, the `git status` line for the untracked
  README and the resource figures differ: 5 of 2,463 leaves
  (`attempt-2/compare-attempt-1.txt`).
- **The committed `result.json`** is attempt 2.

## Cross-check (gate 8)

[independent.py](independent.py) is the preregistered second
implementation.

- **What it takes from the parent harness:** only `load`, `split`, `match`
  and `scores`, plus constants.
- **What it writes itself:**
  - the matched-set assembly;
  - a breadth-first $d_U$;
  - the tie-aware AP, checked at startup against brute force on 400 tied
    vectors;
  - the strata, the histogram, the reproduction check and the verdict.
- **Blindness:** a separate agent wrote it. Its tool calls are archived in
  `attempt-1/independent-reads.txt`, with the session, workflow run and
  transcript path.
  - The agent read the preregistration, the parent's files and
    `ablation_bench.py`.
  - It made no access to this directory's `run.py`, `test_proximity.py`,
    `result.json` or `README.md`.
- **Restart:** a usage-limit interruption restarted the agent after it had
  finished. The restarted copy was stopped before it wrote anything. The
  file is kept exactly as the first copy wrote it.

To run it and compare:

```sh
PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run --locked python experiments/cloud50/wkg-41-proximity/independent.py OUT.json
python3 -c "
import json, sys; a = json.load(open('experiments/cloud50/wkg-41-proximity/result.json'))['projects']; b = json.load(open(sys.argv[1]))['projects']
rows = [(r, q) for p in a for r, q in zip(a[p]['per_seed'], b[p]['per_seed'], strict=True)]
st = [(r['strata'][s], q['strata'][s]) for r, q in rows for s in r['strata']]
print(len(rows) * 4, 'pooled AP values, max |diff|', max(abs(r['ap'][m] - q['ap'][m]) for r, q in rows for m in r['ap']))
print(len(st) * 4, 'per-stratum AP values, max |diff|', max(abs(x['ap'][m] - y['ap'][m]) for x, y in st for m in x['ap']))
print('delta_p max |diff|', max(abs(a[p]['delta_ap_vs_proximity'] - b[p]['delta_ap_vs_proximity']) for p in a))
print('counts, strata, positives, histograms and support flags equal:', all(all(r[k] == q[k] for k in ('seed', 'masked', 'evaluable', 'unmatched')) and r['strata'].keys() == q['strata'].keys() for r, q in rows) and all(x['positives'] == y['positives'] for x, y in st) and all(a[p]['distance_histogram'] == b[p]['distance_histogram'] and a[p]['supports'] == b[p]['supports'] for p in a))" OUT.json
```

Against attempt 2, the comparison gave the following
(`attempt-2/crosscheck.txt`):

- pooled AP: 480 values, largest difference 1.1e-16;
- per-stratum AP: 848 values, largest difference 1.1e-16;
- $\Delta_p$: largest difference 5.6e-17;
- counts, strata, positives, histograms and support flags: equal;
- verdict: SUPPORTED in both, with no reproduction mismatch.

The adversarial review also recomputed all 120 project-seeds with its own
exact rational AP. It matched to within 3.4e-16.

## Reproduction and checks

- **Run:** attempt 2 used checkout `59c54ec` on CPython 3.12.13, numpy 2.5.1
  and networkx 3.7 on macOS arm64, with BLAS pinned to one thread.
- **Input:** `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json`, SHA-256
  `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4`
  (`input_sha256` in `result.json`).

Run these commands from the checkout root:

```sh
uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41-proximity -v
PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run --locked python experiments/cloud50/wkg-41-proximity/run.py
```

`run.py` refuses to start while an uncommitted `result.json` is present.
Once the file is committed, the command rewrites it in place.

- **Gates 1-5** passed in pass 1, before any distance was computed:
  - the digests of the preregistration, the parent harness (as executed), the
    parent result, `ablation_bench.py` and the input matched;
  - the parent directory was clean;
  - each project passed the parent's `load` checks: counts, duplicates,
    self-loops and acyclicity;
  - all 120 project-seeds reproduced the parent's counts exactly, and its
    diffusion and Adamic-Adar AP to within 1e-12;
  - the evaluable set was the parent's five projects.
- **Gate 6:** the Adamic-Adar identity held on every matched pair.
- **Gate 7:**
  - Attempt 2 took 34.1 s of the 1,500 s cap.
  - `getrusage` reported a peak RSS of 159.6 MB, the same as
    `/usr/bin/time -l`, and `tracemalloc` peaked at 48.8 MB.
  - macOS rejected `RLIMIT_AS`, and `result.json` records this as
    `address_space_limit_error`.
- **Tests:** `test_proximity.py` runs 6 tests and returns `OK`, with no
  skips against the committed `result.json`. They cover the following:
  - $d_U$ against Floyd-Warshall, with the identity, on all 543 labelled
    four-vertex DAGs and on random DAGs with isolated vertices;
  - that the parent is the wkg.41 harness, loaded under its own name;
  - on synthetic DAGs:
    - that the matched-set AP and counts equal the parent's `score_seed`;
    - the comparator and its AP against Floyd-Warshall;
    - each pair's stratum against `nx.has_path`;
    - that the strata partition the matched set;
  - the pinned digests;
  - that the verdict, Δ, support flags, negative-lift counts, recovery
    shares and histogram sides follow from the per-seed rows.

  The strengthened tests catch mutants the original tests missed, such as
  `prox = d` and a misaligned stratum array.
- **Repository gates:** these ran at checkout `9afe2b0`, after attempt 1.
  - Unittest ran 268 tests and returned `OK (expected failures=3)`.
  - Pytest reported `354 passed, 3 xfailed`.
  - The corpus command exited 0 with no skips.
  - Later commits change only this directory, which those suites do not
    import.
