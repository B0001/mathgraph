"""Preregistered horizon tests beyond the event commit: juw.11 (--cohort lean) and juw.14 (--cohort text)."""
import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path
import random
from subprocess import CalledProcessError, check_output
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..replay import Encoder, Repo
from .temporal_audit import expected_ap, parse_mentions
from .temporal_cohort import histories
from .temporal_score import (
    BUDGET, MODELS, PRIMARY, ROOT, SEED, Origin, cluster_ci, evaluate,
    lean_features, lean_index, match, mean_ap, pair, permutation_null,
    replay, signature, snapshot,
)

PREREGS = {
    "lean": ("sandbox-handoffs/mathgraph-juw.11-prereg.md",
             "28b4c3c4f45c0bd93b30369a12fc2258da76e0f03378b911d959af136fc961e5"),
    "text": ("sandbox-handoffs/mathgraph-juw.14-prereg.md",
             "845e4822ad3105d9eb4dc1d4d3cbef6aeef15cca54e0e9d16e9a786dd9428712"),
}
TEXT_BUDGET = 5400
NO_LEAN = {"sig_jaccard": 0.0, "sig_xref": 0.0, "same_module": 0.0}
LEAN_PROJECTS = PRIMARY
CACHE = "emb/bge-small-statements.npz"
DIGESTS = {
    "results/juw6-events.jsonl": "be2454826a5efb41a664cb5d6307eecd1442552c368d878693a5945533901f43",
    "results/juw6-rows.jsonl": "2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc",
    "results/juw7-mentions.jsonl": "a47331739e1fe8043ddd9568cbcf40569a6ff8c2cd20a80fc7732aba9d73b0a5",
    CACHE: "5eb466b402bb248e4d9160c4a39a43a07ce9b59fb57eb69899699985182476a1",
    "r3/fresh-census.json": "8a855ed647be4ae16aa2c08a5ed018478dd40947735baa2b8debe57a6688fc34",
}
DAY = 86400
HORIZON = 180 * DAY


