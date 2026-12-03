# Directed diffusion residual against reachability- and degree-matched controls

**Empirical verdict: PASS.** The test covered the six frozen blueprint
snapshots under the preregistered matched-control design. The preregistered
rule needed a paired mean AP gain of at least +0.05 over Adamic-Adar in four
evaluable projects. All five evaluable projects cleared the margin, with gains
from +0.070 to +0.240. LeanAPAP masks only 7 edges per seed, so the
preregistered gate classed it as inconclusive. All 120 project-seeds ran, and
none were skipped.

| Project | Min evaluable positives | AP, diffusion | AP, Adamic-Adar | ΔAP | Seeds with ΔAP < 0 | Full-set Recall@2N, diffusion / AA |
|---|---:|---:|---:|---:|---:|---:|
| pfr | 50 | 0.416 | 0.232 | +0.184 | 0 | 0.018 / 0.011 |
| carleson | 22 | 0.326 | 0.256 | +0.070 | 2 | 0.007 / 0.011 |
| FLT | 32 | 0.532 | 0.324 | +0.208 | 0 | 0.027 / 0.050 |
| con-nf | 29 | 0.579 | 0.380 | +0.198 | 0 | 0.022 / 0.053 |
| LeanAPAP *(inconclusive)* | 7 | 0.508 | 0.416 | +0.092 | 2 | 0.000 / 0.079 |
| equational_theories | 20 | 0.483 | 0.243 | +0.240 | 0 | 0.025 / 0.008 |

AP is the exact tie-aware average precision on the matched set, averaged over
seeds 0-19. Each evaluable positive is pooled with five true nonedges from its
own residual reachability stratum. The five controls minimize the log-L1
distance between residual endpoint degree vectors. A constant scorer gets
0.18-0.23 on these sets. [result.json](result.json) also contains the seeded
tie-broken AP, the full-candidate AP and Recall@2N for every method, and the
per-seed rows. The table and the E1 gains below come from that file:

```sh
python3 -c "
import json; r = json.load(open('experiments/cloud50/wkg-41/result.json'))
for p, x in r['projects'].items():
    m, f = x['mean']['matched_ap'], x['mean']['full_recall_at_2n']; d, a = m['directed_diffusion_residual'], m['adamic_adar']
    print(p, x['status'], x['min_evaluable_positives'], round(d, 3), round(a, 3), round(x['delta_ap'], 3), x['seeds_with_negative_lift'],
          round(f['directed_diffusion_residual'], 3), round(f['adamic_adar'], 3), 'literal:', round(m['directed_diffusion_residual_literal_bifan'] - a, 3))"
```

## What the pass does and does not show

The design matches on reachability and endpoint degrees. Within that design,
the directed diffusion residual separates held-out authored dependencies from
nonedges better than undirected Adamic-Adar. The matching removes degree as a
signal. Preferential attachment scores 0.16-0.27 on the matched sets, close
to the 0.18-0.23 of a constant scorer.

The pass does **not** make the residual a better retriever in the unstratified
juw.2 setting. On the full candidate set, its Recall@2N is below Adamic-Adar's
in four of six projects, as the last column shows. A plausible reason is that
the residual subtracts a row-and-column (gravity) fit of its own coupling.
That removes the marginal effects that full-set rankings reward.

Carleson is close to the margin, at +0.070, and two of its seeds have negative
lift. The decision rule uses the seed mean without an interval, and the
verdict is empirical evidence on these six snapshots.

## Pre-outcome erratum

[The preregistration](preregistration.md) comes from an earlier host session
and is unchanged. [The erratum](preregistration-erratum.md) was written and
committed in `eca2294` before any blueprint score existed. `run.py` pins both
digests.

- **E1. Bi-fan formula.** The printed formula swaps the degree corrections of
  the non-backtracking bi-fan term, contradicting its own definition. The
  primary scorer uses the corrected term. The printed variant is reported as
  `directed_diffusion_residual_literal_bifan`. It also clears the margin in
  all five evaluable projects, with gains from +0.075 to +0.243. The
  correction therefore does not change the verdict.
- **E2. Zero-mean oracle claim.** The claimed zero-mean residual holds only
  when a stratum is a product set. The scorer is unchanged. Instead, the
  oracle checks the properties that do hold and pins a counterexample.
- **E3. Open details.** The erratum also fixes the following: the AP oracle
  domain, `numpy.round` rounding, the macOS memory cap, the witness
  minimization rule and the relabeling check.

## Witnesses

The worst paired lift is LeanAPAP seed 8, at −0.119. Its masked edges are in
`worst_instance`.

The preregistration asked for the smallest instance with negative lift,
ordered by nodes, edges and seed. That instance is LeanAPAP seed 0. One pass
of vertex deletion reduced it from 49 to 11 nodes, with 7 residual edges and
one group. That group pairs the masked dependency
`bohr-majorise -> pos-def-measures` with five stratum-0 controls.

