"""E2d: replicate the SP 800-90B IID verdict on disjoint samples, for two pairing strides.
Each sample takes a different, non-overlapping slice of every board's selected bits."""
import numpy as np, sys
from common import *
out = DATA / "sp80090b_rep"; out.mkdir(exist_ok=True)
b = load_bits(); D = len(b)
for lag in (1024, 2048, 4096):
    _, sel, ref = edp_select(b, 5, lag)
    s = [ref[d][sel[d]] for d in range(D)]
    for k in range(-1, 2):                               # slices of 14 thousand bits per board; k=-1 is the first slice
        seq = np.concatenate([x[14000 * (k + 1):14000 * (k + 2)] for x in s])[:1_000_000]
        (out / f"seq_L{lag}_s{k+1}.bin").write_bytes(seq.astype(np.uint8).tobytes()); print(lag, k + 1, len(seq))
    m = np.stack([x[:12500] for x in s if len(x) >= 12500]); (out / f"cross_L{lag}.bin").write_bytes(m.T.ravel()[:1_000_000].astype(np.uint8).tobytes())
