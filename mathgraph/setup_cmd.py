"""`mathgraph setup` -- fetch the corpora and build the indices locally.

Everything this tool needs is derived from public repositories, so nothing
large ships in the wheel. The bootstrap is deliberately resumable: each stage
checks for its own output and skips if present, because the mathlib clone is
the slow part and nobody should pay for it twice.

Disk: ~400 MB checkouts, ~120 MB indices. Time: a few minutes, dominated by
the clone.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import time

MATHLIB_URL = "https://github.com/leanprover-community/mathlib4.git"
# Blueprint projects: paper prose with author-written \lean{} annotations.
# PFR is held out as the evaluation set and cloned separately.
BLUEPRINTS = [
    "https://github.com/teorth/pfr.git",
    "https://github.com/fpvandoorn/carleson.git",
    "https://github.com/ImperialCollegeLondon/FLT.git",
    "https://github.com/teorth/equational_theories.git",
    "https://github.com/leanprover-community/con-nf.git",
    "https://github.com/YaelDillies/LeanAPAP.git",
]


def needs_build(idx_dir: str, truth_size: int) -> bool:
    """Is this index missing, or built against a different ground truth?

    Every stage of the bootstrap skips its own output if present, which is what
    makes it resumable and is also what used to make an index built before
    `mathgraph elaborate` stay unvalidated forever: nothing ever rebuilt it, so
    `setup` reported success over a corpus whose to_additive names had never
    been checked against anything.

    The index says which it is. `build` records `ground_truth_decls` -- 0 when
    it ran without an elaborated environment -- and `index_version`, and writes
    both beside the index, so this is a small read rather than a 4s
    deserialisation of 240k rows. The version covers the case ground truth
    cannot: an index built by older code against the same environment.

    Deliberately not mtime. The indices this was found on are *newer* than the
    elaborated dump they were never validated against, because what changed was
    the builder rather than the ground truth: the dump landed on 28 Jul and the
    code that consults it on 2 Aug. A file-time heuristic calls that fresh, and
    the first version of this function did.
    """
    from .index import INDEX_VERSION
    if not os.path.exists(os.path.join(idx_dir, "index.pkl.gz")):
        return True
    p = os.path.join(idx_dir, "meta.json")
    if not os.path.exists(p):
        return True           # predates the record, so predates the validation
    with open(p, encoding="utf-8") as fh:
        meta = json.load(fh)
    if meta.get("index_version", 1) != INDEX_VERSION:
        return True           # built by a builder that produced something else
    if not truth_size:
        return False          # laptop path: no ground truth to be stale against
    return meta.get("ground_truth_decls", 0) != truth_size


def _run(cmd, cwd=None, timeout=1800):
    return subprocess.run(cmd, cwd=cwd, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True)


def _log(msg):
    print(f"[mathgraph] {msg}", flush=True)


def clone_mathlib(root: str) -> str:
    dest = os.path.join(root, "mathlib4")
    if os.path.isdir(os.path.join(dest, "Mathlib")):
        _log("mathlib4 present, skipping clone")
        return dest
    _log("cloning mathlib4 (sparse, blobless -- a few minutes)")
    r = _run(["git", "clone", "--depth", "1", "--filter=blob:none",
              "--sparse", MATHLIB_URL, dest])
    if r.returncode:
        raise SystemExit(f"clone failed:\n{r.stdout[-2000:]}")
    r = _run(["git", "sparse-checkout", "set", "Mathlib"], cwd=dest)
    if r.returncode:
        raise SystemExit(f"sparse-checkout failed:\n{r.stdout[-2000:]}")
    return dest


def clone_blueprints(root: str) -> str:
    bp = os.path.join(root, "blueprints")
    os.makedirs(bp, exist_ok=True)
    for url in BLUEPRINTS:
        name = url.rsplit("/", 1)[-1][:-4]
        dest = os.path.join(bp, name)
        if os.path.isdir(dest):
            continue
        _log(f"cloning {name}")
        r = _run(["git", "clone", "--depth", "1", url, dest], timeout=900)
        if r.returncode:
            _log(f"  skipped ({name} unavailable)")
            shutil.rmtree(dest, ignore_errors=True)
    return bp


def build_all(root: str, bp_dir: str, mathlib_dir: str) -> dict:
    from .leanscan import write_index
    from .index import build, find_ground_truth
    from .harvest import harvest

    art = os.path.join(root, "artifacts")
    os.makedirs(art, exist_ok=True)
    meta = {}

    # The scans are not cached. Scanning all of mathlib is ~3s against a clone
    # that costs minutes, so skipping it buys nothing and costs the failure
    # this bootstrap keeps rediscovering: a scraper fix lands, the cached
    # .jsonl predates it, and every index built from it is quietly wrong.
    mathlib_raw = os.path.join(art, "mathlib.jsonl")
    _log("scanning mathlib declarations")
    n = write_index(os.path.join(mathlib_dir, "Mathlib"), mathlib_raw)
    _log(f"  {n} declarations")
    meta["mathlib_decls"] = n

    pfr_dir = os.path.join(bp_dir, "pfr")
    pfr_raw = os.path.join(art, "pfr.jsonl")
    if os.path.isdir(pfr_dir):
        _log("scanning PFR declarations (evaluation set)")
        write_index(os.path.join(pfr_dir, "PFR"), pfr_raw)

    # The pairs are the exception, and the reason is calibration rather than
    # cost: every threshold in cli.py is fitted against these 439, so silently
    # regenerating them would invalidate every published number. The
    # declarations they are scored against are rebuilt like any other scan.
    pairs_path = os.path.join(art, "blueprint_pairs.jsonl")
    decls_path = os.path.join(art, "blueprint_decls.jsonl")
    _log("harvesting paper-prose/declaration pairs (PFR excluded)")
    roots = [os.path.join(bp_dir, d) for d in sorted(os.listdir(bp_dir))
             if os.path.isdir(os.path.join(bp_dir, d))]
    pairs, decls = harvest(roots, exclude={"pfr"})
    if os.path.exists(pairs_path):
        _log(f"  pairs are pinned ({len(pairs)} harvested, keeping the file); "
             f"declarations rebuilt")
    else:
        with open(pairs_path, "w", encoding="utf-8") as fh:
            for p in pairs:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
        _log(f"  {len(pairs)} pairs")
    seen = set()
    with open(decls_path, "w", encoding="utf-8") as fh:
        for d in decls:
            if d["name"] in seen:
                continue
            seen.add(d["name"])
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    meta["blueprint_pairs"] = sum(1 for _ in open(pairs_path, encoding="utf-8"))

    def _combine(parts, out):
        with open(out, "w", encoding="utf-8") as fh:
            for p in parts:
                if os.path.exists(p):
                    fh.write(open(p, encoding="utf-8").read())
        return out

    # Present only if `mathgraph elaborate` has been run. Without it every
    # to_additive reconstruction is kept and marked `:unvalidated`; with it
    # the ~29% that name nothing are dropped.
    truth = find_ground_truth(art)
    n_truth = len(truth) if truth is not None else 0
    if truth is not None:
        _log(f"to_additive ground truth: {n_truth} elaborated declarations")
    else:
        _log("no elaborated corpus: to_additive names will be unvalidated")

    stale = [n for n in ("idx_mathlib", "idx_full", "idx_blueprint")
             if os.path.exists(os.path.join(art, n, "index.pkl.gz"))
             and needs_build(os.path.join(art, n), n_truth)]
    if stale:
        _log(f"{', '.join(stale)}: built by an older builder or against a "
             f"different ground truth -- rebuilding")

    idx_mathlib = os.path.join(art, "idx_mathlib")
    if needs_build(idx_mathlib, n_truth):
        _log("building index: mathlib only (absent-arm reference corpus)")
        meta["idx_mathlib"] = build(mathlib_raw, idx_mathlib, truth=truth)

    idx_full = os.path.join(art, "idx_full")
    if needs_build(idx_full, n_truth):
        _log("building index: mathlib + PFR (present-arm reference corpus)")
        combined = _combine([mathlib_raw, pfr_raw], os.path.join(art, "_full.jsonl"))
        meta["idx_full"] = build(combined, idx_full, truth=truth)
        os.unlink(combined)

    idx_bp = os.path.join(art, "idx_blueprint")
    if needs_build(idx_bp, n_truth):
        _log("building index: mathlib + blueprints (validation corpus)")
        combined = _combine([mathlib_raw, decls_path], os.path.join(art, "_bp.jsonl"))
        meta["idx_blueprint"] = build(combined, idx_bp, truth=truth)
        os.unlink(combined)

    return meta


def main(args) -> int:
    root = os.path.abspath(args.data_dir)
    os.makedirs(root, exist_ok=True)
    t0 = time.time()
    mathlib_dir = clone_mathlib(root)
    bp_dir = clone_blueprints(root)
    meta = build_all(root, bp_dir, mathlib_dir)
    cfg = {"data_dir": root, "artifacts": os.path.join(root, "artifacts")}
    with open(os.path.join(root, "mathgraph.json"), "w") as fh:
        json.dump(cfg, fh, indent=2)
    _log(f"done in {time.time() - t0:.0f}s")
    print(json.dumps(meta, indent=2))
    print(f"\nartifacts: {cfg['artifacts']}")
    print("try:  mathgraph --data-dir %s query \"a compact subset of a "
          "Hausdorff space is closed\"" % shlex.quote(root))
    return 0
