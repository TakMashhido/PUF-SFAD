"""E7: end-to-end update and per-primitive cycle counts on the simulated Cortex-M cores.
The device firmware runs in cmsim; the server is the independent Python implementation."""
import re, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "firmware/host"))
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "experiments"))
from server import *
from common import save, RESULTS
B = np.load(Path(__file__).resolve().parents[1] / "data/sram.npz")["bits"][:, :, 14 * 512:155 * 512]
CORES = ("m0", "m3", "m4")
rnd = np.random.default_rng(3)

class Sim:
    def __init__(s, core, img=None):
        s.p = subprocess.Popen([T / "cmsim", core, T / "build" / f"{img or core}.bin"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    def w(s, *a): s.p.stdin.write(b"".join(a)); s.p.stdin.flush()
    def r(s, n):
        b = s.p.stdout.read(n)
        if len(b) != n: raise RuntimeError(s.p.stderr.read().decode())
        return b
    def end(s):
        out, err = s.p.communicate(timeout=600); err = err.decode()
        if "FAULT" in err or s.p.returncode: raise RuntimeError(err[-500:])
        M = {int(a): (int(b), int(c)) for a, b, c in re.findall(r"M (\d+) (\d+) (\d+)", err)}
        S = {int(a): int(b) for a, b in re.findall(r"S (\d+) (\d+)", err)}
        return M, S, err
d = lambda M, a, b: M[b][0] - M[a][0]

def world(dev=0, size=262144):
    v = Vendor(); s = Server(v); fw = rnd.bytes(size); s.publish(fw, 1)
    x = Device(b"dev-%012d" % dev, [B[dev, r].copy() for r in range(5)], s.pk, v.pk); s.enroll(x.id, x.pk)
    return v, s, fw, x

def enrol(core, dev=0):
    p = Sim(core); un = np.zeros_like(B[dev, 0])
    for r in range(1, 5): un |= B[dev, 0] ^ B[dev, r]
    n = B.shape[2]; p.w(b"E", rnd.bytes(28), struct.pack("<II", n, 0), b"i" * 16, B[dev, 0].tobytes(), un.tobytes())
    pairs = struct.unpack("<I", p.r(4))[0]; rec = p.r(lib.sz_record()); M, S, _ = p.end()
    return dict(pairs_scanned=pairs, select_encode=d(M, 0, 1), keygen=d(M, 1, 2), stack=S[1])

def update(core, dev=0, size=262144, readout=8, img=None):
    v, s, fw, x = world(dev, size); p = Sim(core, img); n = B.shape[2]
    p.w(b"U", rnd.bytes(28), struct.pack("<II", n, size), x.rec.raw, B[dev, readout].tobytes(), s.pk, v.pk)
    m2 = s.respond(p.r(72)); p.w(m2, s.image)
    assert struct.unpack("<i", p.r(4))[0] == 0; assert s.receipt(p.r(56))[:4] == struct.pack(">I", 1)
    M, S, _ = p.end()
    return dict(boot=d(M, 0, 1), m1=d(M, 2, 3), m2=d(M, 4, 5), image=d(M, 6, 7), m3=d(M, 8, 9),
                stack=dict(boot=S[1], m1=S[2], m2=S[3], image=S[4], m3=S[5]), record=lib_len(x), pairs=x.pairs)
def lib_len(x): return PK_OFF + 32 + 16 + x.gap_len

def accum(core):
    v, s, fw, x = world(0, 4096); x.seal_init([B[0, r] for r in range(5)]); p = Sim(core)
    p.w(b"A", rnd.bytes(28), struct.pack("<II", B.shape[2], 0), x.rec.raw, B[0, 5].tobytes(), s.pk, v.pk, x.sealed.raw)
    assert struct.unpack("<i", p.r(4))[0] == 0; M, S, _ = p.end()
    return dict(boot_accumulate=d(M, 0, 1), boot_accumulate_rotate=d(M, 2, 3), stack=dict(accumulate=S[1], rotate=S[2]), sealed_bytes=len(x.sealed.raw))

def base(core, size=262144, img=None):
    v, s, fw, x = world(0, size); p = Sim(core, img)
    p.w(b"B", b"\1" + rnd.bytes(27), struct.pack("<II", B.shape[2], size), x.rec.raw, B[0, 8].tobytes(), v.pk, s.m, s.sig, s.kfw, s.image)
    M, S, _ = p.end()
    r = dict(ecdsa_verify=d(M, 0, 1), sha256_image=d(M, 2, 3), image_gcm_hash=d(M, 4, 5), x25519=d(M, 6, 7), aes_kw=d(M, 8, 9),
             fe_plain=d(M, 10, 11), fe_masked=d(M, 12, 13), hkdf=d(M, 14, 15), fe_encode_only=d(M, 16, 17),
             gcm_init=d(M, 18, 19), aes_ctr_4k=d(M, 19, 20), ghash_4k=d(M, 20, 21), bch_decode=d(M, 22, 23), hmac=d(M, 23, 24),
             stack=dict(ecdsa=S[1], sha=S[2], image=S[3], x25519=S[4], fe_plain=S[6], fe_masked=S[7]))
    if 31 in M: r["x25519_asm_m4"] = d(M, 30, 31)
    return r

if __name__ == "__main__":
    jobs = {(f, c): None for f in ("enrol", "update", "base", "accum") for c in CORES}
    with ThreadPoolExecutor(6) as ex:
        fut = {k: ex.submit(globals()[k[0]], k[1]) for k in jobs}
        sizes = {c: ex.submit(lambda c=c: subprocess.run([T / "arm/bin/arm-none-eabi-size", T / "build" / f"{c}.elf"], capture_output=True, text=True).stdout.split()[6]) for c in ("m0", "m3", "m4", "m0s", "m3s", "m4s", "m0p", "m3p", "m4p")}
        port = {c: ex.submit(update, c, img=c + "p") for c in CORES}; bport = {c: ex.submit(base, c, img=c + "p") for c in CORES}
        out = {f: {c: fut[f, c].result() for c in CORES} for f in ("enrol", "update", "base", "accum")}
    out["update_portable"] = {c: port[c].result() for c in CORES}; out["base_portable"] = {c: bport[c].result() for c in CORES}
    out["text_bytes"] = {c: int(x.result()) for c, x in sizes.items()}
    pub = 548873; got = out["base_portable"]["m4"]["x25519_asm_m4"]
    out["calibration"] = dict(published_hw_m4_x25519=pub, simulated=got, error=got / pub - 1)
    save("e7_cycles", out)
