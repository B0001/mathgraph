# Recovery of the n1oc five-arm comparison

Registered 2026-12-12 before a new scored execution. The original attempt
at c6bc5b22ce24953823d708ff5596e97cce6e8b09 is **inconclusive**. Its time
window expired with no recoverable result in the named worktree or main.
The scorer writes once at the end. Neither the cause nor the last completed
cell is known. No outcome from that attempt enters this analysis.

For mathgraph-33ir adopt the entire [n1oc design](mathgraph-n1oc-prereg.md)
(SHA-256 42cac3087a5369a086dfc126da0363ca115a278693bffbb8a1ece766e4908d87),
including its inherited protocols, six input pins, five arms, exact baseline,
fixed seeds, predictions, E0 gates and H3 voting thresholds. Preserve the
scoring code and add the recovery bead and registration hash to provenance.
Only the execution budget is renewed. Allow one foreground laptop run of
at most two hours and 8 GB, with a saved log and peak RSS. Stop on failure.
Incomplete or over budget is inconclusive. Any gate failure kills E0 and
suppresses H3. No adaptive changes, retries or pooling across attempts.
Report only fixed-seed empirical evidence.

Run with the six original exports under mathgraph-data/qchem at the source
revision recorded in the result.

    uv run python -m pytest tests/test_coherent_floor.py tests/test_fermionic_floor.py
    /usr/bin/time -l uv run python -m mathgraph.discovery.coherent_floor normal --out results/mathgraph-n1oc.json

Audit the JSON independently with
`uv run python -m mathgraph.discovery.verify_normal` and report both attempts
in `sandbox-handoffs/mathgraph-n1oc-results.md`.
