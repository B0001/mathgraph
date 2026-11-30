# mathgraph-33z pre-registration: pool-size-corrected confidence bake-off (poolconf)

Bead `mathgraph-33z`. Code: `mathgraph/poolconf.py` (new; imports
`mathgraph/replay.py` read-only). Results: `results/poolconf.json`. Handoff:
`sandbox-handoffs/mathgraph-poolconf.md`.

## Registration status

This file was written on 2026-11-30, before any fresh project was cloned and
before any rule was scored on any event, dev or fresh. The worker was told
not to commit in this session. So the bead's "commit before scoring" step
could not be done by this worker. Instead:

- this file's sha256 is recorded in the handoff;
- the file timestamp is recorded too, and both predate every scoring
  output (`build/poolconf/*.json`, `results/poolconf.json`);
- this text stays as written. Any later change is listed under
  "Deviations after registration" in the handoff.

A reviewer who commits this file should do so before or together with the
results. They should note that the order is attested by hash, not by git.

At writing time, the only numbers known on any events are the 8c3 results
(`results/replay.json`, `sandbox-handoffs/mathgraph-8c3.md`). The bead also
discloses two post-hoc peeks on the 700 dev events: `cos - 0.05*log10 N`
gives a LOPO Wilson LB of 0.571, and margin gives 0.482. Nothing about the
fresh projects is known beyond the fact that their remotes exist (`git
ls-remote` HEADs below).

## Question

Some confidences carry an explicit max-of-N or pool-size correction. Does any
of them keep a dev-frozen 10%-coverage threshold meaningful on blueprint
projects nobody has scored? Raw cos, z and margin did not transfer in 8c3.

## Data

### Dev set: the 6 replay projects (burned, used only for fitting)

The 8c3 clones are at `$MATHGRAPH_DATA/r2/clones/` and are read-only:
carleson, con-nf, equational_theories, FLT, LeanAPAP and pfr, at the 8c3
HEADs. All fitting happens on them: the b of `cosN` and every threshold.

### Fresh set: ordered candidate list, fixed now

Each remote is cloned in full, as a bare clone, into
`mathgraph-data/r3/fresh-clones/<repo>`. The default branch is pinned to the
SHA below; if the remote has moved, the local branch ref is reset to it.
Candidates are processed in this order:

1. The bead's four, in the bead's order:
   1. AlexKontorovich/PrimeNumberTheoremAnd 471f10c8164d
   2. leanprover-community/sphere-eversion 33ab3d626854
   3. leanprover-community/flt-regular e66a0cf8a2a9
   4. RemyDegenne/brownian-motion 8fd8dc52830c
2. Then the rest, in case-insensitive alphabetical order of `owner/repo`:
   5. b-mehta/exponential-ramsey 2cdad383b323
   6. b-mehta/unit-fractions 10ef71a300cf
   7. emilyriehl/infinity-cosmos 89d7dc3ed861
   8. fpvandoorn/BonnAnalysis af8a23e0fae8
   9. james18lpc/GibbsMeasure 8543dfaa2223
   10. kbuzzard/ClassFieldTheory f11a56b6c915
   11. leanprover-community/lean-liquid ee4795874a99
   12. math-inc/strongpnt 2f5835c32231
   13. mo271/FormalBook 7df264a4d5e5
   14. optsuite/optlib 5da27c5f95aa
   15. pitmonticone/FLT3 a199fa0467f8
   16. RemyDegenne/kolmogorov_extension4 159dbd754dec
   17. RemyDegenne/testing-lower-bounds 6c303c98977b
   18. riccardobrasca/flt3 e7f8239dc11e
   19. teorth/expdb e5010ca118ad
   20. thefundamentaltheor3m/Sphere-Packing-Lean 03cb63c9bf51
   21. YaelDillies/LeanCamCombi 367dbb28b05d

(Ivan-Sergeev/seymour was checked and dropped: its remote did not resolve.)

### Mechanical selection rule

Walk the list in order. For each candidate:

1. **Skip as duplicate history** if its root commit set intersects the root
   commits of a dev clone or of an earlier fresh candidate. This catches
   forks.
