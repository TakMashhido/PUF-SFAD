"""Known-answer, interoperability and protocol tests for the device code."""
import ctypes as C, hashlib, hmac, os
import numpy as np, pytest
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "firmware/host"))
from server import *

rng = np.random.default_rng(7)
def buf(n): return C.create_string_buffer(n)

def test_sha_hmac():
    for n in (0, 1, 55, 56, 63, 64, 65, 119, 1000):
        d = os.urandom(n); o = buf(32); lib.sha256(o, d, C.c_size_t(n)); assert o.raw == hashlib.sha256(d).digest()
        k = os.urandom(n); lib.hmac_sha256(o, k, C.c_size_t(n), d, C.c_size_t(n)); assert o.raw == hmac.digest(k, d, "sha256")

def test_gcm():
    for n in (0, 1, 15, 16, 17, 200, 4096):
        k, iv, a, p = os.urandom(32), os.urandom(12), os.urandom(n % 50), os.urandom(n)
        g = buf(1024); lib.gcm_init(g, k); o = buf(n + 16)
        lib.gcm_seal(g, iv, a, C.c_size_t(len(a)), p, C.c_size_t(n), o); assert o.raw == AESGCM(k).encrypt(iv, p, a)
        q = buf(n + 1); assert lib.gcm_open(g, iv, a, C.c_size_t(len(a)), o, C.c_size_t(n), q) == 1 and q.raw[:n] == p
        bad = bytearray(o.raw); bad[-1] ^= 1; assert lib.gcm_open(g, iv, a, C.c_size_t(len(a)), bytes(bad), C.c_size_t(n), q) == 0

def test_x25519():
    # RFC 7748 section 5.2 vector plus random and edge-case points against an independent library
    k = bytes.fromhex("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4")
    u = bytes.fromhex("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")
    o = buf(32); lib.x25519(o, k, u, None); assert o.raw.hex() == "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"
    for i in range(300):
        s = X25519PrivateKey.generate(); p = X25519PrivateKey.generate().public_key()
        lib.x25519(o, s.private_bytes_raw(), p.public_bytes_raw(), os.urandom(32) if i & 1 else None); assert o.raw == s.exchange(p)
    for e in (0, 1, 2**255 - 20):                                          # low order: all-zero output, rejected by dh()
        lib.x25519(o, os.urandom(32), e.to_bytes(32, "little"), os.urandom(32)); assert o.raw == bytes(32)
    for e in (2**255 - 18 + 5, 2**255 - 1, 2, 2**254):
        s = X25519PrivateKey.generate(); b = e.to_bytes(32, "little"); lib.x25519(o, s.private_bytes_raw(), b, os.urandom(32))
        assert o.raw == s.exchange(X25519PublicKey.from_public_bytes(b))

def test_bch_all_weights():
    N = 400
    for w in list(range(0, T_ + 1)) + [T_ + 1, T_ + 2, T_ + 5, 60, 80]:
        e = np.zeros((N, 256), np.uint8)
        for i in range(N): e[i, rng.choice(255, w, False)] = 1
        ok = buf(N); g = lib.bch_trial(rng.bytes(MSG * N), np.packbits(e, axis=1, bitorder="little").tobytes(), C.c_size_t(N), ok)
        if w <= T_: assert g == N, w
        else: assert ok.raw.count(1) == 0       # never silently returns the enrolled word

@pytest.fixture(scope="module")
def world():
    data = Path(__file__).resolve().parents[1] / "data/sram.npz"
    if not data.exists(): pytest.skip("SRAM corpus not downloaded (make data)")
    B = np.load(data)["bits"][:, :, 14 * 512:155 * 512]
    v = Vendor(); s = Server(v); fw = os.urandom(20000); s.publish(fw, 3)
    d = Device(b"dev-0000-0000-00", [B[0, r].copy() for r in range(5)], s.pk, v.pk); s.enroll(d.id, d.pk)
    e = Device(b"dev-0000-0000-01", [B[1, r].copy() for r in range(5)], s.pk, v.pk); s.enroll(e.id, e.pk)
    return B, v, s, fw, d, e

def test_update(world):
    B, v, s, fw, d, _ = world
    for r in range(5, 9):
        assert d.boot(B[0, r]) == "ok"; m2 = s.respond(d.m1()); assert len(m2) == 196
        assert d.m2(m2) == "ok" and d.image(s.image, len(fw)) == "ok" and d.fw == fw
        assert s.receipt(d.m3())[:4] == (3).to_bytes(4, "big")

