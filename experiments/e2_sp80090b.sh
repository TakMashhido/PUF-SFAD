#!/usr/bin/env bash
# E2b: run the NIST SP 800-90B non-IID estimators and IID permutation tests on every exported file.
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$R/results/sp80090b"
for f in "$R"/data/sp80090b/*.bin; do
  n=$(basename "$f" .bin)
  docker run --rm --cpus=2 -e OMP_NUM_THREADS=2 -v "$R/data/sp80090b:/d:ro" pufsfad-90b \
    ./ea_non_iid -i -a -v "/d/$n.bin" 1 > "$R/results/sp80090b/90b_noniid_$n.txt" 2>&1 &
done
wait
