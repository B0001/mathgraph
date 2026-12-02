# Blueprint omissions dossier: eight curated Lean-certified dependencies

**Internal review artifact. Nothing here has been sent upstream.**

The sources are juw.24 (782 certified pairs), juw.29 (reachability),
juw.32 (axioms) and juw.33. All candidates are from the pinned tips:
- pfr `1ef23c3c5a83`;
- FLT `019805815d7d`;
- brownian-motion `8fd8dc52830c`.

## How the eight were chosen

Starting from the 782 pairs, the filters were applied in this order:

1. Keep pairs that **extend reachability**. 514 pairs are already
   reachable transitively in the blueprint DAG and were dropped.
2. Keep pairs whose Lean path uses **standard axioms only**. 84 paths use
   `sorryAx` and were dropped. That leaves 225 pairs.
3. Keep **theorem → theorem** pairs, by blueprint environment and by Lean
   kind. That leaves 112 pairs: pfr 65, FLT 31, brownian-motion 12 and
   sphere-eversion 4.
4. Pick by hand, weighing two things: the largest reachability gain, and
   whether the blueprint proof text itself shows the omission.

Each entry gives:
- the blueprint locations;
- the current proof citations;
- the Lean witness: a direct constant reference in the elaborated proof
  term, checked by Lean's kernel;
- the reachability gain ("+n" means n new ordered prerequisite relations
  in the blueprint DAG);
- whether the name mapping is exact.

**Ranks are given against roughly 2·10⁴ candidates per project.** The
ranks show that the elaborated-signature ranker (M1) is a poor guide for
theorem → theorem *proof* dependencies. Most entries sit at M1 rank above
500, because a proof dependency is usually invisible in the two
statements' signatures. The review order below therefore follows the
verified witness and the reachability gain, not the ranker.

## Candidates

### 1. pfr: `kv` should cite `alt-submodularity`, not `submodularity`

This is a **citation correction**, and the strongest item in the dossier.

- **Blueprint.** `kv` is at `blueprint/src/chapter/distance.tex:242`. Its
  proof has `\uses{submodularity, add-entropy, relabeled-entropy}` and
  writes "From \Cref{submodularity} we have
  H[X, X+Y+Z] + H[Z, X+Y+Z] ≥ H[X, Z, X+Y+Z] + H[X+Y+Z]".
- **The mismatch.** That displayed inequality is not `submodularity`
  (`entropy.tex:224`, H[X|Y,Z] ≤ H[X|Z]). It is exactly
  `alt-submodularity` (`entropy.tex:232`, H[X,Y,Z] + H[Z] ≤ H[X,Z] +
  H[Y,Z]), with the third variable W = X+Y+Z.
- **Lean witness.** `kaimanovich_vershik` (`PFR/ForMathlib/Entropy/RuzsaDist.lean:1105`)
  is proved by `convert entropy_triple_add_entropy_le …`, which is
  `alt-submodularity`'s declaration (`PFR/ForMathlib/Entropy/Basic.lean:1111`).
  Standard axioms only. **+26.** Exact names at both ends.
- **Suggested diff.** In the `kv` proof, replace `\uses{submodularity, …}`
  with `\uses{alt-submodularity, …}`, and `\Cref{submodularity}` with
  `\Cref{alt-submodularity}`. The dependency on `submodularity` remains
  transitively, through `alt-submodularity`'s own proof.
- Ranks: M0 13034, MT 18044, M1 11588.

### 2. pfr: `conditional-mutual-alt` → `conditional-chain-rule`

**+70**, the largest gain in pfr.

- **Blueprint.** `entropy.tex:283`. The proof reads "Routine computation."
  and has no `\uses`.
- **Lean witness.** `ProbabilityTheory.condMutualInfo_eq'`
  (`PFR/ForMathlib/Entropy/Basic.lean:954`) uses
  `ProbabilityTheory.cond_chain_rule` (`Basic.lean:636`, label
  `conditional-chain-rule` at `entropy.tex:147`). Standard axioms only.
  Exact names.
- **Suggested diff.** Add `\uses{conditional-chain-rule}` to the proof.
  The same proof term also uses `conditional-entropy-def`, worth +2.
- Ranks: M0 365, MT 2160, M1 518.

### 3. pfr: `fibring-ident` → `conditional-nonneg`

**+44.**

- **Blueprint.** `fibring.tex:3`. The proof cites `chain-rule`,
  `cond-dist-alt`, `conditional-mutual-alt`, `independent-exist`,
  `relabeled-entropy`, `ruz-copy` and `submodularity`, but not
  `conditional-nonneg`.
