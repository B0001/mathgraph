#!/bin/bash
# Recreate the two prespecified pilots and the max-d replay in a new directory.
set -euo pipefail
cd "$(dirname "$0")"
p=$(mktemp -d)
echo "$p"
clang++ -O3 -std=c++17 filter.cpp -o "$p/filter"
clang++ -O3 -std=c++17 score.cpp -o "$p/score"
geng -q -k 10 > "$p/all"
"$p/filter" < "$p/all" > "$p/hard"
mkdir "$p/10" "$p/11" "$p/max"
python3 - "$p" <<'PY'
import random, sys
from pathlib import Path
p = Path(sys.argv[1])
for seed, name, n, k in [(10, "all", 2894632, 128), (11, "hard", 3817, 5)]:
    indices = set(random.Random(seed).sample(range(n), k))
    with (p / name).open() as src, (p / str(seed) / "sample").open("w") as out:
        for i, g in enumerate(src):
            if i in indices:
                out.write(g)
        assert i + 1 == n
PY
for s in 10 11; do
  export MATHGRAPH_ARTIFACT_DIR="$p/$s"
  uv run --with scipy==1.18.1 --with networkx==3.7 python ../wkg-27-min/run.py \
    --order 10 --graphs "$p/$s/sample" --wall 600 --out "$p/$s/old.json"
  cat "$p/$s/old.json"
done
geng -q -k 10 33:33 > "$p/max/sample"
for s in 10 11 max; do
  "$p/filter" < "$p/$s/sample" > "$p/$s/todo"
  time "$p/score" < "$p/$s/todo" > "$p/$s/log"
done
python3 - "$p" <<'PY'
from pathlib import Path
import sys, replay
for name in ("11", "max"):
    a = Path(sys.argv[1]) / name
    print(replay.replay((a/"todo").read_text().split(), a/"log", a/"extra",
                        a/"cases-10-0.jsonl.gz" if name == "11" else None))
PY
