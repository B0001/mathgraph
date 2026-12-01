#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'HELP'
Usage: ./sandbox-cloud.sh [--dry-run]
Run one claimed cloud-ready bead. Dispatch with ./sandbox.sh dispatch --swarm.
Dry run validates settings and prints the create command without claiming or billing.

Settings: REPO_URL (public HTTPS), BRANCH, SBX_CPUS, SBX_MEMORY,
SBX_TTL_MINUTES, SBX_ON_TIMEOUT (delete or stop), SBX_ALLOW_NETWORK,
SBX_AGENT (claude or codex), optional SBX_CODEX_MODEL, and SBX_BIN.
Optional bead metadata mathgraph.cloud_inputs is a JSON array of relative
paths under the host's mathgraph-data/ (use --metadata or --set-metadata).
Set up the corresponding sbx cloud secret before dispatch.
For Codex with a ChatGPT subscription: sbx --cloud secret set openai --oauth

Inspect .gc/artifacts/BEAD/cloud-*/ for base, changes.patch, worker.log,
worker.exit, runner.log, sandbox, and results.tar.gz. Check sbx --cloud ls after completion.
HELP
}

case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  ""|--dry-run) [[ $# -le 1 ]] || { usage >&2; exit 2; } ;;
  *) usage >&2; exit 2 ;;
esac

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source "$root/failover-worker.sh"
export COPYFILE_DISABLE=1
repo=${REPO_URL:-https://github.com/B0001/mathgraph.git}
branch=${BRANCH:-main}
ttl=${SBX_TTL_MINUTES:-180}
cpus=${SBX_CPUS:-2}
memory=${SBX_MEMORY:-4g}
on_timeout=${SBX_ON_TIMEOUT:-delete}
agent=${SBX_AGENT:-claude}
codex_model=${SBX_CODEX_MODEL:-}
case "$agent" in
  claude) provider_domains=api.anthropic.com ;;
  codex) provider_domains=api.openai.com,chatgpt.com,*.openai.com ;;
  *) echo "SBX_AGENT must be claude or codex" >&2; exit 2 ;;
esac
network=${SBX_ALLOW_NETWORK-$provider_domains,github.com,*.githubusercontent.com,pypi.org,files.pythonhosted.org,astral.sh}

[[ "$repo" =~ ^https://[a-zA-Z0-9.-]+/[a-zA-Z0-9._/-]+$ ]] && git check-ref-format --branch "$branch" >/dev/null || {
  echo "Set a credential-free HTTPS REPO_URL and a valid BRANCH" >&2; exit 2;
}
[[ "$ttl" =~ ^[1-9][0-9]{0,5}$ ]] && (( ttl >= 10 )) || {
  echo "SBX_TTL_MINUTES must be an integer of at least 10 (including export time)" >&2; exit 2;
}
case "$cpus:$memory" in
  1:2g|2:4g|4:8g|8:16g|16:32g) ;;
  *) echo "Use an sbx cloud billable CPU and memory shape" >&2; exit 2 ;;
