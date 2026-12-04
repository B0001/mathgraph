# Erratum to the mathgraph-wkg.41 preregistration

## Correction, 2026-12-04 (written after outcomes): E1 and E2 are withdrawn

E1 and E2 below were written against an earlier draft of `preregistration.md`.
This session read that draft at its start, when the file was 12,387 bytes
with mtime 2026-12-02 19:43:51 (local). At 20:07:29, another host session
working the same bead replaced the draft with the text that is now pinned:
12,822 bytes, SHA-256 `b7738eef...`. The pinned text already prints the
non-backtracking bi-fan, with the diagonal removed so that `a, b, w, z` are
pairwise distinct. Its step 4 is a ridge regression on log-degree
covariates, which is zero-mean by construction. This session hashed the
replaced file without re-reading it. E1 and E2 therefore do not apply to the
pinned text, and they are withdrawn. `run.py` now implements the pinned text.
The interpretations in E3 still apply.

Two statements in the original text are false:

- **"No blueprint score existed."** The other session's complete scoring run
  wrote `.gc/artifacts/mathgraph-wkg.41/host-run/` between 20:09:35 and
  20:13:02. It finished before commit `eca2294`, although this session did
  not see it.
- **The cloud history.** Only one cloud attempt hit the sandbox quota.
  A second provisioned a sandbox but left no worker output. The third hit
  the Codex usage limit.

## Original text, 2026-12-02 (E1 and E2 superseded as above)


Written on the host on 2026-12-02 at checkout `d83cc404107381a965c4169f9e066d1facfdf8bf`.
[`preregistration.md`](preregistration.md) is unchanged. Its SHA-256 is
`b7738eef840343b8ed7002fed8243536da8a66e5ba2009e2501b6685a5d5e658`. The
cloud attempts never ran research. Two hit the sandbox quota during
provisioning, and the third hit the Codex usage limit. When this erratum was
written, no diffusion score, matched control set or AP had been computed on
any blueprint graph. `run.py` pins the SHA-256 digests of both files and
refuses to score if either one changes. The decision rule, parameters, seeds,
baseline, gate and margin stay exactly as preregistered.

## E1. Bi-fan formula: the degree corrections are swapped

The preregistration defines `B_bifan` as the non-backtracking directed bi-fans
`a -> z <- w -> b` with `a != w` and `z != b`. It then prints

    B_bifan = T T^T T - D_fork T - T D_coll + T^{o3}.

Expanding `(T T^T T)_ab = sum_{z,w} T_az T_wz T_wb` shows that the excluded
terms are as follows:

- `w = a` gives `(sum_z T_az^2) T_ab = (T T^T)_aa T_ab = (D_coll T)_ab`;
- `z = b` gives `T_ab (sum_w T_wb^2) = T_ab (T^T T)_bb = (T D_fork)_ab`;
- both cases give `T_ab^3`.

The non-backtracking sum is therefore

    B_bifan = T T^T T - D_coll T - T D_fork + T^{o3}.

The printed formula disagrees with three other statements in the
preregistration: the definition in words, the claim that `W_+` is
nonnegative, and the requirement that `test_oracle.py` exhaustively verify
the non-backtracking motif formulas. On an isolated edge `a -> b`, the
printed formula gives `2 T_ab^3 = 2`, although no non-backtracking bi-fan
exists. **The primary scorer uses the corrected formula.** The printed
variant is still computed and reported as the descriptive secondary method
`directed_diffusion_residual_literal_bifan`. It does not enter the decision
rule.

## E2. Oracle property "zero-mean stratum residuals" does not hold

The reverse-asymmetry term `-eta((M_asym)_vu - mu_rev)` has exactly zero mean
over `A_r`. The gravity residual `W_+ - W_hat` is zero-mean over `A_r` only
when `A_r` is a product set. This is because
`sum_{A_r} s_row(u) s_col(v) / mu_r = mu_r` holds only for a product set.
`A_r` excludes edges and reverse-reachable pairs, so it is generally not a
product set. On the path `a -> b -> c -> d`, `A_1 = {ac, ad, bd}` and the
gravity residual sums to `W_ac W_bd / mu_1`, which is not zero.
**The scoring formula is unchanged.** `test_oracle.py` checks the following
properties instead on all 543 four-vertex DAGs:

- the reverse term has exactly zero mean;
- `Z_diff` has unit RMS on every stratum with `sigma_r > 1e-12`;
- `Z_diff` is identically zero on every other nonempty stratum.

It also pins the path counterexample above.

## E3. Interpretations of unspecified details

- **AP oracle domain:** "all 5-item label/score vectors" means every label
  vector in `{0,1}^5` with at least one positive, crossed with every score
  vector in `{0,1,2}^5`. That gives 7,533 vectors. Each is compared with the
  mean AP over all 120 tie-breaking orders.
- **Rounding:** `round(x, 12)` is computed with `numpy.round` over arrays.
  Score ties for AP and `delta` ties for matching both group at 12 decimals.
  The seeded tie-broken AP sorts by `(-round(score, 12), key)`.
- **Memory cap:** macOS rejects `RLIMIT_AS`. When `setrlimit` raises,
  `run.py` records the error and continues, as the preregistration's "on
  Linux" qualifier allows. On every platform, it enforces the 4 GiB budget
  after the run from peak RSS and the `tracemalloc` peak.
  BLAS is pinned to one thread for the single-serial-process bound.
- **Witness minimization:** each evaluable positive keeps its `M = 5`
  original matched controls. A vertex deletion is accepted only if all of
  the following hold:
  1. the induced residual graph still has at least one complete group
     (a positive with all five controls);
  2. every surviving control is still in its positive's residual
     reachability stratum, recomputed on the reduced graph;
  3. the paired AP lift on the surviving groups stays strictly negative,
     with `Z_diff` and Adamic-Adar recomputed on the reduced residual graph.

  Groups that lose a vertex are dropped. The minimized witness stores its
  nodes, residual edges, masked edges and groups. `check_witness` in
  `run.py` rechecks every condition from that data alone.
- **Full-candidate metrics:** `ablation_bench.py` reports Recall@2N but
  not AP. On the full set `A`, AP is the same tie-aware AP as the primary
  metric. Recall@2N ranks by `(-score, key)`, as `ablation_bench._rank`
  does, and is computed with `compute_recall_at_k`.
- **Relabeling check:** on seed 0 of each project, the vertices of the
  residual graph are renamed `r000, r001, ...` in a `random.Random(0)`
  shuffle of the sorted names. `Z_diff` and Adamic-Adar must agree pair by
  pair on the candidate set, to within `1e-9`.