def test_manifest_multicast(world):
    B, v, s, fw, d, _ = world
    m_old, sig_old = v.release(os.urandom(100), 2)
    for r in range(5, 9):                                    # honest path: manifest by broadcast, 112-byte m2
        assert d.boot(B[0, r]) == "ok" and d.manifest(s.m, s.sig) == "ok"
        m2 = s.respond(d.m1(), mm=True); assert len(m2) == 112
        assert d.m2mm(m2) == "ok" and d.image(s.image, len(fw)) == "ok" and d.fw == fw
        assert s.receipt(d.m3())[:4] == (3).to_bytes(4, "big")
    assert d.boot(B[0, 5]) == "ok"; bad = bytearray(s.sig); bad[5] ^= 1
    assert d.manifest(s.m, bytes(bad)) == "sig"              # forged broadcast manifest
    d.ctr = 3; assert d.boot(B[0, 5]) == "ok"
    assert d.manifest(m_old, sig_old) == "rollback"          # older signed release than the installed one
    d.ctr = 0
    assert d.boot(B[0, 5]) == "ok"; assert d.m2mm(s.respond(d.m1(), mm=True)) == "state"   # m2 before a manifest
    m_other, sig_other = v.release(os.urandom(100), 4)       # valid but different release than the m2 binds
    assert d.boot(B[0, 6]) == "ok" and d.manifest(m_other, sig_other) == "ok"
    assert d.m2mm(s.respond(d.m1(), mm=True)) == "sig"

def test_rejections(world):
    B, v, s, fw, d, e = world
    assert d.boot(B[1, 5]) == "puf"                                       # other silicon, same record
    r = bytearray(d.rec.raw); r[30] ^= 1; keep = d.rec.raw; d.rec.raw = bytes(r); assert d.boot(B[0, 5]) == "puf"; d.rec.raw = keep
    d.boot(B[0, 5]); m1 = d.m1(); m2 = s.respond(m1)
    with pytest.raises(ValueError): s.respond(m1)                          # request replay
    bad = bytearray(m1); bad[20] ^= 1
    with pytest.raises(Exception): s.respond(bytes(bad))
    d.boot(B[0, 5]); d.m1(); assert d.m2(m2) == "auth"                     # response replay into a new session
    e.boot(B[1, 5]); e.m1(); assert e.m2(m2) == "auth"                     # response for another device
    d.ctr = 3; d.boot(B[0, 5]); assert d.m2(s.respond(d.m1())) == "rollback"; d.ctr = 0
    evil = Vendor(); m, sg = evil.release(fw, 9)
    d.boot(B[0, 5]); assert d.m2(s.respond(d.m1(), m, sg)) == "sig"        # distribution server alone cannot forge firmware
    d.boot(B[0, 5]); assert d.m2(s.respond(d.m1())) == "ok"
    im = bytearray(s.image); im[5000] ^= 1; assert d.image(im, len(fw)) == "image"


def test_lifetime_accumulation_and_rotation(world):
    """Factory enrolment on readouts 0-4, in-field boots on 5-7, rotation at 7, new key on 8."""
    B, v, s, fw, _, _ = world
    d = Device(b"dev-0000-0000-07", [B[7, r].copy() for r in range(5)], s.pk, v.pk); s.enroll(d.id, d.pk); d.seal_init([B[7, r] for r in range(5)])
    old_pk, old_rec = d.pk, d.rec
    for r, rot in ((5, False), (6, False), (7, True)):
        assert d.boot_accumulate(B[7, r], rotate=rot) == "ok"
        m2 = s.respond(d.m1()); assert s.telemetry[-1][1] == d.weights and max(d.weights) <= T_
        assert d.m2(m2) == "ok" and d.image(s.image, len(fw)) == "ok"; s.receipt(d.m3())
    assert s.pending[d.id] != old_pk and s.db[d.id] == old_pk                 # staged, not yet committed
    d.commit_rotation(); assert d.pk != old_pk
    assert d.boot(B[7, 8]) == "ok"; assert d.m2(s.respond(d.m1())) == "ok" and s.db[d.id] == d.pk   # first use commits
    w_new = d.weights; d2 = Device(b"x" * 16, [B[7, r].copy() for r in range(5)], s.pk, v.pk); d2.boot(B[7, 8])
    assert sum(w_new) <= sum(d2.weights) + 8                                  # accumulated record is at least as clean
    rogue = bytearray(d.m3()); rogue[-1] ^= 1
    with pytest.raises(Exception): s.receipt(bytes(rogue))                   # rotation cannot be forged

def test_sealed_state_tamper(world):
    B, v, s, fw, _, _ = world
    d = Device(b"dev-0000-0000-08", [B[8, r].copy() for r in range(5)], s.pk, v.pk); d.seal_init([B[8, r] for r in range(5)])
    x = bytearray(d.sealed.raw); x[100] ^= 1; d.sealed = C.create_string_buffer(bytes(x), len(x))
    assert d.boot_accumulate(B[8, 5]) == "state"
