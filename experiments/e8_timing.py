"""E8: timing invariance on each core: decoder versus error weight, whole reproduction versus
SRAM content (success and failure), X25519 versus key and point."""
from e7_cycles import *
from scipy.stats import pearsonr
def words(n, w):
    e = np.zeros((n, 256), np.uint8)
    for i in range(n): e[i, rnd.choice(255, w, False)] = 1
    m = C.create_string_buffer(32); out = []
    for i in range(n): lib.bch_encode(m, rnd.bytes(MSG)); out.append((np.frombuffer(m.raw, np.uint8) ^ np.packbits(e[i], bitorder="little")).tobytes())
    return b"".join(out)
def times(p):
    _, _, err = p.end(); x = [int(l.split()[2]) for l in err.splitlines() if l.startswith(("M 0 ", "M 1 "))]; return np.diff(np.array(x).reshape(-1, 2))[:, 0], err
def dec(core):
    ws = [0, 1, 5, 10, 20, 30, 42, 43, 60, 120]; n = 20; p = Sim(core)
    p.w(b"T", bytes(28), struct.pack("<III", 0, 0, n * len(ws)), b"".join(words(n, w) for w in ws)); t, _ = times(p)
    return dict(runs=len(t), weights=ws, distinct=len(set(t.tolist())), cycles=int(t[0]), spread=int(np.ptp(t)))
def xd(core, img):
    n = 6; p = Sim(core, img); p.w(b"X", bytes(28), struct.pack("<III", 0, 0, n), rnd.bytes(96 * n)); t, _ = times(p); return dict(runs=n, distinct=len(set(t.tolist())), cycles=int(t[0]), spread=int(np.ptp(t)))
def fe(core):
    v, s, fw, x = world(0, 4096); im = [B[0, r] for r in range(9)] + [B[1, 5], B[2, 5], B[0, 5] ^ 255]; p = Sim(core)
    p.w(b"F", rnd.bytes(28), struct.pack("<III", B.shape[2], 0, len(im)), x.rec.raw, *[i.tobytes() for i in im]); t, err = times(p)
    ok = [int(l.split()[1]) - 100 for l in err.splitlines() if l.startswith("M 10")]; return dict(runs=len(t), successes=sum(ok), distinct=len(set(t.tolist())), cycles=int(t[0]), spread=int(np.ptp(t)))
if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex:
        F = {(k, c): ex.submit(f, *a) for c in CORES for k, f, a in (("decoder", dec, (c,)), ("x25519_portable", xd, (c, c + "p")), ("x25519_asm", xd, (c, c)), ("reproduce", fe, (c,)))}
        save("e8_timing", {k: {c: F[k, c].result() for c in CORES} for k in ("decoder", "reproduce", "x25519_portable", "x25519_asm")})
