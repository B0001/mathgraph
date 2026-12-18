"""Check the ehq report against first-parent trees, retained Lean dumps and cluster counts."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory

import numpy as np

from ..replay import Repo
from .lean_certified import is_aux
from .temporal_elab import (EHQ_DIGESTS, EHQ_PREREG, EHQ_PROJECTS, EHQ_PROTOCOL,
                            PROJECTS, ROOT, default_ehq_uses_dir, history, key, map_name)
from .temporal_score import lean_index, signature, snapshot


def check_references(repo, commit, records, row, checks):
    """Walk out from mapped declarations and invert the mapping to count non-edges."""
    blobs = repo.blobs(commit, ".tex", ("blueprint/src",))
    texts = repo.read(sorted({sha for sha, _ in blobs}))
    with TemporaryDirectory() as tmp:
        graph, blocks = snapshot([(src, texts[sha]) for sha, src in blobs], Path(tmp))
    decls = repo.decls(commit)
    resolve = lean_index(decls)
    dump = {n: r for n, r in records.items() if not is_aux(n)}
    by_last, labels, mapped = defaultdict(list), defaultdict(set), defaultdict(set)
    for name in dump:
        by_last[name.rsplit(".", 1)[-1]].append(name)
    resolved = 0
    for label in graph:
        sig = signature(blocks[label], decls, resolve)
        if sig:
            resolved += 1
            for name in sig[0]:
                target, _ = map_name(name, dump, by_last)
                if target:
                    labels[target].add(label)
                    mapped[label].add(target)
    assert (resolved, len(mapped)) == (row["resolved_statements"], row["mapped_statements"])
    pairs = set()
    for b, roots in mapped.items():
        pending, seen = list(roots), set()
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            for dep in records[name]["uses"]:
                if dep not in records:
                    checks["unrecorded_from_mapped"] += 1
                elif is_aux(dep):
                    pending.append(dep)
                else:
                    for a in labels.get(dep, ()):
                        if roots.isdisjoint(mapped[a]) and not graph.has_edge(a, b):
                            pairs.add((a, b))
    assert len(pairs) == row["referenced_total"]
    checks["references"] += len(pairs)
    return pairs


def check_intervals(rows, report):
    """Independent vectorized bootstrap from the four integers for each parent."""
    fields = ("referenced_positives", "matched_referenced", "control_positives", "matched_controls")
    counts = np.array([[row[k] for k in fields] for row in rows if row["matched_referenced"]])
    assert len(counts) == report["clusters"]
    assert counts.sum(axis=0).tolist() == [report[k] for k in fields]
    assert report["bootstrap_seed"] == 0 and report["bootstrap_resamples"] == 10000
    indices = random.Random(0).choices(range(len(counts)), k=10000 * len(counts))
    draws = counts[np.array(indices).reshape(10000, -1)].sum(axis=1)
    yr, nr, yc, nc = np.vstack((counts.sum(axis=0), draws)).T
    with np.errstate(divide="ignore", invalid="ignore"):
        ratios = (yr * nc) / (yc * nr)
    assert math.isclose(ratios[0], float(report["enrichment_ratio"]))
    draws = ratios[1:]
    assert np.isnan(draws).sum() == report["nan_draws"]
    assert np.isinf(draws).sum() == report["inf_draws"]
    # At 10,000 draws the linear percentile ranks are 249.975 and 9749.025.
    ranks = ((249, .975, 0), (9749, .025, math.inf))
    for (rank, frac, fill), expected in zip(ranks, report["ci95"], strict=True):
        ordered = np.sort(np.where(np.isnan(draws), fill, draws))
        assert math.isclose((1 - frac) * ordered[rank] + frac * ordered[rank + 1], float(expected))


def verify(data, uses_dir, result):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    assert not result["errors"] and all(result["gates"].values())
    assert sha256(EHQ_PREREG.read_bytes()).hexdigest() == result["protocol_sha256"] == EHQ_PROTOCOL
    assert result["data_snapshot"]["tips"] == {p: PROJECTS[p][1] for p in EHQ_PROJECTS}
    assert result["data_snapshot"]["digests"] == EHQ_DIGESTS
    for name, digest in EHQ_DIGESTS.items():
        path = (ROOT if name.startswith("results/") else data) / name
        assert sha256(path.read_bytes()).hexdigest() == digest, name
    coverage = result["coverage"]
    builds = coverage["parent_builds"]
    excluded = coverage["excluded_parents"]
    juw = json.loads((ROOT / "results/mathgraph-juw.28.json").read_text())["builds"]
    evidence = []
    checks = Counter()
    witnesses = result["sorry_audit"]["sorry_positive_witnesses"] + result["sample_anticipated_positives"]
    for project, tip in sorted(result["data_snapshot"]["tips"].items()):
        repo = Repo(str(history(data, project)))
        log = repo.git("rev-list", "--timestamp", "--reverse", "--first-parent", tip).decode().splitlines()
        times = {c: int(t) for t, c in (line.split() for line in log)}
        # Check the scorer's path-limited history against the actual tree at every commit.
        paths = "".join(f"{c}:blueprint/src\n" for c in times).encode()
        trees = repo.git("cat-file", "--batch-check=%(objectname)", stdin=paths).decode().splitlines()
        changes = set(repo.git("rev-list", "--first-parent", tip, "--", "blueprint/src").decode().split())
        prev = None
        rows = []
        for commit, tree in zip(times, trees, strict=True):
            current = None if tree.endswith(" missing") else tree
            assert current == prev or commit in changes, (project, commit)
            prev = current
            checks["commits"] += 1
            k = f"{project}@{commit}"
            if k not in juw or times[tip] - times[commit] < 180 * 86400:
                continue
            if juw[k]["status"] != "OK":
                assert any(e["project"] == project and e["parent"] == commit for e in excluded)
                checks["excluded"] += 1
                continue
            row = builds[k]
            assert row["status"] == "OK" and row["wall_seconds"] <= 1200
            dump = uses_dir / key(project) / f"{commit}-uses.jsonl"
            assert sha256(dump.read_bytes()).hexdigest() == row["sha256"]
            records = {r["name"]: r for r in map(json.loads, dump.read_text().splitlines())}
            assert len(records) == row["declarations"]
            pairs = check_references(repo, commit, records, row, checks)
            for r in records.values():
                if r["value_has_sorry"] or r["type_has_sorry"]:
                    assert "sorryAx" in r["axioms"]
                for dep in r["uses"]:
                    if dep in records:
                        assert set(records[dep]["axioms"]).issubset(r["axioms"])
                        checks["in_dump_uses"] += 1
                    else:
                        checks["unrecorded_targets"] += 1
            for w in witnesses:
                if (w["project"], w["parent"]) != (project, commit):
                    continue
                assert (w["a"], w["b"]) in pairs
                path = w["lean_path"]
                assert len(path) >= 2 and (path[0], path[-1]) == (w["using_decl"], w["used_decl"])
                assert all(b in records[a]["uses"] for a, b in zip(path, path[1:]))
                axioms = set().union(*(records[n]["axioms"] for n in path))
                assert ("sorryAx" in axioms) == (w.get("status") == "uses_sorry")
                checks["paths"] += 1
            checks["declarations"] += len(records)
            rows.append(row)
        check_intervals(rows, result["per_project"][project])
        evidence.extend(rows)

    assert len(evidence) == len(builds) == 58 and checks["excluded"] == len(excluded) == 6
    assert checks["unrecorded_from_mapped"] == 0
    assert checks["references"] == result["pooled"]["referenced_total"]
    assert checks["paths"] == len(witnesses)
    mapped = sum(r["mapped_statements"] for r in evidence)
    total = sum(r["resolved_statements"] for r in evidence) + sum(e["resolved_endpoints"] for e in excluded)
    assert mapped / total == coverage["endpoint_coverage"] >= .8
    assert (mapped, total) == (coverage["mapped_statement_endpoints"], coverage["resolved_statement_endpoints"])
    assert sum(r["wall_seconds"] for r in evidence) == result["bounds"]["total_build_seconds"] <= 43200
    assert result["bounds"]["scoring_wall_seconds"] <= 3600
    assert result["bounds"]["peak_rss_bytes"] <= 16 * 2**30
    check_intervals(evidence, result["pooled"])
    assert result["pooled"]["referenced_positives"] >= 20
    assert sum(float(p["ci95"][0]) > 1.5 for p in result["per_project"].values()) >= 2
    assert result["verdict"] == "PASS"
    print(f"Verified {len(evidence)} parents, {mapped}/{total} endpoints, PASS", dict(checks))


def stable_fields(report):
    return {**report, "source_revision": None,
            "bounds": {**report["bounds"], "scoring_wall_seconds": None, "peak_rss_bytes": None}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="also compare a fresh score using the same dumps")
    args = parser.parse_args()
    saved = json.loads((ROOT / "results/mathgraph-ehq.json").read_text())
    if args.replay:
        replay = json.loads(args.replay.read_text())
        if stable_fields(saved) != stable_fields(replay):
            raise SystemExit("Replay differs from the committed evidence")
    verify(Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")), default_ehq_uses_dir(), saved)
