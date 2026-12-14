#!/bin/bash
# mathgraph-gfml on the spot VM: Cartesian solves (read-offs at D = 1e7), then the CIPSI ladder.
set -u
cd ~/repo
export MATHGRAPH_DATA=$HOME/repo/mathgraph-data
UV="$HOME/.local/bin/uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7"
$UV python -m mathgraph.discovery.coronene_sqd check > logs/check.log 2>&1
e=$?; echo "check exit $e $(date -u +%FT%TZ)" >> logs/run.log; [ $e = 0 ] || exit 1
for N in 5 10 15 20; do
  ( export OMP_NUM_THREADS=8
    O=$MATHGRAPH_DATA/gfml/sqd-N$N.jsonl
    $UV python -m mathgraph.discovery.coronene_sqd sqd D=29737,100000,1000000,4000000,10000000 N=$N readoff=1 out=$O > logs/sqd-N$N.log 2>&1
    e1=$?
    $UV python -m mathgraph.discovery.coronene_sqd sqd D=1000,5000,10000,50000,500000,5000000 arms=P N=$N out=$O >> logs/sqd-N$N.log 2>&1
    echo "sqd N=$N exit $e1 $? $(date -u +%FT%TZ)" >> logs/run.log ) &
done
wait
OMP_NUM_THREADS=32 timeout 10h $UV python -m mathgraph.discovery.coronene_sqd cipsi out=$MATHGRAPH_DATA/gfml/cipsi.jsonl > logs/cipsi.log 2>&1
echo "cipsi exit $? $(date -u +%FT%TZ)" >> logs/run.log
