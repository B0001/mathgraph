"""Pure-logic tests. No corpus, no numpy heavy lifting, runs in under a second.

Everything here is load-bearing in a way that is easy to break silently. The
stemmer in particular is deliberately conservative -- an over-eager stemmer
destroys the direct-match path to the mathlib token of the same name -- so the
cases that must NOT change are as important as the ones that must.

These pin behaviour, not literals. A test asserting `typ_weight == 0.15` would
only restate the source; these assert the properties the constants and
algorithms were chosen for.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import numpy as np

from mathgraph.align import Aligner, MARGIN_TAIL
from mathgraph.graph import build_graph
from mathgraph.index import (STOP, GroundTruth, doc_words, expand_to_additive,
                             stem, type_tokens)
from mathgraph.latex import extract_math, parse, read_project
from mathgraph.names import (additive_tokens, explicit_additive_name,
                             parse_to_additive_attr, split_name,
                             to_additive_name)
from mathgraph.index import INDEX_VERSION
from mathgraph.setup_cmd import needs_build


class Stem(unittest.TestCase):
    def test_does_not_destroy_direct_matches(self):
        """The whole approach rests on a query word hitting the mathlib token
        spelled the same way. `continuous` -> `continuou` would break that."""
        for w in ("continuous", "analysis", "series", "topos", "gas"):
            self.assertEqual(stem(w), w, f"{w} must survive stemming intact")

    def test_irregulars(self):
        self.assertEqual(stem("bases"), "basis")
        self.assertEqual(stem("matrices"), "matrix")
        self.assertEqual(stem("indices"), "index")

    def test_sibilant_plural_drops_two(self):
        """Only `-es` after a sibilant drops both characters."""
        self.assertEqual(stem("classes"), "class")
        self.assertEqual(stem("boxes"), "box")

    def test_plain_plural_drops_one(self):
        self.assertEqual(stem("mappings"), "mapping")

    def test_suffix_rewrites(self):
        self.assertEqual(stem("compactness"), "compact")
        self.assertEqual(stem("boundedly"), "bounded")

    def test_short_words_untouched(self):
        for w in ("set", "map", "le"):
            self.assertEqual(stem(w), w)


class SplitName(unittest.TestCase):
    def test_snake_and_dots(self):
        self.assertEqual(split_name("MeasureTheory.integral_add"),
                         ["measure", "theory", "integral", "add"])

    def test_camel(self):
        self.assertEqual(split_name("IsCompact.isClosed"),
                         ["is", "compact", "is", "closed"])

    def test_primes_are_separators_not_tokens(self):
        self.assertNotIn("'", "".join(split_name("foo'")))


class ToAdditive(unittest.TestCase):
    def test_snake_translation(self):
        self.assertEqual(to_additive_name("mul_comm"), "add_comm")

    def test_camel_translation(self):
        self.assertEqual(to_additive_name("Monoid.foo"), "AddMonoid.foo")

    def test_untranslatable_returns_none(self):
        """None means mathlib would not have generated an additive version --
        it is a real signal, not a failure, and callers branch on it."""
        self.assertIsNone(to_additive_name("continuous_foo"))

    def test_attr_parsing(self):
        self.assertEqual(parse_to_additive_attr("@[to_additive]"), (True, None))
        self.assertEqual(parse_to_additive_attr("@[to_additive add_foo]"),
                         (True, "add_foo"))
        self.assertEqual(parse_to_additive_attr("@[simp]"), (False, None))

    def test_attr_keywords_are_not_names(self):
        """`existing`, `reorder` and friends are to_additive options, not the
        name of the generated declaration."""
        self.assertEqual(parse_to_additive_attr("@[to_additive existing]"),
                         (True, None))

    def test_additive_tokens_translate_type_vocabulary(self):
        self.assertEqual(additive_tokens(["mul", "one"]), ["add", "zero"])

    def test_additive_tokens_expand_structures(self):
        """`Monoid` becomes `AddMonoid`, which is two tokens once split."""
        self.assertEqual(additive_tokens(["monoid"]), ["add", "monoid"])

    def test_additive_tokens_pass_unknowns_through(self):
        """Approximate by construction: it has exactly the coverage of
        mathlib's naming dictionary, and an unlisted structure is left alone."""
        self.assertEqual(additive_tokens(["continuous", "zzz"]),
                         ["continuous", "zzz"])


class ExpandToAdditive(unittest.TestCase):
    def _row(self, **kw):
        base = dict(name="mul_comm", namespace="", module="Mathlib.Algebra",
                    kind="theorem", attrs="@[to_additive]",
                    head="theorem mul_comm : forall {M} [CommMonoid M], ...")
        base.update(kw)
        return base

    def _expand(self, rows, truth=None):
        out, _ = expand_to_additive(rows, truth)
        return out

    def test_generates_the_twin(self):
        names = {r["name"] for r in self._expand([self._row()])}
        self.assertIn("add_comm", names)

    def test_twin_is_flagged_by_provenance(self):
        """A match must always be traceable to how the declaration got here."""
        twin = [r for r in self._expand([self._row()])
                if r["name"] == "add_comm"][0]
        self.assertTrue(twin["provenance"].startswith("to_additive"))

    def test_twin_has_no_source_text(self):
        """No source exists for a generated declaration; inventing one would
        make the provenance a lie."""
        twin = [r for r in self._expand([self._row()])
                if r["name"] == "add_comm"][0]
        self.assertEqual(twin["head"], "")

    def test_twin_still_gets_a_translated_type_field(self):
        """Regression guard. Twins used to carry no type tokens at all, which
        made the third index field structurally unable to fire for any additive
        lemma -- 10,875 declarations in idx_full."""
        twin = [r for r in self._expand([self._row()])
                if r["name"] == "add_comm"][0]
        self.assertTrue(twin["typ_tokens"], "twin must carry type tokens")
        self.assertIn("add", twin["typ_tokens"])
        self.assertNotIn("mul", twin["typ_tokens"])

    def test_explicit_name_is_honoured(self):
        out = self._expand([self._row(attrs="@[to_additive vadd_thing]")])
        self.assertIn("vadd_thing", {r["name"] for r in out})

    def test_existing_names_are_not_duplicated(self):
        rows = [self._row(), self._row(name="add_comm", attrs="")]
        out = self._expand(rows)
        self.assertEqual(sum(1 for r in out if r["name"] == "add_comm"), 1)


