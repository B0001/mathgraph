import tempfile
import unittest
from pathlib import Path

from mathgraph.discovery import openai_math_probe as p

TEX = r"""\documentclass{article}
\newtheorem{theorem}{Theorem}
\title{Fills in the flag complex}
\begin{document}
\begin{abstract}We pack cocycles against triangle fills.\end{abstract}
\begin{theorem}\label{thm:a}\lean{Foo.bar}Every cycle bounds.\end{theorem}
\begin{lemma}\label{lem:b}By \ref{thm:a}, packing equals fill.\end{lemma}
\end{document}
"""

LEAN = """import Mathlib

namespace Foo

theorem bar (n : Nat) : Finset.card (Finset.range n) = n := by simp

end Foo

def baz : Nat := 1
"""

# Real schema at the pin: sources and main_results are not joined.
FORM = {"sources": [{"title": "Fill", "id": "../preprints/fill/paper.pdf", "type": "article"}],
        "status": {"main_results": [
            {"comparator_config": "ComparatorChallenges/Fill.json", "declaration": "Foo.bar", "file": "Foo.lean"},
            {"comparator_config": "ComparatorChallenges/Gone.json", "declaration": "missing.decl", "file": "Foo.lean"}]}}

DOC = """# Fills
- [Fill](../../preprints/fill/paper.pdf)
- [Other](../../preprints/other/paper.pdf)

| Result | Comparator statement |
| --- | --- |
| Fill | [Fill.lean](../ComparatorChallenges/Fill.lean) |
| Gone | [Gone.lean](../ComparatorChallenges/Gone.lean) |
"""


class ProbeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        r = self.repo = Path(self.tmp.name)
        (r / ".git").mkdir()
        (r / ".git" / "HEAD").write_text(p.PINNED_SHA + "\n")
        (r / "CONTENTS.md").write_text("## Graphs\n- [Fill](papers/fill/) clutter duality\n")
        (r / "preprints" / "fill").mkdir(parents=True)
        (r / "preprints" / "fill" / "main.tex").write_text(TEX)
        (r / "preprints" / "fill" / "sec").mkdir()
        (r / "preprints" / "fill" / "sec" / "part.tex").write_text("% included part\n")
        (r / "lean" / "docs").mkdir(parents=True)
        (r / "lean" / "docs" / "001.md").write_text(DOC)
        (r / "lean" / "ComparatorChallenges").mkdir()
        (r / "lean" / "ComparatorChallenges" / "Fill.json").write_text('{"theorem_names": ["Foo.bar", "baz"]}')
        (r / "lean" / "Foo.lean").write_text(LEAN)
        (r / "lean-toolchain").write_text("leanprover/lean4:v4.0.0\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_probe(self):
        res = p.probe(self.repo, FORM)
        self.assertTrue(res["head_matches_pin"])
        self.assertEqual(res["latex"]["parsed"], 1)
        self.assertEqual(res["latex"]["statements"], 2)
        self.assertEqual(res["latex"]["dependency_markup"]["internal_refs"], 1)
        self.assertEqual(res["latex"]["per_manuscript"]["preprints/fill/main.tex"]["files"], 2)
        f = res["formalization"]
        self.assertEqual((f["yaml_main_results"], f["doc_challenges"], f["doc_theorem_links"]), (2, 2, 3))
        # yaml: Foo.bar exact, missing.decl unresolved; docs: Foo.bar exact, baz exact, Gone has no config
        self.assertEqual(f["result_level_resolution"], {"exact": 3, "unresolved": 1, "no_config": 1})
        self.assertEqual((f["statement_level"], f["statement_level_resolved"]), (1, 1))
        self.assertEqual(f["manuscripts_with_resolved_statement_links"], 1)
        self.assertEqual((f["linked_papers"], f["linked_papers_parsed"]), (2, 1))
        self.assertEqual(f["linked_parse_fraction"], 0.5)
        self.assertEqual(res["mathlib_overlap"]["referencing_mathlib_names"], 1)  # Foo.bar uses Finset.*
        self.assertEqual(res["lean"]["toolchain"], "leanprover/lean4:v4.0.0")
        terms = {t for h in res["novelty_hits"] for t in h["terms"]}
        self.assertTrue({"flag complex", "triangle fill", "cocycle packing", "clutter"} <= terms)
        self.assertEqual(res["decision"], "NO-GO")

    def test_decide(self):
        self.assertEqual(p.decide(200, 30, 0.7, 250), "GO")
        self.assertEqual(p.decide(200, 29, 0.9, 250), "INCONCLUSIVE")
        self.assertEqual(p.decide(120, 40, 0.9, 150), "INCONCLUSIVE")
        self.assertEqual(p.decide(49, 40, 0.9, 150), "NO-GO")
        self.assertEqual(p.decide(0, 0, None, 0), "NO-GO")


if __name__ == "__main__":
    unittest.main()
