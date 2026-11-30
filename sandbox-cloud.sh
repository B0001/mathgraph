#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${REPO_URL:?Set REPO_URL in rig/agent env}"
BRANCH="${BRANCH:-main}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export COPYFILE_DISABLE=1   # no macOS xattrs in the tar streams

# Manual: ./sandbox-cloud.sh "prompt" [bead-id]. Under gc: claim a bead on the
# host (the VM has no gc/bd) and hand Claude its full text.
if [[ $# -gt 0 ]]; then
  PROMPT="$1"; GC_BEAD_ID="${2:-${GC_BEAD_ID:-}}"
else
  GC_BEAD_ID=$(gc hook --claim --json | python3 -c 'import json,sys; r=json.load(sys.stdin); print(r.get("bead_id","") if r["action"]=="work" else "")')
  [[ -n "$GC_BEAD_ID" ]] || { echo "no work"; exit 0; }
  PROMPT="Implement this bead. bd and gc are not available here; do not run them. Do not commit; leave changes in the working tree.

$(bd show "$GC_BEAD_ID")"
fi
SBX_NAME="gc-${GC_BEAD_ID:-$(date +%s)}-$$"
SBX_NAME="${SBX_NAME//./-}"   # cloud sandbox names reject periods (child beads: cxh.2)
OUT="$HERE/.gc/artifacts/${GC_BEAD_ID:-latest}"

# mathgraph-data/ is untracked; each bead gets only what it reads.
# ponytail: per-bead map by hand; derive it from the bead's Files: line if this list grows.
case "$GC_BEAD_ID" in
  mathgraph-2xr) DATA="r2 artifacts/idx_mathlib" ;;
  mathgraph-33z) DATA="r2/clones artifacts/idx_mathlib" ;;
  mathgraph-6ns) DATA="artifacts timesplit-xfit lfo mathlib4-nov mathlib4" ;;
  mathgraph-cxh.*) DATA="blueprints/pfr blueprints/carleson blueprints/FLT blueprints/con-nf" ;;
  mathgraph-juw.*) DATA="blueprints" ;;
  *)             DATA="" ;;
esac

UPTMP=$(mktemp -d)
cleanup() { rm -rf "$UPTMP"; sbx --cloud rm --force "$SBX_NAME" >/dev/null 2>&1 || true; }
trap cleanup EXIT

sbx --cloud create --name "$SBX_NAME" --cpus 4 --memory 8g --ttl 3h \
  --allow-network "api.anthropic.com,github.com,*.githubusercontent.com,pypi.org,files.pythonhosted.org,astral.sh" \
  claude
SBX="claude/$SBX_NAME"

# The cloud API resets long transfers and sometimes never returns from a finished
# exec, so every call is time-boxed and retried, and uploads go in 100 MB parts.
retry() {  # retry <secs> <cmd...>
  local t=$1 i; shift
  for i in 1 2 3 4 5; do timeout "$t" "$@" && return 0; echo "retry $i ($t s): ${*:0:6}" >&2; sleep 10; done
  return 1
}
x() { retry 120 sbx --cloud exec "$SBX" sh -c "$1"; }   # short, idempotent VM commands

VHOME=$(x 'echo $HOME')
REPO="$VHOME/repo"   # /workspace isn't writable by the VM's agent user
# ponytail: public repo only; for a private one add an sbx "github" secret or a token in REPO_URL.
retry 600 sbx --cloud exec "$SBX" sh -c "rm -rf '$REPO' && git clone --branch '$BRANCH' '$REPO_URL' '$REPO'"
BASE=$(x "cd '$REPO' && git rev-parse HEAD")

push() {  # push <local-dir> <parent-of-dir> <remote-parent> [tar excludes...]
  local d=$1 from=$2 to=$3; shift 3
  # ponytail: fixed 5 GB floor; this Mac ran out of disk once during an upload.
  (( $(df -k "$UPTMP" | awk 'NR==2{print $4}') > 5*1024*1024 )) || { echo "low disk, refusing to tar $d" >&2; return 1; }
  rm -f "$UPTMP"/part.*
  tar --no-xattrs -czf - -C "$from" "$@" "$d" | split -b 100m - "$UPTMP/part."
  x "rm -rf ~/up && mkdir -p ~/up"
  local p
  for p in "$UPTMP"/part.*; do retry 300 sbx --cloud cp "$p" "$SBX:$VHOME/up/${p##*/}"; done
  rm -f "$UPTMP"/part.*
  # Idempotent: a retry after a hung-but-finished exec must not unpack (or fail) twice.
  retry 900 sbx --cloud exec "$SBX" sh -c "[ -f ~/up/.done ] || { mkdir -p '$to' && cat ~/up/part.* | tar -xzf - -C '$to' && touch ~/up/.done; }"
}
for d in $DATA; do
  push "$d" "$HERE/mathgraph-data" "$REPO/mathgraph-data" --exclude='mathlib4/.lake'
done
[[ -n "$DATA" ]] && for m in bge-small-en-v1.5 bge-base-en-v1.5; do
  # -h: HF snapshot files are symlinks into a shared hub/blobs store; ship the real bytes.
  push "models--BAAI--$m" "$HOME/.cache/huggingface/hub" "$VHOME/.cache/huggingface/hub" -h
done

# Run Claude detached inside the VM and poll for its exit code, so a hung exec
# session can't strand the run. Prompt goes up as a file (no quoting issues).
printf '%s' "$PROMPT" > "$UPTMP/prompt.txt"
retry 120 sbx --cloud cp "$UPTMP/prompt.txt" "$SBX:$VHOME/prompt.txt"
# Auth comes from the stored sbx "anthropic" secret (subscription OAuth), injected by
# the sandbox proxy. Don't pass the host ANTHROPIC_API_KEY: it would bill the API instead.
x "[ -f ~/claude.started ] || { touch ~/claude.started; cd '$REPO' && HF_HUB_OFFLINE=1 nohup setsid sh -c 'claude --dangerously-skip-permissions -p \"\$(cat ~/prompt.txt)\" > ~/claude.log 2>&1; echo \$? > ~/claude.rc' >/dev/null 2>&1 & }"
rc="" deadline=$(( $(date +%s) + 170*60 ))   # just inside the 3h VM TTL
while [[ -z "$rc" ]] && (( $(date +%s) < deadline )); do
  sleep 60
  rc=$(timeout 60 sbx --cloud exec "$SBX" sh -c 'cat ~/claude.rc 2>/dev/null' || true)
done
[[ -n "$rc" ]] || { echo "claude still running at deadline; saving partial work" >&2; rc=124; }

# Diff against the clone base: captures commits, edits and new files alike.
# mathgraph-data/ is gitignored, so uploaded data stays out of the patch.
# Written inside the VM, then downloaded, so a retried exec can't duplicate output.
mkdir -p "$OUT"
x "cd '$REPO' && git add -A && git diff --binary --cached $BASE > ~/changes.patch"
retry 300 sbx --cloud cp "$SBX:$VHOME/changes.patch" "$OUT/changes.patch"
retry 120 sbx --cloud cp "$SBX:$VHOME/claude.log" "$OUT/claude.log" || true
exit "$rc"
