"""Host driver for the preregistered mathgraph-iixy K4-free domain."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import combinations
import json
from math import factorial
import os
from pathlib import Path
import platform
import re
import resource
import signal
import subprocess
import sys
import time

from replay import HERE, PRIOR, oracle, replay, require

ROOT = HERE.parents[2]
DATA = Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data"))
TEN = DATA / "wkg-27-ten"
NINE = DATA / "wkg-27-min" / "order9.g6"
PROTOCOL = ROOT / "sandbox-handoffs/mathgraph-iixy-prereg.md"
CLASSES = 2894632
MANIFEST = "8bbd843ebe8c3b74a2ab1dc333481101e21d35c4c7851cfb60167f99d6dd58d5"


def digest(path):
    with path.open("rb") as f:
        h = sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
        return h.hexdigest()


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def output(*cmd, **kwargs):
    return subprocess.check_output(cmd, **kwargs)


def distinct(raw, count):
    canonical = output("labelg", "-q", input=raw).split()
    require(len(canonical) == count == len(set(canonical)), "duplicate or missing classes")


# Bit s denotes a candidate neighborhood s of the tenth vertex.
NEIGHBORS = [sum(1 << s for s in range(512) if s >> i & 1) for i in range(9)]


def extensions(edges):
    bits = NEIGHBORS
    allowed = (1 << 512) - 1
    for a, b, c in combinations(range(9), 3):
        if (a, b) in edges and (a, c) in edges and (b, c) in edges:
            allowed &= ~(bits[a] & bits[b] & bits[c])
    return allowed.bit_count()


def coverage():
    require(digest(NINE) == "ce9c5d4d27c8e55de5f0c6348ec781a650382e16bdff26b6c3418fa00a9cfcf9",
            "order nine corpus")
    distinct(NINE.read_bytes(), 274668)
    props = output("countg", "-q", "-V", "--ak", NINE).decode().splitlines()
    labeled = expected = 0
    for i, (g, row) in enumerate(zip(NINE.read_text().split(), props, strict=True), 1):
        match = re.fullmatch(rf"Graph {i} : groupsize=(\d+); maxclique=(\d+)", row)
        aut, clique = map(int, match.groups())
        require(aut > 0 and factorial(9) % aut == 0, "group size")
        weight = factorial(9) // aut
        labeled += weight
        if clique <= 3:
            expected += weight * extensions(set(oracle.decode(g)[1]))
    require(labeled == 2**36, "order nine coverage")
    raw = b"".join((TEN / f"{s}.g6").read_bytes() for s in range(8))
    distinct(raw, CLASSES)
    groups = output("countg", "-q", "-1", "--a", input=raw).decode().splitlines()
    total = classes = 0
    for row in groups:
        aut, n = map(int, row.split())
        require(aut > 0 and factorial(10) % aut == 0, "group size")
        classes += n
        total += n * (factorial(10) // aut)
    require(classes == CLASSES and total == expected, "order ten coverage")
    return dict(classes=classes, labeled=total, labeled_by_extension=expected)


def usage():
    peak = max(resource.getrusage(k).ru_maxrss for k in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    rss = peak if sys.platform == "darwin" else peak * 1024
    require(rss < 1536 * 1024**2, "RSS exceeded")
    return rss


def shard(args):
    art, s = args
    start = time.monotonic()
    signal.alarm(3600)
    path = TEN / f"{s}.g6"
    result = dict(shard=s, input_sha256=digest(path))
    try:
        passes = []
        for exe in ("filter", "audit"):
            with path.open("rb") as f:
                p = subprocess.run([art / exe], stdin=f, capture_output=True, check=True)
            passes.append((p.stdout, p.stderr))
        require(passes[0] == passes[1], "T1 disagreement")
        todo, hist = passes[0]
        by_d = dict(row.split() for row in hist.decode().splitlines())
        result["by_d"] = {d: int(n) for d, n in by_d.items()}
        result["todo_sha256"] = sha256(todo).hexdigest()
        log, extra = art / f"{s}.log", art / f"{s}.extra"
        with log.open("xb") as out:
            subprocess.run([art / "score"], input=todo, stdout=out, check=True)
        result.update(replay(todo.decode().split(), log, extra))
        result.update(log_sha256=digest(log), extra_sha256=digest(extra), peak_rss_bytes=usage(),
                      verdict="FALSIFIED" if "gap" in result else "PASS")
    except Exception as exc:
        result.update(verdict="INCONCLUSIVE", error=repr(exc))
    finally:
        signal.alarm(0)
    result["elapsed_s"] = round(time.monotonic() - start, 3)
    save(art / f"{s}.json", result)
    print(s, result["verdict"], result.get("error", ""), flush=True)
    return result


def main():
    art = Path(os.environ["MATHGRAPH_ARTIFACT_DIR"]).resolve()
    art.mkdir(parents=True, exist_ok=True)
    require(not any(art.iterdir()), "fresh artifact directory required")
    require(digest(TEN / "SHA256SUMS") == MANIFEST, "manifest")
    for s, row in enumerate((TEN / "SHA256SUMS").read_text().splitlines()):
        require(row == f'{digest(TEN / f"{s}.g6")}  {s}.g6', "shard hash")
    files = [PROTOCOL, *HERE.glob("*.cpp"), *HERE.glob("*.py"), PRIOR / "verify.py",
             PRIOR / "test_min.py", PRIOR / "run.py"]
    result = dict(bead="mathgraph-iixy", domain="K4-free simple graphs on 10 vertices",
                  revision=output("git", "rev-parse", "HEAD").decode().strip(),
                  hashes={str(f.relative_to(ROOT)): digest(f) for f in files},
                  platform=platform.platform(), python=platform.python_version(),
                  compiler=output("clang++", "--version").decode().splitlines()[0],
                  nauty=output("geng", "--version", stderr=subprocess.STDOUT).decode().strip(), manifest_sha256=MANIFEST)
    save(art / "source.json", result)
    for exe in ("filter", "audit", "score"):
        subprocess.run(["clang++", "-std=c++17", "-O3", HERE / f"{exe}.cpp", "-o", art / exe],
                       check=True)
    signal.alarm(600)
    result["coverage"] = coverage()
    result["coverage"]["peak_rss_bytes"] = usage()
    signal.alarm(0)
    print(result["coverage"], flush=True)
    with ProcessPoolExecutor(max_workers=6) as pool:
        parts = list(pool.map(shard, [(art, s) for s in range(8)]))
    result["shards"] = parts
    for key in ("by_d", "counts", "statuses"):
        result[key] = sum((Counter(p.get(key, {})) for p in parts), Counter())
    hist, counts = result["by_d"], result["counts"]
    skipped = sum(hist[str(i)] for i in range(3))
    result["t1_graphs"] = skipped
    if any("gap" in p for p in parts):
        verdict = "FALSIFIED"
    elif (all(p["verdict"] == "PASS" for p in parts)
          and sum(hist.values()) == CLASSES == skipped + counts["scored_graphs"]
          and counts["cycles"] == counts["fan"] + counts["unfillable"] + counts["packed"]):
        verdict = "EXHAUSTIVE PASS"
    else:
        verdict = "INCONCLUSIVE"
    result["verdict"] = verdict
    save(art / "mathgraph-iixy.json", result)
    print(verdict, counts, flush=True)


if __name__ == "__main__":
    main()
