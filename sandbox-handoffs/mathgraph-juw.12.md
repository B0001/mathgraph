# mathgraph-juw.12 per-parent elaboration

**INCONCLUSIVE.** The coverage gate failed: 63.4% of mention-free positive
endpoints on Lean 4 parents were covered (170 of 268), against a required
70%. Following the [preregistration](mathgraph-juw.12-prereg.md), no model
was compared. The other gates passed:
- three evaluation projects (pfr 36, FLT 25 and brownian-motion 20
  positives on built parents);
- 81 positives against the required 60;
- no input or frozen-L error;
- 5.3 h of 12 h build budget used.

## What the run showed

**Builds.** 48 of 69 Lean 4 parents built and dumped:

| Project | OK | Failed |
|---|---:|---:|
| pfr | 24 | 12 |
| FLT | 10 | 4 |
| brownian-motion | 12 | 5 |
| sphere-eversion | 2 | 0 |

The causes of the 21 failures:
- **17 were network failures during `lake exe cache get`.** Lake re-clones
  Mathlib from GitHub for every parent. Those clones repeatedly died with
  `fatal: early EOF` / `invalid index-pack output`, and one toolchain
  download failed an SSL read. These are infrastructure failures, not
  properties of the projects. Under the prereg they still count as
  uncovered.
- **3 were genuine `lake build` failures.** The project did not compile at
  that commit, as with pfr `055b5f8`.
- **1 was a dump that overran the 20-minute budget.** This was pfr
  `3ccb3cf`, on v4.34. The container's monotonic clock read 483 s, while
  about 64 minutes of wall time passed, consistent with the laptop
  sleeping. The process was killed by hand.

**Name mapping is no longer the bottleneck.** On built parents, 1 of
2,534 scanned names fell back. Its cause was "absent"; no name was
ambiguous. Per-parent elaboration therefore removes juw.8's failure mode,
where renames and upstreaming between parent and tip defeated the
head-identity rule. Every covered endpoint carries its exact elaborated
type. All four sphere-eversion endpoints on its two Lean 4 parents were
covered.

**Sample, scanned head beside elaborated type (pfr):**
- `lemma strictConcaveOn_negMulLog : StrictConcaveOn ℝ (Set.Ici (0 : ℝ)) negMulLog`
  becomes `theorem Real.strictConcaveOn_negMulLog : StrictConcaveOn Real (Set.Ici 0) Real.negMulLog`.
- `lemma I₃_eq : I[V : W | S] = I₂` becomes
  `theorem I₃_eq : ∀ {G : Type u_1} [inst : AddCommGroup G] [inst_1 : Fintype G] …`.
  The elaborated form exposes the binders and instances that the
  notation-heavy scanned head hides.

**Lean 3.** 9 sphere-eversion parents were excluded from metadata before
building, as registered. They carry 107 rows and 10 positives.

## Deviations, all mechanical and made before the single scoring pass

1. **Linux container** (`lean/elab.Dockerfile`). On macOS 27, dyld rejects
   executables linked by old toolchains (`__DATA_CONST segment missing
   SG_READ_ONLY flag`). The first host attempt is kept in
   `mathgraph-data/elab/juw12-host-attempt/`.
2. **Case-sensitive work volume** (`JUW12_WORK=/work`). Mathlib has
   case-only file renames such as `Congrm.lean` and `CongrM.lean`, which an
   APFS bind mount loses.
3. **Mathlib cache cap of 10 GB rather than 20 GB.** The Docker volume has
   31 GB free. The cap affects only re-download time.
4. **Named-def dumper shim.** Lean v4.3 cannot compile `for` loops inside
   an anonymous `run_cmd`. The unchanged body runs as a named def, and the
   print options are identical. The first FLT and brownian-motion dumps
   predate the shim and were not rebuilt.
5. **Import list from built `.olean`s,** not from every `.lean` source.
   `lake build`'s default targets do not compile every file, and an import
   of an unbuilt module fails the whole dump. Both counts are in the JSON.
6. **Fallback causes in two categories** (absent and ambiguous). Scanner
   artifacts cannot be separated from "absent".

## Follow-up

A re-registration (see the bead linked from mathgraph-juw.12) retries only
the network-failed parents, against a local Mathlib mirror. It keeps the
same gates and test. What has been seen is limited to:
- coverage of 63.4%;
- build statuses;
- the row counts above.

No model metric for M1_elab was computed.

## Reproduction

The source revision is `a8237f6` plus `0a965c0` and `852bc40`. The scoring
pass ran at `fa62013`.

```bash
docker build -t mathgraph-elab -f lean/elab.Dockerfile lean
docker run -d --name juw12-build -v "$PWD":/repo -v mathgraph-elan:/root/.elan -v mathgraph-elab-work:/work \
  -e JUW12_WORK=/work -e JUW12_CACHE_CAP_GB=10 mathgraph-elab \
  bash -c 'uv run python -m mathgraph.discovery.temporal_elab build-parents --retry-failed'
uv run python -m mathgraph.discovery.temporal_elab score-parents --out results/mathgraph-juw.12.json
```