- **Lean witness.** `rdist_le_sum_fibre` (`PFR/Fibring.lean:66`) uses
  `ProbabilityTheory.condMutualInfo_nonneg` (`Basic.lean:922`, label
  `conditional-nonneg` at `entropy.tex:296`). Standard axioms only. Exact
  names.
- **Before suggesting the diff,** check whether the text's inequality step
  implicitly drops a nonnegative conditional mutual information. If it
  does, add `\uses{conditional-nonneg}`.
- Ranks: M0 6339, MT 16945, M1 10517.

### 4. pfr: `first-fibre` → `ruzsa-symm`

**+58.**

- **Blueprint.** `entropy_pfr.tex:79`. The proof reads "Immediate from
  \Cref{cor-fibre}."
- **Lean witness.** `rdist_add_rdist_add_condMutual_eq`
  (`PFR/FirstEstimate.lean:59`) uses `rdist_symm`
  (`RuzsaDist.lean:238`, label `ruzsa-symm` at `distance.tex:123`).
  Standard axioms only. Exact names.
- **Recommended handling:** low priority. `rdist_symm` is cited silently
  by at least 9 blueprint lemmas: `first-upper`, `second-estimate`,
  `lem:100pc`, `rho-increase-symmetrized`, `phi-first-estimate`,
  `dist-diff-bound`, `pfr-rho`, `multidist-lower` and this one. It is also
  used 44 times in the Lean source. Authors evidently treat symmetry as
  background. Either accept that, or note the convention once, rather than
  adding nine arrows.

### 5. FLT: `MeasureTheory.addHaarScalarFactor_tensor_adeles_eq_one` → `NumberField.AdeleRing.baseChange_moduleTopology`

**+81**, the largest gain in the dossier.

- **Blueprint.** `HaarCharacterProject.tex:860`. The proof cites
  `addEquivAddHaarChar_eq_ringHaarChar_det` and
  `addEquivAddHaarChar_restrictedProductCongrRight`. The proof text itself
  says "the original blueprint proof … turned out to be a nightmare to
  formalize".
- **Lean witness.** The Lean proof (`FLT/HaarMeasure/HaarChar/AdeleRing.lean:189`)
  goes through the module-topology instance
  `NumberField.AdeleRing.instIsModuleTopology`
  (`FLT/NumberField/AdeleRing.lean:380`, blueprint label
  `NumberField.AdeleRing.baseChange_moduleTopology` at
  `AdeleMiniproject.tex:954`). Standard axioms only. Exact names.
- **Reading.** The formal proof took a different route from the
  blueprint's original argument, and the `\uses` were not updated to
  match. Its proof also uses `locallyCompactSpace` (+6).
- **Suggested diff.** Add
  `\uses{NumberField.AdeleRing.baseChange_moduleTopology}`, after a
  maintainer confirms that the new route is the intended exposition.
- Ranks: M0 2396, MT 1114, M1 1131.

### 6. FLT: `…Aux.Y_compact` → `…Aux.X_compact`

**+2.**

- **Blueprint.** `FujisakiProject.tex:168`. The proof reads "It's the
  continuous image of the compact set X×X". It names X in prose with no
  `\ref` and no `\uses`.
- **Lean witness.** `Y_compact` (`FLT/DivisionAlgebra/Finiteness.lean:829`)
  is `(X_compact K D).prod (X_compact K D) |>.image_of_continuousOn …`
  (line 831), with `X_compact` at line 824 and `FujisakiProject.tex:156`.
  Standard axioms only.
- **Mapping is not exact at either end.** The scanner did not resolve
  these by exact name. The source lines above confirm the mapping by
  hand.
- **Suggested diff.** Add `\uses{NumberField.AdeleRing.DivisionAlgebra.Aux.X_compact}`.
  This is the cleanest small fix in the dossier.
- Ranks: M0 1331, MT 19, M1 50.

### 7. brownian-motion: `lem:dist_nearestPt_of_isCover` → `lem:dist_nearestPt_le`

**+35.**

- **Blueprint.** `kolmogorov_chentsov.tex:370`. The proof is empty.
- **Lean witness.** `Metric.IsCover.edist_nearestPt_le`
  (`BrownianMotion/Continuity/Chaining.lean:80`) uses
  `Finset.edist_nearestPt_le` (line 66, `kolmogorov_chentsov.tex:357`).
  Standard axioms only. Exact names.
- **Suggested diff.** Add `\uses{lem:dist_nearestPt_le}`.
- This is the one pair the elaborated ranker put in its top 5 (M1 rank 5,
  MT 112).

