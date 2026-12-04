# Directed diffusion residual against reachability- and degree-matched controls

**Empirical verdict: PASS.** The verdict comes from the pinned preregistration
[preregistration.md](preregistration.md), SHA-256 `b7738eef...`, run on the
six frozen blueprint snapshots. The rule needed a paired mean AP gain of at
least +0.05 over Adamic-Adar in four evaluable projects. All five evaluable
projects cleared the margin, with gains from +0.078 to +0.230. LeanAPAP masks
only 7 edges per seed, so the preregistered gate classed it as inconclusive.
All 120 project-seeds ran, and none were skipped.

Two implementations written independently agree on this result. The other
was a harness from a concurrent host session (see the history below). They
agree on every per-seed metric of all 120 project-seeds to within 3.3e-16.

| Project | Min evaluable positives | AP, diffusion | AP, Adamic-Adar | ΔAP | Seeds with ΔAP < 0 | Full-set Recall@2N, diffusion / AA |
|---|---:|---:|---:|---:|---:|---:|
| pfr | 50 | 0.421 | 0.232 | +0.189 | 0 | 0.017 / 0.011 |
| carleson | 22 | 0.333 | 0.256 | +0.078 | 2 | 0.007 / 0.011 |
| FLT | 32 | 0.539 | 0.324 | +0.215 | 0 | 0.027 / 0.050 |
| con-nf | 29 | 0.586 | 0.380 | +0.205 | 0 | 0.026 / 0.053 |
| LeanAPAP *(inconclusive)* | 7 | 0.516 | 0.416 | +0.100 | 3 | 0.000 / 0.079 |
| equational_theories | 20 | 0.473 | 0.243 | +0.230 | 0 | 0.025 / 0.008 |

How the matched sets and metric are built:

- AP is the exact tie-aware average precision on the matched set, averaged
  over seeds 0-19.
- Each evaluable positive is pooled with five true nonedges from its own
  residual reachability stratum.
- The controls are chosen greedily over five rounds. Each round gives every
  positive the nearest unused nonedge, by log-L1 distance between residual
  endpoint degree vectors.
- On these sets, a constant scorer gets 0.18-0.23 and preferential
  attachment gets 0.16-0.27.

[result.json](result.json) also contains the seeded tie-broken AP, the
full-candidate AP and Recall@2N for every method, and the per-seed rows.
To print the table from it, run:

```sh
python3 -c "
import json; r = json.load(open('experiments/cloud50/wkg-41/result.json'))
for p, x in r['projects'].items():
    m, f = x['mean']['matched_ap'], x['mean']['full_recall_at_2n']; d, a = m['directed_diffusion_residual'], m['adamic_adar']
    print(p, x['status'], x['min_evaluable_positives'], round(d, 3), round(a, 3), round(x['delta_ap'], 3), x['seeds_with_negative_lift'],
          round(f['directed_diffusion_residual'], 3), round(f['adamic_adar'], 3))"
```

## Scope

The design matches on binary residual reachability and endpoint degrees.
Within that design, the directed diffusion residual separates held-out
authored dependencies from nonedges better than undirected Adamic-Adar.

The matching does not control residual path length or the number of
paths. The decision rule uses the seed mean, without an interval. Carleson is
close to the margin, at +0.078, with two negative seeds. The verdict is
empirical evidence on these six snapshots.

The gain does not carry over consistently to the full candidate set. There,
the residual has higher AP than Adamic-Adar in three of six projects, but
lower Recall@2N in four of six (last column).

## History and corrections

- **Two sessions worked this bead at once.** This session read a draft of
  `preregistration.md` at its start: 12,387 bytes, mtime 2026-12-02
  19:43:51. That draft specified a "marginal" (gravity) residual. At
  20:07:29, a concurrent host session replaced the draft with the current
  text, which specifies a ridge log-degree residual. That session then ran
  its own harness from 20:09:35 to 20:13:02. It wrote
  `.gc/artifacts/mathgraph-wkg.41/host-run/` and a `result.json` in this
  directory. Its harness is not in the repository.
- **This session hashed the file without re-reading it.** It pinned the
  replaced file. It committed an erratum (`eca2294`) and a PASS (`7afddd1`)
  whose primary scorer implemented the superseded draft. That superseded
  scorer also passed, with gains from +0.070 to +0.240.
- **Review and correction.** An independent review on 2026-12-03 found the
  mismatch. `run.py` now implements the pinned text. The erratum's E1 (bi-fan
  terms) and E2 (zero-mean claim) described the draft, so they are withdrawn
  in [the erratum](preregistration-erratum.md). Its E3 interpretations still
  apply. The rerun overwrote this directory's `result.json`.
- **The "pre-outcome" wording was false.** `eca2294` and `7afddd1` said the
  erratum predated every blueprint score. In fact, the concurrent session's
  complete run had finished 57 seconds before `eca2294`. This session did not
  see that run.
