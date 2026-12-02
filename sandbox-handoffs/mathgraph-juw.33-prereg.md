# Fixed-ranking sensitivity to witnesses with only standard Lean axioms

Does the elaborated-signature retrieval gain persist when recall counts
only already-recorded paths whose declarations use Lean's standard axioms?
This is a sensitivity test for juw.30 on the four pinned project tips.
The juw.30 ranking outcomes were known before registration, along with
the juw.32 partial audit for PFR and FLT and the admitted Doob–Meyer source
declaration. The ranking contrast filtered by axiom status was unseen.

Rebuild the juw.30 rank scores. Use all the original candidates and labels
for training and all candidates in every held-out queue. Join the complete
juw.32 output by `(project, unordered blueprint pair)` and count only
recorded paths with status `standard_axioms_only` as positives for this
recall calculation. Other records can occupy top-50 positions. Score ties
by expectation. An admitted recorded path can have an alternate completed
path. The test takes the recorded path alone as its inclusion certificate.

Primary contrast is project-macro Recall@50 of `M1_elab` minus `M1_scan`,
averaging all projects with at least one eligible positive. Use 10,000
project-cluster bootstrap draws with seed 20261130. **SURVIVE** if delta
is at least 0.03 and the lower 95% bound is above 0. **KILL** otherwise.
**INCONCLUSIVE** if juw.32 did not complete, any input or key check fails,
the rerun disagrees with the original juw.30 metrics, or fewer than 50
eligible positives remain overall or fewer than three projects have at
least 10 eligible positives each. Report per-project recall, the eligible
counts, and a secondary `M1_elab_proof` minus `M1_elab` contrast.

The frozen juw.30 result has SHA-256
`22687aae26a9b032a246f3962edea99a1cb0ed91fe10c5e21992859b9e9b785a`.
Track the digest of the verified juw.32 audit. Reproduce the standard
models and record the producing revision. Budget is 120 seconds, 4 GiB
peak process RSS and two numerical threads. Write the result to
`results/mathgraph-juw.33.json` and the note to
`sandbox-handoffs/mathgraph-juw.33.md`.
