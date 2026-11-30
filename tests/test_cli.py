"""CLI ergonomics: every failure is one line on stderr with a meaningful exit
code, never a traceback. Driven through `cli.main`, no corpus needed -- an
empty temp directory stands in for a data dir that was never set up."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from mathgraph import cli, setup_cmd
from mathgraph.verify import NONEXISTENT, REJECTED, VERIFIED

THEOREM = r"""
\begin{theorem}\label{thm:a}
A compact subset of a Hausdorff space is closed.
\end{theorem}
\begin{lemma}\label{lem:b}\uses{thm:a}
Every closed subset of a compact space is compact.
\end{lemma}
"""


def run(argv):
    """(exit code, stdout, stderr) of `mathgraph argv`."""
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        try:
            code = cli.main(argv)
        except SystemExit as x:            # argparse
            code = x.code
    return code, o.getvalue(), e.getvalue()


class CLITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.empty_data = os.path.join(self.dir, "no-data")
        self.tex = os.path.join(self.dir, "paper.tex")
        with open(self.tex, "w") as fh:
            fh.write(THEOREM)

    def tearDown(self):
        self.tmp.cleanup()

    def assertOneLineError(self, err):
        self.assertTrue(err.startswith("mathgraph: "), err)
        self.assertEqual(err.count("\n"), 1, err)
        self.assertNotIn("Traceback", err)


class MissingIndex(CLITest):
    def test_hint_is_a_command_argparse_accepts(self):
        code, _, err = run(["--data-dir", self.empty_data, "query", "x"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn(f"mathgraph --data-dir {self.empty_data} setup", err)
        self.assertNotIn("setup --data-dir", err)
        self.assertIn("--no-align", err)

    def test_suggested_order_parses(self):
        # what the hint says must get past argparse (exit 2 is the bug)
        with mock.patch.object(cli, "cmd_setup", return_value=0) as m:
            code, _, _ = run(["--data-dir", self.empty_data, "setup"])
        self.assertEqual(code, 0)
        self.assertEqual(m.call_args[0][0].data_dir, self.empty_data)

    def test_graph_without_corpus(self):
        code, _, err = run(["--data-dir", self.empty_data, "graph", self.tex])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn("--no-align", err)


class Graph(CLITest):
    def test_no_align_works_offline(self):
        out = os.path.join(self.dir, "g.json")
        code, stdout, err = run(["--data-dir", self.empty_data, "graph",
                                 self.tex, "--no-align", "--json", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        with open(out) as fh:
            self.assertEqual(len(json.load(fh)["nodes"]), 2)

    def test_missing_input_file(self):
        code, _, err = run(["graph", os.path.join(self.dir, "nope.tex"),
                            "--no-align"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn("nope.tex", err)

    def test_unwritable_json(self):
        bad = os.path.join(self.dir, "no", "such", "dir", "g.json")
        code, _, err = run(["graph", self.tex, "--no-align", "--json", bad])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn("g.json", err)

    def test_unwritable_dot_fails_before_index_load(self):
        bad = os.path.join(self.dir, "no", "g.dot")
        code, _, err = run(["--data-dir", self.empty_data, "graph", self.tex,
                            "--dot", bad])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertIn("g.dot", err)
        self.assertNotIn("missing index", err)

    def test_file_of_inputs_is_not_an_empty_success(self):
        main = os.path.join(self.dir, "main.tex")
        with open(main, "w") as fh:
            fh.write("\\input{chapter/one}\n\\input{chapter/two}\n")
        code, stdout, err = run(["graph", main, "--no-align"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn("\\input", err)
        self.assertEqual(stdout, "")

    def test_no_blocks_at_all(self):
        prose = os.path.join(self.dir, "prose.tex")
        with open(prose, "w") as fh:
            fh.write("Just some prose, no environments.\n")
        code, _, err = run(["graph", prose, "--no-align"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertIn("no theorem-like blocks", err)


class VerifyExitCodes(CLITest):
    def _verify(self, status):
        verdict = mock.Mock(status=status)
        verdict.to_json.return_value = {"status": status}
        with mock.patch.object(cli, "_aligner"), \
                mock.patch("mathgraph.verify.Verifier") as V:
            V.return_value.verify.return_value = verdict
            return run(["verify", "some statement", "Some.Decl"])

    def test_each_verdict_has_its_own_code(self):
        codes = {s: self._verify(s)[0]
                 for s in (VERIFIED, REJECTED, NONEXISTENT)}
        self.assertEqual(codes, {VERIFIED: cli.EXIT_OK,
                                 REJECTED: cli.EXIT_REJECTED,
                                 NONEXISTENT: cli.EXIT_NONEXISTENT})

    def test_missing_index_is_not_a_verdict(self):
        code, stdout, err = run(["--data-dir", self.empty_data, "verify",
                                 "s", "Some.Decl"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertEqual(stdout, "")
        self.assertOneLineError(err)

    def test_crash_is_not_a_verdict(self):
        with mock.patch.object(cli, "_aligner", side_effect=ValueError("boom")):
            code, _, err = run(["verify", "s", "Some.Decl"])
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertOneLineError(err)
        self.assertIn("ValueError: boom", err)

    def test_codes_are_distinct(self):
        codes = [cli.EXIT_OK, cli.EXIT_REJECTED, cli.EXIT_USAGE,
                 cli.EXIT_NONEXISTENT, cli.EXIT_ERROR]
        self.assertEqual(len(set(codes)), len(codes))


class SetupHint(CLITest):
    def test_closing_hint_puts_data_dir_first(self):
        args = mock.Mock(data_dir=self.empty_data)
        with mock.patch.object(setup_cmd, "clone_mathlib"), \
                mock.patch.object(setup_cmd, "clone_blueprints"), \
                mock.patch.object(setup_cmd, "build_all", return_value={}):
            code, stdout, _ = run_fn(setup_cmd.main, args)
        self.assertEqual(code, 0)
        hint = [l for l in stdout.splitlines() if l.startswith("try:")][0]
        self.assertIn(" --data-dir ", hint)
        self.assertLess(hint.index("--data-dir"), hint.index(" query "))


def run_fn(fn, *a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        code = fn(*a)
    return code, o.getvalue(), e.getvalue()


if __name__ == "__main__":
    unittest.main()