Adamic-Adar ranks the positive first, with AP 1.0, because its endpoints
share the parent `bohr-reg-def`. The diffusion residual ranks it last, with
AP 1/6. Its forward coupling is `W = 0.141`, but its reverse asymmetry
`M_asym(v, u) = 0.177` is larger. After the gravity fit and the reverse
penalty, `Z = -0.694`. The five controls have no coupling in either
direction. The centred reverse term gives each of them `Z = +0.175`.
To reproduce these values from the checkout root, run the following:

```sh
cd experiments/cloud50/wkg-41 && uv run --locked python -c "
import json, numpy as np, networkx as nx, run
w = json.load(open('result.json'))['witness']; g = nx.DiGraph(); g.add_nodes_from(w['nodes']); g.add_edges_from(map(tuple, w['residual_edges']))
c, r = run.candidate_pairs(g); n = sorted(g); ix = {x: i for i, x in enumerate(n)}; op = run.operators(n, g.edges())
z = run.residual_z(op['W'], op['Masym'], np.array([ix[u] for u, _ in c]), np.array([ix[v] for _, v in c]), np.array(r))
for p in [w['groups'][0][0], *w['groups'][0][1]]: u, v = ix[p[0]], ix[p[1]]; print(p, op['W'][u, v], op['Masym'][v, u], z[c.index(tuple(p))])"
```

The reduced graph keeps each control in its positive's stratum but not
degree-matched, as the minimization rule allows. `check_witness` rechecks the
witness from its own data, and `test_result_witness_verifies` runs that
check.

## Reproduction and checks

The recorded run used checkout `eca2294`, where this directory held
everything except this note and `result.json`. It used CPython 3.12.13,
numpy 2.5.1 and networkx 3.7 on macOS. Run the commands from the checkout
root.

```sh
uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41 -v
PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
  uv run --locked python experiments/cloud50/wkg-41/run.py
```

- `test_oracle.py` runs 10 tests and returns `OK`. They cover the following:
  - resolvent identity, motif and path-kernel values, multi-path support and
    nonnegative `W_+` against brute force on all 543 labeled four-vertex
    DAGs, together with a loop-by-loop transcription of the stratum
    residual;
  - the chain-versus-diamond separation;
  - score equivariance under all 120 relabelings of a five-vertex DAG;
  - tie-aware AP against the mean over all 120 tie-breaks for 7,533
    label and score vectors;
  - the frozen split and recall against `ablation_bench.run_seed`;
  - the greedy matching against a direct transcription;
  - the committed witness.
- In-memory mutations of the bi-fan formula, the AP tie handling, the stratum
  split and the matching tie-break each made the relevant test fail. The
  script and its output are `wkg-41-mutations.py` and `wkg-41-mutations.log`
  in the artifact directory.
- On the real graphs, the split reproduces the committed juw.2 bench
  exactly. All 120 project-seeds give the same candidate count, masked count
  and Recall@2N for Adamic-Adar, common neighbours, preferential attachment
  and random as `results/discovery-ablation.json`. The comparison read
  `$MATHGRAPH_ARTIFACT_DIR/wkg-41-seeds.json`:

  ```sh
  python3 -c "
  import json, os; a = json.load(open(os.environ['MATHGRAPH_ARTIFACT_DIR'] + '/wkg-41-seeds.json')); b = json.load(open('results/discovery-ablation.json'))['projects']
  same = [r['candidates'] == q['candidates'] and r['masked'] == q['masked'] and all(r['full_recall_at_2n'][m] == q['recall'][m] for m in ('adamic_adar', 'common_neighbours', 'preferential_attachment', 'random'))
          for p in a for r, q in zip(a[p], b[p]['per_seed'])]; print(sum(same), '/', len(same))"
  ```
- The relabeling check on seed 0 of each project gave a maximum score
  difference of 3.6e-15, against a tolerance of 1e-9.
- Budget: 39.2 s of the 1,500 s cap. `tracemalloc` reported a 50.2 MB peak.
  The process's `getrusage` and `/usr/bin/time -l` both reported a 153.6 MB
  peak RSS.
  macOS rejected `RLIMIT_AS`, and `result.json` records this as
  `address_space_limit_error`.

The host artifact directory is
`.gc/artifacts/mathgraph-wkg.41/host-2026-12-02/`. It holds the run log, the
per-seed rows (`wkg-41-seeds.json`) and the test logs.

## Repository checks

These checks ran on the host at `eca2294`, with this directory in the
working tree. Their logs are in the artifact directory, in
`wkg-41-unittest.log`, `wkg-41-pytest.log` and `wkg-41-corpus-full.log`.

- `env -u MATHGRAPH_DATA uv run python -m unittest discover -s tests` ran
  268 tests and returned `OK (expected failures=3)`.
- `env -u MATHGRAPH_DATA uv run python -m pytest tests -q` returned
  `354 passed, 3 xfailed`.
- The corpus verification command in `AGENTS.md` exited 0 with no skips.
  It ran 268 tests and returned `OK (expected failures=3)`.
