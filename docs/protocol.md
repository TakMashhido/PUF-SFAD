# Protocol

The update protocol is Noise `KK_25519_AESGCM_SHA256` with the device as initiator. The device's static key is regenerated from SRAM at every boot; the server knows only its public key.

## Roles

| Role | Holds | Trust |
|---|---|---|
| Vendor | Offline ECDSA P-256 signing key | Trusted for firmware origin |
| Distribution server | Static X25519 key; table of public records `(id, pk)` | Trusted for availability only; its compromise cannot forge firmware |
| Gateway or app | Nothing | Untrusted relay |
| Device | SRAM-PUF, OTP fuse, monotonic counter, public record and sealed state in flash | Root of trust |

## Messages

| Message | Direction | Noise tokens | Payload | Bytes |
|---|---|---|---|---|
| `m1` | device to server | `e, es, ss` | counter (4), decoder weights (4) | 72 |
| `m2` | server to device | `e, ee, se` | manifest (52), vendor signature (64), content key (32) | 196 |
| image | broadcast | none | 4 KiB AES-256-GCM chunks under keys derived from the content key | image + 16 per chunk |
| `m3` | device to server | transport | status (8), optional rotated public key (32) | 56 |

The prologue is `"PUF-SFAD/2" || id`. The manifest is `"PSFM" || class || version || size || chunk size || SHA-256(image)`, big-endian. The device accepts an image only if the vendor signature verifies, the version exceeds its counter, every chunk tag verifies and the image hash matches.

## Manifest multicast

The manifest and its signature are the same for every device, so they can be broadcast once per release with the image fragments. The device verifies the signature and checks the version against its counter when the manifest arrives (`ps_manifest`); `m2` then carries only `SHA-256(manifest)` (32) and the content key (32), 112 bytes in total (`ps_m2mm`). The device accepts the content key only if the hash matches the manifest it verified. [`formal/pufsfad_core_mm.spthy`](../formal/pufsfad_core_mm.spthy) proves the same lemmas for this variant, and `tests/test_device.py::test_manifest_multicast` covers a forged manifest, an older release, a missing manifest and a manifest that `m2` does not bind.

## Running over LoRaWAN

Devices are grouped by downlink data rate into Class C multicast sessions. Inside a session the gateway sends a due handshake frame before the next coded fragment, every frame followed by the duty-cycle off-time; devices send `m1` and `m3` in the gateway's idle time. Fragments are identical for every device, so a device keeps what it heard on earlier contacts of a mobile gateway. [`experiments/lorasim.py`](../experiments/lorasim.py) implements this model.

## Formal model

[`formal/pufsfad_core.spthy`](../formal/pufsfad_core.spthy) models these messages; [`formal/README.md`](../formal/README.md) lists the lemmas.
