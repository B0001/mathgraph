"""Preregistered juw.6 cohort audit: per-commit first authored edges between existing statements."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import time

import networkx as nx

from ..graph import build_graph
from ..latex import read_project
from ..replay import Repo
from .publish_hypotheses import graph_from_json
from .temporal_voids import TIPS, pair

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.6-cohort-prereg.md"
PROTOCOL = "7310b07b288ddee037900f2d8de2fe0a24e463a564944ce069e8f0865b723c03"
BUDGET = 3600
MIN_PROJECT, MIN_TOTAL, MIN_PROJECTS = 10, 100, 4


def read_snapshot(texts, directory):
    """(graph over uniquely labeled statements, {label: declared lean names})."""
    paths = []
    for source, text in texts:
        target = directory / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        paths.append(str(target))
    parsed = read_project(paths)
    blocks = [b for b in parsed if b.kind != "proof" and b.label]
    counts = Counter(b.label for b in blocks)
    labeled = {label for label, n in counts.items() if n == 1}
    graph = graph_from_json(build_graph(parsed), {"uses"}).subgraph(labeled).copy()
    graph.add_nodes_from(sorted(labeled))
    tags = {b.label: list(b.declared_lean) for b in blocks if b.label in labeled}
    return graph, tags


def resolver(decls):
    """Full-name or unique-last-component membership in a snapshot's scanned declarations."""
    last = Counter(name.rsplit(".", 1)[-1] for name in decls)
    return lambda name: name in decls or last.get(name.rsplit(".", 1)[-1]) == 1


def first_edge_events(snapshots):
    """snapshots: [(commit, time, graph, tags)] in replay order -> event dicts (no Lean resolution)."""
    seen, events = set(), []
    previous = (None, None, nx.DiGraph(), {})
    for commit, when, graph, tags in snapshots:
        parent, _, origin, origin_tags = previous
        for a, b in graph.edges():
            key = pair(a, b)
            if key in seen:
                continue
            seen.add(key)
            if key[0] in origin and key[1] in origin:
                events.append({"commit": commit, "parent": parent, "time": when, "pair": list(key),
                               "lean_tagged": all(origin_tags.get(x) for x in key),
                               "candidates": origin.number_of_nodes() * (origin.number_of_nodes() - 1) // 2
                               - origin.to_undirected().number_of_edges()})
        previous = (commit, when, graph, tags)
    return events


def study(path, tip, deadline):
    repo = Repo(str(path))
    if repo.git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("shallow history cannot establish first appearance")
    timeline = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H",
                        tip, "--", "blueprint/src").decode().splitlines()
    snapshots, cache, previous_blobs = [], {}, None
    with TemporaryDirectory() as temporary:
        for line in timeline:
            if time.monotonic() >= deadline:
                raise TimeoutError("registered audit budget exhausted")
            when, commit = line.split()
            blobs = tuple(repo.blobs(commit, ".tex", ("blueprint/src",)))
            if blobs == previous_blobs:
                continue
            cache.update(repo.read(sorted({sha for sha, _ in blobs if sha not in cache})))
            graph, tags = read_snapshot([(source, cache[sha]) for sha, source in blobs],
                                        Path(temporary) / commit)
            snapshots.append((commit, int(when), graph, tags))
            previous_blobs = blobs
    tags_at = {commit: tags for commit, _, _, tags in snapshots}
    events = first_edge_events(snapshots)
    resolved = {}
    for event in events:
        if time.monotonic() >= deadline:
            raise TimeoutError("registered audit budget exhausted")
        parent = event["parent"]
        event["lean_resolved"] = False
        if event["lean_tagged"]:
            if parent not in resolved:
                resolved[parent] = resolver(repo.decls(parent))
            known = resolved[parent]
            event["lean_resolved"] = all(any(known(n) for n in tags_at[parent][x]) for x in event["pair"])
    per_commit = Counter(e["commit"] for e in events)
    summary = {
        "tip": tip, "replayed_commits": len(snapshots), "events": len(events),
        "lean_tagged": sum(e["lean_tagged"] for e in events),
        "lean_resolved": sum(e["lean_resolved"] for e in events),
        "event_commits": len(per_commit), "max_events_one_commit": max(per_commit.values(), default=0),
        "median_candidates": median(e["candidates"] for e in events) if events else None,
    }
    return summary, events


def sufficient(projects, key):
    counts = [p[key] for p in projects if p[key] >= MIN_PROJECT]
    return len(counts) >= MIN_PROJECTS and sum(counts) >= MIN_TOTAL


def histories(data):
    for name, tip in TIPS.items():
        clone = data / "r2/clones" / name
        yield name, clone if clone.exists() else data / "r2/bare" / f"{name}.git", tip  # bare: cloud staging drops .git
    census = json.loads((data / "r3/fresh-census.json").read_text())
    for row in census["walk"]:
        yield row["project"], data / "r3/fresh-clones" / row["project"].replace("/", "__"), row["head"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    deadline = time.monotonic() + BUDGET
    projects, errors, rows, order = {}, {}, [], []
    for name, path, tip in histories(args.data.resolve()):
        try:
            repo = Repo(str(path))
            if not any(True for _ in repo.blobs(tip, ".tex", ("blueprint/src",))):
                errors[name] = "skipped: no .tex under blueprint/src at pin"
                continue
            projects[name], events = study(path, tip, deadline)
            rows += [{"project": name, **e} for e in events]
            order.append(name)
            print(name, projects[name]["events"], projects[name]["lean_resolved"], flush=True)
        except (OSError, ValueError, CalledProcessError, TimeoutError) as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
    verdicts = {}
    for key in ("events", "lean_resolved"):
        stop = None
        for i in range(sum(n in TIPS for n in order), len(order) + 1):
            if sufficient([projects[n] for n in order[:i]], key):
                stop = i
                break
        verdicts[key] = {"verdict": "SUFFICIENT" if stop else "INSUFFICIENT",
                         "stopped_prefix": order[:stop] if stop else order}
    result = {"protocol_sha256": PROTOCOL, "projects": projects, "errors": errors, "cohort": verdicts}
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    with open(args.out.with_name("juw6-events.jsonl"), "w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    print(json.dumps(verdicts), flush=True)


if __name__ == "__main__":
    main()
