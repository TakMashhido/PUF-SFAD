#!/usr/bin/env bash
# Reproduces every result, figure and number. Independent stages run in parallel.
# Set REPLICATE=1 to also rerun the 12-sample SP 800-90B stride replication (about 25 minutes).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
T="${PUFSFAD_TOOLS:-$HOME/.local/share/pufsfad-tools}"; PY="${PY:-$T/venv/bin/python}"; LOG="$REPO/results/logs"; mkdir -p "$LOG"
run() { local n=$1; shift; ( "$@" > "$LOG/$n.log" 2>&1 && echo "  ok   $n" ) || { echo "  FAIL $n (see results/logs/$n.log)"; return 1; }; }
E() { run "$1" bash -c "cd experiments && $PY $2"; }
echo "[0] dataset"; [ -f data/sram.npz ] || { bash data/fetch.sh && E load load_dataset.py; }
echo "[1] builds and independent experiments"
E e1 e1_characterize.py & E e3 e3_helper_attack.py & E e5 e5_model.py & E e6 e6_ml.py & E e11 e11_ablation.py &
E e12 e12_lifetime.py & E e13 e13_telemetry.py & E e14 e14_fleet.py & E e15 e15_stride.py &
( E e2x e2_export.py && run e2n bash experiments/e2_sp80090b.sh && run e2i bash experiments/e2_iid.sh ) &
( [ "${REPLICATE:-0}" = 1 ] && E e2r e2_replicate.py && run e2rr bash experiments/e2_replicate.sh || true ) &
run host bash firmware/host/build_host.sh & run arm bash firmware/build.sh & run sim bash simulator/build.sh & wait
echo "[2] dependent experiments"
run tests "$PY" -m pytest -q tests -p no:cacheprovider & E e5b e5b_params.py & E e5c e5c_reliability.py &
E e7 e7_cycles.py & E e8 e8_timing.py & E e10 e10_attacks.py & run proofs bash scripts/prove.sh &
E e16 e16_ns3_check.py & E e17 e17_netsim_static.py & E e18 e18_netsim_mobile.py & E e19 e19_netsim_sensitivity.py & wait
echo "[3] figures, numbers, schematics"
E figs make_figures.py && E nums make_numbers.py && E net make_netfigures.py && run diag "$PY" diagrams/diagrams.py
