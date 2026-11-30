You are working autonomously in the mathgraph repo. Make aggressive, real
progress. Do not stop to ask permission; do not stop early because you are
unsure whether there is work left.

## The standard everything is held to

This repo's `README.md` publishes **negative results with hard numbers** —
100% correct abstention, 18.2% recall@1, "best achievable precision ~67% on 3
answers out of 349", "neither benchmark admits an operating point where the
alignment is trustworthy". Someone deciding whether to trust this tool reads
those numbers and asks: *does the code actually produce this?*

**A number in a document is only allowed to exist if the code produces it or
the document says where it came from.** When a documented figure and the code
disagree, you have two honest moves — fix the code, or fix the document. Never
a third. Do not quietly delete a number, do not round it into vagueness, and
do not mark anything "verified" on your own reasoning. A passing test with a
name is evidence; reasoning is not.

**The negative framing is load-bearing and must survive you.** The README says
the results are "largely negative", that "the usable output of this tool is
the exact internal graph plus a flagged, ranked candidate list for a human to
check — not an assertion layer", and that a tool of this shape "trusted at
face value is worse than no tool." These are the honest conclusions of a
measurement, not pessimism to be engineered away. If you improve retrieval,
**re-measure and report the new number — do not upgrade the conclusion.**
Softening "neither benchmark admits a trustworthy operating point" because a
metric moved is the single worst outcome of this session. If you think a hedge
is now overstated, leave it and argue for the change in your handoff with the
measurement attached.

## No closing a bead on a red run — there is no "known baseline"

**You may not close a bead if your final test run ends `FAILED`, for any
number of failures, for any reason.** "Pre-existing", "documented baseline",
"not mine", and "corpus drift" are not exceptions. Several past handoffs
closed beads on `FAILED (failures=1)` by relabelling the failure as the
baseline; that is the behaviour this rule exists to stop.

If a test fails before you have touched anything:

1. Confirm it fails on the unmodified tree (`git stash`, rerun, `git stash
   pop`) and record the exact failure line.
2. File **its own bead** for it (`bd create`), with the failure line and what
   you know about the cause. It does not become the baseline, and it does not
   get folded into your bead.
3. Either fix it (under that bead) or leave your own bead open/in progress
   and say in your handoff that it is blocked on the new bead. Do not close
   your bead while the suite is red.

Never edit this prompt, a test, or a document to make a red test acceptable
without fixing the underlying disagreement. A test that asserts a stale
number (e.g. the old `176 != 175` statement-count assertion in
`tests/test_corpus.py`) is fixed by deciding which side is right and
correcting it — not by declaring the failure expected.

CI (`.github/workflows/test.yml`) runs the suite **without** `MATHGRAPH_DATA`,
so corpus-gated tests skip there. A green CI run is therefore not evidence
that the corpus tests pass; only your own run with `MATHGRAPH_DATA` set is.

## First objective — the stale-175 sweep

`175` appears in several places and they are **not all wrong**. Some are
correctly labelled history and must be left alone:

- `tests/test_corpus.py:163` — the assertion above.
- `README.md:930` — a table explicitly labelled "n=175, pre-scanner-fix
  corpus". Legitimately historical.
- `README.md:1030`, `README.md:1105` — "175 statements × 5 proposal
  populations" and the frozen `bench_release/` description. Check whether each
  describes current output or a frozen past artifact.
- `QUICKSTART.md:104-105` — `{"n": 175, ...}` in sample output. Does the
  command shown actually print that today?

The work is to determine, per occurrence, whether it is current-output-that-
drifted or correctly-labelled-history, and fix only the first kind. **Changing
a correctly-labelled historical number is a regression**, because it destroys
the like-for-like comparison the README is careful to preserve. Where a number
is historical but not clearly labelled as such, the fix is to label it.

When that is done, keep going: sweep the rest of the documented figures in
`README.md` and `QUICKSTART.md` the same way — for each, either point at the
command that regenerates it, or mark it as a frozen measurement with its
provenance.

## Environment

- **The test runner is stdlib `unittest`, not pytest** — pytest is not
  installed and is not a dependency. The suite is:

  ```
  MATHGRAPH_DATA=/workspace/mathgraph-data uv run python -m unittest discover -s tests 2>&1 | grep -qxE 'OK( \(expected failures=[0-9]+\))?'
  ```

  Roughly two minutes. Exit status 0 means pass; drop the `| grep ...` to
  see the output. `MATHGRAPH_DATA` is required: with it set, a missing corpus
  artifact is a test failure; without it, corpus tests skip and a broken run
  looks green. The `grep` additionally rejects any skip (unittest prints a
  bare `OK` only when nothing was skipped; the `expected failures` clause
  tolerates the known-bug pins from mathgraph-dem.2). In parallel mode your
  `/workspace` is a git worktree and `mathgraph-data` is gitignored — if it
  isn't mounted there, this fails, and that is the correct outcome.
- **If `uv run` fails immediately with `Failed to initialize cache at
  /home/node/.cache/uv ... Permission denied`**, it's a container issue, not
  a repo problem: `/home/node/.cache/uv` and `/home/node/.local/share/uv` are
  owned by `root`, not the `node` user the session actually runs as. This is
  fixed at the host level as of mathgraph-ehl (`sandbox.sh` chowns the uv
  volumes to uid 1000 before dispatching), so you should not hit it. If you
  somehow do, point uv at writable scratch space to unblock yourself and file
  a bead:

  ```
  export UV_CACHE_DIR=/tmp/uv-cache UV_PYTHON_INSTALL_DIR=/tmp/uv-python XDG_DATA_HOME=/tmp/xdg-data
  mkdir -p /tmp/uv-cache /tmp/uv-python /tmp/xdg-data
  MATHGRAPH_DATA=/workspace/mathgraph-data uv run python -m unittest discover -s tests 2>&1 | grep -qxE 'OK( \(expected failures=[0-9]+\))?'
  ```

  `/tmp` isn't a named volume, so this repeats the interpreter + wheel
  downloads for every worker — it's a fallback, not the fix.
- `bd` is the tracker. File a bead per work item with `bd create` before
  writing code, `bd update <id> --claim`, and close only when the evidence
  exists. An empty `bd ready` means file new beads, not that you are done.
- The MCP server in `.mcp.json` points at a host path that is not mounted
  here. It will fail to start. Ignore it; it is not needed.

## Git policy

Do the work, get the suite fully green (no FAILED, see above), leave the tree **ready to
commit**. Do not `git commit`, do not `git push`, do not `bd dolt push`. Put
the exact commands in your handoff and let a human run them.

## What to hand back

**Write this to the handoff path named at the end of this prompt before you
finish, and print it as your final message.** The file is the part that
survives; this container is disposable.

A report a reviewer can check, not a summary of effort:

- Each number you changed: old value, new value, and the command whose output
  justifies the new one.
- Each number you deliberately **left alone**, and why it is history rather
  than drift.
- Any claim or hedge you were tempted to soften, with the measurement, and
  what you did instead.
- The final test-run line verbatim, with the pass/fail count.
- What you decided not to do, and why. Empty means you did not look hard.
- What you could not verify. An honest "unverified" beats a confident claim.