esac
[[ "$on_timeout" == delete || "$on_timeout" == stop ]] || { echo "Invalid SBX_ON_TIMEOUT" >&2; exit 2; }
[[ -n "$network" && "$network" != "*" ]] || { echo "Set an explicit network allowlist" >&2; exit 2; }
IFS=, read -r -a domains <<< "$network"
for domain in "${domains[@]}"; do
  [[ "$domain" =~ ^(\*\.)?[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$ ]] || {
    echo "Invalid network allowlist entry: $domain" >&2; exit 2;
  }
done

sbx_cli=${SBX_BIN:-sbx}
if [[ -z "${SBX_BIN:-}" && -x "$root/.gc/bin/sbx" ]]; then
  sbx_cli="$root/.gc/bin/sbx"
fi
cloud=("$sbx_cli" --cloud --no-input)
create=(create --cpus "$cpus" --memory "$memory" --ttl "${ttl}m"
  --on-timeout "$on_timeout" --allow-network "$network")
if [[ "${1:-}" == --dry-run ]]; then
  printf 'Repo %s (%s)\n' "$repo" "$branch"
  printf '%q ' "${cloud[@]}" "${create[@]}" --name mathgraph-bead-unique "$agent"
  printf '\n'
  exit 0
fi

command -v timeout >/dev/null || { echo "Install GNU coreutils (timeout)" >&2; exit 1; }
tmp=
creation_attempted=false
run_attempted=false
remote=
deadline=0
phase=claim

set_phase() {
  phase=$1
  printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$phase" | tee -a "$out/runner.log"
}

# Only retry idempotent operations. Reserve the final five minutes of TTL
# for export and removal. No command may use more than the remaining budget.
retry() {
  local cap=$1 remaining attempt
  shift
  for attempt in 1 2 3; do
    remaining=$((deadline - SECONDS))
    (( remaining > 0 )) || return 124
    (( remaining <= cap )) || remaining=$cap
    if timeout -k 5 "$remaining" "${cloud[@]}" "$@"; then
      return 0
    else
      printf '%s: %s attempt %s exited %s\n' "$phase" "$1" "$attempt" "$?" >&2
    fi
    (( attempt == 3 )) || sleep 2
  done
  return 1
}

remote_hash() {
  local path=$1 receipt
  # The API can finish an operation and leave the client hanging. A complete
  # SHA-256 receipt remains usable even when the command times out.
  receipt=$(timeout -k 5 12 "${cloud[@]}" exec "$sandbox_ref" sh -c '
    hash=$(sha256sum -- "$1") || exit
    printf "MATHGRAPH-SHA256 %s\n" "${hash%% *}"
  ' sh "$path" || true)
  sed -n 's/^MATHGRAPH-SHA256 \([0-9a-f]\{64\}\)$/\1/p' <<< "$receipt"
}

local_hash() {
  shasum -a 256 "$1" | cut -d ' ' -f 1
}

copy_file() {
  local direction=$1 host=$2 guest=$3 attempt expected observed src dst budget
  local cap=12
  if [[ "$direction" == upload ]]; then
    expected=$(local_hash "$host") || return 1
    src=$host dst="$sandbox_ref:$guest"
    [[ $(wc -c < "$host") -lt 1048576 ]] || cap=50
  else
    expected=$(remote_hash "$guest")
    src="$sandbox_ref:$guest" dst=$host
  fi
  [[ "$expected" =~ ^[0-9a-f]{64}$ ]] || return 1
  for attempt in 1 2 3; do
    budget=$((deadline - SECONDS))
    (( budget > 0 )) || return 124
    (( budget <= cap )) || budget=$cap
    if [[ "$direction" == upload && "$attempt" == 1 && "$cap" == 50 ]]; then
      # Prefer streaming for archive chunks. The file API remains a fallback.
      timeout -k 5 "$budget" "${cloud[@]}" exec -i "$sandbox_ref" sh -c '
        cat > "$1.partial" && mv -f -- "$1.partial" "$1"
      ' sh "$guest" < "$host" || true
    else
      timeout -k 5 "$budget" "${cloud[@]}" cp "$src" "$dst" || true
    fi
    if [[ "$direction" == upload ]]; then
      observed=$(remote_hash "$guest")
    else
      observed=
      if [[ -f "$host" ]]; then observed=$(local_hash "$host"); fi
    fi
    [[ "$observed" == "$expected" ]] && return 0
  done
  echo "Cloud transfer could not be verified: $direction $guest" >&2
  return 1
}

export_run() {
  local file failed=0
  retry 25 exec "$sandbox_ref" bash "$remote/runner" export "$remote" || failed=1
  for file in base worker.log worker.exit changes.patch results.tar.gz; do
    if ! copy_file download "$out/$file.partial" "$remote/$file" ||
       ! mv -f "$out/$file.partial" "$out/$file"; then
      failed=1
    fi
  done
  return "$failed"
}

confirm_removed() {
  local attempt inventory
  for attempt in 1 2 3; do
    if inventory=$(timeout -k 5 15 "${cloud[@]}" ls --quiet) &&
        ! grep -Fx -e "$name" -e "$sandbox" <<< "$inventory" >/dev/null; then
      return 0
    fi
    (( attempt == 3 )) || sleep 2
  done
  return 1
}

cleanup() {
  local rc=$? deletion_failed=false
  trap - EXIT
  printf 'Runner exit %s during %s\n' "$rc" "$phase" >&2
  trap '' INT TERM HUP
  if "$creation_attempted"; then
    heartbeat || true
    deadline=$((SECONDS + 200))
    if "$run_attempted" && ! export_run; then
      echo "Cloud export incomplete: $out" >&2
      rc=1
    fi
    heartbeat || true
    deadline=$((SECONDS + 90))
    # The delete can complete before the client sees a response.
    timeout -k 5 30 "${cloud[@]}" rm --force "$sandbox_ref" || true
    if ! confirm_removed; then
      retry 65 rm --force "$sandbox_ref" || true
      if ! confirm_removed; then
        echo "Removal unconfirmed for $sandbox. Check sbx --cloud ls." >&2
        deletion_failed=true
        rc=1
      fi
    fi
  fi
  [[ -z "$tmp" ]] || rm -rf "$tmp" || rc=1
  if "$deletion_failed"; then
    printf 'Removal unconfirmed for %s\n' "$sandbox" > "$out/cleanup-error" || true
  fi
  hold_for_review "$rc" "$out" || { [[ "$rc" -ne 0 ]] || rc=1; }
  exit "$rc"
}
claim_assignment
[[ -n "$bead" ]] || exit 0
out="$root/.gc/artifacts/$bead"
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
heartbeat
if [[ -n "${GC_SESSION_NAME:-}" ]]; then
  # Keep Gas City from draining a healthy detached worker during quiet phases.
  "${city[@]}" runtime heartbeat --duration "${ttl}m" >/dev/null
fi
issue=$("${city[@]}" bd show "$bead" --json)
mkdir -p "$out"
run_dir=$(mktemp -d "$out/cloud-XXXXXXXX")
out=$run_dir
exec 2>>"$out/runner.log"
set_phase "prepare staged inputs"
name="mathgraph-${bead#mathgraph-}"
name="${name//./-}"
suffix=$(printf '%s' "${out##*-}" | tr '[:upper:]' '[:lower:]')
name="${name:0:42}-$(date +%s)-$suffix"
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$ && "$name" != default ]] || exit 2
sandbox="$agent/$name"
sandbox_ref=$sandbox
printf '%s\n' "$sandbox" > "$out/sandbox"

