"""E1: uniqueness, reliability, bias and spatial correlation of real SRAM power-up data."""
import numpy as np
from common import *

b = load_bits(); D, R, N = b.shape
f = b[:, 0].astype(np.float32)
same = (f @ f.T + (1 - f) @ (1 - f).T) / N
iu = np.triu_indices(D, 1)
inter = 1 - same[iu]
intra = np.stack([(b[:, 0] != b[:, r]).mean(1) for r in range(1, R)], 1)   # [dev, readout]
phase = f.reshape(D, -1, 64).mean(1)
clsA, clsB = phase[:, :32].mean(1), phase[:, 32:].mean(1)

def acf2(x, rows=64, cols=64):
    """Mean 2-D autocorrelation over devices; x in {-1,1} [dev, row, col], mean removed."""
    x = x - x.mean((1, 2), keepdims=True)
    F = np.fft.rfft2(x, s=(2 * x.shape[1], 2 * x.shape[2]))
    c = np.fft.irfft2(np.abs(F) ** 2)
    cnt = np.fft.irfft2(np.abs(np.fft.rfft2(np.ones(x.shape[1:]), s=(2 * x.shape[1], 2 * x.shape[2]))) ** 2)
    c = c[:, :rows, :cols] / cnt[:rows, :cols]
    return (c / c[:, :1, :1]).mean(0)

raw_acf = acf2((2 * f - 1).reshape(D, -1, 256)[:, :1024])
_, sel, ref = edp_select(b, 5)
L = 4096
ok = sel.sum(1) >= L
edp = np.stack([ref[d][sel[d]][:L] for d in range(D) if ok[d]]).astype(np.float32)
edp_acf = acf2((2 * edp - 1).reshape(len(edp), 64, 64), 32, 32)
e_same = (edp @ edp.T + (1 - edp) @ (1 - edp).T) / L
e_inter = 1 - e_same[np.triu_indices(len(edp), 1)]
off = edp_acf.ravel()[1:]
np.savez(RESULTS / "e1_arrays.npz", inter=inter, intra=intra, phase=phase, raw_acf=raw_acf,
         edp_acf=edp_acf, e_inter=e_inter)
save("e1_characterize", dict(
    devices=D, readouts=R, cells=N,
    inter_raw=dict(mean=inter.mean(), sd=inter.std(ddof=1), min=inter.min(), max=inter.max(), pairs=len(inter)),
    intra_raw=dict(mean=intra.mean(), worst_device_readout=intra.max(), p95=np.quantile(intra, .95),
                   per_readout=intra.mean(0).tolist()),
    bias_word_even=dict(mean=clsA.mean(), min=clsA.min(), max=clsA.max()),
    bias_word_odd=dict(mean=clsB.mean(), min=clsB.min(), max=clsB.max()),
    devices_extreme_bias=int((clsA > .9).sum()),
    raw_acf_max_offpeak=float(np.abs(raw_acf.ravel()[1:]).max()),
    edp_inter=dict(mean=e_inter.mean(), sd=e_inter.std(ddof=1), min=e_inter.min(), max=e_inter.max(),
                   bits=L, devices=len(edp), binomial_sd=0.5 / np.sqrt(L)),
    edp_acf=dict(max_offpeak=float(np.abs(off).max()), rms=float(np.sqrt((off ** 2).mean())))))
