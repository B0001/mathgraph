#!/usr/bin/env bash
set -euo pipefail

# Host-side claim and review helpers are shared by the cloud runner. Worker
# prompts receive a snapshot of the bead; the harness owns its state changes.
worker_root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
city=(gc --city "$worker_root")

claim_assignment() {
  local reply assignment
  reply=$("${city[@]}" hook --claim --drain-ack --json)
  assignment=$(python3 -c '
import json, sys
reply = json.load(sys.stdin)
if reply["action"] == "work":
    print(reply["bead_id"], reply["assignee"], sep="\t")
' <<< "$reply")
  IFS=$'\t' read -r bead assignee <<< "$assignment"
  [[ -z "$bead" ]] && return 0
  [[ -n "$assignee" && "$bead" =~ ^mathgraph-[a-z0-9]+([.][a-z0-9]+)*$ ]] || {
    echo "Invalid claim for bead: $bead" >&2; return 1;
  }
}

heartbeat() {
  "${city[@]}" bd heartbeat "$bead" >/dev/null
}

# gc's execution backstop drains a pool slot whose tmux pane has no output for
# 90 s (#{window_activity}; gc 1.5.1 cmd/gc/execution_backstop.go). claude -p
# and long cloud staging steps print nothing for minutes, so tick the pane with
# each lease heartbeat. A failed heartbeat ends the runner ($$ is the parent).
start_ticker() {
  (
    while sleep 30; do
      heartbeat || { kill -TERM $$ 2>/dev/null || true; exit 1; }
      printf '[%s] %s heartbeat\n' "$(date -u +%FT%TZ)" "$bead"
    done
  ) &
  monitor=$!
}

stop_ticker() {
  if [[ -n "${monitor:-}" ]]; then kill "$monitor" 2>/dev/null || true; fi
}

hold_for_review() {
  local rc=$1 location=$2
  echo "$bead worker exit=$rc review=$location"
  "${city[@]}" bd update "$bead" --if-assignee "$assignee" --if-status in_progress \
    --status open --assignee "" --unset-metadata gc.routed_to --unset-metadata mathgraph.swarm \
    --add-label hold:mayor \
    --append-notes "Worker exit $rc. Review evidence and integrate verified changes before closing. Run: $location"
}

write_prompt() {
  cat "$worker_root/sandbox-prompt.md"
  printf '\n# Current project instructions\n\n'
  cat "$worker_root/AGENTS.md"
  printf '\n# Assigned bead\n\n%s\n' "$issue"
  # Local runs only: the cloud runner exports these inside the sandbox.
  [[ -n "${MATHGRAPH_ARTIFACT_DIR:-}" ]] || return 0
  printf '\n# Paths for this run\n\nShell variables cannot be expanded in approved commands, so use these literal paths.\n'
  printf -- '- MATHGRAPH_ARTIFACT_DIR (writable): %s\n- MATHGRAPH_DATA: %s\n' "$MATHGRAPH_ARTIFACT_DIR" "$MATHGRAPH_DATA"
  if [[ -n "${inputs:-}" ]]; then sed 's/^/- Staged read-only input: /' <<< "$inputs"; fi
}

run_harness() {
  local prompt=$1 log=$2 state=${CLAUDE_FAILOVER_DIR:-$worker_root/.gc/failover}
  local model=${CODEX_MODEL:-gpt-6.2-sol} cooldown=${CLAUDE_5H_COOLDOWN_SECONDS:-3600}
  local until=0 now rc reason="" pending
  local quota="^(Claude( Code)? (usage|session) limit reached|You('ve| have) hit your (session|usage|5-hour) limit|You've hit your limit|You've reached your (session|usage) limit|5[- ]hour (usage )?(cap|limit) (reached|exceeded)|Session limit reached|Usage limit reached|Out of extra usage)([[:space:].:!·—]|$)"
  [[ "$cooldown" =~ ^[1-9][0-9]{0,8}$ ]] || { echo "Invalid Claude cooldown" >&2; return 2; }
  mkdir -p "$state"
  now=$(date +%s)
  if [[ -f "$state/claude_5h_exhausted.until" ]]; then
    read -r until < "$state/claude_5h_exhausted.until" || until=0
  fi
  if [[ "$until" =~ ^[0-9]{1,11}$ ]] && (( 10#$until > now )); then
    reason="Claude's session cooldown is active"
  else
    # Workers hand back for review: no closing, pushing, syncing or dispatching.
    # Subscription auth: a stale host ANTHROPIC_API_KEY would override it ("Invalid API key").
    if env -u ANTHROPIC_API_KEY claude --permission-mode acceptEdits \
        ${add_dirs[@]+--add-dir "${add_dirs[@]}"} \
        --disallowedTools "Bash(git push:*)" "Bash(bd dolt:*)" "Bash(bd close:*)" "Bash(./sandbox.sh:*)" "Bash(sbx:*)" \
        ${input_deny[@]+"${input_deny[@]}"} \
        -p -- "$prompt" 2>&1 | tee "$log"; then
      rc=0
    else
      rc=$?
    fi
    if tail -n 8 "$log" | grep -Ei "$quota" >/dev/null; then
      pending=$(mktemp "$state/.claude_5h_exhausted.until.XXXXXX")
      printf '%s\n' "$(( $(date +%s) + cooldown ))" > "$pending"
      mv -f "$pending" "$state/claude_5h_exhausted.until"
      reason="Claude reached its session quota"
    else
      return "$rc"
    fi
  fi
  printf '%s\n' "$reason. Continuing in $PWD with $model."
  {
    printf '%s. Continue the same task in this worktree. Inspect git status, the existing diff, and any partial evidence before making changes.\n\n' "$reason"
    printf '%s\n' "$prompt"
  } | codex -a never exec --sandbox workspace-write -m "$model" -
}

local_cleanup() {
  local rc=$?
  trap - EXIT
  stop_ticker
  hold_for_review "$rc" "$run" || { [[ "$rc" -ne 0 ]] || rc=1; }
  exit "$rc"
}

local_main() {
  parent=$$
  case "${1:-}" in
    -h|--help)
      cat <<'HELP'
Usage: ./failover-worker.sh [PROMPT]
With no prompt, claim one Gas City assignment and run in an isolated worktree.
With PROMPT, run in the current checkout without changing Beads state.
CODEX_MODEL defaults to gpt-6.2-sol. Set gpt-6.2-astra for hard mathematics.
MATHGRAPH_LOCAL_REF defaults to HEAD. CLAUDE_5H_COOLDOWN_SECONDS defaults to 3600.
HELP
      return ;;
  esac
  if [[ $# -eq 1 ]]; then
    run=$(mktemp -d "${TMPDIR:-/tmp}/mathgraph-failover.XXXXXX")
    trap 'rm -rf "$run"' EXIT
    run_harness "$1" "$run/claude.log"
    return
  fi
  [[ $# -eq 0 ]] || { echo "Expected zero arguments or one prompt" >&2; return 2; }

  claim_assignment
  [[ -n "$bead" ]] || return 0
  # pmset sleep=1 idles the laptop mid-run: the pane goes stale (the backstop nudges)
  # and tool timeouts count the sleep. Hold idle sleep off while this worker lives.
  if command -v caffeinate >/dev/null; then caffeinate -i -w "$parent" & fi
  run="$worker_root/.gc/artifacts/$bead"
  trap local_cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM HUP
  heartbeat
  issue=$("${city[@]}" bd show "$bead" --json)
  mkdir -p "$run"
  run_dir=$(mktemp -d "$run/local-XXXXXX")
  run=$run_dir
  start_ticker
  git -C "$worker_root" worktree add --detach "$run/worktree" "${MATHGRAPH_LOCAL_REF:-HEAD}"
  git -C "$run/worktree" rev-parse HEAD > "$run/base"
  mkdir -p "$run/results"
  export MATHGRAPH_DATA="${MATHGRAPH_DATA:-$worker_root/mathgraph-data}"
  export MATHGRAPH_ARTIFACT_DIR="$run/results"
  # Host-staged inputs, the same mathgraph.cloud_inputs metadata the cloud pool
  # uses: readable by the worker, not editable. Workers have no network; the
  # host fetches external data into mathgraph-data/ before dispatch.
  inputs=$(python3 -c '
import json, pathlib, re, sys
root = pathlib.Path(sys.argv[1]).resolve()
bead = json.load(sys.stdin)
bead = bead[0] if isinstance(bead, list) else bead
values = (bead.get("metadata") or {}).get("mathgraph.cloud_inputs", [])
if isinstance(values, str):
    values = json.loads(values)
if not isinstance(values, list):
    sys.exit("mathgraph.cloud_inputs must be an array")
for path in values:
    if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", path) or ".." in path.split("/"):
        sys.exit(f"Invalid input path: {path!r}")
    source = (root / path).resolve()
    if not source.exists() or root not in source.parents:
        sys.exit(f"Missing or out-of-root staged input: {path}")
    print(source)
' "$MATHGRAPH_DATA" <<< "$issue")
  # The run's results dir sits beside the worktree, so grant it explicitly.
  add_dirs=("$MATHGRAPH_ARTIFACT_DIR") input_deny=()
  while IFS= read -r input; do
    [[ -n "$input" ]] || continue
    add_dirs+=("$input")
    input_deny+=("Edit(/$input/**)")  # Edit rules cover every file-writing tool
  done <<< "$inputs"
  prompt=$(write_prompt)
  cd "$run/worktree"
  run_harness "$prompt" "$run/claude.log" | tee "$run/worker.log"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  local_main "$@"
  exit 0
fi
