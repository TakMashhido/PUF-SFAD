# Legacy: earlier simulation

> NOTE: this directory describes the earlier design and is kept for reference only. Its security properties do not hold; the current design is in the repository root.

`v1-simulation/` is the original Flask simulation: a Gaussian SRAM model, a repetition plus Reed-Solomon fuzzy extractor and a session key `HKDF(K_root, nonce)` with `K_root` stored on the server.

What the current repository shows about it:

| Claim of the earlier design | Finding | Evidence |
|---|---|---|
| Helper data reveals nothing about the key | On real SRAM the root key is recovered from public helper data on 45 of 84 boards | [`e3_v1_attack.json`](../results/e3_v1_attack.json) |
| Forward secrecy and mutual authentication | Falsified in Tamarin | [`formal/v1_submitted.spthy`](../formal/v1_submitted.spthy) |
| Unbiased PUF responses | Real STM32 SRAM is 78 % / 20 % biased by position | [`e1_characterize.json`](../results/e1_characterize.json) |

To run it: `cd legacy/v1-simulation && docker compose up --build`.
