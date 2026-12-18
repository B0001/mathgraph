"""Offline provenance and locator checks for the manual mathgraph-9br0.1 audit."""

import argparse
import csv
import hashlib
import json
import re
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NOTES = ROOT / "sandbox-handoffs/syndrome-memory"
RESULT = ROOT / "results/syndrome-memory-prior.json"
LOCAL = "paper/sections/theorem.tex"
ITEM_LINES = [69, 70, 72, 73, 76]
TEST = ROOT / "tests/test_syndrome_memory_prior.py"
BASE = "95d31203b538fae822db81d3d22e65a0ebc43688"
PROTOCOL_SHA = "9743d8b0839fad8bf7c20dd3d7579b3f76c3b752abe59bfaf8764a8c2963bc50"
COMMAND = "uv run python -m mathgraph.discovery.syndrome_memory.prior"
HEADER = "source pages page anchor locator A B C assessment sha256".split()
ARXIV = re.compile(r"https://arxiv\.org/pdf/(quant-ph/\d{7}|\d{4}\.\d{4,5})v[1-9]\d*")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_pdf(directory, identifier, row):
    """Optional acquisition check with the original PDFs. Never fetch on replay."""
    import pymupdf

    path = directory / (identifier.split("/")[-1] + ".pdf")
    if digest(path) != row["sha256"]:
        raise ValueError(f"PDF digest mismatch for {identifier}")

    def normalize(text):
        return " ".join(unicodedata.normalize("NFKC", text).casefold().split())

    with pymupdf.open(path) as pdf:
        if len(pdf) != int(row["pages"]):
            raise ValueError(f"page count mismatch for {identifier}")
        # The IEEE reprint lacks a stamp. Its version came from submission history.
        version = row["source"].split("/pdf/")[1]
        if identifier != "2007.09963" and f"arXiv:{version}" not in pdf[0].get_text().split():
            raise ValueError(f"version mismatch for {identifier}")
        if normalize(row["anchor"]) not in normalize(pdf[int(row["page"]) - 1].get_text()):
            raise ValueError(f"anchor missing for {identifier}")


def matrix(path, protocol, pdf_dir=None):
    # Kashyap's DOI is represented by the author's arXiv manuscript.
    required = {"0705.1384", *re.findall(r"quant-ph/\d{7}|\b\d{4}\.\d{4,5}\b", protocol)}
    if len(required) != 20 or "10.1137/070691152" not in protocol:
        raise ValueError("invalid seed list")
    rows = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != HEADER:
            raise ValueError("invalid matrix columns")
        for row in reader:
            if None in row or not all(x and x.strip() for x in row.values()):
                raise ValueError(f"incomplete row {reader.line_num}")
            match = ARXIV.fullmatch(row["source"])
            if not match or match[1] in rows:
                raise ValueError(f"invalid or duplicate source {row['source']}")
            if not 1 <= int(row["page"]) <= int(row["pages"]):
                raise ValueError(f"invalid locator for {match[1]}")
            if any(row[c] not in {"I", "-"} for c in "ABC"):
                raise ValueError(f"invalid claim classification for {match[1]}")
            if not re.fullmatch("[0-9a-f]{64}", row["sha256"]):
                raise ValueError(f"invalid PDF hash for {match[1]}")
            if pdf_dir is not None:
                check_pdf(pdf_dir, match[1], row)
            rows[match[1]] = row
    if required - rows.keys() or len(rows) + 1 > 45:
        raise ValueError("missing seed or full text cap exceeded")
    return rows


def evidence(notes=NOTES, pdf_dir=None):
    protocol = notes / "prior-prereg.md"
    if digest(protocol) != PROTOCOL_SHA:
        raise ValueError("changed preregistration")
    plan = protocol.read_text(encoding="utf-8")
    queries = notes / "prior-queries.txt"
    searches = queries.read_text(encoding="utf-8").splitlines()
    if not 0 < len(searches) <= 36 or len(set(searches)) != len(searches) or not all(
        q.strip() for q in searches
    ):
        raise ValueError("invalid search log")
    sources = notes / "prior-matrix.tsv"
    rows = matrix(sources, plan, pdf_dir)
    local = ROOT / LOCAL
    if f"{LOCAL} {digest(local)}" not in plan or BASE not in plan:
        raise ValueError("incorrect local source")
    lines = local.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(ITEM_LINES, start=1):
        if not lines[line - 1].startswith(r"\item[T%d]" % i):
            raise ValueError("path-mask theorem locator mismatch")
    report = notes / "prior.md"
    narrative = report.read_text(encoding="utf-8")
    headings = re.findall(r"^## (PASS|HOLD|KILL|INCONCLUSIVE)\b", narrative, re.MULTILINE)
    if headings != ["HOLD"] or "mathgraph-qe0c" not in narrative:
        raise ValueError("missing manual decision or linked revision")
    # The lists are cross-references into the frozen TSV, not a novelty score.
    return {
        "bead": "mathgraph-9br0.1",
        "base_revision": BASE,
        "protocol_revision": "3512647f9ea3d3166fb81b23fb6c834c894ec1ad",
        "protocol_sha256": PROTOCOL_SHA,
        "code_sha256": digest(Path(__file__)),
        "test_sha256": digest(TEST),
        "inputs_sha256": {p.name: digest(p) for p in (queries, sources, report, local)},
        "manual": True,
        "verdict": "HOLD",
        "follow_up": "mathgraph-qe0c",
        "audit_utc": "2026-12-18",
        "window_utc": ["01:52", "03:32"],
        "manual_decision_utc": "02:01:28",
        "recovery": {
            "base_revision": "60e0daea47d421c0e71c5a2ce909c22df558fe93",
            "after_deadline": True,
            "new_queries": 0,
            "new_works": 0,
            "scope": "Recover the recorded HOLD and verify the saved evidence offline.",
        },
        "tools_at_acquisition": ["web search", "curl 8.7.1", "PyMuPDF 2.2", "Python 3.12.13"],
        "limits": {"cores": 2, "rss_bytes": 3000000000, "minutes": 100,
                   "queries": 36, "works": 45},
        "queries": len(searches),
        "works_including_local": len(rows) + 1,
        "local": {"source": LOCAL, "item_lines": ITEM_LINES, "A": "I", "B": "-", "C": "-"},
        "ingredients": {c: [key for key, row in rows.items() if row[c] == "I"]
                        for c in "ABC"},
        "command": COMMAND + " --verify",
        "tests": "uv run python -m pytest -q tests/test_syndrome_memory_prior.py",
    }


def verify(result=RESULT, notes=NOTES, pdf_dir=None):
    with tempfile.TemporaryDirectory() as tmp:
        replay = Path(tmp) / result.name
        replay.write_text(json.dumps(evidence(notes, pdf_dir), indent=2) + "\n", encoding="utf-8")
        if replay.read_bytes() != result.read_bytes():
            raise ValueError("audit differs from frozen evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare against committed evidence")
    parser.add_argument("--pdf-dir", type=Path, help="also check local PDF hashes and anchors")
    args = parser.parse_args()
    if args.verify:
        verify(pdf_dir=args.pdf_dir)
        print("Verified frozen literature record. Manual verdict HOLD.")
    else:
        print(json.dumps(evidence(pdf_dir=args.pdf_dir), indent=2))