def check_deadline(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("registered wall-time budget exhausted")


def horizon_lag(origin, first, timeline):
    """Return (positive lag in seconds or None, eligible as a control)."""
    if first is None:
        return None, True
    if first <= origin:
        return None, False
    lag = timeline[first] - timeline[origin]
    return (lag if 0 <= lag <= HORIZON else None), lag > HORIZON


def replay_index(path, tip, repo, frozen, deadline, text=False):
    if not ((path / ".git").exists() or (path / "HEAD").is_file()):
        raise ValueError(f"missing Git metadata at {path}")
    if repo.git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("shallow history cannot establish first appearance")

    timeline = repo.git("log", "--first-parent", "--reverse", "--format=%ct %H", tip)
    log = [(int(when), commit) for when, commit in
           (line.split() for line in timeline.decode().splitlines())]
    times = [when for when, _ in log]
    positions = {commit: i for i, (_, commit) in enumerate(log)}
    if not log or log[-1][1] != tip:
        raise ValueError(f"pinned tip did not replay: {tip}")

    first, origins, checked = {}, set(), set()
    last = None
    for commit, parent, graph, _, _, new in replay(path, tip, deadline):
        last = commit
        events = frozen.get(commit, [])
        if (new != {tuple(e["pair"]) for e in events}
                or any(e["parent"] != parent or e["time"] != times[positions[commit]] for e in events)):
            raise ValueError(f"frozen events disagree with replay at {commit}")
        if events:
            checked.add(commit)
        if events and (text or any(e["lean_resolved"] for e in events)):
            origins.add(commit)
        if parent is not None:
            for a, b in graph.edges():
                first.setdefault(pair(a, b), positions[parent])
    if checked != set(frozen):
        raise ValueError("frozen event commits missing from replay")

    if last is None:
        raise ValueError("no blueprint snapshot replayed")

    # Replay yields the preceding graph. Read the tip to include edges from the
    # final changed snapshot, including edges introduced with a new endpoint.
    blobs = repo.blobs(tip, ".tex", ("blueprint/src",))
    texts = repo.read(sorted({sha for sha, _ in blobs}))
    with TemporaryDirectory() as directory:
        graph, _ = snapshot([(source, texts[sha]) for sha, source in blobs], Path(directory))
    # The last changed blueprint snapshot can precede the pinned tip.
    for a, b in graph.edges():
        first.setdefault(pair(a, b), positions[last])
    return first, origins, positions, times, [commit for _, commit in log]


def build_project(name, path, tip, frozen, rng, deadline, counts, text=False):
    repo = Repo(str(path))
    first, origins, positions, times, commits = replay_index(path, tip, repo, frozen, deadline, text)
    counts["primary_origins"] = len(origins)
    assigned = set()
    with TemporaryDirectory() as directory:
        for commit, parent, graph, blocks, seen, _ in replay(path, tip, deadline):
            if commit not in origins:
                continue
            index = positions[commit]
            if times[index] + HORIZON > times[-1]:
                counts["origins_past_tip"] += 1
                continue
            decls = repo.decls(parent)
            resolve = lean_index(decls)
            sigs = {n: s for n in graph if (s := signature(blocks[n], decls, resolve))}
            labeled, stmt, proof = parse_mentions(repo, parent, Path(directory))
            if labeled != set(graph):
                raise ValueError(f"mention parser disagrees with replay labels at {parent}")
            positives, controls = {}, []
            for a, b in combinations(sorted(graph if text else sigs), 2):
                key = a, b
                if key in seen or b in stmt[a] or a in stmt[b] or b in proof[a] or a in proof[b]:
                    continue
                lag, control = horizon_lag(index, first.get(key), times)
                if control:
                    controls.append(key)
                elif lag is not None and key not in assigned:
                    positives[key] = lag
            if not positives:
                continue
            # Order by the first linkage's replay position, then by pair.
            ordered = sorted(positives, key=lambda key: (first[key], key))
            assigned.update(ordered)
            counts["eligible_positives"] += len(ordered)
            origin = Origin(graph)
            picked, dropped = match(origin, ordered, controls, rng)
            counts["dropped_no_control"] += dropped
            for (a, b), label in picked:
                resolved = a in sigs and b in sigs
                if label:
                    lag = positives[a, b]
                    counts["positives"] += 1
                    counts["lean_resolved_positives"] = counts.get("lean_resolved_positives", 0) + resolved
                    counts["positives_0_30d" if lag <= 30 * DAY else "positives_30_180d"] += 1
                else:
                    counts["controls"] += 1
                yield {
                    "project": name, "commit": commit, "parent": parent, "pair": (a, b),
                    "label": label, "matched_lag_seconds": lag,
                    "first_link": commits[first[a, b]] if label else None,
                    "texts": [f"{blocks[x].title} {blocks[x].text}" for x in (a, b)],
                    **origin.features(a, b), **(lean_features(sigs[a], sigs[b]) if resolved else NO_LEAN),
                    **({"lean_resolved": resolved} if text else {}),
                }


def add_embeddings(rows, cache):
    encoder = Encoder(cache=str(cache))
    for row in rows:
        keys = [hashlib.sha1(t.encode()).hexdigest() for t in row.pop("texts")]
        for key in keys:
            if key not in encoder.vec:
                raise ValueError(f"embedding cache miss: {key}")
        a, b = (encoder.vec[key] for key in keys)
        row["text_cos"] = float(a @ b)


def summarize(aps):
    project_ap = {m: {p: mean_ap(commits) for p, commits in folds.items()}
                  for m, folds in aps.items()}
    deltas = {}
    for model in aps.keys() - {"M0"}:
        paired = {p: v - project_ap["M0"][p] for p, v in project_ap[model].items()
                  if v is not None and project_ap["M0"][p] is not None}
        deltas[model] = {
            "per_project": paired,
            "delta": float(np.mean(list(paired.values()))) if paired else None,
        }
    return {"project_ap_star": project_ap, "deltas_vs_M0": deltas,
            "origins_scored": {p: len(v) for p, v in aps["M0"].items()}}


def score(rows, result, deadline):
    aps = evaluate(rows, PRIMARY, tuple(MODELS), metric=expected_ap)
    result["main"] = summarize(aps)
    primary = result["main"]["deltas_vs_M0"]["M1"]
    primary["ci"] = cluster_ci(primary["per_project"].values())
    result["lag"] = {}
    for name, short in (("0_30d", True), ("30_180d", False)):
        mask = np.array([(r["matched_lag_seconds"] <= 30 * DAY) == short for r in rows])
        lag_aps = evaluate(rows, PRIMARY, ("M0", "M1"), metric=expected_ap, test_rows=mask)
        result["lag"][name] = summarize(lag_aps)
    null = permutation_null(rows, PRIMARY, metric=expected_ap,
                            check_budget=lambda: check_deadline(deadline))
    result["permutation_null"] = {
        "n": len(null),
        "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
        "p_ge_observed": sum(v >= primary["delta"] for v in null) / len(null),
    }
    check_deadline(deadline)
    return "SURVIVE" if primary["delta"] >= 0.05 and primary["ci"][0] > 0 else "KILL"


def evaluation_projects(rows, minimum=10):
    """juw.14: projects with >= minimum matched positives, fixed from labels before any fit."""
    counts = Counter(r["project"] for r in rows if r["label"])
    return [p for p in dict.fromkeys(r["project"] for r in rows) if counts[p] >= minimum]


def lean_projects(rows, minimum=10):
    counts = Counter(r["project"] for r in rows if r["label"] and r["lean_resolved"])
    return [p for p in LEAN_PROJECTS if counts[p] >= minimum]


def score_text(rows, projects, result, deadline):
    pair_aps = evaluate(rows, projects, ("M0", "MT"), metric=expected_ap)
    result["main"] = summarize(pair_aps)
    primary = result["main"]["deltas_vs_M0"]["MT"]
    primary["ci"] = cluster_ci(primary["per_project"].values())
    positives = Counter(r["project"] for r in rows if r["label"] and r["project"] in projects)
    largest = max(projects, key=lambda p: positives[p])
    primary["without_largest"] = {"project": largest, "delta": float(np.mean(
        [v for p, v in primary["per_project"].items() if p != largest]))}
    lean_rows = [r for r in rows if r["lean_resolved"] and r["project"] in LEAN_PROJECTS]
    lp = lean_projects(rows)
    result["lean_arm"] = {"projects": lp}
    if len(lp) >= 3:
        result["lean_arm"].update(summarize(evaluate(lean_rows, lp, ("M0", "ML", "M1"), metric=expected_ap)))
    check_deadline(deadline)
    result["lag"] = {}
    for name, short in (("0_30d", True), ("30_180d", False)):
        mask = np.array([r["label"] == 0 or (r["matched_lag_seconds"] <= 30 * DAY) == short for r in rows])
        result["lag"][name] = summarize(evaluate(rows, projects, ("M0", "MT"), metric=expected_ap, test_rows=mask))
    null = permutation_null(rows, projects, metric=expected_ap, pair=("MT", "M0"),
                            check_budget=lambda: check_deadline(deadline))
    result["permutation_null"] = {
        "n": len(null),
        "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
        "p_ge_observed": sum(v >= primary["delta"] for v in null) / len(null),
    }
    check_deadline(deadline)
    return "SURVIVE" if primary["delta"] >= 0.05 and primary["ci"][0] > 0 else "KILL"


def run(data, deadline, rows_out, cohort="lean"):
    text = cohort == "text"
    prereg = PREREGS[cohort]
    result = {
        "source_revision": check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "verdict": "INCONCLUSIVE", "digests": {}, "errors": {}, "counts": {}, "tips": {},
        "main": None, "lag": None, "permutation_null": None, "cohort": cohort, "prereg": prereg[0],
    }
    errors = result["errors"]
    for name, expected in {prereg[0]: prereg[1], **DIGESTS}.items():
        path = (ROOT if name == prereg[0] or name.startswith("results/") else data) / name
        try:
            observed = hashlib.sha256(path.read_bytes()).hexdigest()
            result["digests"][name] = observed
            if observed != expected:
                errors[name] = f"digest mismatch: expected {expected}, got {observed}"
        except OSError as exc:
            errors[name] = str(exc)
    if errors:
        return result

    frozen = defaultdict(lambda: defaultdict(list))
    for line in (ROOT / "results/juw6-events.jsonl").read_text().splitlines():
        event = json.loads(line)
        frozen[event["project"]][event["commit"]].append(event)
    names = [n for n, _, _ in histories(data) if n in frozen] if text else PRIMARY
    inputs = {name: (path, tip) for name, path, tip in histories(data) if name in names}
    rng, rows = random.Random(SEED), []
    for name in names:
        counts = result["counts"][name] = dict.fromkeys(
            ("primary_origins", "origins_past_tip", "eligible_positives", "dropped_no_control",
             "positives", "controls", "positives_0_30d", "positives_30_180d"), 0)
        try:
            path, tip = inputs[name]
            result["tips"][name] = tip
            project_rows = list(build_project(name, path, tip, frozen[name], rng, deadline, counts, text))
            rows.extend(project_rows)
            print(name, counts, flush=True)
        except (OSError, ValueError, CalledProcessError, TimeoutError, KeyError) as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
            print(name, errors[name], flush=True)

    try:
        check_deadline(deadline)
        add_embeddings(rows, data / CACHE)
        if rows_out is not None:
            with rows_out.open("w") as output:
                for row in rows:
                    output.write(json.dumps(row) + "\n")
            result["rows_sha256"] = hashlib.sha256(rows_out.read_bytes()).hexdigest()
        if text:
            projects = evaluation_projects(rows)
            result["evaluation_projects"] = projects
            result["scorable_positives"] = dict(Counter(r["project"] for r in rows if r["label"]))
            n = sum(result["scorable_positives"][p] for p in projects)
            result["coverage_met"] = n >= 150 and len(projects) >= 5
            if not errors and len(projects) >= 2:
                threshold_verdict = score_text(rows, projects, result, deadline)
                if result["coverage_met"]:
                    result["verdict"] = threshold_verdict
            return result
        counts = Counter(r["project"] for r in rows if r["label"])
        result["scorable_positives"] = {name: counts[name] for name in PRIMARY}
        result["coverage_met"] = sum(counts.values()) >= 100 and sum(n >= 10 for n in counts.values()) >= 4
        if not errors and all(counts[name] for name in PRIMARY):
            # Report descriptive metrics when all folds are defined, even
            # when the preregistered coverage gate fixes the verdict.
            threshold_verdict = score(rows, result, deadline)
            if result["coverage_met"]:
                result["verdict"] = threshold_verdict
    except (OSError, ValueError, TimeoutError, np.linalg.LinAlgError) as exc:
        errors["scoring"] = f"{type(exc).__name__}: {exc}"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rows-out", type=Path)
    parser.add_argument("--cohort", choices=PREREGS, default="lean",
                        help="lean: juw.11 (Lean-resolved, primary projects); text: juw.14 (all replayed projects)")
    args = parser.parse_args()
    if args.cohort == "text" and args.rows_out is None:
        args.rows_out = ROOT / "results/mathgraph-juw.14-rows.jsonl"
    budget = TEXT_BUDGET if args.cohort == "text" else BUDGET
    result = run(args.data, time.monotonic() + budget, args.rows_out, args.cohort)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(result["verdict"], flush=True)


if __name__ == "__main__":
    main()