class ToAdditiveValidation(unittest.TestCase):
    """The reconstruction is ~29% wrong, so an elaborated environment is
    allowed to overrule it. What is pinned here is that the check is optional
    and that its absence is never silent."""

    def _row(self, **kw):
        base = dict(name="mul_comm", namespace="", module="Mathlib.Algebra",
                    kind="theorem", attrs="@[to_additive]",
                    head="theorem mul_comm : forall {M} [CommMonoid M], ...")
        base.update(kw)
        return base

    def _truth(self, names, modules=("Mathlib.Algebra",)):
        return GroundTruth(set(names), set(modules))

    def test_without_truth_nothing_is_dropped_and_it_says_so(self):
        """The laptop path. No toolchain means no check, and the provenance
        must not imply one happened."""
        out, stats = expand_to_additive([self._row()])
        twin = [r for r in out if r["name"] == "add_comm"][0]
        self.assertEqual(twin["provenance"], "to_additive:inferred:unvalidated")
        self.assertEqual(stats.get("inferred:dropped", 0), 0)

    def test_a_confirmed_name_is_marked_validated(self):
        out, stats = expand_to_additive([self._row()],
                                        self._truth(["add_comm"]))
        twin = [r for r in out if r["name"] == "add_comm"][0]
        self.assertEqual(twin["provenance"], "to_additive:inferred:validated")
        self.assertEqual(stats.get("inferred:validated"), 1)

    def test_an_invented_name_is_dropped(self):
        """`Filter.le_zero_iff` is one of ~3,000 the dictionary invents. Inside
        a covered module, absence from the environment is conclusive."""
        out, stats = expand_to_additive([self._row()], self._truth([]))
        self.assertNotIn("add_comm", {r["name"] for r in out})
        self.assertEqual(stats.get("inferred:dropped"), 1)

    def test_coverage_is_per_module_so_absence_is_not_overread(self):
        """A PFR declaration is missing from a mathlib environment because
        mathlib does not contain it, not because it does not exist. Outside a
        covered module the reconstruction stands, unvalidated."""
        row = self._row(module="PFR.Main")
        out, _ = expand_to_additive([row], self._truth([], ["Mathlib.Algebra"]))
        twin = [r for r in out if r["name"] == "add_comm"][0]
        self.assertEqual(twin["provenance"], "to_additive:inferred:unvalidated")

    def test_provenance_stays_prefix_compatible(self):
        """Every consumer tests `startswith("to_additive")`; the third
        component must not break them."""
        for truth in (None, self._truth(["add_comm"]), self._truth([])):
            out, _ = expand_to_additive([self._row()], truth)
            for r in out:
                if r["name"] != "mul_comm":
                    self.assertTrue(r["provenance"].startswith("to_additive"))


class TypeTokens(unittest.TestCase):
    HEAD = ("theorem f : forall {X} [T2Space X] {s : Set X}, "
            "IsCompact s -> IsClosed s")

    def test_reaches_hypotheses_the_name_never_mentions(self):
        """The entire reason the third field exists: `T2Space` is the Hausdorff
        hypothesis and appears nowhere in `IsCompact.isClosed`."""
        toks = type_tokens(self.HEAD)
        self.assertIn("t2", toks)
        self.assertIn("space", toks)

    def test_drops_syntax_and_single_letters(self):
        toks = type_tokens(self.HEAD)
        for junk in ("theorem", "X", "s"):
            self.assertNotIn(junk, toks)

    def test_strips_definition_bodies(self):
        """Load-bearing on regex-scraped heads, where 86% carry a `:=` followed
        by an implementation that is not part of the type."""
        self.assertEqual(type_tokens("def g : Nat := Foo.bar"), ["nat"])


class DocWords(unittest.TestCase):
    def test_drops_inline_code_and_math(self):
        out = doc_words("the `Foo.bar` lemma about $x + y$ continuity")
        self.assertNotIn("foo", out)
        self.assertNotIn("x", out)
        self.assertIn("continuity", out)

    def test_drops_stopwords(self):
        self.assertEqual(doc_words("the of and for theorem lemma"), [])

    def test_stopwords_include_the_boilerplate_of_statements(self):
        for w in ("theorem", "lemma", "proof", "we", "shows"):
            self.assertIn(w, STOP)


class Separation(unittest.TestCase):
    """The abstention margin. Measured against the mean of the tail rather than
    against rank 2, because rank-1-vs-2 cannot tell one close rival from nine
    and is destroyed by a single near-duplicate (mathlib is full of `foo`/`foo'`
    pairs and to_additive twins that score identically)."""

    sep = staticmethod(Aligner._separation)

    def test_nothing_else_retrieved(self):
        self.assertEqual(self.sep(np.array([1.0])), 1.0)

    def test_one_duplicate_does_not_collapse_the_statistic(self):
        """The documented case: a lone duplicate is one of nine competitors, so
        it moves the mean by about a ninth instead of pinning it at zero. The
        old rank-1-vs-2 margin read 0.0 on this vector."""
        v = np.array([1.0, 1.0] + [0.1] * 8)
        self.assertAlmostEqual(float(self.sep(v)), 0.80, places=4)

    def test_genuine_tie_reads_zero(self):
        """A real nine-way tie is exactly what the statistic should refuse to
        answer on.

        Note: the README says this case 'still reads 0.01'. It reads 0.0 --
        (1.0 - mean(ones)) / 1.0 is identically zero. The behaviour is correct
        and the documented figure is wrong."""
        self.assertEqual(float(self.sep(np.array([1.0] * 9))), 0.0)

    def test_tail_depth_is_bounded(self):
        """Beyond MARGIN_TAIL the tail stops carrying signal, so competitors
        past it must not move the statistic."""
        short = np.array([1.0] + [0.1] * (MARGIN_TAIL - 1))
        longer = np.array([1.0] + [0.1] * (MARGIN_TAIL - 1) + [0.9] * 20)
        self.assertAlmostEqual(float(self.sep(short)), float(self.sep(longer)))


class Latex(unittest.TestCase):
    SRC = r"""
\begin{theorem}[Nice thm]\label{thm:a}
The sum $a+b$ is continuous.
\lean{Continuous.add}\uses{thm:b}
\end{theorem}
\begin{proof}\uses{thm:a} trivial \end{proof}
"""

    def setUp(self):
        self.blocks = parse(self.SRC)

    def test_authored_edges_are_extracted_verbatim(self):
        """`\\label`, `\\ref` and `\\uses` are authored, not inferred. That
        distinction is the point of the graph command."""
        thm = self.blocks[0]
        self.assertEqual(thm.id, "thm:a")
        self.assertEqual(thm.uses, ["thm:b"])

    def test_lean_annotation(self):
        self.assertEqual(self.blocks[0].declared_lean, ["Continuous.add"])

    def test_title_and_kind(self):
        self.assertEqual(self.blocks[0].title, "Nice thm")
        self.assertEqual(self.blocks[0].kind, "theorem")
        self.assertEqual(self.blocks[1].kind, "proof")

    def test_math_is_kept_verbatim_and_removed_from_prose(self):
        """Formulas carry more signal than the prose, so they are kept as raw
        segments while the prose view sees a placeholder."""
        self.assertEqual(self.blocks[0].math, ["a+b"])
        self.assertNotIn("a+b", self.blocks[0].text)

    def test_comments_are_stripped(self):
        self.assertEqual(parse("% \\begin{theorem}\\label{x}\\end{theorem}"), [])

    def test_extract_math_handles_display_and_inline(self):
        got = extract_math(r"inline $x$ and display \[y\]")
        self.assertIn("x", got)
        self.assertIn("y", got)


class LatexMarkup(unittest.TestCase):
    """mathgraph-cxh.4: blueprint markup that is not statement prose."""

    def test_mathlibok_counts_as_formalized(self):
        """An author-certified "already in mathlib" is as formalized as
        \\leanok; before, only \\leanok was read and these came out false."""
        src = (r"\begin{lemma}\label{m}\lean{Foo.bar}\mathlibok A lemma.\end{lemma}"
               r"\begin{lemma}\label{l}\leanok B lemma.\end{lemma}"
               r"\begin{lemma}\label{n} C lemma.\end{lemma}")
        bs = parse(src)
        self.assertEqual([(b.lean_ok, b.in_mathlib) for b in bs],
                         [(False, True), (True, False), (False, False)])
        nodes = {n["id"]: n for n in build_graph(bs)["nodes"]}
        self.assertEqual({i: (n["formalized"], n["in_mathlib"]) for i, n in nodes.items()},
                         {"m": (True, True), "l": (True, False), "n": (False, False)})
        self.assertNotIn("mathlibok", bs[0].text)

    def test_non_prose_macros_drop_their_arguments(self):
        """The generic rule drops a macro's name but keeps its argument, which
        put FLT's \\discussion{451} issue numbers at the head of pair text."""
        src = (r"\begin{theorem}\label{t}\lean{X}\discussion{451}\notready"
               r" The adeles are locally compact\footnote[2]{See \cite{a}, {nested} 77.}"
               r" (cf.\ \href{https://x.org/{a}}{the link} and \url{https://y.org})."
               r"\end{theorem}"
               r"\begin{proof}\proves{t} Trivial.\end{proof}")
        thm, prf = parse(src)
        self.assertEqual(thm.text, "The adeles are locally compact (cf. and ).")
        self.assertEqual(prf.text, "Trivial.")

    def test_dropped_macro_name_must_match_whole(self):
        """\\urlfoo is not \\url: only exact macro names lose their arguments."""
        self.assertEqual(parse(r"\begin{lemma}\label{u}\urlfoo{kept} word\end{lemma}")[0].text,
                         "kept word")


