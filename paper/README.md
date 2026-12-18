# Building the SqDRIFT manuscript

The [manuscript](../sandbox-handoffs/mathgraph-mtci-manuscript.md) is a
local draft. The [independent review](../sandbox-handoffs/mathgraph-eknd-review.md)
records all eight findings, their fixes and the checks used to verify them.

Run these commands at the repository root. The figure script reads the
saved JSON results. It needs no staged chemistry data or cloud access.

```bash
uv run -q --no-project --python 3.13 --with matplotlib==3.10.7 --with numpy==2.4.6 python paper/make_figures.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
python3 paper/make_markdown.py > sandbox-handoffs/mathgraph-mtci-manuscript.md
```

The build uses REVTeX 4.2 with the APS PRX option. The installed class
does not recognize a separate `prxquantum` option. The PDF is
`paper/main.pdf`. The Markdown export uses Pandoc (tested with 3.14)
and the compiled `main.aux` for reference numbering. It links to the
three vector figures in this directory.

## Evidence

- [Single-sample energies and hardware comparison](../sandbox-handoffs/mathgraph-gfml-results.md)
- [Three-law shot replicates](../sandbox-handoffs/mathgraph-uzf4-results.md)
- [Regime table, inputs and assumptions](../sandbox-handoffs/mathgraph-tggn-regime.md)
- [Exact replay protocol](../sandbox-handoffs/mathgraph-p7qx-results.md)
- [Device experiment](../sandbox-handoffs/mathgraph-2lwb-results.md)

The energy and regime notes give the scoring commands for staged data.
Appendix A maps the remaining results to the commands and research notes.

## Verification

From the repository root, recompute the cascade and normal-ordering
verdicts from the committed records and run the theorem regression tests.
These checks need no chemistry inputs or hardware access.

```bash
uv run python -m mathgraph.discovery.verify_cascade
uv run python -m mathgraph.discovery.verify_normal
uv run python -m pytest tests/test_cascade.py
```

To check the [Lean proof](../sandbox-handoffs/mathgraph-cerf-lean.md) of
the path expansion and cascade equality for independent masks, build the
library and run the axiom audit with the toolchain pinned in `sqdrift/`.

```bash
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
```

For the longer numerical checks in Appendix A, both
[`cascade verify`](../sandbox-handoffs/mathgraph-ks6i-theorem.md) and
[`cascade parity`](../sandbox-handoffs/mathgraph-z8kj-parity.md) exit
with status 1 when they reproduce counterexamples to the original claims
(T6 and R1, respectively). Check that the output JSON also reports
`"finite_checks": "passed"` for the corrected statements.
