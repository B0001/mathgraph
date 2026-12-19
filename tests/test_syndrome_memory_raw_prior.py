"""Regression checks for the readout audit, independent of the literature judgment."""

import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mathgraph.discovery.syndrome_memory import raw_prior as audit


class ReadoutAuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.notes = Path(temp.name)
        for path in audit.NOTES.glob("raw-prior*"):
            shutil.copyfile(path, self.notes / path.name)
        self.matrix = self.notes / "raw-prior-matrix.tsv"
        with self.matrix.open(encoding="utf-8") as stream:
            self.rows = list(csv.reader(stream, delimiter="\t"))

    def replace(self, rows):
        with self.matrix.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream, delimiter="\t", lineterminator="\n").writerows(rows)

    def test_frozen(self):
        audit.verify(notes=self.notes)
        record = audit.evidence(self.notes)
        self.assertTrue(record["manual"])
        self.assertEqual(record["verdict"], "KILL")
        self.assertEqual(record["usage"]["distinct_queries"], 6)
        self.assertEqual(record["usage"]["works"], 4)
        self.assertEqual(record["anchor_pages"]["2309.08676v1"], 21)
        self.assertEqual(record["oracle"]["checks"]["cases"], 32882)

    def test_catches_missing_commutation(self):
        self.assertEqual(audit.proper_subspace()["plus_minus_y_classes"], [[0, 3], [1, 2]])
        direct = audit.raw.effects

        def commuting(k, pivots, inputs):
            return direct(k, (pivots[0], (1, 2, 0)), inputs)

        with patch.object(audit.raw, "effects", commuting):
            with self.assertRaisesRegex(ValueError, "unexpected effect"):
                audit.proper_subspace()

    def test_source_coverage(self):
        for rows in (self.rows[:-1], self.rows + [self.rows[1]]):
            self.replace(rows)
            with self.assertRaisesRegex(ValueError, "missing source|duplicate"):
                audit.evidence(self.notes)

    def test_locators_and_versions(self):
        for field, value in (("source", "https://arxiv.org/pdf/2309.08676v2"),
                             ("tracks", "code"), ("page", "91"), ("page", "15"),
                             ("anchor", " "), ("locator", ""), ("sha256", "ab")):
            with self.subTest(field=field):
                rows = [row[:] for row in self.rows]
                rows[1][rows[0].index(field)] = value
                self.replace(rows)
                with self.assertRaises(ValueError):
                    audit.evidence(self.notes)

    def test_search_limits_and_freeze(self):
        path = self.notes / "raw-prior-queries.txt"
        for text in ("", "q\nq\n", "\n".join(map(str, range(25)))):
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "query log"):
                audit.evidence(self.notes)
        path.write_text("plausible replacement", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs"):
            audit.verify(notes=self.notes)

    def test_decision_and_protocol(self):
        replacement = self.notes / "edited.json"
        record = json.loads(audit.RESULT.read_bytes())
        record["verdict"] = "PASS"
        replacement.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs"):
            audit.verify(replacement)
        with (self.notes / "raw-prior.md").open("a") as stream:
            stream.write("\n## HOLD\n")
        with self.assertRaisesRegex(ValueError, "manual decision"):
            audit.evidence(self.notes)
        with (self.notes / "raw-prior-prereg.md").open("a") as stream:
            stream.write("\n")
        with self.assertRaisesRegex(ValueError, "preregistration"):
            audit.evidence(self.notes)
