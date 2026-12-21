#!/usr/bin/env bash
# Runs ea_iid on every replication sample, six at a time (2 CPUs each).
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$R/results/sp80090b"
ls "$R"/data/sp80090b_rep/*.bin | xargs -P 6 -I{} sh -c 'n=$(basename {} .bin); docker run --rm --cpus=2 -e OMP_NUM_THREADS=2 -v "'"$R"'/data/sp80090b_rep:/d:ro" pufsfad-90b ./ea_iid -i -a -v "/d/$n.bin" 1 > "'"$R"'/results/sp80090b/90b_rep_$n.txt" 2>&1'
