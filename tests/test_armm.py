import os
import shutil
import subprocess
import tempfile
import unittest

from mathgraph.armm import queries

TEX = r"""\begin{theorem}\label{t}\lean{%s}
Every finite group has order equal to the sum of its class sizes.
\end{theorem}
"""


class ArmM(unittest.TestCase):
    def test_history_latest_text_and_mathlib_only(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        g = lambda *a, env=None: subprocess.run(["git", "-C", d, *a], check=True,
                                                capture_output=True, env=env)
        g("init", "-q")
        for i, (name, extra) in enumerate([("Proj.foo", ""), ("Group.classEq", ""),
                                            ("Group.classEq", " Revised.")]):
            with open(os.path.join(d, "b.tex"), "w") as fh:
                fh.write(TEX.replace("sizes.", "sizes." + extra) % name)
            g("add", ".")
            g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", str(i),
              env={**os.environ, "GIT_COMMITTER_DATE": f"2024-01-0{i + 1}T00:00:00"})
        rs = queries(d, "p", {"Group.classEq"})
        self.assertEqual(len(rs), 1)                      # one per gold set
        self.assertEqual(rs[0]["targets"], ["Group.classEq"])
        self.assertTrue(rs[0]["text"].endswith("Revised"))  # latest blob wins


if __name__ == "__main__":
    unittest.main()
