"""E15: choosing the pairing stride from a calibration population (24 boards), checked on the
other 60. A stride is admissible when the selected bits show no population bias (|z| < 2), no
per-position bias across boards (chi^2/dof < 1.05) and no excess per-board bias (rms z < 1.3).
The rule picks the smallest admissible stride, which keeps the two cells of a pair closest."""
import numpy as np
from common import *
b = load_bits(); rng = np.random.default_rng(SEED); perm = rng.permutation(len(b)); cal, hold = perm[:24], perm[24:]
def score(devs, lag):
    a, c = pair_split(b[devs], lag); sa, sc = a[:, :5].sum(1), c[:, :5].sum(1); sel = ((sa == 0) & (sc == 5)) | ((sa == 5) & (sc == 0))
    x = a[:, 0]; n = sel.sum(); k = (x & sel).sum()
    cnt = sel.sum(0); m = (sel * x).sum(0); ok = cnt >= 2
    chi = float(((m[ok] - cnt[ok] / 2) ** 2 / (cnt[ok] / 4)).mean())
    zb = [(x[i][sel[i]].sum() - sel[i].sum() / 2) / np.sqrt(sel[i].sum() / 4) for i in range(len(devs))]
    return dict(lag=lag, ones=float(k / n), z=float((k - n / 2) / np.sqrt(n / 4)), chi=chi, board_rms_z=float(np.sqrt(np.mean(np.square(zb)))),
                yield_per_cell=float(sel.mean() / 2))
adm = lambda s: abs(s["z"]) < 2 and s["chi"] < 1.05 and s["board_rms_z"] < 1.3
rows = []
for lag in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192):
    c, h = score(cal, lag), score(hold, lag); rows.append(dict(lag=lag, calibration=c, holdout=h, admissible=adm(c)))
chosen = min(r["lag"] for r in rows if r["admissible"])
save("e15_stride", dict(calibration_boards=24, holdout_boards=60, rows=rows, chosen=chosen))