2. **Run the census.** This is replay.py's extraction, unchanged
   (`tag_events` and `statement_events`), with no ranker and no score. It
   gives the statement-event count.
3. **Qualify** the project if the census yields at least 20 statement events.
   Projects with 1 to 19 events are listed with their counts, but they are
   not in the scored pool.
4. **Stop** after the first project at which both hold: at least 4 projects
   qualify, and the qualifying projects have at least 150 statement events
   pooled. If the list runs out first, use whatever qualified.

The bead's rule stops at 4 projects with 20 or more events. The 150-event
clause is added so that the pool is not INCONCLUSIVE by construction.
Clones not reached are never made. The census reads labels and counts only.
It never computes an embedding or a score.

### Events, query, candidates and ranker

These are replay.py's, unchanged. `poolconf.dump` calls `Repo`,
`tag_events`, `statement_events`, `Encoder` (bge-small-en-v1.5, offline HF
cache) and `bge_answer`, all from replay.py.

Its snapshot loop repeats the bge half of `replay.rank` line for line:

- candidates are P's untagged declarations, embedded as `name. head`;
- the query is the bge prefix plus `title. text`.

It also dumps the top-100 bge cosines per event, sorted descending, together
with the positions of gold within them. The lexical ranker is not run,
because no rule here uses it.

As a reproduction check, the dev dump's `cos`, `margin`, `top` and `rank`
are compared with `results/replay.json` and the agreement is reported. That
file was computed on MPS and this run is on CPU, so float-level differences
are expected.

## Rules, named now

N is the event's candidate count (`n_cand`). s1 ≥ s2 ≥ … are its sorted
bge cosines. Every rule is −∞ (never answered) when N = 0.

1. **`cos`** (baseline): s1.
2. **`margin`** (baseline): s1 − s2. It is −∞ if N < 2.
3. **`sep`**, the tail-mean separation over ranks 2..9:
   `1 − mean(s2..s9)/s1`. This is `align._separation`'s formula with the
   tail cut at rank 9, as the bead says. If N < 9, the mean is over the
   ranks that exist. It is −∞ if N < 2.
4. **`cosN`**: `s1 − b·log10 N`, with b fitted on the 700 dev events.
   - The grid is b ∈ {0, 0.005, …, 0.200}.
   - The objective is pooled dev AUROC, positive vs negative, with ties to
     the smaller b.
   - Disclosure: b = 0.05 was peeked on these same dev events (LOPO Wilson
     LB 0.571). The fitted b is used whatever it is. b = 0.05 is reported
     as a non-gating sensitivity row.
5. **`evt`**, the corrected EVT confidence.
   - **Tail.** k = min(20, N − 1) and u = s_k. The exceedances are
     y_i = s_i − u for i = 2..k−1, so m = k − 2 values.
   - **Fit.** If N ≥ 40, fit a GPD by probability-weighted moments (Hosking
     & Wallis 1987):
     - a0 = mean(y) and a1 = mean((1 − p_j)·y_(j)), where p_j = (j − 0.35)/m
       over the ascending y;
     - ξ = 2 − a0/(a0 − 2a1), clipped to [−0.5, 0.5];
     - σ = 2·a0·a1/(a0 − 2a1). If that is ≤ 0, use σ = a0·(1 − ξ).
   - **Gumbel fallback.** If N < 40, use ξ = 0 (the exponential tail of the
     Gumbel domain) with σ = mean(y).
   - σ is floored at 1e-6. The rule is −∞ if m < 2, that is N < 5.
   - **Tail probability.** With z = s1 − u, p_tail = (1 + ξz/σ)^(−1/ξ), or
     exp(−z/σ) when ξ = 0.
     - When ξ < 0 and 1 + ξz/σ < 1e-6 (s1 is at or beyond the fitted
       endpoint), log(1 + ξz/σ) is continued by its tangent at 1e-6. This
       keeps the rule finite and strictly monotone.
   - **Pool-size correction.** ζ = m/(N − 1) is the fraction of the N − 1
     non-top candidates that lie above u. p_cond = 1 − (1 − ζ·p_tail)^N is
     the probability that the maximum of N null draws reaches s1. It is
     computed in log space.
   - **Confidence.** conf = −log10 p_cond.
