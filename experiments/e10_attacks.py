"""E10: active attacks against the running protocol (device code + independent server), and server cost."""
import sys, time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "firmware/host"))
from server import *; from common import save, cp_upper
rng = np.random.default_rng(11); B = np.load(Path(__file__).resolve().parents[1] / "data/sram.npz")["bits"][:, :, 14 * 512:155 * 512]
v = Vendor(); s = Server(v); fw = rng.bytes(8192); s.publish(fw, 5); devs = []
for i in range(84):
    d = Device(b"dev-%012d" % i, [B[i, r].copy() for r in range(5)], s.pk, v.pk); s.enroll(d.id, d.pk); devs.append(d)
def flip(x, n=1):
    x = bytearray(x)
    for p in rng.choice(len(x) * 8, n, False): x[p >> 3] ^= 1 << (p & 7)
    return bytes(x)
def tally(f, n): return sum(bool(f(i)) for i in range(n))
res = {}
def rec(name, acc, n): res[name] = dict(trials=n, accepted=int(acc), cp95_upper=cp_upper(int(acc), n))
def respond_ok(m):
    try: s.respond(m); return True
    except Exception: return False
d = devs[0]; honest = 0
for i, x in enumerate(devs):                                              # honest runs, all boards, all held-out readouts
    for r in range(5, 9): honest += x.boot(B[i, r]) == "ok" and x.m2(s.respond(x.m1())) == "ok" and x.image(s.image, len(fw)) == "ok" and s.receipt(x.m3())[7] == 1
res["honest_updates"] = dict(trials=336, completed=honest)
d.boot(B[0, 5]); m1 = d.m1(); rec("request_bit_flip", tally(lambda i: respond_ok(flip(m1)), 3000), 3000)
rec("request_forged_without_key", tally(lambda i: respond_ok(d.id + rng.bytes(56)), 3000), 3000)
s.respond(m1); rec("request_replay", tally(lambda i: respond_ok(m1), 1000), 1000)
def m2flip(i): d.boot(B[0, 5]); return d.m2(flip(s.respond(d.m1()))) == "ok"
rec("response_bit_flip", tally(m2flip, 1500), 1500)
d.boot(B[0, 5]); old = s.respond(d.m1())
def m2replay(i): d.boot(B[0, 5 + i % 4]); d.m1(); return d.m2(old) == "ok"
rec("response_replay", tally(m2replay, 1000), 1000)
def cross(i): x = devs[1 + i % 83]; x.boot(B[1 + i % 83, 5]); x.m1(); return x.m2(old) == "ok"
rec("response_to_other_device", tally(cross, 996), 996)
rec("clone_public_record_other_silicon", tally(lambda i: d.boot(B[1 + i % 83, i // 83 % 9]) == "ok", 747), 747)
keep = d.rec.raw; used = PK_OFF + 48 + d.gap_len
def helper(i): d.rec.raw = flip(keep[:used]) + keep[used:]; ok = d.boot(B[0, 5]) == "ok"; d.rec.raw = keep; return ok
def helper_nopk(i):
    x = bytearray(keep); p = int(rng.integers((used - 32) * 8)); p += 256 if p >= PK_OFF * 8 else 0; x[p >> 3] ^= 1 << (p & 7); d.rec.raw = bytes(x); ok = d.boot(B[0, 5]) == "ok"; d.rec.raw = keep; return ok
rec("helper_data_manipulation", tally(helper_nopk, 3000), 3000)
old_m, old_sig = v.release(fw, 4); d.ctr = 4
def roll(i): d.boot(B[0, 5]); return d.m2(s.respond(d.m1(), old_m, old_sig)) == "ok"
rec("rollback_with_valid_signature", tally(roll, 500), 500); d.ctr = 0
evil = Vendor(); em, es = evil.release(fw, 9)
def rogue(i): d.boot(B[0, 5]); return d.m2(s.respond(d.m1(), em, es)) == "ok"
rec("rogue_distribution_server", tally(rogue, 500), 500)
d.boot(B[0, 5]); d.m2(s.respond(d.m1())); rec("image_bit_flip", tally(lambda i: d.image(flip(s.image), len(fw)) == "ok", 3000), 3000)
# server cost on this host (single thread)
big = rng.bytes(262144); t = time.perf_counter(); s.publish(big, 6); pub = time.perf_counter() - t
ms = []
for i in range(300): x = devs[i % 84]; x.boot(B[i % 84, 5]); ms.append(x.m1())
t = time.perf_counter(); [s.respond(m) for m in ms]; tok = (time.perf_counter() - t) / 300
from cryptography.hazmat.primitives.ciphers.aead import AESGCM as G
t = time.perf_counter(); [G(rng.bytes(32)).encrypt(bytes(12), big, None) for _ in range(200)]; per = (time.perf_counter() - t) / 200
res["server"] = dict(release_once_s=pub, per_device_response_s=tok, monolithic_reencrypt_256k_s=per, per_device_bytes=72 + 196 + 24, per_release_bytes=len(s.image), monolithic_per_device_bytes=262144 + 1048)
res["enrolment"] = dict(boards=84, passed=len(devs), pairs_scanned_median=float(np.median([x.pairs for x in devs])), pairs_scanned_max=max(x.pairs for x in devs),
    record_bytes_median=float(np.median([PK_OFF + 48 + x.gap_len for x in devs])), record_bytes_max=max(PK_OFF + 48 + x.gap_len for x in devs))
save("e10_attacks", res)
