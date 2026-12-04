#!/usr/bin/env bash
set -euo pipefail

: "${MATHGRAPH_ARTIFACT_DIR:?set MATHGRAPH_ARTIFACT_DIR to the run output directory}"
mkdir -p "$MATHGRAPH_ARTIFACT_DIR"
export LC_ALL=C
ulimit -v 4194304
timeout --kill-after=2s 1498s python3 -B "$(dirname "$0")/run.py" \
    --artifact-dir "$MATHGRAPH_ARTIFACT_DIR" 2>&1 | tee "$MATHGRAPH_ARTIFACT_DIR/wkg-07-run.log"
