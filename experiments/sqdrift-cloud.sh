#!/usr/bin/env bash
# One disposable Docker Cloud micro sandbox. No agent, repo clone or mounted credentials.
set -euo pipefail
cd "$(dirname "$0")/.."
cli=${SBX_BIN:-sbx}
if [[ -z ${SBX_BIN:-} && -x .gc/bin/sbx ]]; then cli=.gc/bin/sbx; fi
cloud=("$cli" --cloud --no-input)
name="sqdrift-$(date +%s)-$RANDOM-$RANDOM"
create=(create --name "$name" --no-progress --cpus 1 --memory 2g --ttl 15m --on-timeout delete
        --allow-network pypi.org,files.pythonhosted.org --image-ref docker.io/library/python:3.12-slim)
out=results/sqdrift_krylov_10_14.json
[[ $# -le 1 ]] || exit 2
case ${1:---dry-run} in
  --dry-run) printf '%q ' "${cloud[@]}" "${create[@]}"; printf '\n10..14 qubits -> %s\n' "$out"; exit ;;
  --run) ;;
  *) echo "Usage: $0 [--dry-run|--run]" >&2; exit 2 ;;
esac

command -v timeout >/dev/null
command -v python3 >/dev/null
for f in experiments/{falsify_sqdrift_krylov,sqdrift_sparse}.py; do test -r "$f"; done
run=.gc/artifacts/mathgraph-8dip/$name
mkdir -p results "$run"
echo "Run log: $run/runner.log"
exec > >(tee -a "$run/runner.log") 2>&1
phase() { stage=$1; printf '[%s] %s\n' "$(date -u +%FT%TZ)" "$stage"; }
cloud_cmd() {
  local seconds=$1
  shift
  timeout -k 5 "$seconds" "${cloud[@]}" "$@" </dev/null
}
phase "checking inventory"
inventory=$(cloud_cmd 20 ls --quiet)
if grep -Fxq "$name" <<<"$inventory"; then echo "Name already in use: $name"; exit 1; fi

ref=$name
tmp=$(mktemp "$out.XXXXXX")
cleanup() {
  local rc=$?
  trap - EXIT
  trap '' INT TERM HUP
  if (( rc )); then echo "Failed during $stage (exit $rc). See $run/runner.log" >&2; fi
  rm -f "$tmp"
  phase "removing $ref"
  cloud_cmd 75 rm --force "$ref" || echo "Checking inventory after removal error" >&2
  inventory=$(cloud_cmd 20 ls --quiet) || { echo "Could not verify removal of $ref" >&2; exit 1; }
  if grep -Eq "(^|/)$name$" <<<"$inventory"; then echo "$name still listed" >&2; exit 1; fi
  echo "$name absent from inventory"
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP

phase "creating $name"
rc=0
cloud_cmd 180 "${create[@]}" 2>&1 | tee "$run/create.log" || rc=$?
id=$(awk '/^sbx_[a-z0-9]+$/ {print; exit}' "$run/create.log")
ref=${id:-$name}
if (( rc )); then
  echo "Create exited $rc. Checking whether $ref is ready before continuing."
  cloud_cmd 20 exec "$ref" python -V || exit "$rc"
fi
for file in falsify_sqdrift_krylov.py sqdrift_sparse.py; do
  phase "uploading $file to $ref"
  cloud_cmd 25 cp "experiments/$file" "$ref:/tmp/$file" || {
    echo "Retrying upload via stdin"
    timeout -k 5 20 "${cloud[@]}" exec -i "$ref" sh -c 'cat > "$1"' sh "/tmp/$file" < "experiments/$file"
  }
done
phase "installing packages and running sweep"
cloud_cmd 660 exec "$ref" sh -ec '
  cd /tmp
  python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: numpy==2.4.6 scipy==1.15.3
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -u sqdrift_sparse.py
'
phase "downloading and validating sweep"
cloud_cmd 30 cp "$ref:/tmp/sweep.json" "$tmp" || cloud_cmd 20 exec "$ref" cat /tmp/sweep.json > "$tmp"
python3 - "$tmp" <<'PYTHON'
import json, sys
with open(sys.argv[1]) as f:
    cases = json.load(f)["cases"]
grid = {(m,n,d) for m in ("Heisenberg","TFIM") for n in range(10,15) for d in (8,32,128)}
if len(cases) != len(grid) or grid != {(c["model"],c["n"],c["N"]) for c in cases
                                      if len(c["channels"]) == 5 and len(c["energies"]) == 3}:
    sys.exit("Incomplete sweep")
PYTHON
mv -f "$tmp" "$out"
echo "$out"
