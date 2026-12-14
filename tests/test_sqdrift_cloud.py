"""Exercise partial provisioning without connecting to Docker Cloud."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("failure", ["", "create", "worker"])
def test_create_timeout(tmp_path, failure):
    scripts = tmp_path / "experiments"
    scripts.mkdir()
    launcher = scripts / "sqdrift-cloud.sh"
    shutil.copy(Path(__file__).parents[1] / "experiments" / launcher.name, launcher)
    for name in ("falsify_sqdrift_krylov.py", "sqdrift_sparse.py"):
        (scripts / name).touch()
    fake = tmp_path / "sbx"
    fake.write_text("""#!/bin/bash
set -eu
[[ $1 == --cloud && $2 == --no-input ]]
shift 2
echo "$1" >> calls
case $1 in
  ls) if [[ -f active ]]; then cat active; fi ;;
  create) echo "$3" > active; echo sbx_test123; exit 124 ;;
  exec) [[ $2 == sbx_test123 ]]
        if [[ $3 == python ]]; then [[ $FAIL != create ]]; else [[ $FAIL != worker ]]; fi ;;
  cp) if [[ $2 == sbx_test123:* ]]; then cp -f fixture "$3"; else [[ $3 == sbx_test123:* ]]; fi ;;
  rm) [[ $2 == --force && $3 == sbx_test123 ]]; rm -f active ;;
  *) exit 2 ;;
esac
""")
    fake.chmod(0o700)
    cases = [
        {"model": model, "n": n, "N": depth, "channels": [0] * 5, "energies": [0] * 3}
        for model in ("Heisenberg", "TFIM")
        for n in range(10, 15)
        for depth in (8, 32, 128)
    ]
    (tmp_path / "fixture").write_text(json.dumps({"cases": cases}))
    output = tmp_path / "results" / "sqdrift_krylov_10_14.json"
    output.parent.mkdir()
    output.write_text("old")
    result = subprocess.run(
        ["bash", str(launcher), "--run"],
        env={**os.environ, "SBX_BIN": str(fake), "FAIL": failure},
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    calls = (tmp_path / "calls").read_text().splitlines()
    assert calls.count("create") == 1
    assert calls[-2:] == ["rm", "ls"]
    assert not (tmp_path / "active").exists()
    if failure:
        assert result.returncode == (124 if failure == "create" else 1)
        assert "Failed during" in result.stdout
        assert output.read_text() == "old"
    else:
        assert result.returncode == 0
        assert json.loads(output.read_text())["cases"] == cases
