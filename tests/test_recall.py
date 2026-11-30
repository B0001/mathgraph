"""mathgraph.recall: the cxh.5 protocol on synthetic sources, no corpus."""

import contextlib
import io
import os
import tempfile
import unittest

from mathgraph import recall
from mathgraph.latex import parse

BLUEPRINT = r"""
\begin{definition}[Ruzsa distance]\label{def:d}\lean{rdist}
The distance.
\end{definition}
\begin{lemma}[Distance symmetric]\label{lem:sym}\uses{def:d}
It is symmetric.
\end{lemma}
\begin{proof}\uses{lem:copy}
Copy.
\end{proof}
\begin{lemma}[Copy preserves distance]\label{lem:copy}\uses{def:d}
Copies.
\end{lemma}
\begin{theorem}[Main]\label{thm:main}
Main.
\end{theorem}
\begin{proof}\uses{lem:sym, lem:copy, lem:untitled}
By the lemmas.
\end{proof}
\begin{lemma}\label{lem:untitled}\uses{def:d}
No title.
\end{lemma}
"""

# Titles differ in case and punctuation; two gold edges only by transitivity,
# one through a ref to an equation inside a proof.
PAPER = r"""
\begin{definition}[Ruzsa Distance.]\label{d}
The distance.
\end{definition}
\begin{lemma}[distance -- symmetric]\label{s}
It is symmetric, by \eqref{eq:x}.
\end{lemma}
\begin{lemma}[Copy preserves distance]\label{c}
Copies, using Definition \ref{d}.
\end{lemma}
\begin{proof}
\begin{equation}\label{eq:x} a = b \end{equation}
Immediate from Lemma \ref{c}.
\end{proof}
\begin{theorem}[Main]\label{m}
Main.
\end{theorem}
\begin{proof}
By Lemma \ref{s}.
\end{proof}
"""


class RecallTest(unittest.TestCase):
    def test_title_normalization(self):
        self.assertEqual(recall.norm_title("Balog--Szemer 'edi--Gowers"),
                         "balog szemer edi gowers")

    def test_ambiguous_titles_do_not_map(self):
        self.assertEqual(recall.unique_by_title({"a": "x", "b": "x", "c": "y", "d": ""}),
                         {"y": "c"})

    def test_proof_edges_collapse_onto_statement(self):
        _, gold = recall.statement_graph(parse(BLUEPRINT), {"uses"})
        self.assertEqual(gold, {("lem:sym", "def:d"), ("lem:sym", "lem:copy"),
                                ("lem:copy", "def:d"), ("thm:main", "lem:sym"),
                                ("thm:main", "lem:copy"), ("thm:main", "lem:untitled"),
                                ("lem:untitled", "def:d")})

    def test_measure(self):
        r = recall.measure(parse(BLUEPRINT), parse(PAPER))
        self.assertEqual(r["gold_uses_edges"], 7)
        self.assertEqual(r["mapped_statements"], 4)       # untitled one cannot map
        self.assertEqual(r["scored_edges"], 5)
        # paper direct: s->c (via eq:x in c's proof), c->d, m->s. Missing:
        # sym->def:d and main->copy, both reachable (s->c->d, m->s->c).
        self.assertEqual(r["hits"], 3)
        self.assertEqual(r["recall"], 0.6)
        self.assertEqual(r["recall_transitive"], 1.0)
        lo, hi = r["recall_wilson95"]
        self.assertTrue(lo < 0.6 < hi)
        self.assertEqual({(m["src"], m["dst"]) for m in r["missed"]},
                         {("lem:sym", "def:d"), ("thm:main", "lem:copy")})

    def test_self_is_complete(self):
        r = recall.measure(parse(BLUEPRINT), parse(BLUEPRINT))
        self.assertEqual(r["recall"], 1.0)

    def test_main_rejects_empty_dir(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, "bp"))
            with open(os.path.join(d, "bp", "a.tex"), "w") as fh:
                fh.write(BLUEPRINT)
            os.mkdir(os.path.join(d, "paper"))
            e = io.StringIO()
            with contextlib.redirect_stderr(e):
                code = recall.main([os.path.join(d, "bp"), os.path.join(d, "paper")])
            self.assertEqual(code, 2)
            self.assertIn("no .tex files", e.getvalue())

    def test_main_reads_nested_sources(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "paper", "sections"))
            with open(os.path.join(d, "bp.tex"), "w") as fh:
                fh.write(BLUEPRINT)
            with open(os.path.join(d, "paper", "sections", "s.tex"), "w") as fh:
                fh.write(PAPER)
            o = io.StringIO()
            with contextlib.redirect_stdout(o):
                code = recall.main([os.path.join(d, "bp.tex"), os.path.join(d, "paper")])
            self.assertEqual(code, 0)
            self.assertIn('"recall": 0.6', o.getvalue())


if __name__ == "__main__":
    unittest.main()