class Graph(unittest.TestCase):
    def setUp(self):
        self.g = build_graph(parse(Latex.SRC))

    def test_dangling_reference_is_reported_not_invented(self):
        """A `\\uses` pointing outside the project is recorded as dangling
        rather than dropped or resolved to a guess."""
        self.assertIn("thm:a", {n["id"] for n in self.g["nodes"]})
        self.assertEqual([d["dst"] for d in self.g["dangling_refs"]], ["thm:b"])

    def test_internal_edge_records_which_command_authored_it(self):
        dep = [e for e in self.g["edges"] if e["type"] == "depends_on"]
        self.assertEqual([e["source"] for e in dep], ["uses"])

    def test_proof_is_linked_to_its_theorem(self):
        self.assertIn({"src": "proof:2", "dst": "thm:a", "type": "proves",
                       "source": "adjacent"}, self.g["edges"])

    def test_deferred_proof_is_linked_to_what_it_names(self):
        r"""mathgraph-cxh.3: a proof after an unrelated statement proves what
        its \proves{} or its "[Proof of \Cref{..}]" title names, and the
        title's refs are kept. Adjacency is only the fallback."""
        src = r"""
\begin{theorem}\label{main} M. \end{theorem}
\begin{lemma}\label{aux}\label{aux2} A. \end{lemma}
\begin{proof} by adjacency \end{proof}
\begin{proof}[Proof of \Cref{main}] \leanok \proves{main} via \ref{aux}. \end{proof}
\begin{proof}[Proof of Theorem~\ref{main}] deferred, no proves \end{proof}
\begin{proof}[Proof of \cref{aux2}] secondary label \end{proof}
\begin{proof}\proves{elsewhere} in another chapter \end{proof}
\begin{proof}[Proof of \ref{main} and \ref{aux}] ambiguous title \end{proof}
\begin{theorem}\lean{Foo.bar}\label{fd} F. \end{theorem}
\begin{lemma}\label{z} Z. \end{lemma}
\begin{proof}\proves{Foo.bar} names the lean decl, as FLT does once \end{proof}
"""
        bs = parse(src)
        proofs = [b for b in bs if b.kind == "proof"]
        self.assertEqual([(p.proof_of, p.proof_of_source) for p in proofs],
                         [("aux", "adjacent"), ("main", "proves"), ("main", "title"),
                          ("aux", "title"), ("elsewhere", "proves"), ("aux", "adjacent"),
                          ("fd", "proves")])
        self.assertEqual(proofs[1].refs, ["aux", "main"])        # \Cref in the title kept
        g = build_graph(bs)
        proves = [(e["src"], e["dst"], e["source"]) for e in g["edges"] if e["type"] == "proves"]
        self.assertEqual(proves, [(p.id, p.proof_of, p.proof_of_source)
                                  for p in proofs if p.proof_of != "elsewhere"])
        self.assertIn({"src": proofs[4].id, "dst": "elsewhere"}, g["dangling_refs"])

    def test_alignment_is_absent_without_an_aligner(self):
        """`graph --no-align` must produce pure authored structure: no
        inference, nothing that could be mistaken for an authored edge."""
        self.assertTrue(all("alignment" not in n for n in self.g["nodes"]))
        self.assertEqual(self.g["summary"]["alignment_status"],
                         {"not_attempted": 1})


