"""Offline checks for a manually assessed, frozen literature record."""

import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from mathgraph.discovery.syndrome_memory import prior


class PriorAuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.notes = Path(temp.name)
        for path in prior.NOTES.glob("prior*"):
            shutil.copyfile(path, self.notes / path.name)
        self.matrix = self.notes / "prior-matrix.tsv"
        with self.matrix.open(encoding="utf-8") as stream:
            self.rows = list(csv.reader(stream, delimiter="\t"))

    def replace_rows(self, rows):
        with self.matrix.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream, delimiter="\t", lineterminator="\n").writerows(rows)

    def test_offline_replay(self):
        prior.verify(notes=self.notes)
        result = prior.evidence(self.notes)
        self.assertTrue(result["manual"])
        self.assertEqual(result["verdict"], "HOLD")
        self.assertEqual((result["queries"], result["works_including_local"]), (36, 44))
        self.assertIn("2611.08247", result["ingredients"]["A"])
        self.assertIn("quant-ph/0608014", result["ingredients"]["B"])
        self.assertIn("2411.05785", result["ingredients"]["C"])
        self.assertEqual(result["local"]["item_lines"], [69, 70, 72, 73, 76])

    def test_changed_protocol_or_decision(self):
        report = self.notes / "prior.md"
        original = report.read_text(encoding="utf-8")
        for changed in (original.replace("## HOLD", "## PASS"),
                        original.replace("mathgraph-qe0c", ""), original + "\n## KILL\n"):
            report.write_text(changed, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "manual decision"):
                prior.evidence(self.notes)
        report.write_text(original, encoding="utf-8")
        with (self.notes / "prior-prereg.md").open("a") as stream:
            stream.write("\n")
        with self.assertRaisesRegex(ValueError, "preregistration"):
            prior.evidence(self.notes)

    def test_incomplete_or_invalid_locator(self):
        for column, value in [
            ("source", "https://arxiv.org/pdf/0705.1384"),
            ("page", "0"), ("page", "19"), ("anchor", " "), ("locator", ""),
            ("A", ""), ("B", "PASS"), ("C", "?"), ("sha256", "x"),
        ]:
            with self.subTest(column=column, value=value):
                rows = [row[:] for row in self.rows]
                rows[1][rows[0].index(column)] = value
                self.replace_rows(rows)
                with self.assertRaises(ValueError):
                    prior.evidence(self.notes)

    def test_missing_seed_and_duplicate_version(self):
        self.replace_rows(self.rows[:1] + self.rows[2:])
        with self.assertRaisesRegex(ValueError, "missing seed"):
            prior.evidence(self.notes)
        extra = self.rows[1][:]
        extra[0] = extra[0].replace("v1", "v2")
        self.replace_rows(self.rows + [extra])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            prior.evidence(self.notes)

    def test_limits(self):
        extra = []
        for number in ("00001", "00002"):
            row = self.rows[1][:]
            row[0] = f"https://arxiv.org/pdf/2611.{number}v1"
            extra.append(row)
        self.replace_rows(self.rows + extra)
        with self.assertRaisesRegex(ValueError, "cap"):
            prior.evidence(self.notes)
        with (self.notes / "prior-queries.txt").open("a") as stream:
            stream.write("extra query\n")
        with self.assertRaisesRegex(ValueError, "search log"):
            prior.evidence(self.notes)

    def test_plausible_edit_still_breaks_freeze(self):
        self.rows[1][2] = "5"
        self.replace_rows(self.rows)
        with self.assertRaisesRegex(ValueError, "differs"):
            prior.verify(notes=self.notes)

    def test_cannot_upgrade_manual_verdict(self):
        changed = self.notes / "changed.json"
        result = json.loads(prior.RESULT.read_bytes())
        result["verdict"] = "PASS"
        changed.write_text(json.dumps(result, indent=2) + "\n")
        with self.assertRaisesRegex(ValueError, "differs"):
            prior.verify(changed)
