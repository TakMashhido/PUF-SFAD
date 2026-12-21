#!/usr/bin/env bash
# E2c: SP 800-90B IID permutation tests on the selected bits.
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$R/results/sp80090b"
for n in edp_E5_seq edp_E5_crossdev; do
  docker run --rm --cpus=2 -e OMP_NUM_THREADS=2 -v "$R/data/sp80090b:/d:ro" pufsfad-90b ./ea_iid -i -a -v "/d/$n.bin" 1 > "$R/results/sp80090b/90b_iid_$n.txt" 2>&1 &
done
wait
