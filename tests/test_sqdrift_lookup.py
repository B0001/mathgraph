"""Small synthetic exports exercise the real scanner, serialization and lookup."""

import json
import sys

import pytest

from mathgraph.discovery import sqdrift_lookup as sq


def declaration(name=sq.HIT, module=sq.HIT_MODULE, kind="theorem"):
    return dict(name=name, module=module, kind=kind, type="  ∀ x : Nat,\n  let y := x\t y = x ")


def dump(tmp_path, *rows):
    raw = tmp_path / "decls_elab.jsonl"
    raw.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return raw


def test_full_export_and_cli(tmp_path, monkeypatch, capsys):
    raw = dump(tmp_path, declaration(), declaration("A.f", sq.PROJECT, "def"),
               declaration("B.f", kind="opaque"), declaration("C", kind="inductive"),
               declaration("D", kind="axiom"), declaration("SqDriftFormal.x", "Mathlib"),
               declaration("Other.x", "SqDriftFormalMore.X"),
               *(declaration(kind, kind=kind) for kind in ("rec", "ctor", "quot")))
    dest = tmp_path / "idx"
    counts = {}
    probes = sq.build_index(raw, tmp_path, dest, counts)
    assert probes[sq.MISS] is None
    assert counts["exported"] == 10 and counts["project"] == 8
    assert counts["converted"] == counts["eligible"] == counts["verified"] == 5
    table = sq.load_index(dest)
    assert table.keys() == {sq.HIT, "A.f", "B.f", "C", "D"}
    assert sq.lookup(table, "A.f") == dict(name="A.f", kind="def", module=sq.PROJECT,
                                           head="def f : ∀ x : Nat, let y := x y = x")
    assert sq.lookup(table, "B.f")["kind"] == "opaque"
    for name in ("f", "a.f", " A.f", sq.MISS):
        assert sq.lookup(table, name) is None
    for name, code in [(sq.HIT, 0), (sq.MISS, 1)]:
        monkeypatch.setattr(sys, "argv", ["sqdrift_lookup", "lookup", "--index", str(dest), name])
        assert sq.main() == code
        assert json.loads(capsys.readouterr().out) == sq.lookup(table, name)


@pytest.mark.parametrize("bad", [
    b"\n", b"\xff", b"null", b"[]", b"{", b"{}",
    b'{"module":"Mathlib","kind":"def","type":"Nat","name":"x","name":"y"}',
    *(json.dumps(dict(declaration(module="Mathlib"), **change)).encode()
      for change in [dict(extra=True), dict(type=1), dict(name=" "), dict(kind="lemma"),
                     dict(module=None), dict(type="\ud800")]),
])
def test_strict_before_filtering(tmp_path, bad):
    raw = dump(tmp_path, declaration())
    raw.write_bytes(raw.read_bytes() + bad)
    with pytest.raises(sq.Mismatch) as caught:
        sq.build_index(raw, tmp_path, tmp_path / "idx", {})
    witness = caught.value.witness
    assert witness["line"] == 2 and bytes.fromhex(witness["observed"]) == bad


@pytest.mark.parametrize("bad", [[], [declaration(kind="def")], [declaration(module=sq.PROJECT)],
                                 [declaration(), declaration(sq.MISS)]])
def test_probes_are_required_even_when_index_agrees(tmp_path, bad):
    with pytest.raises(sq.Mismatch, match="required"):
        sq.build_index(dump(tmp_path, *bad), tmp_path, tmp_path / "idx", {})


@pytest.mark.parametrize("mutation", ["duplicate", "missing", "extra", "module", "kind", "head", "malformed"])
def test_reloaded_index_corruption(tmp_path, monkeypatch, mutation):
    raw = dump(tmp_path, declaration(), declaration("A.f"))
    load = sq.index.load

    def corrupt(path):
        data = load(path)
        rows = data["rows"]
        if mutation == "duplicate":
            rows.append(rows[-1])
        elif mutation == "missing":
            rows.pop()
        elif mutation == "extra":
            rows.append(dict(rows[-1], name="X.f"))
        elif mutation == "malformed":
            del rows[-1]["head"]
        else:
            rows[-1][mutation] = "changed"
        return data

    monkeypatch.setattr(sq.index, "load", corrupt)
    with pytest.raises(sq.Mismatch) as caught:
        sq.build_index(raw, tmp_path, tmp_path / "idx", {})
    witness = caught.value.witness
    assert witness["expected"] != witness["observed"]


def test_oracle_rejects_duplicate_even_if_scanner_deduplicates(tmp_path):
    raw = dump(tmp_path, declaration(), declaration())
    with pytest.raises(sq.Mismatch, match="duplicate in eligible export"):
        sq.verify(raw, {}, {})


@pytest.mark.parametrize("outcome", ["PASS", "FAIL", "INCONCLUSIVE"])
def test_report_and_publication(tmp_path, monkeypatch, outcome):
    def extract(work, budget, report):
        if outcome == "INCONCLUSIVE":
            raise TimeoutError("wall_seconds limit reached")
        return dump(work, declaration() if outcome == "PASS" else declaration("A.f"))

    monkeypatch.setattr(sq, "extract", extract)
    dest, path = tmp_path / "idx", tmp_path / "report.json"
    report = sq.build_verify(dest, path)
    assert json.loads(path.read_text()) == report
    assert report["verdict"] == outcome
    assert ("witness" in report) == (outcome == "FAIL")
    assert ("error" in report) == (outcome == "INCONCLUSIVE")
    assert dest.exists() == (outcome == "PASS")
    if dest.exists():
        assert sq.sha256(dest / "decls_elab.jsonl") == report["dump_sha256"]

def test_budget_sums_the_whole_group_only(tmp_path, monkeypatch):
    budget = sq.Budget(tmp_path, {"commands": []})
    monkeypatch.setattr(sq, "output", lambda *_: f"{sq.os.getpid()} 1 10\n2 2 20\n3 2 30\n4 4 70")
    monkeypatch.setitem(sq.LIMITS, "rss_bytes", 60 * 1024)
    with pytest.raises(TimeoutError, match="rss_bytes"):
        budget.check(2)
    assert budget.peak["rss_bytes"] == 60 * 1024