### 8. brownian-motion: `lem:elemStochIntegralBilin_assoc` → `lem:elemStochIntegral_stoppedProcess`

**+23.**

- **Blueprint.** `elementary.tex:471`. The proof reads "Unfold
  definitions, use linearity."
- **Lean witness.** `ProbabilityTheory.SimpleProcess.integral_assoc`
  (`BrownianMotion/StochasticIntegral/SimpleProcess.lean:634`) uses
  `stoppedProcess_integral` (line 453, `elementary.tex:550`). Standard
  axioms only. Exact names.
- **Note.** The used lemma appears *later* in the blueprint (line 550)
  than its user (line 471). Adding the edge also implies reordering the
  section.
- Ranks: M0 3156, MT 2303, M1 824.

## An organization discrepancy: Doob–Meyer, brownian-motion

**Not a `\uses` suggestion.**
- The Lean proof of
  `ProbabilityTheory.IsLocalSubmartingale.monotone_predictablePart`
  (blueprint `lem:Submartingale.monotone_predictablePart`) uses
  `ProbabilityTheory.IsLocalSubmartingale.doob_meyer`
  (`thm:local_doobMeyer`).
- Adding that edge would close a **cycle**: in the blueprint, the
  Doob–Meyer theorem depends, transitively, on the monotonicity lemma.
- `doob_meyer`'s value contains `sorry` directly (juw.32), so the Lean
  dependency rests on an admitted theorem.

**Worth raising with the maintainers as a question, not a patch.**
- Either the formalization will be reorganized when Doob–Meyer is proved,
  or the blueprint's order is the intended one and the Lean proof of
  monotonicity should not route through Doob–Meyer.
- Separately, the 511-relation extension through
  `ProbabilityTheory.continuousPart._proof_2` inherits `sorryAx`. It is
  excluded here.

## Innovation test: does a dependency suggest a better proof?

**Candidate 1 led to a small, Lean-checked refactor.**
- **The pattern.** `kaimanovich_vershik` proves the step
  H[X, X+W] = H[X] + H[W] (W independent of X) twice by hand, as
  `(entropy_add_right …).trans (IndepFun.entropy_pair_eq_add …)`.
  `condRho_of_sum_le` (`PFR/RhoFunctional.lean:1066`) proves the same
  composite twice more, inside `I'` and `J'`.
- **The refactor.** Two new lemmas in `RuzsaDist.lean`:
  - `IndepFun.entropy_pair_add_eq_add : IndepFun X Y μ → H[⟨X, X + Y⟩] = H[X] + H[Y]`
  - `IndepFun.entropy_pair_add_eq_add'`, for `⟨X, Y + X⟩`.

  The four sites use them.
- **Lean-checked.** `lake build PFR.RhoFunctional` succeeds at the pinned
  tip with the patch (Lean v4.36.0-rc2, in the juw.12 Linux container).
  A full `lake build` of pfr also succeeds: 7,178 jobs, no errors.
  - The diff: `results/pfr-refactor-entropy-pair-add-2026-12.diff`,
    2 files, +18/−10.
  - The patch script: `mathgraph-data/elab-build/refactor_patch.py`.
- **Assessment: modest.**
  - It names one reusable step and unifies four hand-composed proofs.
  - It does not shorten anything: the two lemma definitions add more
    lines than the call sites save.
  - It does not reveal new mathematics.

  Three other files use `entropy_add_right` (Endgame, ImprovedPFR and
  TorsionEndgame). They were not inspected for the same pattern. The
  refactor would be worth proposing upstream only alongside them.

**The finding with more substance is candidate 1's citation itself.** The
blueprint's proof of the Kaimanovich–Vershik inequality cites the wrong
form of submodularity. The Lean proof cites the right one.

## What the auditor should do (smallest read-only version)

Reviewing these eight by hand needed exactly these steps:

1. Join juw.24 certificates with juw.29 reachability and juw.32 axiom
   status.
2. Filter: extends reachability, standard axioms only, theorem →
   theorem. Flag cycles separately.
3. For each pair, print:
   - both `\label` locations;
   - the user's proof `\uses` and `\ref`s;
   - the Lean path, with each declaration's module and line;
   - whether the mapping is exact.
4. Flag silent "background" lemmas cited by many users, such as
   `ruzsa-symm`, as conventions rather than omissions.
5. Sort by reachability gain, not by ranker score. The ranker is useful
   only for definition dependencies, which are visible in signatures.

That is a read-only report over existing JSON plus `git show`. It is
specified here and has not been built.