class Project(unittest.TestCase):
    """mathgraph-cxh.1: the files given to `graph` are one paper."""
    FILES = {
        "preamble.tex": "\\newtheorem{metatheorem}{Metatheorem}\n",
        "a.tex": "\\section{A}\n\\begin{lemma}\\label{a} x \\end{lemma}\n"
                 "\\begin{proof} y \\end{proof}\n",
        "b.tex": "\\begin{proof} orphan \\end{proof}\n"
                 "\\begin{metatheorem} z \\end{metatheorem}\n\\begin{proof} w \\end{proof}\n",
    }

    def setUp(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [os.path.join(d, f) for f in self.FILES]
            for p, src in zip(paths, self.FILES.values()):
                with open(p, "w") as fh:
                    fh.write(src)
            self.g = build_graph(read_project(paths))
            self.twice = build_graph(read_project(paths[1:2] * 2))
        self.proofs = [n for n in self.g["nodes"] if n["kind"] == "proof"]

    def test_proof_ids_are_unique_across_files(self):
        """Each file used to restart the counter, so both files had a
        `proof:2` and a reader by id merged them."""
        self.assertEqual(len({n["id"] for n in self.proofs}), 3)
        self.assertEqual(self.g["summary"]["duplicate_ids"], [])

    def test_a_preamble_newtheorem_applies_to_every_file(self):
        (meta,) = [n for n in self.g["nodes"] if n["env"] == "metatheorem"]
        self.assertEqual(meta["kind"], "theorem")
        self.assertIn({"src": self.proofs[-1]["id"], "dst": meta["id"], "type": "proves",
                       "source": "adjacent"}, self.g["edges"])

    def test_no_file_inherits_the_last_ones_section_or_statement(self):
        """Files usually arrive in glob order, not \\input order."""
        orphan = self.proofs[1]
        self.assertEqual((os.path.basename(orphan["file"]), orphan["line"], orphan["section"]),
                         ("b.tex", 1, ""))
        self.assertNotIn(orphan["id"], {e["src"] for e in self.g["edges"]})

    def test_a_label_used_twice_is_reported(self):
        self.assertEqual(self.twice["summary"]["duplicate_ids"], ["a"])


class CliSmoke(unittest.TestCase):
    """mathgraph-ltq.1: scan -> index -> query -> verify -> graph through
    `cli.main` on a tiny tempdir fixture, no corpus needed. Every command's
    exit code and output is checked, so a break anywhere in the published
    path fails here in well under a second."""
    LEAN = ("namespace Foo\n\n"
            "/-- The sum of two even numbers is even. -/\n"
            "theorem even_add_even (a b : Nat) (ha : Even a) (hb : Even b) : Even (a + b) := sorry\n\n"
            "/-- Every prime number greater than two is odd. -/\n"
            "public theorem pub_thm (p : Nat) (hp : p.Prime) (h : 2 < p) : Odd p := sorry\n\n"
            "/-- A rooted lemma about bars. -/\n"
            "theorem _root_.Bar.rooted : True := trivial\n\n"
            "end Foo\n")
    # b.tex uses the `claim` environment a.tex declares.
    TEX = {"a.tex": "\\newtheorem{claim}{Claim}\n"
                    "\\begin{theorem}\\label{thm:a} The sum of two even numbers is even. \\end{theorem}\n"
                    "\\begin{proof} x \\end{proof}\n",
           "b.tex": "\\begin{claim}\\label{thm:b}\\uses{thm:a} Every prime number greater than two is odd. \\end{claim}\n"
                    "\\begin{proof} y \\end{proof}\n"}

    @classmethod
    def run_cli(cls, *argv):
        import contextlib
        import io
        from mathgraph import cli
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--data-dir", cls.dir.name, *argv])
        return rc, buf.getvalue()

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = cls.dir.name
        src = os.path.join(d, "Proj")
        art = os.path.join(d, "artifacts")
        os.makedirs(src)
        os.makedirs(art)
        with open(os.path.join(src, "Basic.lean"), "w", encoding="utf-8") as fh:
            fh.write(cls.LEAN)
        tex = []
        for name, body in cls.TEX.items():
            tex.append(os.path.join(d, name))
            with open(tex[-1], "w", encoding="utf-8") as fh:
                fh.write(body)
        raw = os.path.join(art, "mathlib.jsonl")

        cls.scan = cls.run_cli("scan", src, raw)
        with open(raw, encoding="utf-8") as fh:
            cls.names = [json.loads(line)["name"] for line in fh]
        cls.index = cls.run_cli("index", raw, os.path.join(art, "idx_mathlib"))
        cls.query = cls.run_cli("query", "The sum of two even numbers is even")
        cls.verify_ok = cls.run_cli("verify", "The sum of two even numbers is even",
                                    "Foo.even_add_even")
        cls.verify_pub = cls.run_cli("verify", "Every prime number greater than two is odd",
                                     "Foo.pub_thm")
        gj = os.path.join(d, "g.json")
        cls.graph_run = cls.run_cli("graph", "--json", gj, *tex)
        with open(gj, encoding="utf-8") as fh:
            cls.graph = json.load(fh)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_scan_and_index_succeed(self):
        self.assertEqual(self.scan[0], 0)
        self.assertIn(f"{len(self.names)} declarations", self.scan[1])
        self.assertEqual(self.index[0], 0)
        self.assertEqual(json.loads(self.index[1])["n_decls"], len(self.names))

    def test_built_index_loads_through_restricted_unpickler(self):
        """mathgraph-431.10: a freshly built index.pkl.gz uses no globals, so
        the restricted `index.load` still reads it."""
        from mathgraph.index import load
        art = load(os.path.join(self.dir.name, "artifacts", "idx_mathlib"))
        self.assertEqual(len(art["rows"]), len(self.names))

    def test_scan_qualifies_by_namespace(self):
        self.assertIn("Foo.even_add_even", self.names)

    def test_query_top1(self):
        rc, out = self.query
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["candidates"][0]["name"], "Foo.even_add_even")

    def test_query_reports_status_and_labels_relative_score(self):
        """mathgraph-431.7: the ranked list carries an abstention status, and
        the struct reranker's top-relative score is not called `score`."""
        q = json.loads(self.query[1])
        self.assertIn(q["status"], ("matched", "ambiguous", "unmatched"))
        self.assertIn("coverage", q)
        self.assertIn("rel_score", q["candidates"][0])
        self.assertNotIn("score", q["candidates"][0])

    def test_verify_accepts_the_right_declaration(self):
        rc, out = self.verify_ok
        self.assertEqual((rc, json.loads(out)["status"]), (0, "verified"))

    def test_graph_ids_are_unique(self):
        self.assertEqual(self.graph_run[0], 0)
        ids = [n["id"] for n in self.graph["nodes"]]
        self.assertEqual(len(ids), 4)
        self.assertEqual(len(set(ids)), len(ids), ids)
        self.assertEqual(self.graph["summary"]["duplicate_ids"], [])

    def test_graph_honours_newtheorem_from_another_file(self):
        by_id = {n["id"]: n for n in self.graph["nodes"]}
        self.assertEqual((by_id["thm:b"]["env"], by_id["thm:b"]["kind"]), ("claim", "theorem"))
        (pb,) = [n["id"] for n in self.graph["nodes"]
                 if n["kind"] == "proof" and n["file"].endswith("b.tex")]
        self.assertIn({"src": pb, "dst": "thm:b", "type": "proves", "source": "adjacent"}, self.graph["edges"])
        self.assertIn({"src": "thm:b", "dst": "thm:a", "type": "depends_on", "source": "uses"},
                      self.graph["edges"])

    def test_graph_aligns_against_the_built_index(self):
        a = {n["id"]: n for n in self.graph["nodes"]}["thm:a"]["alignment"]
        self.assertEqual((a["status"], a["candidates"][0]["name"]),
                         ("matched", "Foo.even_add_even"))

    @unittest.expectedFailure   # mathgraph-dem.2: `public` is not a known modifier
    def test_scan_finds_public_theorem(self):
        self.assertIn("Foo.pub_thm", self.names)

    @unittest.expectedFailure   # mathgraph-dem.2: so verify calls it nonexistent
    def test_verify_finds_public_theorem(self):
        self.assertNotEqual(json.loads(self.verify_pub[1])["status"], "nonexistent")

    @unittest.expectedFailure   # mathgraph-dem.2: scanned as Foo._root_.Bar.rooted
    def test_scan_root_escapes_namespace(self):
        self.assertIn("Bar.rooted", self.names)
        self.assertFalse(any("_root_" in n for n in self.names), self.names)


class Labels(unittest.TestCase):
    r"""mathgraph-cxh.2: every \label names its block, refs resolve through it."""
    SRC = r"""
\begin{lemma}\label{lem:a} A. \end{lemma}
\begin{theorem}\label{thm:b}
  B holds with
  \begin{equation}\label{eq:b} x = y \end{equation}
\end{theorem}
\begin{proof}
  First
  \begin{equation}\label{lhs-to-bound} u \le v \end{equation}
  and \eqref{lhs-to-bound} again.
  \begin{claim}\label{cl:inner} C. \end{claim}
  \begin{proof} by \ref{lem:a} \end{proof}
  Hence by \eqref{eq:b} and \ref{cl:inner}, \ref{lem:a}.
\end{proof}
\begin{theorem}\label{thm:c} uses \eqref{eq:b} and \eqref{lhs-to-bound}. \end{theorem}
"""

    def setUp(self):
        self.blocks = parse(self.SRC)
        self.by_id = {b.id: b for b in self.blocks}
        self.g = build_graph(self.blocks)
        self.dep = {(e["src"], e["dst"]) for e in self.g["edges"] if e["type"] == "depends_on"}
        (self.outer,) = [b for b in self.blocks if b.kind == "proof" and b.proof_of == "thm:b"]

    def test_inner_equation_does_not_name_the_proof(self):
        """A proof used to take the label of the first equation in it."""
        self.assertTrue(self.outer.id.startswith("proof:"))
        self.assertEqual(self.outer.label, "")
        self.assertIn("lhs-to-bound", self.outer.labels)

    def test_nested_proof_does_not_end_the_outer_one(self):
        r"""Refs after an inner \end{proof} belong to the outer proof, and the
        outer proof does not take the inner claim's label."""
        self.assertIn("eq:b", self.outer.refs)
        self.assertNotIn("cl:inner", self.outer.labels)
        self.assertIn((self.outer.id, "cl:inner"), self.dep)
        self.assertIn((self.outer.id, "lem:a"), self.dep)
        inner = [b for b in self.blocks if b.kind == "proof" and b is not self.outer]
        self.assertEqual([b.proof_of for b in inner], ["cl:inner"])

    def test_refs_resolve_through_every_label(self):
        self.assertIn((self.outer.id, "thm:b"), self.dep)       # via eq:b
        self.assertIn(("thm:c", "thm:b"), self.dep)
        self.assertIn(("thm:c", self.outer.id), self.dep)     # via lhs-to-bound
        self.assertEqual(self.g["dangling_refs"], [])

    def test_no_self_loops_and_one_edge_per_pair(self):
        self.assertFalse([e for e in self.g["edges"] if e["src"] == e["dst"]])
        pairs = [(e["src"], e["dst"]) for e in self.g["edges"] if e["type"] == "depends_on"]
        self.assertEqual(len(pairs), len(set(pairs)))


