import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import networkx as nx

from mathgraph import cli
from mathgraph.discovery.publish_hypotheses import graph_from_json, load_graph, main, publish_hypotheses
from mathgraph.graph import build_graph
from mathgraph.latex import parse

ROOT = Path(__file__).resolve().parent.parent

# a small blueprint: one \ref (not a \uses), proofs carrying \uses
TEX = r"""
\begin{definition}[A]\label{def:a}
The a.
\end{definition}
\begin{definition}[B]\label{def:b}\uses{def:a}
The b.
\end{definition}
\begin{lemma}[C]\label{lem:c}\uses{def:a}
The c.
\end{lemma}
\begin{lemma}[D]\label{lem:d}
The d, see Definition \ref{def:b}.
\end{lemma}
\begin{proof}\uses{lem:c}
Proof.
\end{proof}
\begin{theorem}[E]\label{thm:e}
The e.
\end{theorem}
\begin{proof}\uses{lem:d, def:b}
Proof.
\end{proof}
\begin{lemma}[Lonely]\label{lem:lonely}
Nothing uses it.
\end{lemma}
"""


class GraphJsonLoader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tex = Path(self.tmp.name) / 'bp.tex'
        tex.write_text(TEX, encoding='utf-8')
        self.json = str(Path(self.tmp.name) / 'g.json')
        # the real CLI, offline, exactly as a user would produce the file
        with open(os.devnull, 'w') as null:
            old, sys.stdout = sys.stdout, null
            try:
                rc = cli.main(['graph', '--no-align', '--json', self.json, str(tex)])
            finally:
                sys.stdout = old
        self.assertEqual(rc, 0)

    def test_uses_only_graph_is_prerequisite_oriented_and_collapsed(self):
        G = load_graph(self.json, sources={'uses'})
        self.assertEqual(set(G.edges()), {
            ('def:a', 'def:b'), ('def:a', 'lem:c'),
            ('lem:c', 'lem:d'),                      # proof's \uses -> its statement
            ('lem:d', 'thm:e'), ('def:b', 'thm:e'),
        })
        self.assertNotIn('lem:lonely', G)            # isolated statements dropped
        self.assertTrue(nx.is_directed_acyclic_graph(G))

    def test_all_sources_adds_refs(self):
        G = load_graph(self.json)
        self.assertIn(('def:b', 'lem:d'), G.edges())     # the \ref
        self.assertNotIn(('def:b', 'lem:d'), load_graph(self.json, sources={'uses'}).edges())

    def test_same_graph_as_build_graph(self):
        g = build_graph(parse(TEX))
        self.assertEqual(set(graph_from_json(g, {'uses'}).edges()),
                         set(load_graph(self.json, {'uses'}).edges()))

    def test_publish_on_graph_json(self):
        out = Path(self.tmp.name) / 'hyp.json'
        records = publish_hypotheses(graph_path=self.json, out_path=str(out), top_k=20,
                                     sources={'uses'})
        loaded = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(len(loaded), len(records))
        self.assertGreater(len(records), 0)
        G = load_graph(self.json, sources={'uses'})
        for rec in loaded:
            for key in ('source_node', 'target_node', 'hypothesis_type', 'confidence', 'metadata'):
                self.assertIn(key, rec)
            self.assertIn(rec['source_node'], G)

    def test_cli(self):
        out = Path(self.tmp.name) / 'cli.json'
        with open(os.devnull, 'w') as null:
            old, sys.stdout = sys.stdout, null
            try:
                rc = main([self.json, '--uses-only', '--out', str(out), '--top-k', '10'])
            finally:
                sys.stdout = old
        self.assertEqual(rc, 0)
        self.assertLessEqual(len(json.loads(out.read_text(encoding='utf-8'))), 10)

    def test_rejects_non_graph_json(self):
        bad = Path(self.tmp.name) / 'edges.json'
        bad.write_text(json.dumps([['a', 'b']]), encoding='utf-8')
        with self.assertRaises(ValueError):
            load_graph(str(bad))
        with open(os.devnull, 'w') as null:
            old, sys.stderr = sys.stderr, null
            try:
                self.assertEqual(main([str(bad), '--out', str(Path(self.tmp.name) / 'x.json')]), 2)
            finally:
                sys.stderr = old


class NoTestsImport(unittest.TestCase):
    def test_discovery_imports_nothing_from_tests(self):
        # run outside the checkout's root so `tests` is not importable by accident
        code = ("import sys, mathgraph.discovery, mathgraph.discovery.publish_hypotheses; "
                "bad = sorted(m for m in sys.modules if m == 'tests' or m.startswith('tests.')); "
                "print(bad); sys.exit(1 if bad else 0)")
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, PYTHONPATH=str(ROOT))
            r = subprocess.run([sys.executable, '-c', code], cwd=d, env=env,
                               capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for p in (ROOT / 'mathgraph' / 'discovery').glob('*.py'):
            src = p.read_text(encoding='utf-8')
            for bad in ('from tests', 'import tests', 'sys.path'):
                self.assertNotIn(bad, src, p.name)

if __name__ == '__main__':
    unittest.main()
