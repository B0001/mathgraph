# mathgraph-wkg.27: cocycle packing lower bounds for minimum triangle fills

**Verdict: PASS** under the frozen protocol `preregistration.md`
(sha256 `112c38c9…aed131`). This is exhaustive validity evidence over the
1,632-instance family 5 plus empirical tightening evidence on the three
generated families. It does not claim anything beyond the tested domain.

- Checkout `ce786a2691a27967722ff2893dc67dc8aec51177`, with only this
  directory untracked.
- `run.py` sha256 `a0994885…646331`.
- Python 3.12.13, numpy 2.5.1, scipy 1.18.1 (HiGHS), macOS 27.2.1 arm64.
- Wall time 66.3 s. Peak RSS 77 MiB.
- `RLIMIT_AS` could not be set on macOS (`ValueError: current limit exceeds
  maximum limit`), so memory was enforced through the getrusage check at case
  boundaries.

## Reproduce

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 \
  python experiments/cloud50/wkg-27/run.py
uv run --offline --with scipy==1.18.1 --with pytest \
  python -m pytest -q experiments/cloud50/wkg-27/test_packing.py
```

`result.json` (in this directory) holds the verdict, settings, versions,
denominators, per-family metrics, controls and witnesses. The per-case records
(`cases.jsonl`, 2,021 lines) and `run.log` are in `MATHGRAPH_ARTIFACT_DIR`.

## Results

The decision rule uses τ = (B_coc − ⌈L/3⌉) / ⌈L/3⌉.

| family | generated | skipped seeds | unfillable | denominator | median τ | B_coc = OPT | B_coc > B_LP | B_star = OPT |
|---|---|---|---|---|---|---|---|---|
| lattice_disk (R=4) | 128 | 0 | 0 | 128 | 2.000 | 128/128 | 90.6% | 9.4% |
| gnp | 122 | 6 (2, 21, 46, 66, 86, 114) | 62 | 60 | 0.500 | 60/60 | 21.7% | 78.3% |
| lattice_plus (R=3) | 128 | 0 | 0 | 128 | 1.690 | 128/128 | 80.5% | 19.5% |
| **pooled** | 378 | 6 | 62 | **316** | **1.536** | 316/316 | | |

- The rule requires a median τ of at least 0.10; the pooled value is 1.536.
  90.8% of instances individually reach τ ≥ 0.10.
- B_coc never fell below B_LP. Certificate subproblems hit no timeouts.
  B_coc was unchanged under relabeling in every instance.
- Validity:
  - No instance had B_coc > OPT or B_star > OPT.
  - No cocycle or infeasibility certificate failed re-verification.
  - The ILP, GF(2) rank and brute force never disagreed.
  - No ILP optimum was left unproven.
  - All five controls matched: triangle OPT 1; octahedron equator OPT 4 with
    two optimal fills; bare 4-cycle and annulus outer cycle unfillable;
    hexagon R=2 boundary OPT 24, where B_LP = 12 and B_coc = 24.
- Exhaustive family 5 (1,632 graphs): 1,083 fillable and 549 unfillable.
  Every unfillable case has a verified cocycle certificate.
  B_coc = OPT on all 1,083 fillable cases, with OPT ranging from 2 to 5.
- Both lattice hosts have 6R² triangles and no 2-cycles, so every lattice-disk
  instance has the unique fill OPT = m. This was confirmed on all 128.
- Witnesses:
  - There was no validity failure, so no failing witness exists.
  - The largest OPT − B_coc gap is 0. The stored "largest gap" witness
    (gnp seed 78) is therefore only a tie-break.

### Post-hoc, descriptive only (not part of the rule)

Tightness has a trivial explanation when the complex has no 2-cycles. In that
case every 2-cochain is a coboundary, so each triangle t of the unique fill is
δφ for some φ, and those m single-triangle certificates are disjoint. The
lattice-disk τ = 2 therefore follows almost by construction. It measures how
weak ⌈L/3⌉ is, and says little about the cocycle method. The informative
evidence is elsewhere:

- In family 5, 600 of the 1,083 fillable instances have more than one optimal
  fill. B_coc = OPT on all 600.
- B_LP < OPT on 145 of the exhaustive instances, and B_star < OPT on 178.
  Greedy packing therefore beats both the LP relaxation and its own
  single-edge special case on these small complexes.

Produced from `cases.jsonl` by counting records with `n_opt_fills > 1`.

## Deviations and run history

1. **Implementation, fixed before any scored outcome was read.** On the
   hexagon R=2 control, the literal certificate ILP took 0.6–1.8 s per round
   and 19.4 s per instance, which projected far beyond the 25-minute budget.
   Two exact reformulations were added:
   - φ is fixed to 0 on a spanning forest. Adding a vertex coboundary δf leaves
     D and |φ∩C| mod 2 unchanged, because C is a cycle.
   - Each round is preceded by a GF(2) feasibility check. A certificate
     avoiding U exists iff {φ·t = 0 for t ∈ U, φ·C = 1} is solvable, so the
     slow MIP parity-infeasibility proof is skipped.

   Neither changes the stopping rule or the attainable bound. The control's
   B_coc stayed 24, and the instance now takes 0.08 s. Sizing was then checked
   only on out-of-domain full hexagons R=3 and R=4.
2. **One aborted start.** The first launch ran under a 10-minute shell cap that
   was shorter than the protocol's 1,500 s alarm. It was stopped after about 65
   case records. No outcome values were read; only the progress lines and the
   line count were seen. The complete run reported here is the relaunch, under
   a 30-minute cap. Earlier worker attempts (cloud-qLVprtE8, local-G8E5Lz, and
   the killed part of local-l4rvk2) produced no scored result.

## Limits and suggested follow-up

These complexes are small (n ≤ 12, OPT ≤ 30) and mostly have low 2-dimensional
homology rank. The bead's 10% baseline is weak by design: B_LP ≥ ⌈L/2⌉ for
chordless C. Exact equality B_coc = OPT everywhere is an empirical
observation, not a theorem. It resembles a packing/covering (Fulkersonian)
property of the binary clutter of fills and odd cocycles, which fails for
general binary clutters.

A linked bead should search directly for a strict gap B_coc < OPT. Candidate
domains include flag complexes with many 2-cycles, such as random flag
complexes at higher density, Möbius-band-type fills, and flag triangulations
of RP² and the torus. It should also bound the greedy-versus-optimal packing
difference with an exact max-packing ILP.

## Checks

- `pytest experiments/cloud50/wkg-27/test_packing.py`: 4 passed, covering the
  controls, a K4 oracle outside the scored domain, relabeling, and certificate
  rejection.
- `uv run python -m unittest discover -s tests`: 272 tests, OK (expected
  failures=3).
- `uv run python -m pytest tests`: 358 passed, 3 xfailed.
- The corpus verification was not run, because no `mathgraph-data` is staged
  in this worktree. This bead does not read the corpus.