# The remote process is detached from the cloud exec connection. Its start
# marker prevents retries from launching a second worker.
tmp=$(mktemp -d "${TMPDIR:-/tmp}/mathgraph-cloud.XXXXXX")
write_prompt > "$tmp/prompt.txt"
cat > "$tmp/runner" <<'REMOTE'
#!/usr/bin/env bash
set -euo pipefail
mode=$1 root=$2
agent=${3:-} model=${4:-}
cd "$root"
case "$mode" in
  start)
    if mkdir started 2>/dev/null; then
      nohup setsid bash "$root/runner" run "$root" "$agent" "$model" </dev/null >/dev/null 2>&1 &
      printf '%s\n' "$!" > worker.pid
    fi
    ;;
  run)
    export MATHGRAPH_ARTIFACT_DIR="$root/results"
    mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
    cd repo
    if [[ -f "$root/staged-data" ]]; then export MATHGRAPH_DATA="$PWD/mathgraph-data"; fi
    rc=0
    case "$agent" in
      claude)
        claude --dangerously-skip-permissions -p -- "$(cat "$root/prompt.txt")" || rc=$?
        ;;
      codex)
        # The outer Docker microVM and egress policy isolate the worker.
        command=(codex -a never exec --sandbox danger-full-access)
        if [[ -n "$model" ]]; then command+=(-m "$model"); fi
        "${command[@]}" - < "$root/prompt.txt" || rc=$?
        ;;
      *) rc=2 ;;
    esac > "$root/worker.log" 2>&1
    printf '%s\n' "$rc" > "$root/worker.exit.tmp"
    mv -f "$root/worker.exit.tmp" "$root/worker.exit"
    ;;
  export)
    if [[ ! -f worker.exit ]]; then
      if [[ -s worker.pid ]]; then
        read -r pid < worker.pid
        kill -TERM -- "-$pid" 2>/dev/null || true
        sleep 2
        kill -KILL -- "-$pid" 2>/dev/null || true
      fi
      [[ -f worker.exit ]] || printf 'interrupted\n' > worker.exit
    fi
    touch worker.log
    mkdir -p results
    git -C repo add -A
    git -C repo diff --binary --cached "$(cat base)" > changes.patch
    tar -czf results.tar.gz results
    ;;
esac
REMOTE

