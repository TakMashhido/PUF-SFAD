"""E5a: fit the heterogeneous cell model (Maes, CHES 2013) to the measured readouts and
predict the error rate of the selected bits when noise at reconstruction grows.

Cell i: p_i = Phi((m_i)/s), m_i ~ N(mu_c, 1); noise s; class c in {even, odd word}.
Fitted per device and class from the distribution of ones-counts over the readouts.
"""
import numpy as np
from scipy.special import comb
from scipy.stats import norm
from scipy.optimize import minimize, brentq
from common import *

b = load_bits(); D, R, N = b.shape
par = np.arange(N) % 64 < 32
cnt = b.sum(1)
G = np.linspace(-6, 6, 1201); W = norm.pdf(G); W /= W.sum()
def hist_model(mu, s, n=R):
    p = norm.cdf((G + mu) / s)[None]; k = np.arange(n + 1)[:, None]
    return (comb(n, k) * p ** k * (1 - p) ** (n - k) * W).sum(1)
def fit(h):
    f = lambda q: -(h * np.log(hist_model(q[0], np.exp(q[1])) + 1e-300)).sum() / h.sum()
    r = minimize(f, [norm.ppf(np.clip((h * np.arange(R + 1)).sum() / h.sum() / R, .002, .998)), np.log(.1)],
                 method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-9))
    return r.x[0], np.exp(r.x[1])
Q = np.zeros((D, 2, 2))
for d in range(D):
    for c, m in enumerate((par, ~par)):
        Q[d, c] = fit(np.bincount(cnt[d][m], minlength=R + 1).astype(float))

def raw_ber(mu, s0, k):          # enrolment readout at s0, later readout at k*s0
    p, q = norm.cdf((G + mu) / s0), norm.cdf((G + mu) / (k * s0))
    return (W * (p * (1 - q) + (1 - p) * q)).sum()
def edp(mu, s0, k, E):           # returns (selection yield per pair, BER of the selected bit)
    p, q = norm.cdf((G + mu) / s0), norm.cdf((G + mu) / (k * s0))
    one, zero = (W * p ** E).sum(), (W * (1 - p) ** E).sum()
    e1, e0 = (W * p ** E * (1 - q)).sum() / one, (W * (1 - p) ** E * q).sum() / zero
    return 2 * one * zero, (e1 + e0) / 2
def dev(k, E):
    r = np.array([[raw_ber(*Q[d, c], k) for c in (0, 1)] for d in range(D)]).mean(1)
    y = np.array([[edp(*Q[d, c], k, E) for c in (0, 1)] for d in range(D)])
    w = y[:, :, 0]
    return r, w.mean(1), (y[:, :, 1] * w).sum(1) / w.sum(1)

out = dict(median_sigma=float(np.median(Q[:, :, 1])), sweep=[])
r1, _, _ = dev(1., 5)
for target in (None, .075, .10, .125, .15, .175, .20):
    k = 1. if target is None else brentq(lambda k: dev(k, 5)[0].mean() - target, 1, 40, xtol=1e-3)
    row = dict(noise_scale=k)
    for E in (1, 3, 5):
        r, y, e = dev(k, E)
        row["raw_ber_mean"], row["raw_ber_worst"] = r.mean(), r.max()
        row[f"E{E}"] = dict(yield_per_cell=y.mean() / 2, ber_mean=e.mean(), ber_worst=e.max(),
                            ber_p95=np.quantile(e, .95))
    out["sweep"].append(row)
# measured counterpart
meas = {}
for E in (1, 3, 5):
    a, sel, ref = edp_select(b, E)
    e = np.array([[(a[d, r][sel[d]] != ref[d][sel[d]]).mean() for r in range(E, R)] for d in range(D)])
    meas[f"E{E}"] = dict(yield_mean=sel.mean() / 2, yield_min=sel.mean(1).min() / 2, ber_mean=e.mean(),
                         ber_worst_device_readout=e.max(), ber_p95=np.quantile(e, .95))
    np.save(RESULTS / f"e5_ber_E{E}.npy", e)
    if E == 5: np.save(RESULTS / "e5_yield_E5.npy", sel.mean(1) / 2)
out["measured"] = meas
save("e5_model", out)
