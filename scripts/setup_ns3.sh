#!/usr/bin/env bash
# Builds ns-3.49 with the lorawan module (v0.4.0, signetlabdei) and the uplink scenario used by
# experiments/e16_ns3_check.py. Only needed to rerun the cross-check: its outputs are cached in
# results/ns3_runs/. cmake and ninja come from the Python environment of scripts/setup_tools.sh.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; export PATH="$T/venv/bin:$PATH"
"$T/venv/bin/python" -m pip install -q cmake ninja 2>/dev/null || uv pip install --python "$T/venv/bin/python" -q cmake ninja
mkdir -p "$T/ns3" && cd "$T/ns3"
[ -d ns-3 ] || git clone -q --depth 1 --branch ns-3.49 https://gitlab.com/nsnam/ns-3-dev.git ns-3
[ -d ns-3/src/lorawan ] || git clone -q --depth 1 --branch v0.4.0 https://github.com/signetlabdei/lorawan.git ns-3/src/lorawan
cp "$REPO/netsim/ns3/pufsfad-uplink.cc" ns-3/scratch/
cd ns-3
./ns3 configure --build-profile=optimized --enable-examples --enable-modules=lorawan -G Ninja
./ns3 build -j "$(nproc)" scratch/pufsfad-uplink