# Only explicitly requested files in mathgraph-data are eligible for staging.
# Keep chunks small enough for the cloud file API and verify each upload.
inputs=$(python3 -c '
import json, pathlib, re, sys
root = pathlib.Path(sys.argv[1]).resolve()
bead = json.load(sys.stdin)[0]
metadata = bead.get("metadata") or {}
batch = set(metadata.get("mathgraph.swarm", "").split(",")) - {""}
if "cloud-ready" not in (bead.get("labels") or []) or len(batch) < 2 or bead["id"] not in batch:
    sys.exit("Use sandbox.sh dispatch --swarm for at least two cloud-ready beads")
values = metadata.get("mathgraph.cloud_inputs", [])
if isinstance(values, str):
    values = json.loads(values)
if not isinstance(values, list):
    sys.exit("mathgraph.cloud_inputs must be an array")
for path in values:
    if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", path):
        sys.exit(f"Invalid input path: {path!r}")
    p = pathlib.PurePosixPath(path)
    if ".." in p.parts:
        sys.exit(f"Input traverses its data root: {path}")
    source = root / path
    if not source.exists() or root not in source.resolve().parents:
        sys.exit(f"Missing or out-of-root staged input: {path}")
    print(path)
' "$root/mathgraph-data" <<< "$issue")
if [[ -n "$inputs" ]]; then
  printf '%s\n' "$inputs" > "$tmp/inputs"
  timeout -k 5 120 tar --no-xattrs -czf - -C "$root/mathgraph-data" --exclude=.git --exclude=.lake -T "$tmp/inputs" |
    split -a 4 -b 8m - "$tmp/input."
fi

heartbeat
deadline=$((SECONDS + (ttl - 5) * 60))
set_phase provision
creation_attempted=true
create_rc=0
timeout -k 5 120 "${cloud[@]}" "${create[@]}" --name "$name" "$agent" 2>&1 |
  tee "$out/provision.log" || create_rc=$?
sandbox_id=$(awk '/^sbx_[a-z0-9]+$/ {print; exit}' "$out/provision.log")
if [[ -n "$sandbox_id" ]]; then
  sandbox_ref=$sandbox_id
  printf '%s\n' "$sandbox_id" > "$out/sandbox_id"
fi
(( create_rc == 0 )) || exit "$create_rc"
set_phase "resolve sandbox workspace"
workspace_reply=$(timeout -k 5 25 "${cloud[@]}" exec "$sandbox_ref" sh -c '
  printf "MATHGRAPH-WORKSPACE %s/mathgraph-run\n" "$HOME"
' || true)
remote=$(sed -n 's|^MATHGRAPH-WORKSPACE \(/[a-zA-Z0-9_./-]*/mathgraph-run\)$|\1|p' <<< "$workspace_reply" | tail -1)
[[ -n "$remote" ]] || { echo "Missing valid sandbox workspace receipt" >&2; exit 1; }
set_phase "initialize sandbox workspace"
retry 30 exec "$sandbox_ref" bash -c 'mkdir -p "$1/results" "$1/inputs"' bash "$remote"
heartbeat
set_phase "clone project branch"
retry 80 exec "$sandbox_ref" bash -c '
  cd "$1"
  if [[ ! -f base ]]; then
    rm -rf repo
    git clone --branch "$2" --single-branch -- "$3" repo
    git -C repo rev-parse HEAD > base.tmp
    mv -f base.tmp base
  fi
' bash "$remote" "$branch" "$repo"
if [[ -n "$inputs" ]]; then
  set_phase "upload declared data"
  for part in "$tmp"/input.*; do
    heartbeat
    copy_file upload "$part" "$remote/inputs/${part##*/}"
    printf '[%s] Verified staged chunk %s for %s\n' "$(date -u +%FT%TZ)" "${part##*/}" "$bead"
  done
  heartbeat
  retry 90 exec "$sandbox_ref" bash -c '
    cd "$1"
    mkdir -p repo/mathgraph-data
    cat inputs/input.* | tar -xzf - -C repo/mathgraph-data
    touch staged-data
  ' bash "$remote"
fi
heartbeat
set_phase "upload worker prompt and entry point"
copy_file upload "$tmp/prompt.txt" "$remote/prompt.txt"
copy_file upload "$tmp/runner" "$remote/runner"
heartbeat
set_phase "start research worker"
run_attempted=true
retry 30 exec "$sandbox_ref" bash "$remote/runner" start "$remote" "$agent" "$codex_model"

set_phase "wait for research worker"
next_progress=$((SECONDS + 30))
while (( SECONDS < deadline )); do
  heartbeat
  if (( SECONDS >= next_progress )); then
    printf '[%s] Cloud worker still running for %s\n' "$(date -u +%FT%TZ)" "$bead"
    next_progress=$((SECONDS + 30))
  fi
  worker_status=$(timeout -k 5 15 "${cloud[@]}" exec "$sandbox_ref" bash -c '
    if [[ -f "$1/worker.exit" ]]; then cat "$1/worker.exit"; fi
  ' bash "$remote" || true)
  if [[ "$worker_status" =~ ^[0-9]{1,3}$ ]]; then exit "$worker_status"; fi
  sleep 10
done
echo "Cloud time budget exhausted; exporting partial work" >&2
exit 124
