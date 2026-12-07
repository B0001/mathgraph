# mathgraph project instructions

Use mathgraph to discover and verify mathematics about graphs. Study dependency
DAGs and other graph families, synthesize algorithms and invariants, and test
combinatorial, spectral, and topological conjectures. The Python CLI in
`mathgraph/` extracts dependencies from LaTeX and ranks mathlib4 alignments
with calibrated abstention. The discovery pipeline lives in
`mathgraph/discovery/`. The README maps the existing pipeline and benchmarks.

## Discovery beads

Use `bd` for durable tasks and `bd remember` for project memory. Run `bd prime`
when starting without current Beads context. Inspect existing beads, research
notes in `sandbox-handoffs/`, and `results/` before proposing a search.

A discovery bead must specify:

- A mathematical statement or candidate invariant, with the graph family,
  assumptions, quantifiers, and exact definitions.
- A proof obligation or executable verification procedure. For algorithm or
  invariant synthesis, include a baseline or small exact oracle when feasible.
- A pass rule, explicit falsification witness or kill criterion, and conditions
  for an inconclusive result. State whether the verdict is a proof, an exhaustive
  result over a finite domain, or empirical evidence.
- Search bounds and stopping conditions such as maximum graph size, sample
  count, seeds, wall time, and memory. Preregister the test and decision rule
  before inspecting outcomes. Open a linked bead with a revised hypothesis or
  budget when the original search is exhausted.
- Named outputs and a reproduction command. Keep scripts and tests with the
  relevant module, compact machine-readable evidence under `results/`, and
  preregistrations or research notes under `sandbox-handoffs/`. Include the
  source revision, corpus or graph generator version, parameters, commands,
  and observed verdict. Save counterexamples as edge lists or another exact
  representation, with a verifier when practical.

Record falsified and inconclusive hypotheses in the bead or a linked research
note, including the explored domain and evidence. Keep diffs focused and
independently verifiable. Judge proof-dependency predictions on later authored
edges and compare against semantic statement and elaborated Lean signals.
A structural null comparison measures enrichment under its chosen null. Every documented measurement needs a producing
command or an attributable source. Keep historical figures labeled with their
original scope. Preserve the README's negative alignment conclusions unless
new measurements justify a change.

## Verification

```bash
uv run python -m unittest discover -s tests
uv run python -m pytest tests
# Corpus verification, with zero skips required
(
  set -o pipefail
  MATHGRAPH_DATA="${MATHGRAPH_DATA:-$PWD/mathgraph-data}" uv run python -m unittest discover -s tests 2>&1 |
    grep -xE 'OK( \(expected failures=[0-9]+\))?'
)
```

Run the relevant unit and property checks. Pytest collects function-style tests,
including discovery cases. Corpus verification requires staged data and permits
the existing expected-failure pins. The default CI run lacks the explicit
corpus environment. Report actual commands, results, skips, and missing inputs. Resolve failures
before closing work. Record the exact failure and link a follow-up bead when
a verified baseline failure blocks the current bead.
Use the shared `run-mathgraph` skill for CLI and corpus probes. Its driver
loads an index once for repeated queries. Build corpus data with
`uv run mathgraph setup` and keep shared inputs read-only during experiments.

## Local work and cloud escalation

Use the laptop for interactive exploration, single beads, small convoys and
fast tests. Use `./sandbox.sh dispatch BEAD...` or
`./sandbox.sh dispatch --convoy ID` for ready work. The launcher routes to
`local-polecat` by default. `./sandbox.sh legacy ...` invokes the existing
verified-sandbox tool.

Use `dispatch --swarm` only for multiple independent, cloud-eligible beads
whose combined time, memory, or concurrency needs justify offloading. Mark
each eligible bead `cloud-ready` after reviewing its scope, required inputs,
and independence. Host Docker checks and routine edits belong on the laptop.
Use `--dry-run` to inspect a dispatch before enqueuing it. With a convoy, the
launcher routes its ready children and reports those waiting on dependencies.
Run it again after reviewing and closing prerequisites.

Local workers use isolated worktrees and share a Claude cooldown under
`.gc/failover/`. On quota exhaustion, Codex continues in the same worktree
with the bead and current diff available. The default is `gpt-6.2-sol`. An
operator may set `CODEX_MODEL=gpt-6.2-astra` in the local pool environment
for difficult mathematics, or export it when invoking the harness directly.

