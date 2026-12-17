"""E13: fleet health telemetry. Each device reports the number of bits its decoder corrected
(per block, encrypted inside the handshake). We reconstruct those weights on real data and test
whether the fleet monitor detects the common-mode shift of 2023-01-23."""
import numpy as np
from scipy.stats import wilcoxon
from common import *
b = load_bits(); D = len(b); a, sel, ref = edp_select(b, 5); t = np.load(DATA / "sram.npz")["t"]
W = np.zeros((D, 4), int)                                  # max corrected weight over the 4 blocks of key 0
for d in range(D):
    s = sel[d]
    for j, r in enumerate(range(5, 9)):
        e = (a[d, r][s] ^ ref[d][s])[:1020].reshape(4, 255); W[d, j] = e.sum(1).max()
tests = []
for j in range(1, 4):
    st, p = wilcoxon(W[:, j], W[:, j - 1], alternative="greater")
    tests.append(dict(epoch=str(t[5 + j])[:10], prev=str(t[4 + j])[:10], median=float(np.median(W[:, j])), median_prev=float(np.median(W[:, j - 1])),
                      boards_up=int((W[:, j] > W[:, j - 1]).sum()), p_value=float(p)))
np.save(RESULTS / "e13_weights.npy", W)
save("e13_telemetry", dict(t=42, max_weight=int(W.max()), margin_min=int(42 - W.max()), median_by_epoch=np.median(W, 0).tolist(),
     p95_by_epoch=np.quantile(W, .95, 0).tolist(), tests=tests, dates=[str(x)[:10] for x in t[5:9]]))