class ExplicitAdditiveName(unittest.TestCase):
    """`@[to_additive <name>]` names the twin's last components; the namespace
    it lands in is the source's, additively translated. Ported from mathlib's
    `targetName`, and every case here was checked against a real elaborated
    environment -- the names asserted below exist, the ones rejected do not."""

    def test_short_name_keeps_the_translated_namespace(self):
        """The case that exposed the bug. Appending to the scraped namespace
        gave a root-level `prod`, which is not a declaration."""
        self.assertEqual(
            explicit_additive_name("Submonoid.FG.prod", "prod"),
            "AddSubmonoid.FG.prod")
        self.assertEqual(
            explicit_additive_name("ContMDiffMul.prod", "prod"),
            "ContMDiffAdd.prod")

    def test_twin_keeps_the_depth_of_the_source(self):
        """A multi-part explicit name gives back one namespace component per
        component beyond its first, so the twin is as deep as the original."""
        self.assertEqual(
            explicit_additive_name("Foo.Submonoid.bar_mul", "Submonoid.bar_add"),
            "Foo.Submonoid.bar_add")

    def test_root_names_absolutely(self):
        self.assertEqual(
            explicit_additive_name("Submonoid.FG.prod", "_root_.sum"), "sum")

    def test_untranslatable_namespace_is_kept_as_is(self):
        """`translateNamespace` leaves components it has no translation for."""
        self.assertEqual(explicit_additive_name("Foo.bar_mul", "bar_add"),
                         "Foo.bar_add")

    def test_source_with_no_namespace(self):
        self.assertEqual(explicit_additive_name("one_lt_two", "zero_lt_two"),
                         "zero_lt_two")

    def test_scrape_artifacts_do_not_leak_into_the_name(self):
        """`_root_.Foo.bar` inside `namespace Baz` scrapes as
        `Baz._root_.Foo.bar`, and `abbrev GrpMax.{u}` as `GrpMax.` -- neither
        artifact is part of the declaration's actual name."""
        self.assertEqual(
            explicit_additive_name("QuotientGroup._root_.Subgroup.orderIsoCon",
                                   "AddSubgroup.orderIsoAddCon"),
            "AddSubgroup.orderIsoAddCon")
        self.assertEqual(explicit_additive_name("GrpMax.", "GrpMaxAux"),
                         "GrpMaxAux")


