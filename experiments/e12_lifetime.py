"""E12: reliability versus number of accumulated readouts. Measured: E = 1..8 consecutive
readouts, tested on readout 8. Model: the fitted heterogeneous-cell model, noise matched to
readout 8, extrapolated to E = 32."""
import numpy as np
from scipy.stats import norm
from scipy.optimize import brentq
from common import *
import e5_model as M
b = load_bits(); D = len(b); a, c = pair_split(b)
meas = []
for E in range(1, 9):
    sa, sc = a[:, :E].sum(1), c[:, :E].sum(1); sel = ((sa == 0) & (sc == E)) | ((sa == E) & (sc == 0))
    e = np.array([(a[d, 8][sel[d]] != a[d, 0][sel[d]]).mean() for d in range(D)])
    meas.append(dict(E=E, yield_per_cell=float(sel.mean() / 2), ber_mean=float(e.mean()), ber_worst=float(e.max())))
raw8 = float((b[:, 8] != b[:, 0]).mean())
k = brentq(lambda k: M.dev(k, 1)[0].mean() - raw8, .5, 10, xtol=1e-4)
model = []
for E in (1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 24, 32):
    _, y, e = M.dev(k, E); model.append(dict(E=E, yield_per_cell=float(y.mean() / 2), ber_mean=float(e.mean()), ber_worst=float(e.max())))
save("e12_lifetime", dict(raw_ber_readout8=raw8, noise_scale=k, measured=meas, model=model))
