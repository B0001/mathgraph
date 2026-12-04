# Preregistration for mathgraph-4jn: does residual path length explain the wkg.41 matched-set gain?

## Provenance and pre-outcome freeze

- **Bead:** `mathgraph-4jn`, discovered from `mathgraph-wkg.41`.
- **Base checkout:** `dcbf64c04a8252dda45b9f6fcd92545f1c3f87be`.
  - Drafting began at `e6534b9`. HEAD then moved to `dcbf64c`, a wkg.47
    commit that changes only `experiments/cloud50/wkg-47/`.
  - Every file pinned below is byte-identical at both commits.
- **Pinned files.** `run.py` checks every digest before it scores:

  | File | Role | SHA-256 |
  |---|---|---|
  | `$MATHGRAPH_DATA/cloud50-wkg/blueprints.json` | frozen input | `56c0388838ff83d3624ca31669d99452eebb195172133c1e7dbb35184d49cdb4` |
  | `experiments/cloud50/wkg-41/run.py` | parent harness, imported and never modified | `e89fef7165329322fba82f442eea5332d4fbb685dada554b8f9296c60850263c` |
  | `experiments/cloud50/wkg-41/result.json` | parent result, read by gates 4 and 5 and used to name $P_{\text{eval}}$ | `37f9fa79d3b7f7a10aeba04ce9c1ce5dcbc7ed7ca81f3e034826737cb255747a` |
  | `mathgraph/discovery/ablation_bench.py` | `PROJECTS`, the split size and Adamic-Adar | `3552739012515822ed1b82df95a73b498c481de3b9296f235e582100abf00d8b` |

  `run.py` also pins this file's digest, which cannot be listed here.

### What was known before the freeze

- **Read:**
  - the bead text;
  - the parent's `preregistration.md`, `preregistration-erratum.md`,
    `run.py`, `test_oracle.py`, `README.md` and `result.json`;
  - `mathgraph/discovery/ablation_bench.py`.
- **The parent result reports:**
  - the pooled matched-set AP of the diffusion residual, Adamic-Adar and four
    other methods, per project;
  - the diffusion and Adamic-Adar AP per seed.
- **Not computed or read by this study's author:**
  - any undirected distance or proximity score on a blueprint graph;
  - any AP restricted to one reachability stratum;
  - any count of zero Adamic-Adar scores.
- **Prior artifact, not read:** the concurrent 2026-12-02 wkg.41 session left
  `.gc/artifacts/mathgraph-wkg.41/host-run/wkg-41-seeds.jsonl.gz`. Its records
  carry a `stratum_ap` field keyed `"0"` and `"1"`. The prereg audit read that
  field's name only. No one working on this study has read its values.
- **The 2026-12-03 review's two figures, quoted in the bead and not verified:**
  - *Claim 1:* Adamic-Adar is constant on 61-93% of matched positives. It
    depends only on `split`, `match` and Adamic-Adar, which have not changed
    since the scorer was corrected. So it applies to these matched sets. By
    the identity below, it is a prior unverified figure for the share of
    positives at $d_U \ge 3$.
  - *Claim 2:* the gain comes mostly from the unreachable stratum. It
    concerned the superseded gravity scorer.
- **Margin and count:** the 0.05 margin and the 4-of-5 count are copied from
  the bead and from wkg.41. They were not chosen in light of either claim.

## Question and hypothesis

The wkg.41 design matches each masked edge with five true nonedges on binary
residual reachability and endpoint degrees. It does not match residual path
length. If undirected residual distance alone separates held-out
dependencies from their controls, part of the wkg.41 gain may need no
diffusion structure.

