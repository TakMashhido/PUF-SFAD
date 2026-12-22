# Reproducing the results

`make all` runs [`scripts/run_all.sh`](../scripts/run_all.sh), which executes every experiment, proof and generator in dependency order, with independent stages in parallel. Logs go to `results/logs/`. A full run takes about 25 minutes on a 12-core machine; `REPLICATE=1 make all` also reruns the 12-sample SP 800-90B stride replication (about 25 more minutes).

## Where each result comes from

| Paper element | Produced by | Result file |
|---|---|---|
| Silicon figure (bias, uniqueness) | `e1_characterize.py` | `e1_characterize.json`, `e1_arrays.npz` |
| Helper-data attack | `e3_helper_attack.py` | `e3_helper_attack.json` |
| Entropy estimates, IID verdicts | `e2_export.py`, `e2_*.sh` | `sp80090b/*.txt` |
| Stride calibration table | `e15_stride.py`, `e2_replicate.*` | `e15_stride.json`, `sp80090b/90b_rep_*` |
| Code selection and entropy budget | `e5_model.py`, `e5b_params.py` | `e5_model.json`, `e5b_params.json` |
| Code design-space figure | `e5b_params.py`, `make_figures.py` | `e5b_params.json`, `figures/f_codes.pdf` |
| Reliability figure | `e5c_reliability.py` | `e5c_reliability.json` |
| Ablation figure | `e11_ablation.py`, `e3_helper_attack.py` | `e11_ablation.json` |
| Modelling attack | `e6_ml.py` | `e6_ml.json` |
| Lifetime and telemetry figure | `e12_lifetime.py`, `e13_telemetry.py` | `e12_lifetime.json`, `e13_telemetry.json` |
| Cycle breakdown, scheme comparison | `e7_cycles.py`, `make_figures.py` | `e7_cycles.json`, `e9_comparison.json` |
| Constant-time results | `e8_timing.py` | `e8_timing.json` |
| Fleet airtime figure (analytic bound) | `e14_fleet.py` | `e14_fleet.json` |
| Simulator against ns-3 | `e16_ns3_check.py`, `netsim/ns3/pufsfad-uplink.cc` | `e16_ns3_check.json`, `ns3_runs/` |
| Fixed-gateway scaling, image size, load | `e17_netsim_static.py` | `e17_netsim_static.json`, `tab_netsim.tex` |
| Mobile gateway | `e18_netsim_mobile.py` | `e18_netsim_mobile.json` |
| Sensitivity to margin, shadowing and cell radius; cost-model check | `e19_netsim_sensitivity.py`, `make_netfigures.py` | `e19_netsim_sensitivity.json`, `tab_sens.tex` |
| Network figures and numbers | `make_netfigures.py` | `figures/f_ns3.pdf`, `f_netscale.pdf`, `f_mobile.pdf`, `netnumbers.tex` |
| Active attacks, server cost | `e10_attacks.py` | `e10_attacks.json` |
| Tamarin table | `scripts/prove.sh` | `tamarin/summary.txt` |
| Every number in the text | `make_numbers.py` | `numbers.tex` |

## Expected variation

- ECDSA verification time depends on the signature, which is regenerated each run, so cycle totals change by under 0.5 %.
- The SP 800-90B permutation tests are randomised. A single test can fail at the 0.001 level on one rerun; `e5b_params.json` records every verdict.
- The ns-3 cross-check reuses the cached runs in `results/ns3_runs/`; delete them and run `make ns3` to rerun ns-3 (about half an hour on 12 cores; the shadowed runs stop at 5,000 devices because ns-3's correlated shadowing needs more than 16 GB at 10,000).
- All other experiments use fixed seeds and reproduce exactly.

## Cycle model calibration

`e7_cycles.py` runs the published Cortex-M4 X25519 assembly on the model and compares it with the author's hardware figure of 548,873 cycles. The model reports 547,840 cycles, an error of 0.19 %.
