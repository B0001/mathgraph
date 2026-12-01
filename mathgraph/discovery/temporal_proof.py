"""Preregistered juw.17 lexical proof-to-statement test on frozen mention-free rows."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Repo
from .temporal_audit import expected_ap, read_origin_blocks
from .temporal_cohort import histories
from .temporal_score import BUDGET, LAMBDA, PRIMARY, RATIO, ROOT, S, SEED, T
from .temporal_score import cluster_ci, delta, evaluate, mean_ap, permutation_null, replay

ID = "mathgraph-juw.17"
PINS = {
    f"sandbox-handoffs/{ID}-prereg.md": "391806bc71de46109f910f17236088e43860d20fa402339449948a220b1c6749",
    "results/juw6-events.jsonl": "be2454826a5efb41a664cb5d6307eecd1442552c368d878693a5945533901f43",
    "results/juw6-rows.jsonl": "2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc",
    "results/juw7-mentions.jsonl": "a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5",
    "results/mathgraph-juw.14-rows.jsonl": "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a",
}
CACHE = "emb/bge-small-statements.npz"
CACHE_SHA = "5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1"
SETS = {"MT": S + T, "MTP": S + T + ["proof_x", "has_proof"],
        "MTP-has_proof": S + T + ["proof_x"]}
TOKENS = re.compile(r"[A-Za-z]{2,}")


def tfidf(documents):
    counts = {key: Counter(token for token in TOKENS.findall(text.lower()) if token != "ref")
              for key, text in documents.items()}
    df = Counter(token for count in counts.values() for token in count)
    idf = {token: math.log((1 + len(documents)) / (1 + n)) + 1 for token, n in df.items()}
    vectors = {}
    for key, count in counts.items():
        weighted = {token: n * idf[token] for token, n in count.items()}
        norm = math.sqrt(sum(value ** 2 for value in weighted.values()))
        vectors[key] = {token: value / norm for token, value in weighted.items()}
    return vectors


def cosine(left, right):
    return sum((value * right.get(token, 0.0) for token, value in left.items()), 0.0)


def origin_features(rows, statements, blocks):
    proof_parts, proof_refs = defaultdict(list), defaultdict(set)
    for block in blocks:
        if block.kind == "proof" and block.proof_of in statements:
            proof_parts[block.proof_of].append(block.text)
            proof_refs[block.proof_of].update(block.refs)
    proofs = {label: " ".join(parts).strip() for label, parts in proof_parts.items()}
    documents = {("stmt", label): f"{block.title} {block.text}" for label, block in statements.items()}
    documents.update({("proof", label): text for label, text in proofs.items() if text})
    vectors = tfidf(documents)
    for row in rows:
        a, b = row["pair"]
        if (b in statements[a].refs or a in statements[b].refs
                or b in proof_refs[a] or a in proof_refs[b]):
            raise ValueError(f"frozen mention flag disagrees at {row['parent']} for {row['pair']}")
        row["has_proof"] = int(bool(proofs.get(a))) + int(bool(proofs.get(b)))
        row["proof_x"] = max(cosine(vectors.get(("proof", a), {}), vectors["stmt", b]),
                             cosine(vectors.get(("proof", b), {}), vectors["stmt", a]))


def jsonl(name):
    with (ROOT / "results" / name).open() as handle:
        return [json.loads(line) for line in handle]


def frozen_key(row):
    return row["cohort"], row["commit"], tuple(row["pair"])


def frozen_rows():
    flags = {frozen_key(row): row["mention"] for row in jsonl("juw7-mentions.jsonl")}
    rows = [row for row in jsonl("juw6-rows.jsonl")
            if row["cohort"] == "primary" and flags[frozen_key(row)] is False]
    if (len(rows), sum(row["label"] for row in rows), {row["project"] for row in rows}) != (
            1841, 144, set(PRIMARY)):
        raise ValueError("unexpected frozen cohort counts")
    return rows


def replay_features(rows, data, deadline, check_budget, tips):
    events = defaultdict(lambda: defaultdict(set))
    for row in jsonl("juw6-events.jsonl"):
        events[row["project"]][row["commit"]].add((row["parent"], tuple(row["pair"])))
    by_commit = defaultdict(list)
    for row in rows:
        by_commit[row["project"], row["commit"]].append(row)

    with TemporaryDirectory() as temporary:
        for project, path, tip in histories(data):
            if project not in PRIMARY:
                continue
            repo = Repo(str(path))
            tips[project] = tip
            seen_commits, seen_events = set(), set()
            for commit, parent, graph, statements, seen, new in replay(path, tip, deadline):
                if events[project].get(commit, set()) != {(parent, pair) for pair in new}:
                    raise ValueError(f"frozen event replay mismatch for {project} at {commit}")
                if new:
                    seen_events.add(commit)
                cohort = by_commit.get((project, commit))
                if cohort is None:
                    continue
                check_budget()
                for row in cohort:
                    pair = tuple(row["pair"])
                    if (row["parent"] != parent or any(label not in graph for label in pair)
                            or pair in seen or (pair in new) != bool(row["label"])):
                        raise ValueError(f"frozen row replay mismatch for {project} at {commit}: {pair}")
                blocks = read_origin_blocks(repo, parent, Path(temporary))
                origin_features(cohort, statements, blocks)
                seen_commits.add(commit)
            if missing := events[project].keys() - seen_events:
                raise ValueError(f"unreplayed frozen events for {project}: {sorted(missing)}")
            required = {commit for name, commit in by_commit if name == project}
            if not required <= seen_commits:
                raise ValueError(f"unreplayed row commits for {project}: {sorted(required - seen_commits)}")
    if set(tips) != set(PRIMARY):
        raise ValueError(f"missing primary histories: {sorted(set(PRIMARY) - set(tips))}")


def coverage(rows):
    total = len(rows)
    counts = Counter(row["has_proof"] for row in rows)
    covered = total - counts[0]
    return {"n": total, "covered": covered, "fraction": covered / total,
            "endpoint_counts": [counts[i] for i in range(3)]}


def contrast(aps, model):
    per_project = delta(aps, model, "MT", PRIMARY)
    return {"delta": float(np.mean(list(per_project.values()))), "per_project": per_project,
            "ci_95": cluster_ci(per_project.values())}


def run(data):
    start = time.monotonic()
    deadline = start + BUDGET

    def check_budget():
        if time.monotonic() >= deadline:
            raise TimeoutError("registered wall-time budget exhausted")

    result = {"verdict": "INCONCLUSIVE", "digests": {}, "project_tips": {},
              "parameters": {"seed": SEED, "ratio": RATIO, "lambda": LAMBDA,
                             "bootstrap_draws": 10000, "permutation_draws": 1000,
                             "wall_seconds": BUDGET, "memory_gib": 4, "cpus": 2}}
    try:
        result["source_revision"] = Repo(str(ROOT)).git("rev-parse", "HEAD").decode().strip()
        for name, path, expected in [
            *((name, ROOT / name, pin) for name, pin in PINS.items()),
            (CACHE, data / CACHE, CACHE_SHA),
        ]:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            result["digests"][name] = digest
            if digest != expected:
                raise ValueError(f"digest mismatch for {path}: expected {expected}, got {digest}")
        rows = frozen_rows()
        positives = sum(row["label"] for row in rows)
        result["counts"] = {"rows": len(rows), "positives": positives,
                            "controls": len(rows) - positives, "projects": len(PRIMARY)}
        replay_features(rows, data, deadline, check_budget, result["project_tips"])
        check_budget()
        result["positive_proof_coverage"] = coverage([row for row in rows if row["label"]])
        result["project_proof_coverage"] = {
            project: {name: coverage([row for row in rows if row["project"] == project
                                      and row["label"] == label])
                      for name, label in (("positives", 1), ("controls", 0))}
            for project in PRIMARY
        }
        if result["positive_proof_coverage"]["fraction"] < 0.40:
            result["reason"] = "fewer than 40% of positives have an endpoint with nonempty proof text"
        else:
            aps = evaluate(rows, PRIMARY, SETS, metric=expected_ap, sets=SETS)
            result["project_ap_star"] = {model: {p: mean_ap(aps[model][p]) for p in PRIMARY} for model in SETS}
            result["commits_scored"] = {p: len(aps["MT"][p]) for p in PRIMARY}
            result["MTP_vs_MT"] = primary = contrast(aps, "MTP")
            result["MTP_minus_has_proof_vs_MT"] = contrast(aps, "MTP-has_proof")
            null = permutation_null(rows, PRIMARY, metric=expected_ap, sets=SETS, pair=("MTP", "MT"),
                                    check_budget=check_budget)
            result["permutation_null"] = {
                "draws": len(null),
                "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
                "fraction_ge_observed": sum(value >= primary["delta"] for value in null) / len(null),
            }
            check_budget()
            result["verdict"] = "SURVIVE" if primary["delta"] >= 0.03 and primary["ci_95"][0] > 0 else "KILL"
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, MemoryError) as exc:
        result["reason"] = f"{type(exc).__name__}: {exc}"
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            result["git_stderr"] = exc.stderr.decode(errors="replace").strip()
    result["elapsed_seconds"] = time.monotonic() - start
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.data.resolve())
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["verdict"], result.get("reason", ""), flush=True)


if __name__ == "__main__":
    main()
