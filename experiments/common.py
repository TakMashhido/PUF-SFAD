"""Shared helpers for every experiment: dataset access, stable-pair selection, statistics, JSON output."""
import json
from pathlib import Path
import numpy as np
from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[1]
DATA, RESULTS = ROOT / "data", ROOT / "results"
FIGS = ROOT / "results" / "figures"
SP90B = ROOT / "results" / "sp80090b"
# Blocks 0..13 hold the acquisition firmware's data and 155..159 its stack: excluded.
FIRST, LAST = 14 * 512, 155 * 512
LAG = 2048                 # pair stride in cells (256 bytes), chosen by family calibration (e15_stride)
SEED = 20261221

def load_bits():
    """uint8 {0,1} array [84 devices, 9 readouts, 577536 cells]."""
    B = np.load(DATA / "sram.npz")["bits"][:, :, FIRST:LAST]
    return np.unpackbits(B, axis=2)

def pair_split(x, lag=LAG):
    n = x.shape[-1] // (2 * lag) * (2 * lag)
    y = x[..., :n].reshape(*x.shape[:-1], -1, 2 * lag)
    return (y[..., :lag].reshape(*x.shape[:-1], -1),
            y[..., lag:].reshape(*x.shape[:-1], -1))

def edp_select(bits, E, lag=LAG):
    """Stable differential pairs over the first E readouts of [.., readout, cell].
    Returns (first-cell readouts, selection mask, reference bits)."""
    a, b = pair_split(bits, lag)
    sa, sb = a[..., :E, :].sum(-2, dtype=np.int16), b[..., :E, :].sum(-2, dtype=np.int16)
    sel = ((sa == 0) & (sb == E)) | ((sa == E) & (sb == 0))
    return a, sel, a[..., 0, :]

def clopper_pearson(k, n, conf=0.95):
    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi

def cp_upper(k, n, conf=0.95):
    """One-sided upper bound."""
    return 1.0 if k == n else float(beta.ppf(conf, k + 1, n - k))

def save(name, obj):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(obj, indent=1, default=float))
    print(json.dumps(obj, indent=1, default=float)[:3500])
