<div align="center">

# PUF-SFAD

**Device-bound broadcast firmware distribution for LoRaWAN fleets, with no provisioned secrets**

[![License: MIT](https://img.shields.io/badge/license-MIT-0072B2.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-0072B2.svg)](environment/requirements.txt)
[![Tamarin: 11 lemmas, 2 variants](https://img.shields.io/badge/Tamarin-11%20lemmas%2C%202%20variants-009E73.svg)](formal/)
[![Cortex-M0+, M3, M4](https://img.shields.io/badge/Cortex--M-M0%2B%2C%20M3%2C%20M4-D55E00.svg)](firmware/)
[![Cross-checked against ns-3](https://img.shields.io/badge/LoRaWAN%20model-checked%20against%20ns--3-CC79A7.svg)](netsim/)
[![Data: 84 real boards](https://img.shields.io/badge/data-84%20STM32%20boards-6B6B6B.svg)](data/)

</div>

PUF-SFAD binds every firmware update to the target silicon using the SRAM power-up state of an ordinary microcontroller, and still sends the image once to the whole fleet. The device stores no secret, and the update server stores none either. This repository holds the device firmware, the analysis pipeline on real SRAM data from 84 STM32L152RE boards, a calibrated Cortex-M cycle model, a LoRaWAN firmware-update simulator cross-checked against ns-3, the Tamarin proofs, and every result and figure.

<p align="center"><img src="docs/images/architecture.png" width="900" alt="PUF-SFAD architecture in four zones: the vendor signs releases offline and enrols devices at the factory; the cloud holds the distribution server, the fleet monitor and a table of public records; an untrusted gateway multicasts the image; the field device regenerates its key from SRAM and keeps only public or sealed data in flash, with a fuse and a monotonic counter."></p>

## What it does

- **Regenerates a key from biased SRAM safely.** A calibrated stable-pair extractor removes the layout-dependent bias of real SRAM. Its output passes the NIST SP 800-90B IID track on all 6 samples and leaves 184 bits of residual entropy after error correction.
- **Keeps multicast while binding the update to one device.** The regenerated key is the static identity of a Noise `KK` handshake, which gives mutual authentication and forward secrecy and delivers the release key. The image is vendor-signed, encrypted once and multicast as coded fragments. With manifest multicast, the per-device downlink is 112 bytes.
- **Runs over LoRaWAN with fixed and mobile gateways.** The handshake runs inside the Class C multicast session. Fragments are identical for every device, so a device keeps what it heard on earlier passes of a gateway on a vehicle.
- **Gets more reliable with use.** Each update folds a fresh readout into a sealed stability state, reports decoder health to the server, and can re-enrol and rotate the key inside the authenticated session.

## Key results

| Result | Value | Source |
|---|---|---|
| Root key recovered from public helper data, conventional Rep+RS extractor | 45 of 84 boards | [`e3_v1_attack.json`](results/e3_v1_attack.json) |
| Selected bits: inter-board Hamming distance | 49.98 % (raw cells: 33.07 %) | [`e1_characterize.json`](results/e1_characterize.json) |
| SP 800-90B IID track at the calibrated stride | 6 of 6 samples pass, min-entropy 0.996 bit/bit | [`e5b_params.json`](results/e5b_params.json) |
| Key reconstructions on held-out readouts | 20,772 keys, 0 failures (95 % bound 1.4e-4) | [`e5c_reliability.json`](results/e5c_reliability.json) |
| Secret-bit prediction by a model trained on 63 boards | 50.0 % (chance), 79.5 % on raw cells | [`e6_ml.json`](results/e6_ml.json) |
| Selected-bit error, factory (E=5) vs. after 3 field updates (E=8) | 2.77 % to 1.89 % | [`e12_lifetime.json`](results/e12_lifetime.json) |
| Fleet monitor detects a common-mode shift | p = 4.9e-13, 71 of 84 boards | [`e13_telemetry.json`](results/e13_telemetry.json) |
| 256 KiB update on Cortex-M4 / M0+ | 77.5 M / 166.0 M cycles, 1.74 KB peak stack | [`e7_cycles.json`](results/e7_cycles.json) |
| Simulator uplink model against ns-3 lorawan, 100 to 10,000 devices | within 1.7 percentage points | [`e16_ns3_check.json`](results/e16_ns3_check.json) |
| Fleet update, 1,000 devices, one gateway, 64 KiB image | key wrap 25.0 h; PUF-SFAD 27.8 h (+11.4 ± 1.8 %); manifest multicast 26.3 h (+5.4 ± 1.0 %); per-device images 43 days | [`e17_netsim_static.json`](results/e17_netsim_static.json) |
| Mobile gateway at 10 m/s, 300 devices, 32 KiB image | median device updated after 1.08 passes (manifest multicast); per-device images reach 10 % in 30 passes | [`e18_netsim_mobile.json`](results/e18_netsim_mobile.json) |
| Active attacks (11 vectors, 500 to 3,000 attempts each) | 0 accepted; 336 of 336 honest updates complete | [`e10_attacks.json`](results/e10_attacks.json) |

<p align="center"><img src="docs/images/ablation.png" width="900" alt="Extractor ablation: the helper-data attack on the conventional extractor, attacker accuracy for seven extractor designs, and worst-board key failure with residual entropy."></p>

## Repository layout

```
.
├── firmware/        Device code in C: crypto, BCH decoder, extractor, protocol (src/),
│                    benchmark image (bench/), host build and reference server (host/)
├── simulator/       cmsim: Cortex-M0+/M3/M4 cycle model on Unicorn and Capstone
├── netsim/          ns-3 scenario used to cross-check the LoRaWAN model
├── experiments/     One script per experiment (e1 to e19), the LoRaWAN simulator (lorasim.py),
│                    figure and number generators
├── formal/          Tamarin models of the earlier design, PUF-SFAD and its manifest-multicast variant
├── tests/           Known-answer, interoperability and protocol tests
├── diagrams/        Generator for the five schematics (vector PDF, SVG, HTML)
├── data/            Provenance and download script for the SRAM corpus
├── results/         Every JSON result, cached ns-3 runs, SP 800-90B reports, Tamarin proofs, figures
├── docs/            Method, protocol and reproduction notes; README images
├── environment/     Pinned Python requirements and the SP 800-90B container
├── scripts/         Tool setup (including ns-3), full pipeline, proofs
└── legacy/          The earlier simulation, kept for reference (see its README)
```

## Quick start

Requirements: Linux x86-64, Python 3.12, `gcc`, `git`, `curl` and Docker. Everything else installs into `~/.local/share/pufsfad-tools` (override with `PUFSFAD_TOOLS`).

```bash
git clone https://github.com/TakMashhido/PUF-SFAD.git && cd PUF-SFAD
make setup      # ARM GCC 13.3, Tamarin 1.12, Maude 3.5.1, Python venv, NIST tool, cycle model
make data       # download the 209 MB corpus from Zenodo and check its SHA-256
make test       # device code against independent libraries (cryptography, noiseprotocol)
make all        # every experiment, proof, figure and number
```

Individual targets: `make bench` (cycle counts), `make proofs` (Tamarin), `make netsim` (LoRaWAN simulations), `make ns3` (build ns-3 to rerun the cross-check), `make figures`. [`docs/reproducing.md`](docs/reproducing.md) maps every figure and table to the experiment that produces it.

## How it works

<p align="center"><img src="docs/images/pipeline.png" width="900" alt="Key regeneration in five stages: real SRAM power-up cells, pairing at the calibrated stride of 2,048 cells, keeping pairs that are opposite in every enrolment readout, four BCH(255,47,42) blocks against public helper data, and HKDF to the static X25519 key. Field readouts refine the selection through a sealed stability state; an attacker who sees only the public record guesses kept bits at chance."></p>

<p align="center"><img src="docs/images/protocol.png" width="900" alt="One update between device, gateway and server in four phases: key regeneration on the device, the Noise KK handshake (m1 72 B with counter and decoder weights, m2 196 B with the signed manifest and content key), the image multicast once per release in 4 KiB AES-256-GCM chunks, and the 56 B receipt that can announce a rotated key. Device steps are annotated with their Cortex-M4 cycle counts and the server step with its time per device."></p>

<p align="center"><img src="docs/images/lorawan.png" width="900" alt="PUF-SFAD on LoRaWAN. Left, a fixed gateway serves one Class C session per downlink data rate; inside a session it sends a due handshake frame first and a coded fragment otherwise, each followed by the duty-cycle off-time, and devices send m1 and m3 in the idle gaps. Right, a gateway on a vehicle passes the devices; identical coded fragments are kept across passes and an interrupted handshake resumes on the next contact."></p>

| Device lifecycle | Code design space |
|:-:|:-:|
| <img src="docs/images/lifecycle.png" width="400" alt="Device lifecycle: manufactured, enrolled, PUF path after the fuse is blown, field updates that accumulate readouts, and re-enrolment with key rotation when decoder health drops."> | <img src="docs/images/codes.png" width="440" alt="Code design space: residual min-entropy against key failure at a 10 percent raw error rate for every BCH code of length 255 with the fewest blocks that clear 128 bits. The chosen BCH(255,47,42) with four blocks is the only code above the entropy floor that stays reliable under stress."> |

[`docs/method.md`](docs/method.md) describes the extractor and the lifetime mechanism; [`docs/protocol.md`](docs/protocol.md) gives the message formats, manifest multicast and the LoRaWAN mapping.

## LoRaWAN evaluation

[`experiments/lorasim.py`](experiments/lorasim.py) is a discrete-event model of firmware distribution in a LoRaWAN cell: Class C multicast sessions per data rate, coded fragments, the per-device exchange of each scheme inside the session, duty cycles, a half-duplex gateway, background sensor traffic and per-frame Rayleigh fading. Its physical and medium-access layer reproduces the ns-3 `lorawan` module (path loss, shadowing, sensitivities, the Goursaud inter-SF isolation matrix, eight reception paths). [`netsim/ns3/pufsfad-uplink.cc`](netsim/ns3/pufsfad-uplink.cc) runs the same cells in ns-3.49 with `lorawan` v0.4.0, and the two agree on uplink delivery to within 1.7 percentage points.

| Cross-check against ns-3 | Mobile gateway |
|:-:|:-:|
| <img src="docs/images/ns3.png" width="380" alt="Uplink delivery ratio against the number of devices in a 5 km cell: ns-3 points and simulator lines agree with and without shadowing, falling to about 64 percent at 10,000 devices."> | <img src="docs/images/mobile.png" width="520" alt="Mobile gateway: fraction of devices updated against passes at 10 m/s, and median passes per scheme for 5, 10 and 20 m/s. Multicast schemes update every device within a few passes; per-device images update 27, 10 and 3 percent of devices in 30 passes."> |

<p align="center"><img src="docs/images/netscale.png" width="900" alt="Fixed gateway with a 64 KiB image: fleet completion time and radio energy per device against the number of devices, from 100 to 10,000, for per-device images, PUF-SFAD, PUF-SFAD with manifest multicast, SUIT key wrap and plaintext multicast."></p>

Five schemes are compared on the same cells: signed plaintext multicast (no confidentiality, the lower bound), SUIT key wrap (needs a provisioned device key), PUF-SFAD, PUF-SFAD with manifest multicast, and per-device encrypted images as in earlier PUF-bound designs. Every scheme runs on the same ten placements (five at 10,000 devices), so overheads are paired differences with 95 % confidence intervals. Over key wrap, PUF-SFAD costs 1.2 ± 0.3 % of fleet time at 100 devices and 11.4 ± 1.8 % at 1,000 (5.4 ± 1.0 % with manifest multicast). The cost grows linearly with the number of devices per gateway, because every exchange takes gateway airtime from the fragments; a first-order airtime model predicts most of it, and the rest is uplink contention. At 10,000 devices the overhead is 70 ± 16 % (52 ± 25 % with manifest multicast). Per-device images are 4.7 times slower than PUF-SFAD at 100 devices, 37 times at 1,000 and 161 times at 10,000. `e19_netsim_sensitivity.py` varies the session margin, shadowing and cell radius.

## Experiments

| Script | Question | Output |
|---|---|---|
| `e1_characterize.py` | Uniqueness, reliability, bias and spatial correlation of real SRAM | `e1_characterize.json` |
| `e2_*` | NIST SP 800-90B estimators and IID tests, including stride replication | `sp80090b/` |
| `e3_v1_attack.py` | Helper-data-only key recovery against a Rep+RS code offset | `e3_v1_attack.json` |
| `e5_model.py`, `e5b_params.py` | Cell reliability model; code selection under an entropy budget | `e5_model.json`, `e5b_params.json` |
| `e5c_reliability.py` | Shipped decoder on every real word; Monte Carlo waterfall | `e5c_reliability.json` |
| `e6_ml.py` | Modelling attack with learned classifiers across boards | `e6_ml.json` |
| `e7_cycles.py`, `e8_timing.py` | End-to-end cycles, memory and constant-time checks on three cores | `e7_cycles.json`, `e8_timing.json` |
| `e10_attacks.py` | Active protocol attacks and server cost | `e10_attacks.json` |
| `e11_ablation.py` | Seven extractor designs on the same boards | `e11_ablation.json` |
| `e12_lifetime.py` | Reliability versus accumulated readouts, measured and modelled | `e12_lifetime.json` |
| `e13_telemetry.py` | Fleet health telemetry and drift detection | `e13_telemetry.json` |
| `e14_fleet.py` | Analytic LoRaWAN airtime bound: multicast, key wrap and per-device images | `e14_fleet.json` |
| `e15_stride.py` | Pairing-stride calibration on 24 boards, checked on 60 | `e15_stride.json` |
| `e16_ns3_check.py` | Simulator uplink model against ns-3 `lorawan` | `e16_ns3_check.json`, `ns3_runs/` |
| `e17_netsim_static.py` | Fixed gateway: fleet size, image size and background load | `e17_netsim_static.json` |
| `e18_netsim_mobile.py` | Gateway on a vehicle at three speeds | `e18_netsim_mobile.json` |
| `e19_netsim_sensitivity.py` | Session margin, shadowing and cell radius; check of the airtime cost model | `e19_netsim_sensitivity.json` |

## Formal verification

All lemmas for PUF-SFAD and its manifest-multicast variant are verified with Tamarin 1.12. The same compromise model falsifies the corresponding properties of the earlier nonce-based design. Proof outputs are in [`results/tamarin/`](results/tamarin/).

| Property | Earlier design | PUF-SFAD | Manifest multicast |
|---|:-:|:-:|:-:|
| Firmware confidentiality, including a database breach | falsified | verified | verified |
| Request authentication and injective agreement | falsified | verified | verified |
| Forward secrecy | falsified | verified | verified |
| Vendor origin with a compromised server | n/a | verified | verified |
| No downgrade after a flash erase; no rollback | n/a | verified | shared models |
| Key-rotation authenticity and secrecy | n/a | verified | verified |

[`formal/README.md`](formal/README.md) describes each model and its assumptions.

## Data

The SRAM readouts are the public corpus of Vinagrero et al., *SRAM-Based PUF Readouts*, Scientific Data 10 (2023), [doi:10.5281/zenodo.7529513](https://doi.org/10.5281/zenodo.7529513), released under CC BY 4.0. `make data` downloads it; it is not redistributed here. See [`data/README.md`](data/README.md).

## License and contact

Code is released under the [MIT License](LICENSE). Bundled third-party code keeps its BSD-2-Clause license ([`firmware/third_party/`](firmware/third_party/)). Contact: koustav@koustavmondal.com.
