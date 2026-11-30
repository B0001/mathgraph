"""`mathgraph setup` -- fetch the corpora and build the indices locally.

Everything this tool needs is derived from public repositories, so nothing
large ships in the wheel. The bootstrap is deliberately resumable: each stage
checks for its own output and skips if present, because the mathlib clone is
the slow part and nobody should pay for it twice.

Disk: ~400 MB checkouts, ~120 MB indices. Time: a few minutes, dominated by
the clone.
"""

from __future__ import annotations

import hashlib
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


def inputs_hash(paths) -> str:
    """A digest of the files an index is built from, recorded in its meta.json.

    Order-insensitive within a file (the scans walk the filesystem, whose
    directory order is not promised to be stable) but sensitive to which file a
    line came from and to a file being absent: idx_full built while the PFR
    clone was unavailable must not look current once pfr.jsonl exists.
    """
    h = hashlib.sha256()
    for p in paths:
        h.update(os.path.basename(p).encode() + b"\0")
        if not os.path.exists(p):
            h.update(b"<missing>\0")
            continue
        with open(p, "rb") as fh:
            lines = sorted(hashlib.sha256(ln).digest() for ln in fh)
        h.update(len(lines).to_bytes(8, "big"))
        for d in lines:
            h.update(d)
    return h.hexdigest()


def _stamp_inputs(idx_dir: str, digest: str) -> None:
    p = os.path.join(idx_dir, "meta.json")
    with open(p, encoding="utf-8") as fh:
        meta = json.load(fh)
    meta["inputs_sha256"] = digest
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    os.replace(tmp, p)


def needs_build(idx_dir: str, truth_size: int,
                inputs: str | None = None) -> bool:
    """Is this index missing, or built against a different ground truth?

    `inputs`, when given, is the `inputs_hash` of the files the index would be
    built from now; an index whose recorded hash differs (or that has none) is
    stale. Without this, an idx_full built while the PFR clone was unavailable
    -- mathlib alone -- was never rebuilt once PFR arrived.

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
    if inputs is not None and meta.get("inputs_sha256") != inputs:
        return True           # built from different input files
    if not truth_size:
        return False          # laptop path: no ground truth to be stale against
    return meta.get("ground_truth_decls", 0) != truth_size


def _run(cmd, cwd=None, timeout=1800):
    """Never raises for a failed or hung command: callers check returncode.

    A timeout used to escape as TimeoutExpired, past the cleanup that would
    have removed the half-written checkout.
    """
    try:
        return subprocess.run(cmd, cwd=cwd, timeout=timeout,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True)
    except subprocess.TimeoutExpired as e:
        out = e.output or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        return subprocess.CompletedProcess(
            cmd, 124, out + f"\ntimed out after {timeout}s: {shlex.join(cmd)}")
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, f"{cmd[0]}: {e}")


def _log(msg):
    print(f"[mathgraph] {msg}", flush=True)


def _fresh_partial(dest: str) -> str:
    """The scratch directory a checkout is built in before being moved to
    `dest`. Existence of `dest` then means the checkout completed; an
    interrupted run leaves only the .partial, which the next run discards."""
    partial = dest + ".partial"
    shutil.rmtree(partial, ignore_errors=True)
    return partial


def _publish(partial: str, dest: str) -> None:
    # `dest` can only be a leftover from before checkouts were staged (the
    # caller has already decided it is incomplete), so it goes.
    if os.path.lexists(dest):
        shutil.rmtree(dest, ignore_errors=True)
    os.replace(partial, dest)


def clone_mathlib(root: str) -> str:
    dest = os.path.join(root, "mathlib4")
    if os.path.isdir(os.path.join(dest, "Mathlib")):
        _log("mathlib4 present, skipping clone")
        return dest
    _log("cloning mathlib4 (sparse, blobless -- a few minutes)")
    partial = _fresh_partial(dest)
    r = _run(["git", "clone", "--depth", "1", "--filter=blob:none",
              "--sparse", MATHLIB_URL, partial])
    if r.returncode:
        shutil.rmtree(partial, ignore_errors=True)
        raise SystemExit(f"clone failed:\n{r.stdout[-2000:]}")
    # This is the step that downloads the blobs, so the likeliest to fail.
    r = _run(["git", "sparse-checkout", "set", "Mathlib"], cwd=partial)
    if r.returncode:
        shutil.rmtree(partial, ignore_errors=True)
        raise SystemExit(f"sparse-checkout failed:\n{r.stdout[-2000:]}")
    _publish(partial, dest)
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
        partial = _fresh_partial(dest)
        r = _run(["git", "clone", "--depth", "1", url, partial], timeout=900)
        if r.returncode:
            _log(f"  skipped ({name} unavailable)")
            shutil.rmtree(partial, ignore_errors=True)
            continue
        _publish(partial, dest)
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
    elif os.path.exists(pfr_raw):
        os.unlink(pfr_raw)    # a scan of a checkout that is no longer there

    # The pairs are the exception, and the reason is calibration rather than
    # cost: every threshold in cli.py is fitted against these 439, so silently
    # regenerating them would invalidate every published number. The
    # declarations they are scored against are rebuilt like any other scan.
    pairs_path = os.path.join(art, "blueprint_pairs.jsonl")
    decls_path = os.path.join(art, "blueprint_decls.jsonl")
    _log("harvesting paper-prose/declaration pairs (PFR excluded)")
    roots = [os.path.join(bp_dir, d) for d in sorted(os.listdir(bp_dir))
             if os.path.isdir(os.path.join(bp_dir, d))
             and not d.endswith(".partial")]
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

    # Each index with the files it is built from. The hash of those files is
    # recorded beside the index, so an index built from a different set --
    # idx_full from mathlib alone because the PFR clone failed that run --
    # is rebuilt rather than trusted.
    plan = [
        ("idx_mathlib", [mathlib_raw],
         "mathlib only (absent-arm reference corpus)"),
        ("idx_full", [mathlib_raw, pfr_raw],
         "mathlib + PFR (present-arm reference corpus)"),
        ("idx_blueprint", [mathlib_raw, decls_path],
         "mathlib + blueprints (validation corpus)"),
    ]
    digests = {name: inputs_hash(parts) for name, parts, _ in plan}

    stale = [n for n, _, _ in plan
             if os.path.exists(os.path.join(art, n, "index.pkl.gz"))
             and needs_build(os.path.join(art, n), n_truth, digests[n])]
    if stale:
        _log(f"{', '.join(stale)}: built by an older builder, against a "
             f"different ground truth, or from different inputs -- rebuilding")

    for name, parts, what in plan:
        out = os.path.join(art, name)
        if not needs_build(out, n_truth, digests[name]):
            continue
        _log(f"building index: {what}")
        if len(parts) == 1:
            meta[name] = build(parts[0], out, truth=truth)
        else:
            combined = _combine(parts, os.path.join(art, f"_{name}.jsonl"))
            meta[name] = build(combined, out, truth=truth)
            os.unlink(combined)
        _stamp_inputs(out, digests[name])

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