class NeedsBuild(unittest.TestCase):
    """`setup` skips any stage whose output exists, which is what makes the
    bootstrap resumable and is what let an index built before `elaborate` stay
    unvalidated forever -- nothing rebuilt it and nothing said so."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.idx = os.path.join(self.d, "idx_mathlib")
        os.makedirs(self.idx)
        open(os.path.join(self.idx, "index.pkl.gz"), "w").close()

    def _meta(self, **kw):
        kw.setdefault("index_version", INDEX_VERSION)
        with open(os.path.join(self.idx, "meta.json"), "w") as fh:
            json.dump(kw, fh)

    def test_missing_index_is_built(self):
        self.assertTrue(needs_build(os.path.join(self.d, "nope"), 464208))

    def test_present_index_is_not_rebuilt_without_ground_truth(self):
        """The laptop path. Nothing to be stale against, so nothing to redo,
        however the index was built."""
        self._meta(ground_truth_decls=0)
        self.assertFalse(needs_build(self.idx, 0))

    def test_index_from_an_older_builder_is_stale(self):
        """Ground truth cannot catch this one: same environment, different
        code. Without the stamp an index built by the old to_additive rule
        looks current forever."""
        self._meta(ground_truth_decls=464208, index_version=INDEX_VERSION - 1)
        self.assertTrue(needs_build(self.idx, 464208))
        self._meta(ground_truth_decls=0, index_version=INDEX_VERSION - 1)
        self.assertTrue(needs_build(self.idx, 0))   # even on the laptop path

    def test_index_with_no_meta_is_stale(self):
        """The trap, and the shape it was actually found in: built by a
        version of `build` that had no ground truth to record."""
        self.assertTrue(needs_build(self.idx, 464208))

    def test_index_built_without_the_ground_truth_is_stale(self):
        self._meta(ground_truth_decls=0)
        self.assertTrue(needs_build(self.idx, 464208))

    def test_index_built_against_a_different_ground_truth_is_stale(self):
        """A re-elaborated mathlib is a different corpus, not the same one."""
        self._meta(ground_truth_decls=460000)
        self.assertTrue(needs_build(self.idx, 464208))

    def test_index_built_against_this_ground_truth_is_done(self):
        self._meta(ground_truth_decls=464208)
        self.assertFalse(needs_build(self.idx, 464208))


    def test_index_built_from_different_inputs_is_stale(self):
        """mathgraph-431.9: idx_full built while the PFR clone was unavailable
        is mathlib alone, and must be rebuilt once pfr.jsonl exists."""
        from mathgraph.setup_cmd import inputs_hash
        ml = os.path.join(self.d, "mathlib.jsonl")
        pfr = os.path.join(self.d, "pfr.jsonl")
        with open(ml, "w") as fh:
            fh.write('{"name": "a"}\n{"name": "b"}\n')
        without_pfr = inputs_hash([ml, pfr])
        self._meta(ground_truth_decls=0, inputs_sha256=without_pfr)
        self.assertFalse(needs_build(self.idx, 0, without_pfr))
        with open(pfr, "w") as fh:
            fh.write('{"name": "PFR.x"}\n')
        with_pfr = inputs_hash([ml, pfr])
        self.assertNotEqual(with_pfr, without_pfr)
        self.assertTrue(needs_build(self.idx, 0, with_pfr))
        # changed contents, not just presence
        with open(pfr, "w") as fh:
            fh.write('{"name": "PFR.y"}\n')
        self.assertNotEqual(inputs_hash([ml, pfr]), with_pfr)

    def test_inputs_hash_ignores_scan_order_but_not_file_assignment(self):
        from mathgraph.setup_cmd import inputs_hash
        a = os.path.join(self.d, "a.jsonl")
        b = os.path.join(self.d, "b.jsonl")
        with open(a, "w") as fh:
            fh.write("1\n2\n")
        with open(b, "w") as fh:
            fh.write("3\n")
        h = inputs_hash([a, b])
        with open(a, "w") as fh:
            fh.write("2\n1\n")
        self.assertEqual(inputs_hash([a, b]), h)
        with open(a, "w") as fh:
            fh.write("1\n")
        with open(b, "w") as fh:
            fh.write("2\n3\n")
        self.assertNotEqual(inputs_hash([a, b]), h)

    def test_index_with_no_recorded_inputs_is_stale_when_inputs_known(self):
        """Built before the hash was recorded: nothing says what it was built
        from, which is exactly the case that hid the mathlib-only idx_full."""
        self._meta(ground_truth_decls=0)
        self.assertTrue(needs_build(self.idx, 0, "abc"))
        self.assertFalse(needs_build(self.idx, 0))


class BuildAllRebuildsOnChangedInputs(unittest.TestCase):
    """mathgraph-431.9: the first run's PFR clone fails, so idx_full is
    mathlib alone; the next run has PFR and must rebuild idx_full (only)."""

    def test_pfr_arriving_rebuilds_idx_full(self):
        from mathgraph import setup_cmd, leanscan, harvest, index
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        bp = os.path.join(d, "blueprints")
        os.makedirs(bp)
        built = []

        def fake_scan(src, out):
            with open(out, "w") as fh:
                fh.write(json.dumps({"name": src}) + "\n")
            return 1

        def fake_build(raw, out, truth=None):
            built.append(os.path.basename(out))
            os.makedirs(out, exist_ok=True)
            open(os.path.join(out, "index.pkl.gz"), "w").close()
            with open(os.path.join(out, "meta.json"), "w") as fh:
                json.dump({"index_version": INDEX_VERSION,
                           "ground_truth_decls": 0}, fh)
            return {}

        with mock.patch.object(leanscan, "write_index", fake_scan), \
                mock.patch.object(harvest, "harvest", return_value=([], [])), \
                mock.patch.object(index, "build", fake_build), \
                mock.patch.object(index, "find_ground_truth", return_value=None), \
                mock.patch.object(setup_cmd, "_log"):
            setup_cmd.build_all(d, bp, os.path.join(d, "mathlib4"))
            self.assertEqual(sorted(built), ["idx_blueprint", "idx_full", "idx_mathlib"])
            built.clear()
            setup_cmd.build_all(d, bp, os.path.join(d, "mathlib4"))
            self.assertEqual(built, [])             # nothing changed
            os.makedirs(os.path.join(bp, "pfr"))    # the clone succeeds this time
            setup_cmd.build_all(d, bp, os.path.join(d, "mathlib4"))
            self.assertEqual(built, ["idx_full"])


@unittest.skipUnless(shutil.which("git"), "needs git")
class InterruptedClone(unittest.TestCase):
    """mathgraph-431.9: resumability used to check that files existed, not
    that a step completed, so an interrupted clone wedged every rerun."""

    def setUp(self):
        from mathgraph import setup_cmd
        self.setup_cmd = setup_cmd
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)
        src = os.path.join(self.d, "src")
        os.makedirs(os.path.join(src, "Mathlib"))
        with open(os.path.join(src, "Mathlib", "A.lean"), "w") as fh:
            fh.write("theorem a : True := trivial\n")
        with open(os.path.join(src, "README"), "w") as fh:
            fh.write("x\n")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                    ["git", "commit", "-q", "-m", "init"]):
            subprocess.run(cmd, cwd=src, env=env, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.url = "file://" + src
        self.root = os.path.join(self.d, "data")
        os.makedirs(self.root)
        p = mock.patch.object(setup_cmd, "MATHLIB_URL", self.url)
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.object(setup_cmd, "_log")
        q.start()
        self.addCleanup(q.stop)

    def test_failed_sparse_checkout_recovers_on_rerun(self):
        sc = self.setup_cmd
        real = sc._run

        def failing(cmd, cwd=None, timeout=1800):
            if cmd[:2] == ["git", "sparse-checkout"]:
                return subprocess.CompletedProcess(cmd, 1, "network down")
            return real(cmd, cwd=cwd, timeout=timeout)

        with mock.patch.object(sc, "_run", failing):
            with self.assertRaises(SystemExit):
                sc.clone_mathlib(self.root)
        dest = os.path.join(self.root, "mathlib4")
        self.assertFalse(os.path.exists(dest))
        dest = sc.clone_mathlib(self.root)
        self.assertTrue(os.path.isfile(os.path.join(dest, "Mathlib", "A.lean")))
        self.assertFalse(os.path.exists(dest + ".partial"))

    def test_wedged_layout_from_older_code_recovers(self):
        """The shape it was found in: mathlib4/ present, no Mathlib/, and a
        stale .partial from a killed run for good measure."""
        sc = self.setup_cmd
        dest = os.path.join(self.root, "mathlib4")
        os.makedirs(os.path.join(dest, ".git"))
        os.makedirs(dest + ".partial")
        sc.clone_mathlib(self.root)
        self.assertTrue(os.path.isfile(os.path.join(dest, "Mathlib", "A.lean")))
        self.assertFalse(os.path.exists(dest + ".partial"))

    def test_blueprint_timeout_is_caught_and_not_trusted(self):
        sc = self.setup_cmd

        def hang(cmd, **kw):
            os.makedirs(cmd[-1], exist_ok=True)   # half-written checkout
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))

        with mock.patch.object(sc, "BLUEPRINTS", [self.url + "/pfr.git"]), \
                mock.patch.object(sc.subprocess, "run", hang):
            bp = sc.clone_blueprints(self.root)
        self.assertEqual(os.listdir(bp), [])

    def test_blueprint_clone_is_published_whole(self):
        sc = self.setup_cmd
        src = self.url[len("file://"):]
        bare = os.path.join(self.d, "pfr.git")
        subprocess.run(["git", "clone", "-q", "--bare", src, bare], check=True)
        with mock.patch.object(sc, "BLUEPRINTS", ["file://" + bare]):
            bp = sc.clone_blueprints(self.root)
        self.assertEqual(os.listdir(bp), ["pfr"])
        self.assertTrue(os.path.isfile(os.path.join(bp, "pfr", "README")))


class PrecisionAtCoverageTest(unittest.TestCase):
    """mathgraph-br3: the headline metric. Absent-arm answers are always wrong."""

    def test_answers_highest_scores_first_and_counts_absent_as_wrong(self):
        from mathgraph.bench_pretrained import precision_at_coverage
        recs = ([{"score": 0.9, "ok": 1}, {"score": 0.8, "ok": 0}]    # present hit, absent answer
                + [{"score": 0.1, "ok": 0}] * 8)
        (r,) = precision_at_coverage(recs, "score", coverages=(0.2,))
        self.assertEqual((r["answered"], r["correct"], r["precision"]), (2, 1, 0.5))

    def test_ties_at_the_cut_never_inflate_coverage(self):
        from mathgraph.bench_pretrained import precision_at_coverage
        recs = [{"score": 0.9, "ok": 1}] + [{"score": 0.5, "ok": 0}] * 9
        (r,) = precision_at_coverage(recs, "score", coverages=(0.2,))
        self.assertEqual(r["answered"], 1)  # the 9-way tie at the cut is left out, not half-answered

    def test_wilson_interval_brackets_the_rate(self):
        from mathgraph.bench_pretrained import wilson
        lo, hi = wilson(9, 10)
        self.assertLess(lo, 0.9)
        self.assertGreater(hi, 0.9)
        self.assertAlmostEqual(lo, 0.5958, places=3)  # standard Wilson 95% for 9/10


class NeighbourAnchoredCompletion(unittest.TestCase):
    """mathgraph-fxh: candidates one Lean reference from a neighbour's tag."""

    def test_candidates_split_by_edge_direction(self):
        from mathgraph.complete import PilotRefs, graph_top, neighbourhoods
        refs = PilotRefs({"A.up": "theorem A.up : True := trivial",
                     "B.tgt": "theorem B.tgt : True := A.up",     # cites its upstream anchor
                     "C.down": "theorem C.down : True := B.tgt",  # its downstream anchor cites it
                     "D.sib": "theorem D.sib : True := X.up"})    # `X.up` mentions every `*.up`
        tags = {"u": {"A.up"}, "t": {"B.tgt"}, "d": {"C.down"}}
        (r,) = [x for x in neighbourhoods(tags, {"t": {"u"}, "d": {"t"}}, refs) if x["id"] == "t"]
        self.assertEqual(r["gold"], ["B.tgt"])
        self.assertEqual(dict(r["links"]["n1"]), {"B.tgt": 2, "D.sib": 1})   # anchors excluded
        self.assertEqual(set(r["links"]["up"]), {"B.tgt", "D.sib"})
        self.assertEqual(set(r["links"]["down"]), {"B.tgt"})
        self.assertEqual(graph_top(r["links"]["n1"], 2)[0], "B.tgt")
        self.assertIsNone(graph_top(r["links"]["up"], 1)[0])                 # flat: abstain

    def test_proof_uses_count_for_its_statement_and_unlabelled_ids_stay_apart(self):
        from mathgraph.complete import blueprint
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "blueprint"))
            for f, lean in (("a.tex", "A.x"), ("b.tex", "B.y")):
                with open(os.path.join(d, "blueprint", f), "w") as fh:
                    fh.write("\\begin{lemma}\\lean{%s} x \\end{lemma}\n"
                             "\\begin{proof}\\uses{dep-%s} \\end{proof}\n" % (lean, f))
            tags, uses, _ = blueprint(d)
        self.assertEqual(sorted(map(sorted, tags.values())), [["A.x"], ["B.y"]])
        self.assertEqual(sorted(map(sorted, uses.values())), [["dep-a.tex"], ["dep-b.tex"]])

    def test_tied_or_empty_ranking_abstains(self):
        from mathgraph.complete import pick
        names, s = ["a", "b", "c"], np.array([0.5, 0.5, 0.1])
        self.assertIsNone(pick(names, s, s, np.arange(3), 0.0)[0])
        self.assertEqual(pick(names, s, s, np.array([1, 2]), 0.0), ("b", 0.5))
        self.assertIsNone(pick(names, np.zeros(3), s, np.arange(3), 0.0)[0])  # nothing above the floor
        self.assertIsNone(pick(names, s, s, np.array([], dtype=int), 0.0)[0])

    def test_resolved_refs_invert_cites(self):
        from mathgraph.complete import Refs
        refs = Refs({"a": {"b"}, "b": set(), "c": {"b"}})
        self.assertEqual((refs.cites("a"), refs.cited_by("b"), refs.cited_by("a")), ({"b"}, {"a", "c"}, set()))
        self.assertIn("b", refs)                 # in the population even though it cites nothing
        self.assertNotIn("z", refs)

    def test_sign_test_is_exact_and_two_sided(self):
        from mathgraph.complete import sign_test
        rec = lambda a, b: {"gold": ["g"], "top": {"a": (a, 1.0), "b": (b, 1.0)}}   # noqa: E731
        recs = [rec("g", None)] * 5 + [rec("g", "g")] * 3 + [rec(None, "x")] * 2     # concordant pairs drop out
        self.assertEqual(sign_test(recs, "a", "b"), {"plus": 5, "minus": 0, "p": 0.0625})   # 2 / 2**5
        self.assertEqual(sign_test(recs, "b", "a")["p"], 0.0625)
        self.assertEqual(sign_test(recs[5:], "a", "b")["p"], 1.0)                 # no discordant pair

    def test_handcheck_scores_each_matcher_on_the_shared_candidates(self):
        from mathgraph.handcheck import score
        c = lambda new, pilot, genuine: {"new": new, "pilot": pilot, "genuine": genuine}   # noqa: E731
        s = score({"bodies": [{"candidates": {"a": c(True, True, True), "b": c(False, True, False),
                                              "c": c(True, False, True)}},
                              {"candidates": {"d": c(True, False, False)}}]})
        self.assertEqual((s["new"]["genuine"], s["new"]["extracted"], s["new"]["bodies_with_spurious"]), (2, 3, 1))
        self.assertEqual((s["pilot"]["genuine"], s["pilot"]["extracted"], s["pilot"]["bodies_with_spurious"]),
                         (1, 2, 1))
        self.assertEqual((s["genuine_new_only"], s["genuine_pilot_only"]), (1, 0))
        self.assertTrue(s["recall_not_lower"])
        self.assertFalse(s["precision_at_least_70"])          # 2/3


