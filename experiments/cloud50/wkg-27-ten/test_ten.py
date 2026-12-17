"""Controls for mathgraph-iixy. Use the pinned ab9z SciPy environment."""
from itertools import combinations
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ten
from replay import check, replay
sys.path.pop(0)

# First graph and cycle from the seed-11 pilot.
GRAPH = "I?rfFM}~_"


def test_extensions():
    assert ten.extensions(set()) == 512
    assert ten.extensions({(0, 1), (0, 2), (1, 2)}) == 448
    assert ten.extensions(set(combinations(range(9), 2))) == 46


def test_controls(tmp_path):
    raw = (GRAPH + "\n").encode()
    for exe in ("filter", "audit", "score"):
        path = tmp_path / exe
        subprocess.run(["clang++", "-O2", "-std=c++17", ten.HERE / f"{exe}.cpp", "-o", path],
                       check=True)
        if exe != "score":
            p = subprocess.run([path], input=b"I????????\n" + raw, capture_output=True, check=True)
            assert p.stdout == raw and p.stderr == b"0 1\n3 1\n"
            continue
        data = subprocess.check_output([path], input=raw).decode()
    log = tmp_path / "log"
    log.write_text(data)
    counts = replay([GRAPH], log, tmp_path / "extra")["counts"]
    assert counts["packed"] and counts["fan"]
    header, case, tail = data.split("\n", 2)
    # Force the exact ab9z route on one case, and replay its supports too.
    log.write_text(f"{header}\n{case.split()[0]} ?\n{tail}")
    result = replay([GRAPH], log, tmp_path / "fallback")
    assert result["counts"].pop("fallback") == 1 and counts == result["counts"]
    for i, bad in enumerate(("0", "1", case.split()[0], "1298 2 2 256 1536", "1298 2 16 256 1536")):
        log.write_text(f"{header}\n{bad}\n{tail}")
        with pytest.raises(ValueError):
            replay([GRAPH], log, tmp_path / str(i))


def test_orthogonality():
    # The tetrahedron boundary generates the kernel. A singleton is odd on
    # the proposed fill, yet cannot be a coboundary.
    with pytest.raises(ValueError, match="odd coboundary"):
        check(7, [1, 2, 4], 7, 3, [1, 2, 4, 7], [15], [])
