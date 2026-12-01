#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'HELP'
Usage:
  ./sandbox.sh dispatch [--dry-run] [--swarm] BEAD...
  ./sandbox.sh dispatch [--dry-run] [--swarm] --convoy CONVOY
  ./sandbox.sh legacy [verified-sandbox arguments...]

Dispatch ready, unassigned beads to local-polecat. --swarm explicitly
selects cloud-polecat for at least two ready, independent cloud-ready
beads. Check independence and staging needs before using --swarm.
For a convoy, dependencies stay queued until they become ready.

Validate the resolved pools: gc config explain --agent local-polecat
                            gc config explain --agent cloud-polecat
Inspect each bead's notes for its worktree or cloud export path.
HELP
}

case "${1:-}" in
  ""|-h|--help) usage; exit 0 ;;
  legacy) shift; exec sandbox "$@" ;;
  dispatch) shift ;;
  *) usage >&2; exit 2 ;;
esac

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
city=(gc --city "$root")
target=local-polecat
dry_run=false
convoy=
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) dry_run=true; shift ;;
    --swarm) target=cloud-polecat; shift ;;
    --convoy) [[ -z "$convoy" ]] || exit 2; convoy=${2:?Missing convoy ID}; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    --) shift; break ;;
    -*) usage >&2; exit 2 ;;
    *) break ;;
  esac
done

if [[ -n "$convoy" ]]; then
  [[ $# -eq 0 && "$convoy" =~ ^[a-z0-9][a-z0-9.-]+$ ]] || { usage >&2; exit 2; }
  members=$("${city[@]}" convoy status "$convoy" --json | python3 -c '
import json, sys
for child in json.load(sys.stdin)["children"]:
    print(child["id"])
')
  [[ -n "$members" ]] || { echo "Convoy has no children: $convoy" >&2; exit 1; }
  requested=()
  while IFS= read -r member; do requested+=("$member"); done <<< "$members"
else
  [[ $# -gt 0 ]] || { usage >&2; exit 2; }
  requested=("$@")
fi

for bead in "${requested[@]}"; do
  [[ "$bead" =~ ^mathgraph-[a-z0-9]+([.][a-z0-9]+)*$ ]] || {
    echo "Expected a mathgraph bead ID, got: $bead" >&2; exit 2;
  }
done
ready=$("${city[@]}" ready --unassigned --exclude-type epic --exclude-type convoy --exclude-label hold:mayor)
selected=$(python3 -c '
import json, sys

target, convoy, *ids = sys.argv[1:]
if len(ids) != len(set(ids)):
    sys.exit("Duplicate bead IDs")
ready = {
    bead["id"]: bead for bead in json.load(sys.stdin)
    if not (bead.get("metadata") or {}).get("gc.routed_to")
}
missing = [bead for bead in ids if bead not in ready]
if missing:
    print("Unavailable (closed, blocked, held, routed, or assigned): " + ", ".join(missing), file=sys.stderr)
    if not convoy:
        sys.exit(1)
selected = [bead for bead in ids if bead in ready]
if target == "cloud-polecat":
    if len(selected) < 2:
        sys.exit("Cloud swarms require at least two ready beads")
    ineligible = [bead for bead in selected if "cloud-ready" not in (ready[bead].get("labels") or [])]
    if ineligible:
        sys.exit("Missing cloud-ready label: " + ", ".join(ineligible))
print("\n".join(selected))
' "$target" "$convoy" "${requested[@]}" <<< "$ready")
[[ -n "$selected" ]] || { echo "No ready work"; exit 0; }

# Validate the complete batch before mutating routes.
while IFS= read -r bead; do
  "${city[@]}" sling "$target" "$bead" --no-formula --no-convoy --dry-run
done <<< "$selected"
if ! "$dry_run"; then
  batch=${selected//$'\n'/,}
  while IFS= read -r bead; do
    if [[ "$target" == cloud-polecat ]]; then
      "${city[@]}" bd update "$bead" --if-status open --if-assignee "" \
        --set-metadata "mathgraph.swarm=$batch"
    fi
    "${city[@]}" sling "$target" "$bead" --no-formula --no-convoy
  done <<< "$selected"
fi