The cloud pool stages a configured HTTPS repo branch and explicit data paths
from `mathgraph-data/`. It uses disposable sandboxes with unique names,
bounded resources, an egress allowlist, and delete-on-timeout by default.
The cloud pool selects the provider via `SBX_AGENT`. It currently uses Codex.
Set up account-scoped credentials with `sbx --cloud secret set openai --oauth`.
The cloud kit chooses the Codex model unless `SBX_CODEX_MODEL` is set.
Use the cloud account's running-sandbox quota when sizing the pool. This
city uses eight slots against the measured ten-slot quota.
On hosts that require a different Docker CLI or environment, put an executable
shim at `.gc/bin/sbx` or set `SBX_BIN` in a local deployment override.
Keep host credentials and
Beads state on the host. Each run exports its source revision, patch, log, and
any files written to `MATHGRAPH_ARTIFACT_DIR` before sandbox removal. Stage
required inputs through the bead's `mathgraph.cloud_inputs` metadata, using
a JSON array of paths relative to `mathgraph-data/`. Local workers read the
same metadata: each listed path is readable but not editable, and the run's
`MATHGRAPH_ARTIFACT_DIR` is writable. Workers have no network, so the host
fetches external data into `mathgraph-data/` and lists it before dispatch. Inspect
the listed artifact directory and verify cleanup with `sbx --cloud ls`. Use
`runner.log` for provisioning and staging phase diagnostics and `worker.log`
for the research process output.

Local and cloud runner attempts return the bead to host review with
`hold:mayor` and an artifact or worktree path in its notes. Verify the
evidence and integrate verified changes on main before closing the bead.
For a retry, remove the hold with
`gc bd update ID --remove-label hold:mayor` after resolving the failure. Keep the worktree
until its changes have been reviewed. See `./sandbox.sh --help` and
`./sandbox-cloud.sh --help` for exact invocation and output paths.

## Beads and handoff

Use `bd ready`, `bd show ID`, and `bd update ID --claim` for manual work.
Close completed work after the relevant quality gates. File unresolved work
in Beads and inspect `git status` before handoff. Commit, push, or remotely
sync Beads only with project or user authority. Issues live in Dolt.
`bd dolt push/pull` syncs via `refs/dolt/data`. The JSONL export is passive.
Use non-interactive shell operations such as `cp -f` and `mv -f`.

## Orchestration smoke tests

From the city root, validate and reload the worker definitions:

```bash
gc lint "$PWD"
gc config explain --agent local-polecat
gc config explain --agent cloud-polecat
./sandbox-cloud.sh --dry-run
gc reload
```

Create disposable infrastructure test beads. Run the following in Bash with
an active city. A local test uses the laptop subscription. A cloud dispatch
uses billable Docker sandbox capacity and the configured agent credential.

```bash
smoke_bead() {
  bd create "Orchestration smoke: $1" --type task --silent \
    --description "Run printf '%s\\n' '$1' > \"\$MATHGRAPH_ARTIFACT_DIR/smoke.txt\". Verify its contents, report the command and leave the checkout unchanged."
}

local_bead=$(smoke_bead laptop)
./sandbox.sh dispatch --dry-run "$local_bead"
./sandbox.sh dispatch "$local_bead"
# Once the bead is held for review, inspect the latest run noted by Beads.
gc bd show "$local_bead"
find ".gc/artifacts/$local_bead" -name smoke.txt -exec cat {} \;
# After verifying the file contains laptop:
bd close "$local_bead"
```

For cloud, configure the account's restrictive default network policy and
store a Codex subscription credential with `sbx --cloud secret set openai --oauth`.
Run a baseline inventory so unrelated sandboxes can be left alone:

```bash
sbx --cloud ls
cloud_a=$(smoke_bead cloud-a)
cloud_b=$(smoke_bead cloud-b)
gc bd update "$cloud_a" "$cloud_b" --add-label cloud-ready
convoy=$(gc convoy create --json "Cloud orchestration smoke" "$cloud_a" "$cloud_b" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["convoy_id"])')
./sandbox.sh dispatch --dry-run --swarm --convoy "$convoy"
./sandbox.sh dispatch --swarm --convoy "$convoy"

# After both beads are held for review:
gc bd show "$cloud_a"
gc bd show "$cloud_b"
for bead in "$cloud_a" "$cloud_b"; do
  for run in ".gc/artifacts/$bead"/cloud-*; do
    cat "$run/sandbox" "$run/base" "$run/worker.exit"
    test "$(cat "$run/worker.exit")" = 0 &&
      test -f "$run/changes.patch" && test ! -s "$run/changes.patch" &&
      test ! -e "$run/cleanup-error" &&
      tar -xOzf "$run/results.tar.gz" results/smoke.txt || exit 1
  done
done
inventory=$(sbx --cloud ls --quiet)
if printf '%s\n' "$inventory" | grep -Ff <(
  cat ".gc/artifacts/$cloud_a"/cloud-*/sandbox ".gc/artifacts/$cloud_b"/cloud-*/sandbox |
    sed 's|^claude/||'
); then
  echo "Smoke sandbox still listed" >&2
  exit 1
fi
sbx --cloud ls
# After verifying both smoke outputs and their absence from the inventory:
bd close "$cloud_a" "$cloud_b"
gc convoy close "$convoy"
```

If removal is unconfirmed, match the recorded sandbox name in the inventory
and remove only that run with `sbx --cloud rm --force SANDBOX`. Recheck the
inventory before closing the smoke beads.
