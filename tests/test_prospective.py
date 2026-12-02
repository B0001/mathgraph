"""Tests for the Track D prospective queue freeze (prospective.py)."""
import hashlib
import json
from pathlib import Path

from mathgraph.discovery import prospective

ROOT = Path(__file__).resolve().parents[1]


def test_prospective_rows14_pin():
    path = ROOT / prospective.ROWS14[0]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == prospective.ROWS14[1]


def test_prospective_freeze_integrity():
    jsonl_path = ROOT / "results/prospective-2026-12-02.jsonl"
    meta_path = ROOT / "results/prospective-2026-12-02.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert hashlib.sha256(jsonl_path.read_bytes()).hexdigest() == meta["records_sha256"]
    rows = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line]
    assert len(rows) == 600
    by_project = {}
    for row in rows:
        by_project.setdefault(row["project"], []).append(row)
    assert len(by_project) == 12
    for project, items in by_project.items():
        assert len(items) == 50
        assert [it["rank_MT"] for it in items] == list(range(1, 51))
        scores = [it["score_MT"] for it in items]
        assert scores == sorted(scores, reverse=True)
        assert items[0]["head"] == meta["projects"][project]["head"]