**Hypothesis (the bead's wording):** the pinned directed diffusion residual
keeps its AP advantage when compared with an undirected residual proximity
baseline.

**Statement.** Let $P_{\text{eval}}$ be the projects that pass the wkg.41
evaluability gate. The parent result names five: `pfr`, `carleson`, `FLT`,
`con-nf` and `equational_theories`. The hypothesis is SUPPORTED if, for at
least 4 of these 5 projects $p$,

$$\Delta_p = \frac{1}{20}\sum_{s=0}^{19}\Big(\operatorname{AP}\big(Z_{\text{diff}}; C_{\text{matched}}(p,s)\big) - \operatorname{AP}\big(\operatorname{prox}; C_{\text{matched}}(p,s)\big)\Big) \ge 0.05.$$

**Interpretation, fixed before any outcome.**

- **SUPPORTED:** ranking by undirected closeness falls at least 0.05 AP
  short of the diffusion residual in at least four evaluable projects.
  - Undirected distance therefore does not account for the whole wkg.41
    gain. It may still account for much of it. The descriptive recovery share
    below reports how much.
  - Any strictly decreasing function of $d_U$ gives the same order and the
    same ties, and so the same tie-aware AP. The result therefore covers
    every such scorer.
  - It does not cover scorers that are non-monotone in $d_U$, scorers that
    combine $d_U$ with degree, or scorers that use other path statistics.
    $Z_{\text{diff}}$ is itself built from residual walks.
- **NOT SUPPORTED:** in at least two evaluable projects, ranking by
  undirected closeness comes within 0.05 AP of the diffusion residual or
  exceeds it.
  - The wkg.41 PASS against Adamic-Adar stands as measured.
  - In those projects, the diffusion residual's advantage over a
    parameter-free distance ranking is below the margin.
  - This does not show that the two scorers rank the same pairs.
  - Proximity, unlike $Z_{\text{diff}}$, is not adjusted for residual degree.
  - A linked bead then tests controls matched on undirected distance as well.
- **INCONCLUSIVE:** the study makes no claim about path length either way.
  The README names the failed gate and its evidence. A retry for any cause
  outside this study's own code gets a linked bead.

**Scope.** The verdict is a matched-set retrieval contrast under random 10%
masking of frozen snapshots. It is not a proof-dependency prediction on later
authored edges, and no semantic or Lean comparator is run. Neither outcome
concerns the full candidate set or unauthored dependencies.

## Domain, inherited unchanged from wkg.41

Every object below comes from the parent harness. This study adds no new
split, matching or diffusion code. `run.py` loads the parent harness as
follows:

- It reads the bytes of `experiments/cloud50/wkg-41/run.py` once and
  hashes those bytes.
- It executes them as a module named `wkg41_parent`, so the parent cannot be
  confused with this study's own `run.py`.
- It sets `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS` and
  `VECLIB_MAXIMUM_THREADS` to 1 before importing numpy, as wkg.41 does.

The inherited objects are these:

- **Graphs:** the six projects of `ablation_bench.PROJECTS`, loaded and
  checked by the parent's `load`. They are `pfr`, `carleson`, `FLT`,
  `con-nf`, `LeanAPAP` and `equational_theories`.
- **Seeds:** $s \in \{0, \dots, 19\}$.
- **Split:** `split(G, s)` returns the residual DAG $G_{\text{res}}$, the
  masked edges, the acyclic candidate universe $A$, the tie keys and the
  binary residual reachability $r$ of each candidate. It reproduces
  `ablation_bench.run_seed`.
- **Matched set:** `match(...)` implements step 3 of the parent
  preregistration.
  - Within each reachability stratum, positives are taken in key order.
    Truncation keeps $K_r = \min(|P_r|, |\text{Neg}_r| /\!/ M)$ of them, with
    $M = 5$.
  - Over $M$ rounds, each evaluable positive receives the unused true
    nonedge from its own stratum that minimizes the rounded log-L1 degree
    distance, with ties broken by key.
  - $C_{\text{matched}}(p, s)$ pools the evaluable positives, labelled 1, and
    their controls, labelled 0.
- **Evaluability gate:** a project is EVALUABLE if
  $\min_s |\text{evaluable positives}(p, s)| \ge 20$.
  - `LeanAPAP` masks 7 edges per seed, so it is INCONCLUSIVE by this gate.
    It is reported descriptively.
  - In the parent result, every project-seed has `unmatched = 0`.

## Scorers

All scorers read only $G_{\text{res}}$.

1. **Diffusion residual $Z_{\text{diff}}$ (`directed_diffusion_residual`):** the
   parent's `scores(...)`, with $\alpha = 0.5$, $\lambda_{\text{chain}} =
   0.25$, $\eta = 0.5$ and $\tau_{\text{ridge}} = 10$. It is computed over all
   of $A$, as in wkg.41, and then restricted to $C_{\text{matched}}$.
2. **Undirected residual proximity (`undirected_proximity`), the comparator:**
   - Let $U$ be the simple undirected graph on $V$ with an edge $\{a, b\}$
     when $(a, b) \in E_{\text{res}}$ or $(b, a) \in E_{\text{res}}$.
   - Let $d_U(u, v)$ be the number of edges on a shortest $u$-$v$ path in
     $U$, or $\infty$ if no path exists.
   - Then $\operatorname{prox}(u, v) = 1 / d_U(u, v)$, with $1/\infty = 0$.
   - It has no parameters.
3. **Descriptive references, outside the decision rule:**
   - Adamic-Adar (`adamic_adar`), from the parent's `scores(...)`.
   - The constant scorer (`random`), also from `scores(...)`, which gives
     every pair 0.

**Identity.** Take any $(u, v) \in A$. The pair $(u, v)$ is not a residual
edge, by the definition of $A$. Nor is $(v, u)$, because $v$ does not reach
$u$. So $u$ and $v$ are not adjacent in $U$, and $d_U(u, v) \ge 2$. Every
common neighbour $w$ has $|N_U(w)| \ge 2$, so each Adamic-Adar term
$1 / \ln |N_U(w)|$ is finite and positive. Hence, on $A$,

$$\operatorname{AA}(u, v) > 0 \iff d_U(u, v) = 2.$$

So the share of evaluable positives at $d_U \ge 3$ equals the share with
zero Adamic-Adar, which is the subject of the review's first claim.

## Metric

The metric is the parent's `tie_aware_ap`. It computes the exact expected AP
over uniform orderings within score ties, with ties grouped at 12 decimals.
$\operatorname{AP}_m(p, s)$ is method $m$'s AP on $C_{\text{matched}}(p, s)$.

`run.py` computes $\Delta_p$ as
`float(np.mean([AP_diff(p, s) - AP_prox(p, s) for s in 0..19]))`, the same
way as the parent's `summarize`. It compares the result with 0.05 in float64
without rounding. `run.py`'s value decides each project's flag.

## Gates

Any failure makes the verdict INCONCLUSIVE.

**Pass 1.** Gates 1-5 are checked before any distance or proximity score
exists. If any of them fails, the run stops there.

1. **Pins:**
   - The input, the parent result and `ablation_bench.py` match the digests
     in the table above.
   - The bytes that `run.py` executes as the parent harness match that
     file's digest.
   - This file matches the digest pinned in `run.py`.
   - The imported `ablation_bench` module is the pinned file.
2. **Parent directory unmodified:** `git status --porcelain` reports nothing
   for `experiments/cloud50/wkg-41`.
3. **Graphs:** each project passes the parent's `load` checks. These cover
   node and edge counts, duplicates, self-loops and acyclicity.
4. **Reproduction:**
   - For all 120 project-seeds, the `seed`, `masked`, `evaluable` and
     `unmatched` values equal the parent result's `per_seed` rows.
   - The diffusion and Adamic-Adar AP satisfy
     $|\text{ours} - \text{parent}| \le 10^{-12}$ against
     `ap_directed_diffusion_residual` and `ap_adamic_adar`.
   - The parent ran on CPython 3.12.13, numpy 2.5.1, networkx 3.7 and
     macOS arm64.
   - A mismatch on any platform is INCONCLUSIVE, not an implementation error.
5. **Evaluable set:** the projects that pass the gate in this run are exactly
   those the parent result marks EVALUABLE.

**Pass 2** computes the comparator and the descriptive outputs.

6. **Identity:** the identity above holds on every matched pair.
7. **Completion and budget:**
   - `run.py` raises no exception anywhere, including in the descriptive
     outputs.
   - All 120 project-seeds complete.
   - The run finishes within 1,500 s of wall time, enforced by a `SIGALRM`
     timer.
   - Memory stays within 4 GiB:
     - `RLIMIT_AS` is set where the operating system accepts it. A rejected
       call is recorded as `address_space_limit_error`; macOS raises
       `ValueError`.
     - On every platform, the peak RSS (`ru_maxrss`) and the `tracemalloc`
       peak are recorded and compared with 4 GiB.

**After the run.**

8. **Cross-check:** `independent.py` reproduces every project-seed's matched
   AP for diffusion, proximity and Adamic-Adar within $10^{-12}$, and every
   $\Delta_p$.
   - A separate agent writes it from this protocol without reading this
     study's `run.py`, `test_proximity.py` or `result.json`.
   - It may load the parent's `load`, `split`, `match` and `scores`, which
     define the domain.
   - It implements its own matched-set assembly, $d_U$, tie-aware AP, strata
     and histogram.
   - A disagreement traced to a defect in `run.py` falls under the repeat
     rule.
   - An untraced disagreement makes the bead's verdict INCONCLUSIVE, whatever
     `result.json` says.
   - Per-stratum and histogram differences are reported but do not block.

## Decision rule

- **SUPPORTED:** every gate passes, and $\Delta_p \ge 0.05$ for at least 4 of
  the 5 evaluable projects.
- **NOT SUPPORTED:** every gate passes, and $\Delta_p \ge 0.05$ for at most 3
  of the 5 evaluable projects.
- **INCONCLUSIVE:** any gate fails.

**Verdict class:** empirical evidence on the five evaluable frozen snapshots
under the wkg.41 matched design. LeanAPAP is descriptive only.

### No tuning, and when a run may be repeated

The protocol allows no tuning and no alternative distance definitions.

- **Complete run:** a run that evaluates every gate and writes `result.json`
  without an exception.
- **A complete run's verdict is final,** unless the cross-check or a
  synthetic test then shows a defect in `run.py`.
- **An attempt that stops on an error** is recorded as INCONCLUSIVE.
- **Repeats** are allowed only to fix a defect in this study's own code that
  leaves the protocol unchanged.
  - A gate failure caused by the parent, the data or the platform is not
    such a defect.
- **Before each repeat:**
  - record the defect and its diff;
  - archive the previous attempt's `result.json` and log under
    `.gc/artifacts/mathgraph-4jn/attempt-N/`.
- **The README** lists every attempt and its verdict.
- **Stop sign:** `run.py` refuses to start while an uncommitted
  `result.json` is present in its directory.

## Descriptive outputs, outside the decision rule

1. **Per project:**
   - the mean matched AP of each method;
   - $\Delta_p$, and the number of seeds where diffusion falls below
     proximity;
   - the reproduced diffusion-minus-Adamic-Adar contrast
     $\Delta^{\text{AA}}_p$;
   - the recovery share
     $\operatorname{mean}_s(\operatorname{AP}_{\text{prox}} - \operatorname{AP}_{\text{AA}}) / \Delta^{\text{AA}}_p$,
     reported as null when $\Delta^{\text{AA}}_p = 0$. It is the fraction of
     the wkg.41 gain over Adamic-Adar that proximity reaches. No threshold
     applies to it.
2. **Per reachability stratum $r \in \{0, 1\}$:** let $C_r(p, s)$ be the
   groups in $C_{\text{matched}}(p, s)$ whose positive lies in $A_r$. Matching
   keeps every control in its positive's stratum, so $C_0$ and $C_1$
   partition $C_{\text{matched}}$. When $C_r(p, s)$ is nonempty, compute the
   tie-aware AP of each method on it. Per project and stratum, report:
   - the number of seeds with a nonempty $C_r$;
   - the number of positives in $C_r$, summed over seeds;
   - the unweighted mean AP of each method over those seeds;
   - the mean paired lifts of diffusion over Adamic-Adar and over proximity.

   If no seed has a nonempty $C_r$, the seed count is 0 and the means are
   null. These numbers describe separation within each stratum only. Pooled
   AP also depends on how the strata interleave. So they do not decompose
   $\Delta_p$ or the wkg.41 gain, and the README will not use them to settle
   the review's second claim.
3. **Distance histogram:** per project, stratum and label, count the members
   of $C_{\text{matched}}$, pooled over the 20 seeds, by $d_U$. The bins are
   2, 3, 4, at least 5, and disconnected.
4. **Worst instance:** record the project-seed with the smallest
   $\operatorname{AP}_{\text{diff}} - \operatorname{AP}_{\text{prox}}$ over all
   120 project-seeds, with its masked edges.
   - A tie means exact float64 equality.
   - Ties go to the earlier project in `ablation_bench.PROJECTS` order, then
     the smaller seed.

The bead notes record the verdict, the explored domain and the path of
`result.json`. A NOT SUPPORTED verdict opens the linked bead named above.

## Checks

`test_proximity.py` checks the following:

- $d_U$ against Floyd-Warshall on the symmetrized adjacency matrix, for all
  543 labelled four-vertex DAGs and for seeded random DAGs with isolated
  vertices;
- on every candidate pair of those graphs, $d_U \ge 2$ and the identity, and
  that every histogram bin occurs;
- that `run.py`'s parent module is `experiments/cloud50/wkg-41/run.py`,
  loaded under its own name;
- on seeded synthetic DAGs, that this harness's matched-set AP for the
  parent's methods equals the parent's `score_seed`, and so do its
  `masked`, `evaluable` and `unmatched` counts;
- on the same DAGs, that the stratum subsets partition $C_{\text{matched}}$,
  with five controls per positive in each stratum;
- that the pinned digests match the files;
- once `result.json` exists, that each project's $\Delta_p$ (computed as
  above), its support flag and the verdict follow from the per-seed rows.

