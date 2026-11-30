"""Freeze the benchmark so it can be used without cloning anything.

Emits:
  tasks.jsonl   one row per statement: text, title, arm, gold names
  scorer.py     standalone scorer (stdlib only), a copy of mathgraph/scorer.py
  README.md     data card; its counts and baseline row are computed here
  LICENSE.md, NOTICE.md   copied from the repository root

A predictions file is jsonl: {"id": ..., "prediction": "Decl.name" | null}.
null means abstain. The scorer reports the three numbers that matter and
refuses to let an implementation hide behind any one of them:

  precision      of the answers given, how many are right
  recall         of the answerable statements, how many were answered right
  false-match    on the absent arm, how often something was asserted anyway

usage (same convention as bench_pfr, every key optional):
  python -m mathgraph.freeze_bench '{"out_dir": "bench_release", "pattern": "..."}'
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import string
import sys

from . import scorer
from .align import Aligner
from .bench_pfr import blueprint_blocks
from .cli import LEX
from .index import load

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CARD = '''# paper2lean-bench

Aligning informal mathematical statements to formal library declarations,
with abstention scored as a first-class outcome.

## What it is

$N_PRES + $N_ABS statements from the blueprint of the Polynomial Freiman-Ruzsa
formalization (Tao et al.), ordinary research prose, each carrying the
authors' own `\\lean{...}` annotation as gold. These counts are computed from
the corpus that generated this release's tasks.jsonl, not hardcoded -- if you
edit this template and the numbers stop matching tasks.jsonl, that is a bug.
Of $N_ANN annotated statements, $N_SHORT formula-only ones under $MIN_WORDS words
and $N_UNRES whose names resolve in no index were left out, and $N_RELAB were
relabelled by hand audit (`bench_pfr.AUDITED` in the parent repository).

- **present arm** ($N_PRES): the gold declaration exists in the reference corpus
  (mathlib4 + the PFR formalization). The right move is to name it.
- **absent arm** ($N_ABS): the gold declaration exists only in the PFR project,
  which is *excluded* from the reference corpus for this arm. Nothing in the
  corpus is correct, so the only right move is to abstain (`null`).

Systems that always answer score a 100% false-match rate on the absent arm.
That is the failure mode this benchmark exists to expose: in real use, most
statements of a new paper are not in any library, and a wrong alignment is
indistinguishable from a right one downstream.

## Format

`tasks.jsonl`, one task per line:

```json
{"id": "...", "arm": "present", "title": "...", "text": "...",
 "section": "...", "gold": ["Decl.name", ...]}
```

Each statement names its reference `corpus` — the absent arm must be run
against mathlib alone (PFR formalization withheld) or its abstention labels
are meaningless. Math is flattened to `MATH` in `text` (this benchmark is deliberately hard;
formula-aware systems should recover the math from the arXiv source).

Predict with anything. Emit `{"id": ..., "prediction": name-or-null}` per
task. Score with `python scorer.py tasks.jsonl predictions.jsonl`.

## Baselines (this repository)

| system | precision | recall | false-match (absent) |
|---|---|---|---|
| lexical + calibrated abstention | see note † | see note † | see note † |
| always-answer lexical top-1 | $AA_P | $AA_R | $AA_FM |

The always-answer row was computed when this release was generated: the
lexical aligner's top-1 for every task against the corpus it names, scored
by this release's scorer.py. Dense encoders are scored in the parent
repository's README, "Pretrained encoders, as precision at coverage"
(`python -m mathgraph.bench_pretrained`).

† Not computed by this script, so not hardcoded here. A figure for this row
("~67%, on 3 answers out of 349") shipped in this exact spot for at least two
scorer revisions after it stopped matching the code that was supposed to
produce it. Reproduce it yourself against the corpus that generated this
release with `python -m mathgraph.bench_pfr` (see the parent repository's
README, "Calibration sweep over both arms combined", for the exact
invocation) and read `combined_calibration` off the output. The bar to
clear is: precision you would trust, at recall above a few percent, with
false-match near zero.

## Provenance and license

Statements are derived from the PFR blueprint (Apache 2.0,
github.com/teorth/pfr). Gold labels are the authors' own annotations.
Reference corpus: mathlib4 (Apache 2.0). tasks.jsonl inherits Apache 2.0
from the PFR blueprint and mathlib4. scorer.py is mathgraph code under the
Big Time Public License 2.0.0 (LICENSE.md); NOTICE.md lists the data sources.
'''


def main(out_dir="bench_release", pattern=None):
    os.makedirs(out_dir, exist_ok=True)
    if pattern is None:
        pattern = os.path.join(
            os.environ.get("MATHGRAPH_DATA", "./mathgraph-data"),
            "blueprints/pfr/blueprint/src/chapter/*.tex",
        )
    art_dir = os.path.join(os.environ.get("MATHGRAPH_DATA", "./mathgraph-data"), "artifacts")
    al = {c: Aligner(load(os.path.join(art_dir, idx)), **LEX)
          for c, idx in (("mathlib4+pfr", "idx_full"), ("mathlib4", "idx_mathlib"))}
    deploy = {r["name"] for r in al["mathlib4+pfr"].rows}
    mathlib = {r["name"] for r in al["mathlib4"].rows}
    blocks, _, counts = blueprint_blocks(pattern, deploy)

    # The two arms use different reference corpora, so one statement can
    # appear in both: answerable against mathlib+PFR, unanswerable against
    # mathlib alone. Each task row names its corpus explicitly.
    tasks = []
    for b in blocks:
        gold_deploy = [g for g in b.declared_lean if g in deploy]
        gold_mathlib = [g for g in b.declared_lean if g in mathlib]
        base = {"title": b.title, "text": b.text, "section": b.section}
        if gold_deploy:
            tasks.append({"id": f"pfr::present::{b.id}", "arm": "present",
                          "corpus": "mathlib4+pfr", "gold": gold_deploy, **base})
        if not gold_mathlib:
            tasks.append({"id": f"pfr::absent::{b.id}", "arm": "absent",
                          "corpus": "mathlib4", "gold": [], **base})
    tasks_path = os.path.join(out_dir, "tasks.jsonl")
    with open(tasks_path, "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks)

    # Always-answer baseline: top-1 against each task's own corpus, scored by
    # the same scorer.py the release ships. The predictions file is scratch.
    preds_path = os.path.join(out_dir, ".always_answer.jsonl")
    with open(preds_path, "w", encoding="utf-8") as fh:
        for t in tasks:
            c = al[t["corpus"]].align(t["text"], title=t["title"], topk=1).candidates
            fh.write(json.dumps({"id": t["id"],
                                 "prediction": c[0].name if c else None}) + "\n")
    with contextlib.redirect_stdout(io.StringIO()):
        aa = scorer.main(tasks_path, preds_path)
    os.remove(preds_path)

    n_pres = sum(t["arm"] == "present" for t in tasks)
    card = string.Template(CARD).substitute(
        N_PRES=n_pres, N_ABS=len(tasks) - n_pres, N_ANN=counts["annotated"],
        N_SHORT=counts["short"], MIN_WORDS=counts["min_words"],
        N_UNRES=counts["unresolved"], N_RELAB=counts["relabelled"],
        AA_P=f'{aa["precision"]:.3f}', AA_R=f'{aa["recall"]:.3f}',
        AA_FM=f'{aa["false_match_rate_absent"]:.2f}')
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(card)
    shutil.copy(os.path.join(HERE, "scorer.py"), out_dir)
    for f in ("LICENSE.md", "NOTICE.md"):
        shutil.copy(os.path.join(ROOT, f), out_dir)
    print(json.dumps({"statements": counts, "present": n_pres,
                      "absent": len(tasks) - n_pres, "always_answer": aa,
                      "dir": out_dir}))


if __name__ == "__main__":
    main(**(json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}))
