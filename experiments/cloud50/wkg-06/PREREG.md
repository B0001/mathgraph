# Dimension-two obstruction signatures

Protocol fixed before executing the experiment. Base revision
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1`. This synthetic search uses
no corpus, index, or prior alignment outputs.

- A labeled height-at-most-two poset consists of disjoint antichains
  `a0,...,a(n-1)` and `b0,...,b(n-1)` with `ai < bj` exactly when
  row-major bit `i*n+j` is set. Include isolated elements. Enumerate every
  16-bit mask at n=4 in increasing order. At n=5 use exactly one
  `random.Random(seed).getrandbits(25)` per seed 0 through 127 in seed
  order. Samples are scored as drawn and duplicate masks are reported.
- The exact oracle enumerates bottom orders and tests the interval
  characterization in the research note. A positive label means dimension
  greater than two. Validate the explicit pair of linear extensions
  for every negative label. For every positive label, save the count of
  bottom orders rejected by each criterion as replayable infeasibility evidence.
- The signature is `(c2,c3)`. Vertices are missing cross pairs `(a,b)`
  with an arc to `(a',b')` when `a < b'`. Count simple directed cycles
  of lengths two and three up to cyclic rotation. The prediction score
  is `c2+c3`. The baseline counts induced crowns of sizes 3 through n,
  where a size-k crown has k vertices per side and its cross-edge graph
  is one chordless cycle of length 2k. Larger scores predict dimension
  greater than two. Neither score is fitted.
- Compute grouped, noninterpolated average precision (AP) with ties
  handled at a single threshold. The primary endpoint is the pooled
  AP difference, `AP(signature)-AP(crowns)`. Reject if it is strictly
  below 0.08. Report both strata separately. A pass is empirical evidence
  on this domain. A missing class in the pooled set, missing prerequisite,
  failed check, or exhausted budget makes the experiment INCONCLUSIVE.
- Find mixed-label collisions on the full tuple within each size and
  check the one with the fewest total cross edges in each size, breaking
  ties by the two masks in increasing (dimension-at-most-two,
  dimension-greater-than-two) order. Independently check these and the
  exact fixtures under side-preserving relabelings. Attempt an explicit
  three-extension certificate on selected positive witnesses by bounded
  exhaustive cover search (at most 10,000 recursive calls per witness).
  The AP labels require only the exact dichotomy at dimension two.
- One process, hard address-space cap of four GiB and 25 minutes of
  wall-clock search, no retries with expanded limits. Save compact JSON
  and optional gzip JSON Lines evidence with the command in the research note.