6. **`dnull`**: per-project, past-only deletion-null split-conformal at
   α = 0.10. It is reported as FMR only and is never called a guarantee.
   - The statistic is raw `cos`.
   - **Calibration set.** For an event at commit C of project p, take every
     positive event of p at a commit strictly earlier in replay's
     `git log --reverse` order. From each, take its deletion-null score: the
     top-1 cosine after deleting its gold from the candidates. This is read
     off the top-100 dump.
   - **Threshold.** With n calibration scores, q = the ⌈(n+1)(1−α)⌉-th
     smallest. Answer iff s1 > q.
   - If n < 9, q is undefined and the event is refused. These refusals are
     counted.
   - The threshold uses calibration events only: nothing from the event
     itself or from later events.

## Target, thresholds and metrics (fixed now)

- **Target.** The gated target is **positive vs negative**, as in 8c3's K2.
  An answered event counts as a hit iff it is a positive. The other target,
  correct top-1 (positive and top-1 in gold) vs the rest, is reported for
  every rule but gates nothing.
- **Threshold.** For each of rules 1–5, τ is frozen on the 700 dev events at
  10% coverage, using replay's `cut` rule: the top ⌈0.1·N⌉ are answered, and
  a straddling tie group is left out. τ is then applied unchanged to the
  pooled fresh events with `replay.answers`.
- **Pooled fresh metrics** per rule:
  - realised coverage;
  - precision, with a Wilson 95% interval;
  - AUROC, positive vs negative (Mann-Whitney, ties ½), with a bootstrap 95%
    interval;
  - the same precision and AUROC for the correct-top-1 target, reported;
  - per-project coverage, precision and AUROC, reported.
- **Paired test.** A commit-cluster bootstrap over fresh events: clusters
  are (project, commit), stratified by project, B = 2000, seed 20261120.
  - Thresholds stay frozen; nothing is refitted.
  - For rule R against baseline Bl, d = prec(R) − prec(Bl) in each
    replicate.
  - The one-sided p-value is the fraction of replicates with d ≤ 0, or with
    either precision undefined because nothing was answered.
  - "Beats" means p < 0.05.
- **`dnull`.** Reported per pooled fresh set and on dev:
  - FMR = answered negatives / negatives with a defined q, with a Wilson
    95% interval;
  - the equivalence check: Wilson upper bound ≤ 1.5·α = 0.15;
  - the refusal count, and FMR with refusals counted as not answered;
  - positive coverage.

## Kill test, on fresh projects only

The rules under test are `sep`, `cosN` and `evt`. `cos` and `margin` are
baselines. Their own LB and coverage checks are reported, but they are not
verdicts. A tested rule is **KILLED** if any of these holds:

- **P1.** Pooled fresh precision at its dev-frozen τ has a Wilson 95% lower
  bound below 0.50. If nothing is answered, the LB is 0.
- **P2.** Pooled fresh realised coverage is outside [5%, 20%].
- **P3.** It fails to beat raw `cos` or fails to beat plain `margin` on
  precision. That is, the paired bootstrap gives p ≥ 0.05 against either
  baseline.
- **P4.** This applies to `evt` only. Its pooled fresh AUROC (positive vs
  negative, point) is less than `cosN`'s + 0.03.

The pool is **INCONCLUSIVE**, and is reported descriptively with no
verdicts, if it has fewer than 150 statement events, or if fewer than 4
projects qualify.

The `dnull` row gets no kill verdict. It gets the FMR, the Wilson CI and the
equivalence check (UB ≤ 0.15) only.

## Not done here

- No refit of any threshold on fresh events.
- No new rules after fresh scoring. Anything extra is labelled exploratory.
- No edits to replay.py or any other shared module.

## Compute

Embedding runs on CPU at nice 19. If the fresh dump goes over about 3 hours,
the stop rule is not changed. The run is instead resumed from the embedding
cache.
