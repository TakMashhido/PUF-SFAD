#!/usr/bin/env bash
# Downloads the public STM32L152RE SRAM-PUF corpus (Vinagrero et al., Scientific Data 2023,
# doi:10.5281/zenodo.7529513, CC BY 4.0) and checks its SHA-256 digests.
set -euo pipefail
cd "$(dirname "$0")"
for f in crps.csv sensors.csv; do [ -f "$f" ] || curl -sSL -o "$f" "https://zenodo.org/api/records/7529513/files/$f/content"; done
sha256sum -c <<'SUM'
b9099556f771df6b5df52f204ae46e15b9cb07a914c666b716625ba4b8ebeaa4  crps.csv
bb49bd59f5255e8343765007bf3ea188da47360b76e0fd40772976c3c71f6ba1  sensors.csv
SUM