## Bounds, outputs and reproduction

- **Bounds:**
  - one serial process, with BLAS pinned to one thread;
  - 1,500 s of wall time and 4 GiB of memory;
  - no tuning.
- **Outputs:** `experiments/cloud50/wkg-41-proximity/` holds this file,
  `run.py`, `test_proximity.py`, `independent.py`, `result.json` and
  `README.md`. Each attempt's logs go to
  `.gc/artifacts/mathgraph-4jn/attempt-N/`:
  - the run log, with `/usr/bin/time -l` output;
  - the test log;
  - the cross-check output.

  `result.json` records the following:
  - the command, the checkout SHA, and the `git status` of both experiment
    directories;
  - the digests, package versions, BLAS thread settings and settings;
  - the gates;
  - the per-project, per-stratum and per-seed metrics;
  - the worst instance;
  - the resources and denominators;
  - the verdict.
- **Reproduction,** from the checkout root:

  ```sh
  uv run --locked python -m unittest discover -s experiments/cloud50/wkg-41-proximity -v
  PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
    uv run --locked python experiments/cloud50/wkg-41-proximity/run.py
  PYTHONHASHSEED=0 MATHGRAPH_DATA=$PWD/mathgraph-data \
    uv run --locked python experiments/cloud50/wkg-41-proximity/independent.py OUT.json
  ```

  The README gives the command that compares `OUT.json` with `result.json`.
