#!/usr/bin/env bash
# Build cmsim against the unicorn and capstone libraries shipped with the Python wheels.
set -euo pipefail
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; V="$T/venv/lib/python3.12/site-packages"
cd "$(dirname "$0")"
ln -sf "$V/capstone/lib/libcapstone.so" "$T/libcapstone.so.5"; ln -sf "$V/unicorn/lib/libunicorn.so.2" "$T/libunicorn.so.2"
gcc -O2 -o "$T/cmsim" cmsim.c -I"$V/unicorn/include" -I"$T/src/capstone/include" \
  "$V/unicorn/lib/libunicorn.so.2" "$V/capstone/lib/libcapstone.so" -Wl,-rpath,"$T" -lm -lpthread
