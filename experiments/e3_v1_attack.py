"""E3: helper-data-only key recovery against the extractor of the original submission.

Original construction (public repository): Rep(15) + RS(255,195), P = R xor C, K = H(C).
The attacker sees only P. Because R is biased (the bias depends only on the word parity of
the cell address, a property of the chip family), each repetition block of P reveals its code bit.
"""
import numpy as np, reedsolo
from common import *

b = load_bits(); D = b.shape[0]
rng = np.random.default_rng(SEED)
rs = reedsolo.RSCodec(60)
n = 255 * 8 * 15

def attack(R, p1, trials):
    ok = np.zeros(D, int); acc = np.zeros(D)
    for d in range(D):
        for _ in range(trials):
            msg = bytes(rng.integers(0, 256, 195, dtype=np.uint8))
            cw = np.unpackbits(np.frombuffer(bytes(rs.encode(msg)), np.uint8))
            P = R[d] ^ np.repeat(cw, 15)
            pr = p1[d]
            l1, l0 = np.log(pr), np.log1p(-pr)
            s0 = np.where(P == 1, l1, l0).reshape(-1, 15).sum(1)
            s1 = np.where(P == 1, l0, l1).reshape(-1, 15).sum(1)
            g = (s1 > s0).astype(np.uint8); acc[d] += (g == cw).mean() / trials
            try: ok[d] += bytes(rs.decode(bytes(np.packbits(g)))[0]) == msg
            except reedsolo.ReedSolomonError: pass
    return ok, acc

parity = (np.arange(n) % 64) < 32
R = b[:, 0, :n]
all_mean = np.stack([b[:, 0][:, np.arange(b.shape[2]) % 64 < 32].mean(1),
                     b[:, 0][:, np.arange(b.shape[2]) % 64 >= 32].mean(1)], 1)
# leave-one-device-out family profile: the attacker never sees the target's own statistics
prof = np.stack([np.where(parity, *np.delete(all_mean, d, 0).mean(0)) for d in range(D)])
T = 10
ok, acc = attack(R, prof, T)
sim = rng.integers(0, 2, (D, n), dtype=np.uint8)
ok_s, acc_s = attack(sim, prof, 1)
per_dev = ok > 0
save("e3_v1_attack", dict(trials_per_device=T,
    codebit_accuracy=dict(mean=acc.mean(), min=acc.min()),
    keys_recovered=int(ok.sum()), keys_total=D * T, success_rate=ok.sum() / (D * T),
    devices_broken_at_least_once=int(per_dev.sum()), devices_always=int((ok == T).sum()), devices=D,
    control_unbiased_simulated=dict(codebit_accuracy=acc_s.mean(), keys_recovered=int(ok_s.sum()))))
np.savez(RESULTS / "e3_arrays.npz", acc=acc, ok=ok, bias=all_mean)
