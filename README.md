<div align="center">

# PUF-SFAD

**Lifetime-adaptive, device-bound firmware distribution for industrial IoT microcontrollers**

[![License: MIT](https://img.shields.io/badge/license-MIT-0072B2.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-0072B2.svg)](environment/requirements.txt)
[![Tamarin: 11 lemmas verified](https://img.shields.io/badge/Tamarin-11%20lemmas%20verified-009E73.svg)](formal/)
[![Cortex-M0+, M3, M4](https://img.shields.io/badge/Cortex--M-M0%2B%2C%20M3%2C%20M4-D55E00.svg)](firmware/)
[![Data: 84 real boards](https://img.shields.io/badge/data-84%20STM32%20boards-6B6B6B.svg)](data/)

</div>

PUF-SFAD binds every firmware update to the target silicon using the SRAM power-up state of an ordinary microcontroller. The device stores no secret, and the update server stores none either. This repository holds the device firmware, the analysis pipeline on real SRAM data from 84 STM32L152RE boards, a calibrated Cortex-M cycle model, the Tamarin proofs, and every result and figure.

<p align="center"><img src="docs/images/architecture.png" width="900" alt="PUF-SFAD architecture in four zones: the vendor signs releases offline and enrols devices at the factory; the cloud holds the distribution server, the fleet monitor and a table of public records; an untrusted gateway multicasts the image; the field device regenerates its key from SRAM and keeps only public or sealed data in flash, with a fuse and a monotonic counter."></p>

## What it does

- **Regenerates a key from biased SRAM safely.** A calibrated stable-pair extractor removes the layout-dependent bias of real SRAM. Its output passes the NIST SP 800-90B IID track on all 6 samples and leaves 184 bits of residual entropy after error correction.
- **Distributes firmware over an authenticated channel.** The regenerated key is the static identity of a Noise `KK` handshake, which gives mutual authentication and forward secrecy. The image is vendor-signed and encrypted once, so it can be multicast.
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
| Fleet monitor detects a common-mode shift | p = 4.9e-13, 74 of 84 boards | [`e13_telemetry.json`](results/e13_telemetry.json) |
| 256 KiB update on Cortex-M4 / M0+ | 77.6 M / 166.5 M cycles, 1.9 KB peak stack | [`e7_cycles.json`](results/e7_cycles.json) |
| LoRaWAN airtime for 1,000 devices (SF7, 1 % duty cycle) | 510 days with per-device images, 1.16 days multicast | [`e14_fleet.json`](results/e14_fleet.json) |
| Active attacks (11 vectors, 500 to 3,000 attempts each) | 0 accepted; 336 of 336 honest updates complete | [`e10_attacks.json`](results/e10_attacks.json) |

<p align="center"><img src="docs/images/ablation.png" width="900" alt="Extractor ablation: the helper-data attack on the conventional extractor, attacker accuracy for seven extractor designs, and worst-board key failure with residual entropy."></p>

## Repository layout

```
.
├── firmware/        Device code in C: crypto, BCH decoder, extractor, protocol (src/),
│                    benchmark image (bench/), host build and reference server (host/)
├── simulator/       cmsim: Cortex-M0+/M3/M4 cycle model on Unicorn and Capstone
├── experiments/     One script per experiment (e1 to e15), figure and number generators
├── formal/          Tamarin models of the earlier design and of PUF-SFAD
├── tests/           Known-answer, interoperability and protocol tests
├── diagrams/        Generator for the four schematics (vector PDF, SVG, HTML)
├── data/            Provenance and download script for the SRAM corpus
├── results/         Every JSON result, SP 800-90B reports, Tamarin proofs, figures
├── docs/            Method, protocol and reproduction notes; README images
├── environment/     Pinned Python requirements and the SP 800-90B container
├── scripts/         Tool setup, full pipeline, proofs
└── legacy/          The earlier simulation, kept for reference (see its README)
```

## Quick start

Requirements: Linux x86-64, Python 3.12, `gcc`, `git`, `curl` and Docker. Everything else installs into `~/.local/share/pufsfad-tools` (override with `PUFSFAD_TOOLS`).

```bash
git clone https://github.com/TakMashhido/PUF-SFAD.git && cd PUF-SFAD
make setup      # ARM GCC 13.3, Tamarin 1.12, Maude 3.5.1, Python venv, NIST tool, cycle model
make data       # download the 209 MB corpus from Zenodo and check its SHA-256
make test       # device code against independent libraries (cryptography, noiseprotocol)
make all        # every experiment, proof, figure and number (about 25 minutes)
```

Individual targets: `make bench` (cycle counts), `make proofs` (Tamarin), `make figures`. [`docs/reproducing.md`](docs/reproducing.md) maps every figure and table to the experiment that produces it.

## How it works

<p align="center"><img src="docs/images/pipeline.png" width="900" alt="Key regeneration in five stages: real SRAM power-up cells, pairing at the calibrated stride of 2,048 cells, keeping pairs that are opposite in every enrolment readout, four BCH(255,47,42) blocks against public helper data, and HKDF to the static X25519 key. Field readouts refine the selection through a sealed stability state; an attacker who sees only the public record guesses kept bits at chance."></p>

<p align="center"><img src="docs/images/protocol.png" width="900" alt="One update between device, gateway and server in four phases: key regeneration on the device, the Noise KK handshake (m1 72 B with counter and decoder weights, m2 196 B with the signed manifest and content key), the image multicast once per release in 4 KiB AES-256-GCM chunks, and the 56 B receipt that can announce a rotated key. Device steps are annotated with their Cortex-M4 cycle counts and the server step with its time per device."></p>

| Device lifecycle | Code design space |
|:-:|:-:|
| <img src="docs/images/lifecycle.png" width="400" alt="Device lifecycle: manufactured, enrolled, PUF path after the fuse is blown, field updates that accumulate readouts, and re-enrolment with key rotation when decoder health drops."> | <img src="docs/images/codes.png" width="440" alt="Code design space: residual min-entropy against key failure at a 10 percent raw error rate for every BCH code of length 255 with the fewest blocks that clear 128 bits. The chosen BCH(255,47,42) with four blocks is the only code above the entropy floor that stays reliable under stress."> |

[`docs/method.md`](docs/method.md) describes the extractor and the lifetime mechanism; [`docs/protocol.md`](docs/protocol.md) gives the message formats.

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
| `e14_fleet.py` | LoRaWAN multicast versus per-device distribution | `e14_fleet.json` |
| `e15_stride.py` | Pairing-stride calibration on 24 boards, checked on 60 | `e15_stride.json` |

## Formal verification

All lemmas for PUF-SFAD are verified with Tamarin 1.12. The same compromise model falsifies the corresponding properties of the earlier nonce-based design. Proof outputs are in [`results/tamarin/`](results/tamarin/).

| Property | Earlier design | PUF-SFAD |
|---|:-:|:-:|
| Firmware confidentiality, including a database breach | falsified | verified |
| Request authentication and injective agreement | falsified | verified |
| Forward secrecy | falsified | verified |
| Vendor origin with a compromised server | n/a | verified |
| No downgrade after a flash erase; no rollback | n/a | verified |
| Key-rotation authenticity and secrecy | n/a | verified |

[`formal/README.md`](formal/README.md) describes each model and its assumptions.

## Scope and limitations

- Cycle counts come from an instruction-accurate model with zero wait states, calibrated within 0.19 % of a published hardware measurement. They are not measurements on a physical board. ECDSA verification time depends on the signature, so cycle totals vary by under 0.5 % between runs.
- The SRAM corpus covers 11 weeks at 9 to 34 °C. Behaviour across the industrial temperature range is covered only by model-based stress points.
- Timing side channels are evaluated; power and electromagnetic side channels and invasive readout are not.
- LoRaWAN airtime is computed from the Semtech time-on-air formula, not measured on a network.

## Data

The SRAM readouts are the public corpus of Vinagrero et al., *SRAM-Based PUF Readouts*, Scientific Data 10 (2023), [doi:10.5281/zenodo.7529513](https://doi.org/10.5281/zenodo.7529513), released under CC BY 4.0. `make data` downloads it; it is not redistributed here. See [`data/README.md`](data/README.md).

## Citation

If you use this code or pipeline, please cite it with the metadata in [`CITATION.cff`](CITATION.cff).

## License and contact

Code is released under the [MIT License](LICENSE). Bundled third-party code keeps its BSD-2-Clause license ([`firmware/third_party/`](firmware/third_party/)). Questions about the research: research@koustavmondal.com.
