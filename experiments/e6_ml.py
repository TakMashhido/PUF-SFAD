"""E6: can an attacker with full SRAM dumps of other boards predict a target's secret bits from
its public record? Devices are split 63 train / 21 test. The raw-cell task is a positive control."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from common import *
b = load_bits(); rng = np.random.default_rng(SEED); D = len(b)
a, sel, ref = edp_select(b, 5); A, Bc = pair_split(b[:, 0]); P = A.shape[1]
perm = rng.permutation(D); tr, te = perm[:63], perm[63:]
sa, sb = A[tr].sum(0, dtype=np.float32), Bc[tr].sum(0, dtype=np.float32); trs = set(tr.tolist())
def feats(d, idx, mask):
    n = len(tr) - (d in trs); own_a, own_b = (A[d], Bc[d]) if d in trs else (0, 0)     # leave-one-out profile
    pa, pb = (sa - own_a) / n, (sb - own_b) / n; F = [pa[idx], pb[idx], (pa - pb)[idx]]
    for o in (-32, -8, -1, 1, 8, 32): F.append((pa - pb)[np.clip(idx + o, 0, P - 1)])
    for o in list(range(-8, 0)) + list(range(1, 9)): F.append(mask[np.clip(idx + o, 0, P - 1)].astype(np.float32))    # public selection map
    F += [((idx >> k) & 1).astype(np.float32) for k in range(10)] + [idx / P]
    return np.stack(F, 1).astype(np.float32)
def data(task, devs, n):
    X, y, g = [], [], []
    for d in devs:
        m = sel[d]; pool = np.flatnonzero(m) if task == "selected" else np.arange(P)
        i = np.sort(rng.choice(pool, min(n, len(pool)), False)); X.append(feats(d, i, m if task == "selected" else np.zeros(P, bool)))
        y.append((ref if task == "selected" else A)[d][i]); g.append(np.full(len(i), d))
    return np.concatenate(X), np.concatenate(y), np.concatenate(g)
out = {}
for task in ("selected", "raw"):
    X, y, _ = data(task, tr, 4000); Xt, yt, g = data(task, te, 8000); r = {}
    for name, m in dict(logistic=make_pipeline(StandardScaler(), LogisticRegression(max_iter=300)),
                        gradient_boosting=HistGradientBoostingClassifier(max_iter=150, random_state=1),
                        mlp=make_pipeline(StandardScaler(), MLPClassifier((64, 32), max_iter=12, random_state=1))).items():
        m.fit(X, y); ok = m.predict(Xt) == yt; per = np.array([ok[g == d].mean() for d in te])
        half = 2.086 * per.std(ddof=1) / np.sqrt(len(per))                             # t interval over 21 boards
        r[name] = dict(accuracy=per.mean(), ci95=[per.mean() - half, per.mean() + half], worst_board=per.max())
    out[task] = dict(train=len(y), test=len(yt), majority_class=max(yt.mean(), 1 - yt.mean()), models=r)
save("e6_ml", out)
