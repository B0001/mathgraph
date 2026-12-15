#!/usr/bin/env bash
# End-to-end verification gate for Epic mathgraph-orqn (Bead mathgraph-orqn.4):
#   Gate 1: Zero sorry/sorryAx/admit scan + Lean v4.37.0-rc2 (-DwarningAsError=true) build,
#           Probe.lean non-vacuity check, and AuditAxioms.lean (#audit_sqdrift) standard-axiom audit.
#   Gate 2: Workspace Cargo.toml scan & cargo clippy (-D warnings) check.
#   Gate 3: Python syntax/ruff check, pytest suite, zero-skip MATHGRAPH_DATA corpus unittest gate,
#           and optional sibling krylov-quantum-solver (CHEM_REPO) spec test gate.
#   Gate 4: mathgraph juw.28 temporal elaborated-parent SURVIVE reproduction & exact parity check,
#           plus SqDriftFormal elaborated declaration dump, index bijection, and PRX theorem lookup.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="${MATHGRAPH_DATA:-$ROOT/mathgraph-data}"
CHEM_DIR="${CHEM_REPO:-$HOME/Downloads/chem}"
LEAN_TOOLCHAIN="leanprover/lean4:v4.37.0-rc2"

DRY_RUN=0
SKIP_CHEM=0
FULL_MATHLIB_DUMP=0

usage() {
  cat <<'EOF'
Usage: scripts/verify_juw28_gate.sh [OPTIONS]

Options:
  --dry-run             Print planned gate commands and validate static prerequisites without running builds.
  --skip-chem           Skip optional sibling krylov-quantum-solver (CHEM_REPO) spec pytest gate.
  --full-mathlib-dump   Dump all ~303k transitive Mathlib declarations before filtering to SqDriftFormal.
  -h, --help            Show this help message and exit.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --skip-chem)
      SKIP_CHEM=1
      shift
      ;;
    --full-mathlib-dump)
      FULL_MATHLIB_DUMP=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -d "$HOME/.elan/bin" ]]; then
  export PATH="$HOME/.elan/bin:$PATH"
fi

run_lake() {
  if command -v elan >/dev/null 2>&1; then
    elan run "$LEAN_TOOLCHAIN" lake "$@"
  else
    lake "$@"
  fi
}

echo "=== [Gate 1/4] Lean v4.37.0-rc2 Zero-Sorry, -DwarningAsError=true & Standard-Axiom Gate ==="
for req in \
  "$ROOT/sqdrift/SqDriftFormal.lean" \
  "$ROOT/sqdrift/Probe.lean" \
  "$ROOT/sqdrift/checks/AuditAxioms.lean" \
  "$ROOT/sqdrift/SqDriftFormal/Hybrid/SqDriftKrylov.lean" \
  "$ROOT/results/sqdrift_prx_stress.json" \
  "$ROOT/results/mathgraph-juw.28.json"; do
  if [[ ! -f "$req" ]]; then
    echo "Missing required file: $req" >&2
    exit 1
  fi
done

if [[ "$DRY_RUN" -eq 1 ]]; then
  echo "[dry-run] scan sqdrift/*.lean for sorry / sorryAx / admit tokens"
  echo "[dry-run] lake --dir $ROOT/sqdrift build SqDriftFormal (-DwarningAsError=true)"
  echo "[dry-run] lake --dir $ROOT/sqdrift env lean -DwarningAsError=true $ROOT/sqdrift/Probe.lean"
  echo "[dry-run] lake --dir $ROOT/sqdrift env lean -DwarningAsError=true $ROOT/sqdrift/checks/AuditAxioms.lean"
  echo "[dry-run] cargo clippy --manifest-path <Cargo.toml> --all-targets -- -D warnings"
  echo "[dry-run] uv run python -m pytest tests"
  echo "[dry-run] MATHGRAPH_DATA=$DATA_DIR uv run python -m unittest discover -s tests (zero-skip grep OK)"
  if [[ "$SKIP_CHEM" -eq 0 ]]; then
    echo "[dry-run] uv run --directory $CHEM_DIR python -m pytest -q tests/test_qdrift_krylov_spec.py (if present)"
  fi
  echo "[dry-run] MATHGRAPH_DATA=$DATA_DIR uv run --offline python -m mathgraph.discovery.temporal_elab score-parents --prereg juw28 --data $DATA_DIR --out <tmp>/juw28.json"
  echo "[dry-run] DumpLookupGate.lean + mathgraph.discovery.sqdrift_lookup build_index & exact-name theorem verification"
  exit 0
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/verify_juw28_gate.XXXXXX")"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

