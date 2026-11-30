# Project Instructions for AI Agents

This file provides instructions and context for AI coding agents working on this project.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:970c3bf2 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/SYNC_CONCEPTS.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   bd dolt push
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->


## Build & Test

Stdlib `unittest` via `uv run` (pytest is not installed; bare `python`
lacks numpy on some hosts).

```bash
# Unit tests only (no corpus, seconds): corpus tests skip, prints "OK (skipped=N ...)"
uv run python -m unittest discover -s tests

# Corpus run (~4 min) -- skip-intolerant. Exit 0 only if nothing failed AND nothing skipped.
MATHGRAPH_DATA=./mathgraph-data \
  uv run python -m unittest discover -s tests 2>&1 | grep -qxE 'OK( \(expected failures=[0-9]+\))?'
```

Setting `MATHGRAPH_DATA` explicitly turns every missing-artifact skip in
`tests/test_corpus.py` into a failure. The `grep` catches any other skip; its
`expected failures` clause tolerates the `@expectedFailure` pins for
mathgraph-dem.2 (tighten to `grep -qx OK` once those are gone). Never report
a corpus run as passing from `OK (skipped=N)`.

CI (`.github/workflows/test.yml`) runs without `MATHGRAPH_DATA`, so a green CI
run says nothing about the corpus tests.

## Architecture Overview

Python CLI (`mathgraph/`, numpy only) that extracts a LaTeX paper's dependency
graph and aligns statements to mathlib4, abstaining when unsure. The corpus
(indices, scanned mathlib) lives in gitignored `mathgraph-data/`, built by
`uv run mathgraph setup`. README.md's pipeline table maps modules to stages.
To run, query, benchmark, or probe it, use the `run-mathgraph` skill
(`.claude/skills/run-mathgraph/SKILL.md`). Its `driver.py` loads an index
once for many probes.

## Conventions & Patterns

- **Provenance rule: a number in a document may exist only if the code
  produces it or the document says where it came from.** When a documented
  figure and the code disagree, fix the code or fix the document. Never
  quietly delete or blur the number.
- Keep the README's negative conclusions (no trustworthy operating point;
  output is a ranked candidate list for a human) unless a new measurement
  justifies changing them. If a metric moves, report the new number; don't
  upgrade the conclusion.
- Label historical figures as history (e.g. "n=175, pre-scanner-fix") rather
  than updating them. Changing them breaks like-for-like comparisons.
- Don't paste command output into instruction files as "expected". Point at
  the README section or command that regenerates it.
