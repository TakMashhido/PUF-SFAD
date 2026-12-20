#!/usr/bin/env bash
# Installs every tool the pipeline needs into $PUFSFAD_TOOLS (default ~/.local/share/pufsfad-tools).
# Pinned versions: xPack arm-none-eabi-gcc 13.3.1-1.1, Tamarin 1.12.0, Maude 3.5.1, capstone 5.0.9,
# micro-ecc 13d27b5, NIST SP800-90B 87c104d. Needs curl, git, gcc, python3.12, docker.
set -euo pipefail
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; REPO="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$T"/{arm,tamarin,maude,src,dl}; cd "$T/dl"
fetch() { [ -f "$2" ] || curl -sSL -o "$2" "$1"; }
fetch https://github.com/xpack-dev-tools/arm-none-eabi-gcc-xpack/releases/download/v13.3.1-1.1/xpack-arm-none-eabi-gcc-13.3.1-1.1-linux-x64.tar.gz arm.tgz
[ -x "$T/arm/bin/arm-none-eabi-gcc" ] || tar -xzf arm.tgz -C "$T/arm" --strip-components=1
fetch https://github.com/tamarin-prover/tamarin-prover/releases/download/1.12.0/tamarin-prover-1.12.0-linux64-ubuntu.tar.gz tamarin.tgz
[ -x "$T/tamarin/tamarin-prover" ] || tar -xzf tamarin.tgz -C "$T/tamarin"
fetch https://github.com/maude-lang/Maude/releases/download/Maude3.5.1/Maude-3.5.1-linux-x86_64.zip maude.zip
[ -x "$T/maude/maude" ] || { python3 -m zipfile -e maude.zip "$T/maude"; chmod +x "$T/maude/maude"; }
clone() { [ -d "$T/src/$2" ] || git clone -q "$1" "$T/src/$2"; git -C "$T/src/$2" -c advice.detachedHead=false checkout -q "$3"; }
clone https://github.com/capstone-engine/capstone capstone 5.0.9
clone https://github.com/kmackay/micro-ecc micro-ecc 13d27b5c093ff99246b87bad0b4e496afcd5fa41
clone https://github.com/usnistgov/SP800-90B_EntropyAssessment SP800-90B_EntropyAssessment 87c104d0ed4cbc96103e7b8b38d6f2c7e0a6b289
cp "$T/src/micro-ecc"/{uECC.c,uECC.h,uECC_vli.h,types.h} "$T/src/micro-ecc"/*.inc "$REPO/firmware/third_party/"
[ -x "$T/venv/bin/python" ] || python3.12 -m venv "$T/venv"
"$T/venv/bin/python" -m pip install -q -r "$REPO/environment/requirements.txt"
docker image inspect pufsfad-90b >/dev/null 2>&1 || docker build -q -t pufsfad-90b -f "$REPO/environment/Dockerfile.90b" "$T/src/SP800-90B_EntropyAssessment"
bash "$REPO/simulator/build.sh"
echo "tools ready in $T"