def lean_refs(files: dict, mathlib=()) -> dict:
    """leanrefs.Project(...).refs over Lean sources {module: text}, every
    named declaration a row; `mathlib` names the Mathlib declarations."""
    from mathgraph.leanrefs import Mathlib, Project
    with tempfile.TemporaryDirectory() as d:
        ml = os.path.join(d, "mathlib.jsonl")
        with open(ml, "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps({"name": n, "head": ""}) + "\n" for n in mathlib)
        paths = {}
        for m, src in files.items():
            paths[m] = os.path.join(d, m + ".lean")
            with open(paths[m], "w", encoding="utf-8") as fh:
                fh.write(src)
        proj = Project(paths, Mathlib(ml))
    return proj.refs([{"name": x.name, "module": x.module, "line": x.line} for x in proj.decls if x.name])


class LeanRefs(unittest.TestCase):
    """mathgraph-ydf: an identifier links to the declaration Lean's name
    resolution would pick, not to every namesake (the pilot's 39.5%)."""

    def test_strip_blanks_comments_and_strings_but_keeps_positions(self):
        from mathgraph.leanrefs import strip
        src = 'theorem a : True := by\n  -- uses b\n  /- nested /- c -/ d -/\n  exact "e" ▸ trivial\n'
        out = strip(src)
        self.assertEqual((len(out), out.count("\n")), (len(src), src.count("\n")))
        self.assertEqual(out.split(), ["theorem", "a", ":", "True", ":=", "by", "exact", "▸", "trivial"])

    def test_body_ends_at_the_next_column0_command(self):
        r = lean_refs({"M": "def b : Nat := 1\ntheorem a : True := trivial\nattribute [simp] b\n"
                            "/-- see `b` -/\ntheorem c : b = 1 := rfl\n"})
        self.assertEqual((r["a"], r["c"]), (set(), {"b"}))   # neither the attribute nor the docstring is a's

    def test_innermost_namespace_first_and_own_name_opens_its_namespace(self):
        r = lean_refs({"M": "def foo : Nat := 0\nnamespace A\ndef foo : Nat := 1\nnamespace B\n"
                            "theorem t : foo = 1 := rfl\nend B\nend A\ntheorem u : foo = 0 := rfl\n"
                            "def Foo.baz : Nat := 0\ntheorem Foo.bar : baz = 0 := rfl\n"
                            "theorem other : baz = 0 := rfl\n"})
        self.assertEqual((r["A.B.t"], r["u"]), ({"A.foo"}, {"foo"}))
        self.assertEqual((r["Foo.bar"], r["other"]), ({"Foo.baz"}, set()))

    def test_open_in_explicit_hiding_and_renaming(self):
        r = lean_refs({"M": "namespace X\ndef f : Nat := 0\ndef g : Nat := 1\nend X\n"
                            "open X in\ntheorem t1 : f = 0 := rfl\ntheorem t2 : f = 0 := rfl\n"
                            "section\nopen X (g)\ntheorem t3 : g = f := rfl\nend\n"
                            "section\nopen X hiding f\ntheorem t4 : g = f := rfl\nend\n"
                            "section\nopen X renaming g → gg\ntheorem t5 : gg = 1 := rfl\nend\n"})
        self.assertEqual([r[t] for t in ("t1", "t2", "t3", "t4", "t5")],
                         [{"X.f"}, set(), {"X.g"}, {"X.g"}, {"X.g"}])   # `open X in` covers t1 only

    def test_protected_private_and_export(self):
        r = lean_refs({"A": "namespace Y\nprotected def p : Nat := 0\nend Y\nopen Y\n"
                            "theorem t5 : p = 0 := rfl\ntheorem t6 : Y.p = 0 := rfl\n"
                            "private def h : Nat := 0\ntheorem ta : h = 0 := rfl\n"
                            "namespace Z\ndef e : Nat := 0\nend Z\nnamespace W\nexport Z (e)\nend W\n"
                            "theorem t7 : W.e = 0 := rfl\n",
                       "B": "theorem tb : h = 0 := rfl\n"})
        self.assertEqual((r["t5"], r["t6"]), (set(), {"Y.p"}))      # a protected name needs its qualifier
        self.assertEqual((r["ta"], r["tb"]), ({"h"}, set()))        # private stays in its file
        self.assertEqual(r["t7"], {"Z.e"})                          # the export alias is the original

    def test_locals_shadow_globals_and_anonymous_suffices_binds_nothing(self):
        r = lean_refs({"M": "def x : Nat := 0\ntheorem t8 (x : Nat) : x = x := rfl\n"
                            "theorem t9 : ∀ x : Nat, x = x := fun x => rfl\n"
                            "section\nvariable (x : Nat)\ntheorem t10 : x = x := rfl\nend\n"
                            "theorem t11 : x = 0 := rfl\n"
                            "def s : Prop := True\ntheorem t12 : s ∧ True := by\n  suffices s by exact ⟨this, trivial⟩\n"
                            "  exact trivial\ntheorem t13 : True := by\n  obtain ⟨s, hs⟩ : ∃ n : Nat, n = n := ⟨0, rfl⟩\n"
                            "  exact trivial\n"})
        self.assertEqual([r[t] for t in ("t8", "t9", "t10", "t11")], [set(), set(), set(), {"x"}])
        self.assertEqual((r["t12"], r["t13"]), ({"s"}, set()))

    def test_dot_notation(self):
        r = lean_refs({"M": "structure S where\n  n : Nat\ndef S.double (a : S) : Nat := 2 * a.n\n"
                            "theorem t14 (a : S) : a.double = 2 * a.n := rfl\n"
                            "def Foo.go : Nat := 0\ndef Bar.go : Nat := 0\ndef Baz.solo : Nat := 0\n"
                            "theorem t15 (h) : h.solo = h.go ∧ True := sorry\n"})
        self.assertEqual(r["t14"], {"S", "S.double"})               # the written binder type picks S.double
        self.assertEqual(r["t15"], {"Baz.solo"})                    # untyped: only a field with one owner

    def test_a_mathlib_name_shadows_a_project_namesake(self):
        r = lean_refs({"M": "def card_le : Nat := 0\nnamespace Finset\ntheorem t : card_le = card_le := rfl\n"
                            "end Finset\ntheorem u : card_le = 0 := rfl\n"}, mathlib=["Finset.card_le"])
        self.assertEqual((r["Finset.t"], r["u"]), (set(), {"card_le"}))


class IndexDeterminism(unittest.TestCase):
    def test_pmi_ties_ordered_by_token(self):
        """mathgraph-gno: equal PMI scores sort by token, not set/hash order."""
        from mathgraph.index import translation
        rows = [{"doc": "widget lemma", "tokens": ["zeta", "alpha", "mid"]}
                for _ in range(6)] + [{"doc": "other thing", "tokens": ["q"]}
                                      for _ in range(6)]
        toks = [t for t, _ in translation(rows)["widget"]]
        self.assertEqual(toks, sorted(toks))
        self.assertEqual(len(toks), 3)

    def test_precomputed_skel_df_matches_rescan(self):
        """mathgraph-431.11: the stored skeleton DF gives the rescan's IDF."""
        from mathgraph.structmatch import StructReranker, skel_df
        rows = [{"head": "theorem a (x : ℕ) : x + 0 = x"},
                {"head": "theorem b (s : Set α) : s ⊆ s ∪ t"},
                {"head": "lemma c (f : α → β) : f ∘ id = f"}]
        al = type("A", (), {"rows": rows, "skel_df": None})()
        old = StructReranker(al)._idf
        al.skel_df = skel_df(rows)
        self.assertEqual(StructReranker(al)._idf, old)


class CorruptMatchesLinearScan(unittest.TestCase):
    """mathgraph-ltq.5: `verify.corrupt` looks siblings and same-tail names up
    in prebuilt maps instead of scanning every name per call. The candidate
    lists must come out in the same order, so seeded draws are identical to
    the old linear scan."""

    @staticmethod
    def _old(rng, rows, name2id, gold, mode):
        if mode == "sibling":
            gid = name2id.get(gold)
            if gid is None:
                return None
            mod = rows[gid]["module"]
            sibs = [r["name"] for r in rows
                    if r["module"] == mod and r["name"] != gold]
            return rng.choice(sibs) if sibs else None
        tail = gold.split(".")[-1]
        alts = [n for n in name2id if n.endswith("." + tail) and n != gold]
        return rng.choice(alts) if alts else None

    def test_same_draws_as_linear_scan(self):
        import random
        from mathgraph.verify import corrupt
        gen = random.Random(7)
        segs = ["add", "mul", "comm", "zero", "one", "le", "lt"]
        rows = []
        for i in range(400):
            k = gen.randint(1, 3)
            name = ".".join(gen.choice(segs).capitalize() if j < k - 1
                            else gen.choice(segs) for j in range(k))
            rows.append({"name": name, "module": f"M{gen.randint(0, 5)}"})
        rows.append({"name": "add", "module": "M0"})       # dotless gold
        name2id = {r["name"]: i for i, r in enumerate(rows)}
        golds = [r["name"] for r in rows[::7]] + ["add", "Not.in.index"]
        for mode in ("sibling", "wrong_namespace"):
            a, b = random.Random(1), random.Random(1)
            for g in golds:
                self.assertEqual(corrupt(a, rows, name2id, g, mode),
                                 self._old(b, rows, name2id, g, mode),
                                 f"{mode} {g}")


_UNPICKLE_CALLS = []


def _unpickle_side_effect(*args):
    _UNPICKLE_CALLS.append(args)


class _Planted:
    """Pickles as a call to `_unpickle_side_effect` -- the shape of an
    `os.system` payload, without the payload."""
    def __reduce__(self):
        return (_unpickle_side_effect, ("ran",))


class RestrictedUnpickle(unittest.TestCase):
    """mathgraph-431.10: artifact pickles may not resolve globals."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        _UNPICKLE_CALLS.clear()

    def _write_index(self, obj):
        import gzip
        import pickle
        with gzip.open(os.path.join(self.dir.name, "index.pkl.gz"), "wb") as fh:
            pickle.dump(obj, fh, protocol=4)

    def test_index_refuses_global(self):
        import pickle
        from mathgraph.index import load
        self._write_index({"rows": [_Planted()]})
        with self.assertRaises(pickle.UnpicklingError):
            load(self.dir.name)
        self.assertEqual(_UNPICKLE_CALLS, [])

    def test_index_refuses_builtin_global(self):
        """Even `builtins` names are refused: eval/exec live there."""
        import pickle
        from mathgraph.index import load
        import gzip
        # GLOBAL builtins.eval, then REDUCE on ("1",)
        raw = b"\x80\x04cbuiltins\neval\n(V1\ntR."
        with gzip.open(os.path.join(self.dir.name, "index.pkl.gz"), "wb") as fh:
            fh.write(raw)
        with self.assertRaises(pickle.UnpicklingError):
            load(self.dir.name)

    def test_index_builtins_round_trip(self):
        from mathgraph.index import load
        art = {"rows": [{"name": "a", "tokens": ["x", "y"]}], "df": {"x": 1},
               "s": {1, 2}, "f": frozenset({3}), "t": (1.5, None, True),
               "b": b"\x00"}
        self._write_index(art)
        self.assertEqual(load(self.dir.name), art)



if __name__ == "__main__":
    unittest.main()
