# Building the SqDRIFT manuscript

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
The manuscript is a local draft for independent review.
