#!/usr/bin/env bash
# Host build of the device code as a shared library (used by the Python tests and attacks).
set -euo pipefail
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; cd "$(dirname "$0")/.."
gcc -O2 -Wall -Wextra -Wno-misleading-indentation -shared -fPIC -o "${1:-$T/libpsfad.so}" src/*.c host/host_random.c third_party/uECC.c -Ithird_party -Isrc \
  -DuECC_SUPPORTS_secp160r1=0 -DuECC_SUPPORTS_secp192r1=0 -DuECC_SUPPORTS_secp224r1=0 -DuECC_SUPPORTS_secp256k1=0
