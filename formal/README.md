# Formal models

Tamarin 1.12 models of the protocol. `scripts/prove.sh` proves all of them and writes the proofs to [`results/tamarin/`](../results/tamarin/).

| Model | What it covers | Result |
|---|---|---|
| `nonce_hkdf.spthy` | Nonce-HKDF baseline: session key `HKDF(K_root, nonce)` with `K_root` on the server | Forward secrecy, device authentication, injective agreement and confidentiality under a database breach are falsified |
| `pufsfad_core.spthy` | Noise `KK` handshake over a PUF-regenerated static key, vendor-signed manifest, broadcast image, key rotation | 11 lemmas verified, including an exists-trace witness for the confidentiality exception |
| `pufsfad_core_mm.spthy` | Manifest multicast: the signed manifest is broadcast once and `m2` carries only its hash and the content key | The same 11 lemmas verified |
| `pufsfad_helper.spthy` | A public record in attacker-writable flash | Helper-data integrity and root-key secrecy verified |
| `pufsfad_fuse.spthy` | Legacy path, one-way fuse, flash erase | No downgrade, including after an erase |
| `pufsfad_rollback.spthy` | Monotonic counter against reordered signed manifests | No rollback |

## Modelling assumptions

- The PUF is the equation `fe_rep(fe_gen(s, r), r) = s` with a fresh, never-transmitted `r`. Physical unclonability is not a symbolic property; the repository supports it empirically (entropy budget, modelling attack).
- The adversary controls the network and may reveal the silicon (`Reveal_Silicon`), the server key (`Reveal_Server`) and the vendor key (`Reveal_Vendor`). Each lemma names the compromise that breaks it.
- The enrolment database is public from the start.
