import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("pre", Path(__file__).with_name("run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class Pre(unittest.TestCase):
    @unittest.skipUnless(run.t98.geng_path() and run.n12.TARBALL.exists(), "geng or nauty tarball missing")
    def test_build_and_validate_small(self):
        with tempfile.TemporaryDirectory() as d:
            cli = lambda *a: subprocess.run([sys.executable, run.__file__, *a, "--bins", d, "--out", f"{d}/r.json"],
                                            check=True, env=os.environ | {"MATHGRAPH_ARTIFACT_DIR": d})
            cli("build")
            cli("validate", "--max-n", "7", "--procs", "2")
            r = json.loads(Path(f"{d}/r.json").read_text())
            self.assertTrue(r["verdict"].startswith("PASS"), r)


if __name__ == "__main__":
    unittest.main()