(
  cd "$ROOT"
  uv run python - <<'PY'
import pathlib
import re

roots = [
    pathlib.Path("sqdrift/SqDriftFormal"),
    pathlib.Path("sqdrift/SqDriftFormal.lean"),
    pathlib.Path("sqdrift/Probe.lean"),
    pathlib.Path("sqdrift/checks"),
]
files = []
for r in roots:
    if r.is_file():
        files.append(r)
    else:
        files.extend(sorted(r.rglob("*.lean")))

assert files, "No Lean files found under sqdrift/"
pattern = re.compile(r"\b(sorry|sorryAx|admit)\b")
hits = []
for path in files:
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), 1):
        code = line.split("--", 1)[0]
        m = pattern.search(code)
        if m:
            hits.append(f"{path}:{lineno}: forbidden token {m.group(1)!r}")

if hits:
    raise SystemExit("Forbidden Lean tokens detected:\n" + "\n".join(hits))
print(f"[Gate 1] 0 sorry/sorryAx/admit tokens across {len(files)} Lean files.")
PY
)

run_lake --dir "$ROOT/sqdrift" build SqDriftFormal
run_lake --dir "$ROOT/sqdrift" env lean -DwarningAsError=true "$ROOT/sqdrift/Probe.lean"
run_lake --dir "$ROOT/sqdrift" env lean -DwarningAsError=true "$ROOT/sqdrift/checks/AuditAxioms.lean" \
  | tee "$TMP_DIR/audit_axioms.log"
grep -E '^[0-9]+ SqDriftFormal declarations, standard axioms only$' "$TMP_DIR/audit_axioms.log" >/dev/null

echo "=== [Gate 2/4] Rust Cargo Manifest Discovery & cargo clippy Gate ==="
MANIFESTS=()
while IFS= read -r -d '' mf; do
  MANIFESTS+=("$mf")
done < <(
  find "$ROOT" \
    \( -path "$ROOT/.git" -o -path "$ROOT/.venv" -o -path "$ROOT/.gc" \
       -o -path "$ROOT/mathgraph-data" -o -path "$ROOT/sqdrift/.lake" \) -prune \
    -o -name Cargo.toml -print0
)
if [[ "$SKIP_CHEM" -eq 0 && -d "$CHEM_DIR" ]]; then
  while IFS= read -r -d '' mf; do
    MANIFESTS+=("$mf")
  done < <(
    find "$CHEM_DIR" \
      \( -path "$CHEM_DIR/.git" -o -path "$CHEM_DIR/.venv" -o -path "$CHEM_DIR/target" \) -prune \
      -o -name Cargo.toml -print0
  )
fi

if [[ "${#MANIFESTS[@]}" -eq 0 ]]; then
  echo "[Gate 2] cargo clippy: 0 Cargo.toml manifests found (pure Lean + Python workspaces)."
else
  for mf in "${MANIFESTS[@]}"; do
    echo "[Gate 2] cargo clippy --manifest-path $mf --all-targets -- -D warnings"
    cargo clippy --manifest-path "$mf" --all-targets -- -D warnings
  done
fi

echo "=== [Gate 3/4] Python Lint/Compile, Pytest, Zero-Skip Corpus Unittest & Solver Gate ==="
NEW_PY_FILES=(
  "$ROOT/experiments/stress_sqdrift_prx_theorem.py"
  "$ROOT/tests/test_sqdrift_prx_stress.py"
  "$ROOT/tests/test_verify_juw28_gate.py"
)
(
  cd "$ROOT"
  uv run python -m py_compile "${NEW_PY_FILES[@]}"
)
if command -v ruff >/dev/null 2>&1; then
  ruff check "${NEW_PY_FILES[@]}"
elif [[ "$SKIP_CHEM" -eq 0 && -x "$CHEM_DIR/.venv/bin/ruff" ]]; then
  "$CHEM_DIR/.venv/bin/ruff" check "${NEW_PY_FILES[@]}"
else
  echo "[Gate 3] py_compile passed (ruff binary not in PATH)."
fi

(
  cd "$ROOT"
  uv run python -m pytest tests
)

(
  set -o pipefail
  cd "$ROOT"
  MATHGRAPH_DATA="$DATA_DIR" uv run python -m unittest discover -s tests 2>&1 \
    | tee "$TMP_DIR/unittest.log"
  grep -xE 'OK( \(expected failures=[0-9]+\))?' "$TMP_DIR/unittest.log" >/dev/null
  echo "[Gate 3] Corpus unittest verification passed with zero skips."
)

if [[ "$SKIP_CHEM" -eq 0 && -f "$CHEM_DIR/tests/test_qdrift_krylov_spec.py" ]]; then
  uv run --directory "$CHEM_DIR" python -m pytest -q tests/test_qdrift_krylov_spec.py
  echo "[Gate 3] Sibling krylov-quantum-solver spec suite passed ($CHEM_DIR)."
else
  echo "[Gate 3] Sibling krylov-quantum-solver check skipped (--skip-chem or $CHEM_DIR absent)."
fi

echo "=== [Gate 4/4] mathgraph juw.28 SURVIVE Parity & SqDriftFormal Elaborated Lookup Gate ==="
if [[ ! -d "$DATA_DIR" ]]; then
  echo "Missing staged corpus directory MATHGRAPH_DATA=$DATA_DIR" >&2
  exit 1
