"""mathgraph-2xr: the frontier forecaster's risk set, labels and models, on a tiny dated history."""

import collections
import os
import subprocess
import tempfile
import unittest

import numpy as np

from mathgraph import replay
from mathgraph.frontier import (Blueprint, History, add_scores, auroc, counts, dag_features, excluded,
                                fit_logistic, kill_test, lopo, month_ts, parse_nodes, risk_rows)
from mathgraph.replay import Repo

TEX = "blueprint/src/content.tex"
GRID = [(y, m) for y in (2022, 2023) for m in range(1, 13)]


def commit(d: str, files: dict, when: str, delete: tuple = ()) -> None:
    for path, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, path)), exist_ok=True)
        with open(os.path.join(d, path), "w", encoding="utf-8") as fh:
            fh.write(text)
    for path in delete:
        os.remove(os.path.join(d, path))
    env = {**os.environ, "GIT_COMMITTER_DATE": when + "T12:00:00Z", "GIT_AUTHOR_DATE": when + "T12:00:00Z"}
    git = ["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
           "-c", "core.hooksPath=/dev/null"]
    subprocess.run(git + ["add", "-A"], check=True, env=env)
    subprocess.run(git + ["commit", "-qm", when], check=True, env=env)


def node(label: str, tags: str = "", extra: str = "", uses: str = "") -> str:
    lean = "\\lean{%s}" % tags if tags else ""
    u = "\\uses{%s}" % uses if uses else ""
    return "\\begin{theorem}\\label{%s}%s%s%s Statement %s about sums.\\end{theorem}\n" % (
        label, lean, extra, u, label)


def tex(**tags) -> str:
    """Nodes a..e; `tags` overrides each node's \\lean (and a's \\leanok)."""
    return (node("a", tags.get("a", ""), "\\leanok" if tags.get("a") else "")
            + node("b", tags.get("b", ""), uses="a")
            + "\\begin{proof}\\uses{c} A long proof.\\end{proof}\n"
            + node("c", "", "\\mathlibok")
            + node("d", tags.get("d", ""))
            + node("e", tags.get("e", "")))


def history(d: str) -> None:
    subprocess.run(["git", "init", "-q", d], check=True)
    commit(d, {TEX: tex(), "P/X.lean": "theorem X.old : True := trivial\ntheorem Y.keep : True := trivial\n"},
           "2022-01-15")
    commit(d, {"P/A.lean": "namespace A\ntheorem foo : True := trivial\nend A\n"}, "2022-02-20")
    commit(d, {TEX: tex(a="A.foo", d="X.old")}, "2022-03-10")
    commit(d, {TEX: tex(a="A.foo", d="X.old", e="Z.keep"),
               "P/X.lean": "theorem X.old : True := trivial\ntheorem Z.keep : True := trivial\n"}, "2022-03-15")
    # moving a declaration between files in one commit is neither an entry nor an exit
    commit(d, {"P/X.lean": "theorem Z.keep : True := trivial\n", "P/X2.lean": "theorem X.old : True := trivial\n"},
           "2022-06-01")
    commit(d, {TEX: tex(a="A.foo", d="X.old", e="Z.keep", b="B.bar"),
               "P/B.lean": "theorem B.bar : True := trivial\n"}, "2022-11-20")
    commit(d, {"P/C.lean": "theorem C.unrelated : True := trivial\n"}, "2023-06-01")


class FrontierRiskSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        history(cls.tmp.name)
        cls.repo = Repo(cls.tmp.name)
        cls.hist = History(cls.repo)
        cls.rows, cls.strata = risk_rows("toy", cls.repo, cls.hist, Blueprint(cls.repo), {"Nat.add_comm"}, GRID)
        cls.by = {(r["label"], r["month"]): r for r in cls.rows}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_entries_and_exits(self):
        h = self.hist
        self.assertEqual([len(h.entries[n]) for n in ("X.old", "A.foo", "Z.keep", "B.bar")], [1, 1, 1, 1])
        self.assertEqual(set().union(*h.exits.values()), {"Y.keep"})     # the file move is not an exit
        self.assertEqual(set(self.repo.decls(h.commits[-1][0])), {k for k, v in h.entries.items()} - {"Y.keep"})

    def test_strata_and_labels(self):
        s = lambda lab, m: self.by[(lab, m)]["stratum"]   # noqa: E731
        self.assertEqual((s("a", "2022-02"), self.by[("a", "2022-02")]["y"]), ("at_risk", 1))
        self.assertEqual(self.by[("a", "2022-02")]["entry"]["name"], "A.foo")
        self.assertEqual(s("a", "2022-03"), "already_formalized")         # declared, not yet tagged
        self.assertNotIn(("a", "2022-04"), self.by)                       # tagged: out of scope
        self.assertEqual(s("c", "2022-02"), "mathlib")
        self.assertEqual(s("d", "2022-02"), "already_formalized")         # the tag-lag stratum
        self.assertTrue(self.by[("d", "2022-02")]["tagged_within_90d"])
        self.assertEqual(s("e", "2022-03"), "rename")                     # Y.keep -> Z.keep
        self.assertEqual(s("e", "2022-02"), "rename")
        b = {m: self.by[("b", m)]["y"] for m in ("2022-08", "2022-09", "2022-10", "2022-11")}
        self.assertEqual(b, {"2022-08": 0, "2022-09": 1, "2022-10": 1, "2022-11": 1})
        self.assertNotIn(("b", "2022-12"), self.by)

    def test_censoring_and_grid(self):
        months = sorted({r["month"] for r in self.rows})
        self.assertEqual(months[0], "2022-02")                            # nothing before the first commit
        self.assertEqual(months[-1], "2023-03")                           # 2023-03-01 + 90d <= 2023-06-01
        self.assertNotIn("2023-04", months)

    def test_features(self):
        r = self.by[("b", "2022-02")]
        self.assertEqual((r["f_dag"], r["unproven"]), (0.5, 1))           # a unproven; c (via the proof) mathlibok
        r = self.by[("b", "2022-04")]
        self.assertEqual((r["f_dag"], r["unproven"]), (1.0, 0))           # a leanok, c mathlibok
        self.assertAlmostEqual(self.by[("b", "2022-04")]["age"], 2.0, delta=0.1)

    def test_counts_and_gate(self):
        c = counts(self.rows, {"toy": self.strata})
        self.assertEqual(c["genuine_events"], 2)                          # a and b
        self.assertTrue(c["inconclusive"])
        self.assertEqual(c["at_risk"]["positive_rows"], 4)

    def test_scores_exclude_gold_name_matches(self):
        class Enc:
            def __call__(self, texts):
                V = np.array([[hash(w) % 7 == k for k in range(7)] for w in texts], float) + 1.0
                return V / np.linalg.norm(V, axis=1, keepdims=True)
        rows = [dict(r) for r in self.rows]
        add_scores(rows, {"toy": self.repo}, Enc(), None)
        r = next(r for r in rows if r["label"] == "b" and r["month"] == "2022-09")
        self.assertEqual(r["n_cand"], 3)                                  # X.old, Z.keep, A.foo
        self.assertTrue(-1 <= r["f_cos"] <= 1)


class FrontierUnits(unittest.TestCase):
    def test_parse_nodes_proof_uses_and_mathlibok(self):
        ns = {n["label"]: n for n in parse_nodes(tex())}
        self.assertEqual(ns["b"]["uses"], ["a", "c"])
        self.assertTrue(ns["c"]["mathlibok"])
        self.assertFalse(ns["a"]["mathlibok"])
        self.assertEqual(dag_features(ns["e"], ns), (1.0, 0))            # no parents: ready

    def test_excluded(self):
        m = excluded(["A.foo"], ["A.foo", "B.foo", "A.foo_bar", "C.x"])
        self.assertEqual(m.tolist(), [True, True, False, False])

    def test_auroc_matches_replay(self):
        rng = np.random.default_rng(0)
        s = rng.integers(0, 5, 200).astype(float)
        y = rng.random(200) < 0.3
        self.assertAlmostEqual(auroc(s, y), replay.auroc(s[y], s[~y]), places=10)
        self.assertIsNone(auroc(s, np.zeros(200, bool)))

    def test_fit_and_lopo(self):
        rng = np.random.default_rng(1)
        rows = []
        for p in "ABC":
            for i in range(300):
                x = rng.normal()
                rows.append({"project": p, "label": f"{p}{i}", "month": "2022-01", "f_cos": x,
                             "y": int(rng.random() < 1 / (1 + np.exp(-2 * x)))})
        X = np.c_[np.ones(len(rows)), [r["f_cos"] for r in rows]]
        w = fit_logistic(X, np.array([r["y"] for r in rows], float))
        self.assertGreater(w[1], 1.0)
        pred = lopo(rows, ["f_cos"], fe=True)
        self.assertFalse(np.isnan(pred).any())
        self.assertGreater(auroc(pred, [r["y"] for r in rows]), 0.75)

    def test_kill_rules(self):
        ev = lambda g, lo, c: {"gain": {"point": g, "project_boot": {"ci95": [lo, 0.1]}},   # noqa: E731
                               "models": {"cos_only": {"pooled_lopo_auroc": c}}}
        self.assertEqual(kill_test(ev(0.05, 0.01, 0.7), False)["verdict"], "SURVIVE")
        self.assertEqual(kill_test(ev(0.02, 0.01, 0.7), False)["verdict"], "KILL")
        self.assertEqual(kill_test(ev(0.05, 0.0, 0.7), False)["verdict"], "KILL")
        self.assertEqual(kill_test(ev(0.05, 0.01, 0.6), False)["verdict"], "KILL")
        self.assertEqual(kill_test(ev(0.05, 0.01, 0.7), True)["verdict"], "INCONCLUSIVE")

    def test_month_ts(self):
        self.assertEqual(month_ts(2022, 1), 1640995200)


if __name__ == "__main__":
    unittest.main()
