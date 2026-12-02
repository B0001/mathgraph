# mathgraph-juw.24 Lean-proof-certified missing blueprint edges

**KILL.** The question was whether the statement-text queue surfaces
blueprint dependencies that are missing from the blueprint but that the
Lean proofs already use. At the four pinned tips it ranks them *worse*
than structure alone: **ΔR@50(MT − M0) = −0.051, 95% project-cluster
interval [−0.097, −0.005]**. MT was below M0 in three of the four
projects:

| Project | ΔR@50 |
|---|---:|
| pfr | +0.002 |
| FLT | −0.081 |
| brownian-motion | −0.013 |
| sphere-eversion | −0.114 |

The registered bar was Δ ≥ 0.05 with a lower bound above 0
([preregistration](mathgraph-juw.24-prereg.md)). The gates were met:
782 certified pairs, with all four projects having at least 79.

## The discovery output

**782 missing direct blueprint links with a reference in an elaborated Lean value.**
`results/mathgraph-juw.24-certified.jsonl` lists every pair {a, b} that
is unlinked and unmentioned in the blueprint, where a mapped Lean
declaration of one endpoint directly uses a mapped declaration of the
other, through auxiliary constants. Each record carries its witness: the
using declaration, the used declaration and their modules. Anyone with
the build can recheck it.

| Project | Lean-mapped statements | Candidates | Certified missing edges |
|---|---:|---:|---:|
| pfr | 202 of 219 | 19,830 | 450 |
| FLT | 148 of 264 | 10,713 | 99 |
| brownian-motion | 295 of 663 | 42,892 | 154 |
| sphere-eversion | 63 of 73 | 1,861 | 79 |

- 502 of the 782 cross Lean modules.
- In 90.3%, the later statement in blueprint document order is the user.

**Blueprint–Lean agreement.** Of the blueprint's own `\uses` edges between
Lean-mapped statements, 768 of 1,137 (67.5%) also occur in the Lean reference
relation. The extracted relation records 782 additional pairs with no direct blueprint edge.

**What the omissions look like.** The top of each project's list (by M1
rank) is dominated by lemma → definition uses. The statement's own type
mentions a definition, and blueprint authors often leave out a `\uses`
for it:
- `IsUniform.entropy_eq` uses `IsUniform` (pfr: `uniform-entropy` → `uniform-def`);
- `SimpleProcess.integralEval_assoc` uses `SimpleProcess` (brownian-motion);
- `QHat.canonicalForm` uses `ZHat` (FLT);
- `mem_slice` uses `RelMfld` (sphere-eversion).

There are also lemma → lemma omissions. For example, in FLT,
`DivisionAlgebra.Aux.Y_compact` uses `X_compact`.

## Reported analyses (not used for the verdict)

**M1 = S+T+L against M0: ΔR@50 = +0.068, interval [+0.029, +0.102].**
It is positive in every project. The scanned Lean signature features,
especially `sig_xref` (one signature names the other declaration), find
these edges, and text does not. This is partly circular: a statement
whose type names a definition will usually have a proof term that uses
it. It confirms where the signal lives, though: in the formal objects,
not in the prose.

AP\* tells the same story: MT − M0 = −0.055 and M1 − M0 = +0.033.
- MT − M0 at R@10: −0.018.
- MT − M0 at R@200: −0.111.

**Grounding ablation, trained on the certified labels, leave one project
out.** IDF-weighted overlap of the constants in the elaborated types (Lc)
adds +0.007 R@50 over S+T. That is no measurable gain.

## Interpretation

Statement-text semantics predicts the dependencies *authors write into
the blueprint* (juw.6–juw.15). It does not predict the dependencies *Lean
proofs use but the blueprint omits*. Those are mostly uses of definitions
and of auxiliary infrastructure, which the prose does not foreground, and
which the type-level constant structure catches.

For the week's goal, grounding semantic text against elaborated Lean
yields a concrete, machine-checked list of blueprint omissions. The text
representation alone, however, is the wrong tool for finding them.
Formal features are the right one.

## Caveats

- This is one snapshot per project, the pinned tips. Labels are direct
  proof-term uses after the auxiliary closure. Transitive uses and uses
  through Mathlib are not counted.
- Unmapped statements are excluded. FLT maps 148 of 264 statements and
  brownian-motion 295 of 663, because many blueprint statements have no
  Lean declaration yet.
- The brownian-motion tip build failed once, on a TLS error fetching
  `LeanSearchClient`. It was rebuilt before scoring, in a second container
  with its own work directory. All builds used the juw.12 container, the
  case-sensitive volume, the local Mathlib mirror and the 10 GB cache cap
  (8 GB for the brownian-motion retry).
- The `DumpUses.lean` value read uses `allowOpaque := true`. That edit
  came from a concurrent session, and it was committed before the builds.
- The label certifies a reference in an elaborated value. The harness does
  not filter `sorryAx` or other axioms. In particular, the Brownian-motion
  cycle witness calls a Doob–Meyer theorem admitted with `sorry` at the
  pinned revision. See the [witness replay](mathgraph-juw.29.md).

## Reproduction

The source revision is `8aa02ae`. Dump sha256 values are in each
`mathgraph-data/elab/uses/<project>-build.json` and in the results JSON.

```bash
docker run --rm -v "$PWD":/repo -v mathgraph-elan:/root/.elan -v mathgraph-elab-work:/work \
  -e JUW12_WORK=/work -e JUW12_CACHE_CAP_GB=10 -e JUW28_MIRROR=/work/mathlib4.git mathgraph-elab \
  uv run python -m mathgraph.discovery.lean_certified build
uv run --with sentence-transformers --with torch python -m mathgraph.discovery.lean_certified embed
uv run python -m mathgraph.discovery.lean_certified score --out results/mathgraph-juw.24.json
```