fi

(
  cd "$ROOT"
  MATHGRAPH_DATA="$DATA_DIR" uv run --offline python -m mathgraph.discovery.temporal_elab \
    score-parents --prereg juw28 --data "$DATA_DIR" --out "$TMP_DIR/juw28.json"
  uv run python - "$TMP_DIR/juw28.json" "$ROOT/results/mathgraph-juw.28.json" <<'PY'
import json
import sys
from pathlib import Path

observed = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
reference = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

assert observed["verdict"] == "SURVIVE", f"Expected SURVIVE, got {observed['verdict']}"
assert observed["primary"]["verdict"] == "SURVIVE", observed["primary"]
delta = observed["primary"]["delta"]
ci_lo, ci_hi = observed["primary"]["ci"]
ref_delta = reference["primary"]["delta"]
ref_ci = reference["primary"]["ci"]

assert delta >= 0.03, f"primary.delta={delta} < 0.03"
assert ci_lo > 0.0, f"primary.ci[0]={ci_lo} <= 0"
assert abs(delta - ref_delta) < 1e-12, f"delta drift: {delta} vs {ref_delta}"
assert [round(ci_lo, 12), round(ci_hi, 12)] == [round(ref_ci[0], 12), round(ref_ci[1], 12)], (
    f"CI drift: {[ci_lo, ci_hi]} vs {ref_ci}"
)
print(f"[Gate 4] juw.28 SURVIVE parity verified (delta={delta:.6f}, 95% CI=[{ci_lo:.6f}, {ci_hi:.6f}]).")
PY
)

(
  cd "$ROOT"
  uv run python - "$TMP_DIR/DumpLookupGate.lean" "$FULL_MATHLIB_DUMP" <<'PY'
import sys
from pathlib import Path
from mathgraph.discovery.temporal_elab import dumper

dest = Path(sys.argv[1])
full_dump = int(sys.argv[2]) == 1
src = dumper(["SqDriftFormal"])
if not full_dump:
    anchor = "    let modName := env.header.moduleNames[modIdx.toNat]!\n"
    assert src.count(anchor) == 1, "DumpDecls anchor changed"
    src = src.replace(
        anchor,
        anchor + "    if !(`SqDriftFormal).isPrefixOf modName then\n      continue\n",
    )
dest.write_text(src, encoding="utf-8")
PY
)

(
  cd "$TMP_DIR"
  run_lake --dir "$ROOT/sqdrift" env lean "$TMP_DIR/DumpLookupGate.lean"
)

(
  cd "$ROOT"
  uv run python - "$TMP_DIR" <<'PY'
import sys
from pathlib import Path
from mathgraph.discovery import sqdrift_lookup as sq

work = Path(sys.argv[1])
raw = work / "decls_elab.jsonl"
dest = work / "sqdrift-index"
counts = {}
probes = sq.build_index(raw, work, dest, counts)
assert probes[sq.MISS] is None
assert probes[sq.HIT] == {"kind": "theorem", "module": sq.HIT_MODULE}
assert counts["eligible"] == counts["indexed"] == counts["verified"] > 0

table = sq.load_index(dest)
required_theorems = {
    "SqDriftFormal.Hybrid.sqdrift_reference_state_bound": "SqDriftFormal.Hybrid.ErrorBudget",
    "SqDriftFormal.Hybrid.sqdrift_trajectory_variance_master_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_trajectory_asymmetric_cubic_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_trajectory_preregistered_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.commutatorVariance_skewed_le": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_effective_variance_sample_complexity": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_sampling_tv_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_krylov_hybrid_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Hybrid.sqdrift_krylov_aposteriori_variance_bound": "SqDriftFormal.Hybrid.SqDriftKrylov",
    "SqDriftFormal.Algebra.rayleigh_nested_optimal_prefix_bound": "SqDriftFormal.Algebra.Krylov",
    "SqDriftFormal.Norms.traceNorm_intervalIntegral_le": "SqDriftFormal.Norms.SchattenDiamond",
    "SqDriftFormal.Norms.sum_norm_diag_le_traceNorm": "SqDriftFormal.Norms.SchattenDiamond",
}
for name, expected_module in required_theorems.items():
    hit = sq.lookup(table, name)
    assert hit is not None, f"Missing expected theorem in SqDriftFormal index: {name}"
    assert hit["kind"] == "theorem", f"Expected theorem kind for {name}, got {hit['kind']}"
    assert hit["module"] == expected_module, (
        f"Module mismatch for {name}: {hit['module']} != {expected_module}"
    )

print(
    f"[Gate 4] SqDriftFormal elaborated index bijection verified: "
    f"{counts['verified']} declarations indexed, all {len(required_theorems)} required theorems resolved."
)
PY
)

echo "=== ALL 4 VERIFICATION GATES PASSED ==="
