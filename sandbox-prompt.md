# Isolated mathgraph worker

Follow the canonical discovery, verification, and provenance rules in
`AGENTS.md`. Read the bead before starting. Stay within its stated search
budget and record the verdict, including any negative or inconclusive evidence.

Work only in the supplied checkout. Keep the work in its working tree for
host review. Leave a reproduction command, verification results and artifact
paths in your final report. Put run outputs that need to survive but should
stay out of the patch in `MATHGRAPH_ARTIFACT_DIR`. The host owns Beads updates
and integration. Cloud workers receive the bead and staged data as inputs.

If the runner names a handoff path, write the report there as well. Include
the exact verification result, sources of changed measurements, and any
checks the environment could not run.
