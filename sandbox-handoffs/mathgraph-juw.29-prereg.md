# Replay of Lean certificates and blueprint reachability consequences

Audit the complete set of juw.24 certificates at the same four pinned tips.
At registration, a partial replay had checked PFR, FLT, and sphere-eversion.
The four-project output and the sizes of reachability changes were unseen.
This is an audit and interpretation of the existing labels.

For each row, replay both declaration mappings, the candidate exclusions,
the module names, and a path in the reference graph of elaborated values.
Every interior declaration on the path must be auxiliary by juw.24's rule.
Record whether each endpoint's declaration equals one of its source-resolved
names. Check the audited count at every tip against the source result.

The blueprint uses graph points prerequisite to dependent. For a Lean
witness that theorem `v` uses `u`, examine inserting `u → v` individually.
Classify the pair as already reachable if `u` reaches `v`, cycle-forming if
`v` reaches `u`, or otherwise extending reachability. Abort the audit if
the original graph is cyclic. For each extension compute the count of
new ordered pairs. Cross-check the five largest counts, ordered by project
and labels on ties, against direct transitive closure with the edge inserted.
An input or witness failure makes the audit inconclusive. The output is
exact on these graphs and the recorded references. Report a rank-filtered
count for the structure and statement-text queues using their recorded
deterministic top-50 ranks. Their original aggregate metric handles ties
by expectation and remains the registered ranking result.

Host budget is 15 minutes and 4 GiB. Store JSON in `results/mathgraph-juw.29.json`
and the findings and reproduction command in `sandbox-handoffs/mathgraph-juw.29.md`.
