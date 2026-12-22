"""Reference server and vendor, written against independent libraries: `noiseprotocol` for the
Noise KK handshake, `cryptography` for AES-GCM, HKDF and ECDSA. Also the ctypes view of the device."""
import ctypes as C, hashlib, os, re, struct
from pathlib import Path
import numpy as np
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDFExpand
from noise.connection import NoiseConnection, Keypair

T = Path(os.environ.get("PUFSFAD_TOOLS", Path.home() / ".local/share/pufsfad-tools"))
lib = C.CDLL(str(T / "libpsfad.so"))
lib.sz_device.restype = lib.sz_record.restype = C.c_size_t
lib.fe_enroll.restype = C.c_uint32
CHUNK = 4096
_P = dict(re.findall(r'#define (\w+) (\d+)', (Path(__file__).resolve().parents[1] / 'src/bch_params.h').read_text()))
K_, T_, BL = int(_P['BCH_K']), int(_P['BCH_T']), int(_P['FE_BLOCKS']); MSG = (K_ + 7) // 8; PK_OFF = 24 + 32 * BL
raw = lambda k: k.private_bytes_raw()

class Vendor:                                   # offline firmware signing key
    def __init__(s):
        s.k = ec.generate_private_key(ec.SECP256R1()); n = s.k.public_key().public_numbers()
        s.pk = n.x.to_bytes(32, "big") + n.y.to_bytes(32, "big")
    def release(s, fw, version, cls=b"DEMO"):
        m = b"PSFM" + cls + struct.pack(">III", version, len(fw), CHUNK) + hashlib.sha256(fw).digest()
        a, b = utils.decode_dss_signature(s.k.sign(m, ec.ECDSA(hashes.SHA256())))
        return m, a.to_bytes(32, "big") + b.to_bytes(32, "big")

