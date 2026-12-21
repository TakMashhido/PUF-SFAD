"""E11: extractor ablation on real silicon. Every variant is enrolled on readouts 0-4 and
tested on readouts 5-8. The attacker is the family-profile predictor: for each selected cell it
guesses the value most frequent at that position on the other 83 boards (leave-one-out)."""
import numpy as np
from scipy.stats import binom
from common import *
b = load_bits(); D, R, N = b.shape; E = 5
TEST = [5, 6, 7, 8]
def fail(p, k=47, t=42, B=4): return float(-np.expm1(B * np.log1p(-binom.sf(t, 255, p))))
def h_of(p): q = np.maximum(p, 1 - p); return -np.log2(np.clip(q, 1e-12, 1))
def evaluate(name, sel, ref, test_cells, prof_p, note=""):
    """sel [D,M] bool, ref [D,M] enrolled bit, test_cells [D,R,M], prof_p [D,M] attacker P(1)."""
    y = sel.sum(1)
    ber = np.array([[(test_cells[d, r][sel[d]] != ref[d][sel[d]]).mean() for r in TEST] for d in range(D)])
    guess = (prof_p >= .5)
    acc = np.array([(guess[d][sel[d]] == ref[d][sel[d]]).mean() for d in range(D)])
    h = np.array([h_of(prof_p[d][sel[d]]).mean() for d in range(D)])
    L = 2048; ok = y >= L
    f = np.stack([ref[d][sel[d]][:L] for d in range(D) if ok[d]]).astype(np.float32)
    inter = 1 - (f @ f.T + (1 - f) @ (1 - f).T)[np.triu_indices(len(f), 1)] / L
    p1 = np.array([ref[d][sel[d]].mean() for d in range(D)])
    resid = max(0.0, 4 * (47 - (1 - h.min()) * 255))
    return dict(name=name, note=note, yield_per_cell=float(y.mean() / N), ones=float(p1.mean()), inter_hd=float(inter.mean()),
                ber_mean=float(ber.mean()), ber_worst=float(ber.max()), attack_acc=float(acc.mean()), attack_acc_max=float(acc.max()),
                h_attacker=float(h.mean()), h_attacker_min=float(h.min()), residual_bits=resid, key_fail_worst=fail(ber.max()))
loo = lambda X: (X.sum(0, keepdims=True) - X) / (len(X) - 1)
rows = []
# raw cells, code offset directly on all cells
ref = b[:, 0]; pr = loo(b[:, 0].astype(np.float32))
rows.append(evaluate("Raw cells", np.ones_like(ref, bool), ref, b, pr, "no selection"))
# dark-bit masking: stable single cells over E readouts
st = (b[:, :E].sum(1) == 0) | (b[:, :E].sum(1) == E)
rows.append(evaluate("Dark-bit masking", st, ref, b, pr, f"stable over {E} readouts"))
# pair-based variants: attacker predicts x from the profile difference of the two cells
def pairs(lag, Eh, reads=None):
    a, c = pair_split(b, lag); reads = reads or list(range(Eh))
    sa, sc = a[:, reads].sum(1), c[:, reads].sum(1); n = len(reads)
    sel = ((sa == 0) & (sc == n)) | ((sa == n) & (sc == 0))
    pa, pc = loo(a[:, 0].astype(np.float32)), loo(c[:, 0].astype(np.float32))
    prof = np.clip(.5 + (pa - pc) / 2, 0, 1)          # P(x=1 | x != x') under the family profile
    return sel, a[:, reads[0]], a, prof
for name, lag, Eh, note in (("Von Neumann (adjacent)", 1, 1, "one readout"), ("Layout-blind pairs", 32, E, "stride crosses bias phase"),
                            ("EDP, E=3", LAG, 3, "stride from calibration"), ("EDP, E=5 (factory)", LAG, E, "this work")):
    sel, r0, a, prof = pairs(lag, Eh); rows.append(evaluate(name, sel, r0, a, prof, note))
# lifetime accumulation: factory E=5 plus in-field readouts 5-7, tested on readout 8 only
sel, r0, a, prof = pairs(LAG, 8, list(range(8)))
e8 = np.array([(a[d, 8][sel[d]] != r0[d][sel[d]]).mean() for d in range(D)])
x = evaluate("EDP + accumulation (E=8)", sel, r0, a, prof, "this work, in-field")
x.update(ber_mean=float(e8.mean()), ber_worst=float(e8.max()), key_fail_worst=fail(e8.max()), test_readouts=[8]); rows.append(x)
f5, _, a5, _ = pairs(LAG, E)
e8_5 = np.array([(a5[d, 8][f5[d]] != a5[d, 0][f5[d]]).mean() for d in range(D)])
save("e11_ablation", dict(rows=rows, factory_on_readout8=dict(ber_mean=float(e8_5.mean()), ber_worst=float(e8_5.max()))))