- **The verdict follows the pinned protocol either way.** Two independent
  implementations of the pinned text produce identical per-seed numbers.

## Witnesses

The worst paired lift is LeanAPAP seed 8, at −0.100. Its masked edges are in
`worst_instance`.

The smallest instance with negative lift, ordered by nodes, edges and seed,
is LeanAPAP seed 2. One preregistered pass of vertex deletion reduced it from
49 to 18 nodes, with 20 residual edges and one group (a positive with its
five controls). On that group, diffusion has AP 0.5 and Adamic-Adar has AP
1.0. The reduced graph keeps each control in its positive's stratum, but not
degree-matched, as the minimization rule allows. `check_witness` rechecks the
witness from its own data, and `test_result_witness_verifies` runs that check.

## Reproduction and checks

The rerun used checkout `3f9d127`, with this directory's corrected files
uncommitted, on CPython 3.12.13, numpy 2.5.1 and networkx 3.7 on macOS.
Run these commands from the checkout root:

```sh
uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41 -v
PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run --locked python experiments/cloud50/wkg-41/run.py
```

- `test_oracle.py` runs 9 tests and returns `OK`. They cover the following:
  - resolvent identity, path-kernel values, motif values (including the
    pairwise-distinct bi-fan), multi-path support of `K_mult` and nonnegative
    `W_+`, against brute force on all 543 labeled four-vertex DAGs;
  - on the same DAGs, the residual against an independent augmented
    least-squares ridge solve, including its zero mean and unit RMS;
  - the chain-versus-diamond separation;
  - score equivariance under all 120 relabelings of a five-vertex DAG;
  - tie-aware AP against the mean over all 120 tie-breaks for 7,533
    label and score vectors;
  - the frozen split and recall against `ablation_bench.run_seed`;
  - the greedy matching against a direct transcription;
  - the committed witness.
- On the real graphs, the split reproduces the committed juw.2 bench on all
  120 project-seeds. Each gives the same candidate count, masked count and
  Recall@2N for Adamic-Adar, common neighbours, preferential attachment and
  random as `results/discovery-ablation.json`. The check runs with
  `MATHGRAPH_ARTIFACT_DIR=.gc/artifacts/mathgraph-wkg.41/host-2026-12-04`:

  ```sh
  python3 -c "
  import json, os; a = json.load(open(os.environ['MATHGRAPH_ARTIFACT_DIR'] + '/wkg-41-seeds.json')); b = json.load(open('results/discovery-ablation.json'))['projects']
  same = [r['candidates'] == q['candidates'] and r['masked'] == q['masked'] and all(r['full_recall_at_2n'][m] == q['recall'][m] for m in ('adamic_adar', 'common_neighbours', 'preferential_attachment', 'random'))
          for p in a for r, q in zip(a[p], b[p]['per_seed'])]; print(sum(same), '/', len(same))"
  ```

- Against the concurrent session's `host-run/wkg-41-seeds.jsonl.gz`, the
  evaluable, unmatched and masked counts are identical. Matched AP,
  tie-broken AP, full AP and Recall@2N agree for all six methods, with a
  largest difference of 3.3e-16:

  ```sh
  python3 -c "
  import gzip, json; d = '.gc/artifacts/mathgraph-wkg.41/'
  h = {(r['project'], r['seed']): r for r in map(json.loads, gzip.open(d + 'host-run/wkg-41-seeds.jsonl.gz', 'rt'))}
  a = json.load(open(d + 'host-2026-12-04/wkg-41-seeds.json')); pairs = (('matched_ap', 'matched_ap'), ('matched_tie_broken_ap', 'matched_tie_broken_ap'), ('full_ap', 'full_acyclic_ap'), ('full_recall_at_2n', 'full_acyclic_recall_at_2n'))
  print(max(abs(r[f][m] - h[p, r['seed']][g][m]) for p in a for r in a[p] for f, g in pairs for m in r[f]))"
  ```

- The relabeling check on seed 0 of each project gave a maximum score
  difference of 3.6e-15, against a tolerance of 1e-9.
- Budget: 42.4 s of the 1,500 s cap. `tracemalloc` reported a 49.7 MB peak,
  and the process's `getrusage` reported a 151.7 MB peak RSS. macOS rejected
  `RLIMIT_AS`, and `result.json` records this as `address_space_limit_error`.

The artifact directory is `.gc/artifacts/mathgraph-wkg.41/host-2026-12-04/`.
It holds the run log, the per-seed rows and the oracle log. The superseded
run's logs are in `host-2026-12-02/`.

The repository gates ran at `eca2294`, before the correction. Unittest ran
268 tests and returned `OK (expected failures=3)`. Pytest reported
`354 passed, 3 xfailed`. The corpus command exited 0 with no skips. The
correction changes only this directory, which those suites do not import.
