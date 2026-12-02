# mathgraph-juw.28 pre-registration

This re-registers juw.12 with one infrastructure change.

**Question.** juw.12's question is unchanged: do elaborated Lean types,
built at each row's parent commit, predict the next authored blueprint
`\uses` edge better than line-scanned heads?

The full protocol is `sandbox-handoffs/mathgraph-juw.12-prereg.md`, with
sha256 `04d7dd7abc0a5f8bdd4779d0f23c268093a6c85a604072016b0786c914b0c3e7`.
These all carry over without change:
- the rows, the Lean 3 exclusion and the name-mapping rule;
- L_elab and the models;
- AP\*, the bootstrap, Δ = AP\*(M1_elab) − AP\*(M1), and the 0.03 margin;
- every gate, including coverage ≥ 70%;
- every reported analysis.

**What had been seen when this was written.** The registered outputs of
juw.12:
- INCONCLUSIVE, with coverage 63.4% (170 of 268 positive endpoints);
- 48 of 69 parents built;
- the build status and error class of each parent;
- positives on built parents: pfr 36, FLT 25, brownian-motion 20 and
  sphere-eversion 4;
- one name fallback in 2,534.

No model metric with elaborated features has been computed. Nothing
outside juw.12's own outputs has been seen either.

## The one change

juw.12's dumps from its 48 OK parents are reused unchanged; their sha256
values are already recorded in each `-build.json`.

The parents that failed in juw.12 are rebuilt only if their failure was a
network failure. The class is fixed now from the recorded errors:
- `lake exe cache get` exited non-zero, with the log tail showing a `git`
  clone or fetch error (`early EOF`, `index-pack`, `exited with code 128`)
  or a toolchain download error;
- or, for pfr `fc915be6`, the `cache` executable failed to build after a
  partial clone.

That covers 17 parents. Each rebuild resolves
`https://github.com/leanprover-community/mathlib4(.git)` to a local bare
mirror in the work volume, through `git config url.<mirror>.insteadOf`.
The mirror is a `git clone --mirror` of upstream, made on 2026-12-02. All
other steps are juw.12's:
- the Linux container and the case-sensitive volume;
- the mathlib cache, capped at 10 GB;
- the named-def dumper;
- imports of built `.olean`s;
- the 20-minute per-parent budget.

The total build budget is the 6.7 h left of juw.12's 12 h. If the
container's monotonic clock and wall time disagree by more than 10 minutes
on any parent, both are recorded.

**These stay FAILED as recorded:**
- the three `lake build` failures: pfr `055b5f83`, pfr `5223844f` and FLT
  `a8c8a84d`;
- the pfr `3ccb3cf3` dump overrun.

The harness reads the class from each `-build.json`. The network class is
every FAILED parent whose recorded `error` names `lake exe cache get`. A
parent whose rebuild fails again stays FAILED.

**Scoring runs once,** after every rebuild has finished, with juw.12's
`score-parents` code unchanged. Its output goes to
`results/mathgraph-juw.28.json`.

## Outputs

- `results/mathgraph-juw.28.json`;
- the note `sandbox-handoffs/mathgraph-juw.28.md`;
- the rebuilt dumps under `mathgraph-data/elab/<project>/`, with their
  sha256 values recorded in each `-build.json`;
- the juw.12 attempt's records, moved to
  `mathgraph-data/elab/juw12-attempt/` before the rebuild.

**Harness.** `temporal_elab` gains `JUW28_MIRROR`, the path of the mirror
used for `insteadOf`, and a `--network-failed-only` filter. Both
`build-parents` and `score-parents` accept `--prereg juw28`, which pins
this file's sha256.

The verdict is empirical. It is not a proof.
