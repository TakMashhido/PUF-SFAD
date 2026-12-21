# Data

| File | Content | Size | SHA-256 |
|---|---|---|---|
| `crps.csv` | SRAM power-up readouts: 84 boards, 160 blocks of 512 bytes, 9 dates | 209 MB | `b9099556...ebeaa4` |
| `sensors.csv` | On-die temperature and supply voltage per board and date | 70 kB | `bb49bd59...6ba1` |
| `sram.npz` | Packed array `[board, readout, byte]`, built by `experiments/load_dataset.py` | 62 MB | derived |

Source: S. Vinagrero et al., *SRAM-Based PUF Readouts*, Scientific Data 10, 2023, [doi:10.5281/zenodo.7529513](https://doi.org/10.5281/zenodo.7529513), CC BY 4.0. Boards are STM32L152RE Nucleo; readouts were taken weekly from 2022-11-14 to 2023-01-23.

Run `bash data/fetch.sh` (or `make data`) to download and verify the files. They are not stored in this repository.

Blocks 0 to 13 and 155 to 159 hold the acquisition firmware's data and stack and are excluded, which leaves 72,192 usable bytes per readout (`FIRST` and `LAST` in [`experiments/common.py`](../experiments/common.py)).