def encrypt_image(fw, m, kfw):                  # once per release, CDN cacheable
    out = b""
    for i in range(0, len(fw), CHUNK):
        k = HKDFExpand(hashes.SHA256(), 32, b"chnk" + struct.pack(">I", i // CHUNK)).derive(kfw)
        out += AESGCM(k).encrypt(bytes(12), fw[i:i + CHUNK], m)
    return out

class Server:
    def __init__(s, vendor):
        s.sk = X25519PrivateKey.generate(); s.pk = s.sk.public_key().public_bytes_raw()
        s.vendor, s.db, s.seen, s.receipts = vendor, {}, set(), {}      # db: id -> pk only
        s.pending, s.telemetry = {}, []                                   # rotated keys awaiting first use; health reports
    def enroll(s, id_, pk): s.db[id_] = pk
    def publish(s, fw, version):
        s.m, s.sig = s.vendor.release(fw, version); s.kfw = os.urandom(32)
        s.image = encrypt_image(fw, s.m, s.kfw)
    def _open(s, id_, body, pk):
        n = NoiseConnection.from_name(b"Noise_KK_25519_AESGCM_SHA256"); n.set_as_responder()
        n.set_prologue(b"PUF-SFAD/2" + id_)
        n.set_keypair_from_private_bytes(Keypair.STATIC, raw(s.sk))
        n.set_keypair_from_public_bytes(Keypair.REMOTE_STATIC, pk); n.start_handshake()
        return n, n.read_message(body)
    def respond(s, m1, manifest=None, sig=None, mm=False):
        id_, body = m1[:16], m1[16:]
        try: n, pt = s._open(id_, body, s.db[id_])
        except Exception:
            if id_ not in s.pending: raise
            n, pt = s._open(id_, body, s.pending[id_]); s.db[id_] = s.pending.pop(id_)   # first use commits the rotation
        if (id_, body[:32]) in s.seen: raise ValueError("replayed request")
        s.seen.add((id_, body[:32])); s.last_counter = struct.unpack(">I", pt[:4])[0]
        s.telemetry.append((id_, list(pt[4:4 + BL])))
        s.n, s.cur = n, id_
        if mm: return bytes(n.write_message(hashlib.sha256(manifest or s.m).digest() + s.kfw))
        return bytes(n.write_message((manifest or s.m) + (sig or s.sig) + s.kfw))
    def receipt(s, m3):
        pt = bytes(s.n.decrypt(m3))
        if pt[6] == 1: s.pending[s.cur] = pt[8:40]                         # authenticated rotation request
        return pt

class Device:
    ERR = {0: "ok", -1: "puf", -2: "auth", -3: "sig", -4: "rollback", -5: "image", -6: "state"}
    def __init__(s, id_, readouts, pk_server, pk_vendor):
        """readouts: list of packed power-up images used for enrolment."""
        s.id = id_; ref = readouts[0]; un = np.zeros_like(ref)
        for r in readouts[1:]: un |= ref ^ r
        s.rec = C.create_string_buffer(lib.sz_record()); root = C.create_string_buffer(32)
        s.pairs = lib.fe_enroll(s.rec, root, id_, ref.tobytes(), un.tobytes(), C.c_size_t(ref.size), os.urandom(BL * MSG))
        if not s.pairs: raise ValueError("enrolment health test failed")
        lib.ps_finish_enrol(s.rec, root); s.root = root.raw
        s.pks, s.pkv = C.create_string_buffer(pk_server, 32), C.create_string_buffer(pk_vendor, 64)
        s.ctr = 0; s.d = C.create_string_buffer(lib.sz_device()); s.fw = None
    @property
    def gap_len(s): return struct.unpack_from("<H", s.rec.raw, 20)[0]
    @property
    def pk(s): return s.rec.raw[PK_OFF:PK_OFF + 32]
    def boot(s, sram): return s.ERR[lib.ps_boot(s.d, s.rec, sram.tobytes(), C.c_size_t(sram.size), C.c_uint32(s.ctr), s.pks, s.pkv)]
    REGION = 24576
    def seal_init(s, readouts):
        ref = readouts[0]; un = np.zeros_like(ref)
        for r in readouts[1:]: un |= ref ^ r
        s.sealed = C.create_string_buffer(lib.fe_sealed_len(C.c_size_t(s.REGION)))
        assert lib.fe_seal_init(s.root, ref.tobytes(), un.tobytes(), C.c_size_t(s.REGION), s.sealed) == 1
    def boot_accumulate(s, sram, rotate=False):
        out = C.create_string_buffer(len(s.sealed.raw)); nrec = C.create_string_buffer(lib.sz_record())
        e = s.ERR[lib.ps_boot_ex(s.d, s.rec, sram.tobytes(), C.c_size_t(sram.size), C.c_uint32(s.ctr), s.pks, s.pkv,
                                 C.c_size_t(s.REGION), s.sealed, out, int(rotate), nrec)]
        if e == "ok": s.sealed = out; s.pending_rec = nrec if rotate else None
        return e
    def commit_rotation(s): s.rec = s.pending_rec; s.pending_rec = None
    @property
    def weights(s): return list(s.d.raw[lib.off_weights():lib.off_weights() + BL])
    def m1(s):
        b = C.create_string_buffer(72); assert lib.ps_m1(s.d, s.rec, b) == 0; return b.raw
    def m2(s, m): return s.ERR[lib.ps_m2(s.d, bytes(m))]
    def manifest(s, m, sig): return s.ERR[lib.ps_manifest(s.d, bytes(m), bytes(sig))]
    def m2mm(s, m): return s.ERR[lib.ps_m2mm(s.d, bytes(m))]
    def image(s, ct, size):
        out = C.create_string_buffer(size + CHUNK); r = s.ERR[lib.ps_image(s.d, bytes(ct), out)]
        if r == "ok": s.fw = out.raw[:size]
        return r
    def m3(s):
        b = C.create_string_buffer(56); lib.ps_m3(s.d, b); return b.raw
