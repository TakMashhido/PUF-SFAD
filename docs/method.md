# Method

PUF-SFAD regenerates a device-unique static key from SRAM power-up values, and keeps improving the reliability of that key while the device is in the field. This page explains the extractor and the lifetime mechanism; the numbers it quotes come from [`results/`](../results/).

## Why raw SRAM cannot be used directly

On the STM32L152RE, cells in the two 32-bit halves of each 64-bit word settle to one with probability 0.78 and 0.20 ([`e1_characterize.json`](../results/e1_characterize.json)). A code-offset extractor `P = R xor C` over such cells publishes a biased vote on every code bit. An attacker who knows only `P` and the bias profile of the chip family recovers the root key of a repetition plus Reed-Solomon design on 45 of 84 boards ([`e3_helper_attack.json`](../results/e3_helper_attack.json)).

## Stable-pair selection

A cell `x` is paired with a partner `x'` a fixed stride `L` away. The pair is kept when `x` and `x'` take opposite values in every enrolment readout, and the output bit is `x`. The selection only tests stability and complementarity, which treats both cells alike, so the kept bit is unbiased when the two cells are exchangeable. Kept positions are public and stored as a gap-coded index.

Exchangeability depends on the layout. A stride of 32 cells pairs opposite word halves and gives 94 % ones. The stride is therefore chosen by a fixed rule on 24 calibration boards ([`e15_stride.py`](../experiments/e15_stride.py)):

- admissible: population bias `|z| < 2`, per-position chi-square per degree of freedom below 1.05, per-board rms `z` below 1.3;
- chosen: the smallest admissible stride, which keeps the two cells physically close.

The rule selects 2,048 cells. On the 60 hold-out boards the selected bits are 50.02 % ones, and every SP 800-90B IID-track sample passes ([`sp80090b/`](../results/sp80090b/)).

## Error correction and entropy budget

Four blocks of BCH(255, 47, 42) correct the selected bits. With `B` blocks and an IID-track rate `h`, the residual min-entropy is at least `B (k - (1 - h) 255)`; for `h = 0.996` this is 184 bits, and it stays above 128 bits for any `h >= 0.941` ([`e5b_params.json`](../results/e5b_params.json)). The decoder is constant time and fails closed through a re-encoding check. The root key is `HKDF(salt = H(record), seed)` with a key-check value, so a modified public record aborts exactly like a wrong board.

## Lifetime adaptation

| Mechanism | What the device does | Where |
|---|---|---|
| Sealed stability state | Keeps one reference bit and one "stable so far" bit per pair of a 24 KiB region, AEAD-sealed under a key derived from the regenerated root. Every update clears pairs whose cells changed. | `fe_seal_init`, `fe_accumulate` in [`fe.c`](../firmware/src/fe.c) |
| Health telemetry | Reports the number of corrected bits per BCH block inside the encrypted first handshake message. | `ps_m1` in [`psfad.c`](../firmware/src/psfad.c) |
| Authenticated re-enrolment | Builds a new record from the accumulated evidence, derives a new static key and announces it in the receipt. The server commits it on first use. | `fe_enroll_state`, `ps_boot_ex`, `ps_m3` |

On real readouts, accumulating three field readouts on top of the factory enrolment lowers the selected-bit error from 2.77 % to 1.89 % ([`e12_lifetime.json`](../results/e12_lifetime.json)).
