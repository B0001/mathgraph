"""Offline provenance and proper-subspace replay for the manual mathgraph-o731 audit."""

import argparse
import csv
import json
import re
import tempfile
from pathlib import Path

from . import prior, raw

NOTES = prior.NOTES
RESULT = prior.ROOT / "results/syndrome-memory-raw-prior.json"
TEST = prior.ROOT / "tests/test_syndrome_memory_raw_prior.py"
BASE = "a562c442ad844641fc52c9f9b41a94d9c84cab1a"
PROTOCOL_SHA = "8fdc71e02794cfc91d0fe1fcd5081b7d41060e1fdf11541befc746f6d8ab95ea"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.raw_prior"
HEADER = "source pages page anchor locator tracks assessment sha256".split()
# Exact editions inspected before stopping. Multiple tracks can share one paper.
SOURCES = {
    "2309.08676v1": {"code", "normal"},
    "quant-ph/0304125v1": {"normal", "quadratic"},
    "quant-ph/0103162v3": {"unbiased"},
    "2202.12980v1": {"compression"},
}


def check_sources(path, report, pdf_dir=None):
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != HEADER:
            raise ValueError("incorrect matrix header")
        for row in reader:
            if None in row or not all(v and v.strip() for v in row.values()):
                raise ValueError(f"incomplete source row {reader.line_num}")
            url = row["source"]
            edition = url.removeprefix("https://arxiv.org/pdf/")
            if not prior.ARXIV.fullmatch(url) or edition not in SOURCES or edition in rows:
                raise ValueError(f"unexpected or duplicate edition {url}")
            if set(row["tracks"].split(",")) != SOURCES[edition]:
                raise ValueError(f"incorrect track coverage for {edition}")
            if not 1 <= int(row["page"]) <= int(row["pages"]):
                raise ValueError(f"invalid page for {edition}")
            if f"({url}#page={row['page']})" not in report:
                raise ValueError(f"missing page citation for {edition}")
            if not re.fullmatch("[a-f0-9]{64}", row["sha256"]):
                raise ValueError(f"invalid PDF digest for {edition}")
            if pdf_dir is not None:
                prior.check_pdf(pdf_dir, edition.rsplit("v", 1)[0], row)
            rows[edition] = row
    if rows.keys() != SOURCES.keys() or len(rows) > 30:
        raise ValueError("missing source or work cap exceeded")
    return rows


def proper_subspace():
    """Z0 propagates to X0 X1. Check this pairing against direct scaled effects."""
    pivots = ((1, 1, 0), (1, 2, 1))  # X0 then Z0 X1
    effects = raw.effects(0, pivots, {0, 2})
    classes = [[0, 3], [1, 2]]
    for sign, pair in zip((1, -1), classes):
        for s in pair:
            _, (real, imag) = effects[s, 0]  # four times the effect is I ± Y
            if (real.tolist() != [[1, 0], [0, 1]]
                    or imag.tolist() != [[0, -sign], [sign, 0]]):
                raise ValueError(f"unexpected effect for syndrome {s}")
    return {"pivots": pivots, "D": [0, 2], "plus_minus_y_classes": classes}


def evidence(notes=NOTES, pdf_dir=None):
    protocol = notes / "raw-prior-prereg.md"
    if prior.digest(protocol) != PROTOCOL_SHA:
        raise ValueError("changed preregistration")
    plan = protocol.read_text(encoding="utf-8")
    pins = re.findall(r"^    ([0-9a-f]{64})  (\S+)$", plan, re.MULTILINE)
    inputs = {name: prior.digest(prior.ROOT / name) for _, name in pins}
    if BASE not in plan or len(inputs) != 7 or any(inputs[name] != h for h, name in pins):
        raise ValueError("incorrect base revision or input digest")
    log = notes / "raw-prior-queries.txt"
    queries = log.read_text(encoding="utf-8").splitlines()
    if not (0 < len(queries) <= 24 and all(q.strip() for q in queries)
            and len(set(queries)) == len(queries)):
        raise ValueError("invalid query log")
    report = notes / "raw-prior.md"
    narrative = report.read_text(encoding="utf-8")
    decisions = re.findall(r"^## (KILL|PASS|HOLD|INCONCLUSIVE)$", narrative, re.MULTILINE)
    if len(decisions) != 1 or "mathgraph-o731" not in narrative:
        raise ValueError("expected a single manual decision")
    matrix = notes / "raw-prior-matrix.tsv"
    rows = check_sources(matrix, narrative, pdf_dir)
    oracle = json.loads(raw.RESULT.read_bytes())
    return {
        "bead": "mathgraph-o731",
        "base_revision": BASE,
        "protocol_revision": "e3d0254651a2de39eb09f5da33571dea76a1d1e0",
        "protocol_sha256": PROTOCOL_SHA,
        "code_sha256": prior.digest(Path(__file__)),
        "test_sha256": prior.digest(TEST),
        "inputs_sha256": inputs,
        "audit_sha256": {p.name: prior.digest(p) for p in (log, matrix, report)},
        "manual": True,
        "verdict": decisions[0],
        "scope": "Operational novelty of raw.md L1-L2 only",
        "limits": {"cores": 2, "rss_bytes": 3000000000, "minutes": 90,
                   "distinct_queries": 24, "works": 30},
        "usage": {
            "start_utc": "2026-12-19T02:45:44Z",
            "decision_utc": "2026-12-19T02:47:18Z",
            "distinct_queries": len(queries),
            "works": len(rows),
            "oracle_peak_rss_bytes": 50020352,
            "pdf_extraction_peak_rss_bytes": 82100224,
        },
        "anchor_pages": {key: int(row["page"]) for key, row in rows.items()},
        "proper_subspace": proper_subspace(),
        "oracle": {"command": oracle["replay"], "checks": oracle["checks"]["exhaustive"]},
        "command": COMMAND + " --verify",
        "tests": "uv run python -m pytest -q tests/test_syndrome_memory_raw_prior.py",
    }


def render(notes=NOTES, pdf_dir=None):
    return (json.dumps(evidence(notes, pdf_dir), indent=2) + "\n").encode()


def verify(result=RESULT, notes=NOTES, pdf_dir=None):
    with tempfile.TemporaryDirectory() as tmp:
        replay = Path(tmp) / result.name
        replay.write_bytes(render(notes, pdf_dir))
        if replay.read_bytes() != result.read_bytes():
            raise ValueError("audit differs from frozen evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare to the frozen record")
    parser.add_argument("--pdf-dir", type=Path, help="check local PDF versions, hashes and anchors")
    args = parser.parse_args()
    if args.verify:
        verify(pdf_dir=args.pdf_dir)
        print("Verified frozen sources and example. Novelty assessment is manual.")
    else:
        print(render(pdf_dir=args.pdf_dir).decode(), end="")
