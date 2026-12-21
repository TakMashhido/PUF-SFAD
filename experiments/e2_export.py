"""E2a: export 1 Mbit-scale one-bit-per-byte sample files for the NIST SP 800-90B tool."""
import numpy as np
from common import *
out = DATA / "sp80090b"; out.mkdir(exist_ok=True)
b = load_bits(); D = b.shape[0]
def w(name, x): (out / name).write_bytes(np.asarray(x, np.uint8).tobytes()); print(name, len(x))
per = 12000
w("raw.bin", b[:, 0, :per].ravel())
for E in (3, 5):
    _, sel, ref = edp_select(b, E)
    s = [ref[d][sel[d]] for d in range(D)]
    w(f"edp_E{E}_seq.bin", np.concatenate([x[:14000] for x in s])[:1_000_000])
L = 3500                                  # column order: same output index across devices
_, sel, ref = edp_select(b, 5)
m = np.stack([ref[d][sel[d]][:12500] for d in range(D) if sel[d].sum() >= 12500])
w("edp_E5_crossdev.bin", m.T.ravel()[:1_000_000])
rng = np.random.default_rng(SEED); w("ideal.bin", rng.integers(0, 2, 1_000_000))
