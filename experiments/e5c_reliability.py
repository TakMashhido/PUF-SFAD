"""E5c: key reconstruction with the shipped C decoder.
 (a) every 255-bit word that real boards provide, enrolled on readouts 0-4, decoded on 5-8;
 (b) Monte Carlo waterfall for one key (all blocks) versus selected-bit error rate."""
import ctypes as C, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.stats import binom
from common import *
sys.path.insert(0, str(ROOT / "firmware/host"))
from server import lib, MSG, T_, BL

def decode(err):                       # err [n,255] -> status per codeword
    n = len(err); e = np.packbits(np.pad(err, ((0, 0), (0, 1))), axis=1, bitorder="little")
    ok = C.create_string_buffer(n); lib.bch_trial(np.random.default_rng().bytes(MSG * n), e.tobytes(), C.c_size_t(n), ok)
    return np.frombuffer(ok.raw, np.uint8)[:n]
def mc(a):
    p, n, s = a; r = np.random.default_rng(s); bad = wrong = 0
    for _ in range(n // 5000):
        st = decode((r.random((5000 * BL, 255)) < p).astype(np.uint8)).reshape(-1, BL)
        bad += int((st != 1).any(1).sum()); wrong += int((st == 2).sum())
    return p, bad, wrong

if __name__ == "__main__":
    b = load_bits(); real = dict(words=0, word_fail=0, keys=0, key_fail=0); wmax = 0; hist = np.zeros(256, int)
    for d in range(len(b)):
        a, sel, ref = edp_select(b[d][None], 5); s = sel[0]; w = s.sum() // 255
        for r in range(5, 9):
            e = (a[0, r][s] ^ ref[0][s])[:w * 255].reshape(w, 255); hist += np.bincount(e.sum(1), minlength=256); wmax = max(wmax, int(e.sum(1).max()))
            st = decode(e); real["words"] += w; real["word_fail"] += int((st != 1).sum())
            k = (st[:w // BL * BL].reshape(-1, BL) != 1).any(1); real["keys"] += len(k); real["key_fail"] += int(k.sum())
    real.update(max_errors_in_word=wmax, t=T_, cp95_upper_key=cp_upper(real["key_fail"], real["keys"]), devices=len(b), readouts_per_device=4)
    ps = [.04, .06, .08, .09, .10, .11, .12, .13, .14, .15, .16, .17, .18, .20, .22]
    N, parts = 200_000, 8
    with ProcessPoolExecutor(8) as ex: R = list(ex.map(mc, [(p, N // parts, SEED + 97 * i + j) for i, p in enumerate(ps) for j in range(parts)]))
    pts = []
    for p in ps:
        k = sum(x[1] for x in R if x[0] == p); lo, hi = clopper_pearson(k, N)
        pts.append(dict(p=p, trials=N, failures=k, rate=k / N, lo=lo, hi=hi, undetected=sum(x[2] for x in R if x[0] == p),
                        analytic=float(-np.expm1(BL * np.log1p(-binom.sf(T_, 255, p))))))
    np.save(RESULTS / "e5c_hist.npy", hist); save("e5c_reliability", dict(real=real, monte_carlo=pts))
