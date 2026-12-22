"""Discrete-event model of firmware distribution over a single-gateway LoRaWAN (EU868) cell.

The physical and medium-access layer reproduces the ns-3 lorawan module (Magrin et al.), against
which it is checked in e16_ns3_check: log-distance path loss (exponent 3.76, 7.7 dB at 1 m) with
log-normal shadowing (sigma 4 dB), SX1272 end-device and SX1301 gateway sensitivities, the
Goursaud inter-SF isolation matrix applied to interference energy, eight gateway reception paths,
three default channels, a half-duplex gateway, 1 % uplink duty cycle and 10 % at 27 dBm on the
869.525 MHz RX2 channel. Frame airtime follows the Semtech formula (AN1200.13).

On top of that the protocol study adds per-frame Rayleigh fading, a 10 dB ADR margin, Class C
multicast sessions with fragmentation (LoRa Alliance TS004/TS005) and the per-device exchange of
each scheme, run inside the session. Fragments carry a random binary linear code: a device
decodes after K + X fragments, P(X >= x) = 2**-x. Energy uses the ns-3 radio currents.
"""
import heapq, math
import numpy as np

SF = (7, 8, 9, 10, 11, 12)
SENS_DEV = dict(zip(SF, (-124., -127., -130., -133., -135., -137.)))     # ns-3 EndDeviceLoraPhy
SENS_GW = dict(zip(SF, (-130., -132.5, -135., -137.5, -140., -142.5)))   # ns-3 GatewayLoraPhy
ISO = np.array([[6, -16, -18, -19, -19, -20], [-24, 6, -20, -22, -22, -22],   # Goursaud, as in
                [-27, -27, 6, -23, -25, -25], [-30, -30, -30, 6, -26, -28],   # ns-3: row = signal
                [-33, -33, -33, -33, 6, -29], [-36, -36, -36, -36, -36, 6]])  # SF, col = interferer
MAXPL = {7: 242, 8: 242, 9: 115, 10: 51, 11: 51, 12: 51}                  # EU868 N (no repeater)
I_RX, I_TX, VDD = 10.8e-3, 28e-3, 3.3          # ns-3 LoraRadioEnergyModel defaults (A), supply (V)
PL1, GAMMA, SIGMA = 7.7, 3.76, 4.0             # ns-3 path loss and shadowing
P_DEV, P_GW = 14.0, 27.0                       # dBm: EU868 uplink sub-bands; 869.4-869.65 MHz
MAC, FRAG_HDR, ADR_MARGIN, PATHS, CHANNELS, GIVE_UP = 13, 3, 10.0, 8, 3, 64
DC_UP, DC_GW = 0.01, 0.10
BG_PERIOD, BG_PAYLOAD = 600.0, 20              # background sensor traffic of every device
MSG = dict(m1=72, m2=196, m3=56, key=40)       # bytes: psfad.h; key = RFC 3394 wrap of 256 bits
MSG_MM = dict(MSG, m2=112)                     # manifest multicast: e (32) + AEAD(H(M), k_fw) (64) + tag (16)


def toa(pl, sf, crc=1):
    """Time on air of a frame with pl bytes of PHY payload (BW 125 kHz, CR 4/5, 8 preamble symbols)."""
    de = 1 if sf >= 11 else 0; ts = 2 ** sf / 125e3
    n = 8 + max(math.ceil((8 * pl - 4 * sf + 28 + 16 * crc) / (4 * (sf - 2 * de))) * 5, 0)
    return (8 + 4.25) * ts + n * ts


def frames(nbytes, sf):
    """PHY payload sizes (application data plus MAC overhead) that carry nbytes at sf."""
    if nbytes == 0: return [MAC]
    per = MAXPL[sf]; k = math.ceil(nbytes / per)
    return [min(per, nbytes - i * per) + MAC for i in range(k)]


def sf_rule(p, sens, margin):
    out = np.full(np.shape(p), 0)
    for f in reversed(SF): out = np.where(p - sens[f] >= margin, f, out)
    return out                                       # 0: not reachable with this margin


class Cell:
    """Devices uniform in a disc around one gateway; mean link budgets and data rates."""
    def __init__(s, n, radius, rng, sigma=SIGMA, margin=ADR_MARGIN, bg_period=BG_PERIOD):
        s.n = n; s.d = np.maximum(radius * np.sqrt(rng.random(n)), 1.0)
        pl = PL1 + 10 * GAMMA * np.log10(np.hypot(s.d, 13.8)) + rng.normal(0, sigma, n)
        s.up = P_DEV - pl; s.dn = P_GW - pl
        s.sf_up = sf_rule(s.up, SENS_DEV, 0.0); s.sf_up = np.where(s.sf_up == 0, 12, s.sf_up)   # ns-3 rule
        s.sf_dn = sf_rule(s.dn, SENS_DEV, margin); s.sf_dn = np.where(s.sf_dn == 0, sf_rule(s.dn, SENS_DEV, 0), s.sf_dn)
        s.covered = (s.up >= SENS_GW[12]) & (s.sf_dn > 0)
        s.bg = Background(s, rng, bg_period)


def lin(dbm): return 10 ** (np.asarray(dbm) / 10)


def survives(p_sig, sf, dur, p_int, sf_int, ov):
    """ns-3 rule: for every interferer SF, signal energy over interference energy must reach ISO."""
    if len(p_int) == 0: return True
    e_sig = lin(p_sig) * dur; e = np.zeros(6)
    np.add.at(e, np.asarray(sf_int) - 7, lin(p_int) * ov)
    with np.errstate(divide="ignore"):
        sir = 10 * np.log10(e_sig / e)
    return bool(np.all(sir >= ISO[sf - 7]))


class Background:
    """Periodic unconfirmed sensor uplinks of all devices (random offset, random channel)."""
    def __init__(s, cell, rng, period=BG_PERIOD):
        s.rng = rng; s.by_sf = {}; s.T = period
        for f in SF:
            j = np.where(cell.sf_up == f)[0]; o = rng.uniform(0, period, j.size); k = np.argsort(o)
            s.by_sf[f] = (o[k], cell.up[j[k]], toa(BG_PAYLOAD + MAC, f))

    def interferers(s, t, dur, fading=True):
        """Background frames overlapping [t, t+dur] on the same channel: power, SF, overlap."""
        P, F, O = [], [], []; busy = 0
        for f, (o, pw, d) in s.by_sf.items():
            if o.size == 0: continue
            a, b = (t - d) % s.T, (t + dur) % s.T
            idx = np.where((o >= a) & (o <= b))[0] if a <= b else np.where((o >= a) | (o <= b))[0]
            if idx.size == 0: continue
            st = t - ((t - o[idx]) % s.T)                    # start of the overlapping frame
            st = np.where(st + d < t, st + s.T, st)
            busy += int(np.sum((st <= t) & (st + d > t)))     # reception paths held at time t
            same = s.rng.random(idx.size) < 1 / CHANNELS
            if not same.any(): continue
            st = st[same]; ov = np.minimum(st + d, t + dur) - np.maximum(st, t)
            p = pw[idx][same] + (10 * np.log10(s.rng.exponential(1, same.sum())) if fading else 0)
            P += list(p); F += [f] * len(p); O += list(ov)
        return P, F, O, busy


def validate_uplink(n, radius, rng, sim=1200.0, period=BG_PERIOD, sigma=0.0, payload=BG_PAYLOAD):
    """Every frame simulated explicitly, in the ns-3 configuration (no fast fading)."""
    c = Cell(n, radius, rng, sigma=sigma, margin=0.0)
    dev = np.repeat(np.arange(n), int(sim / period)); off = rng.uniform(0, period, n)
    t = off[dev] + np.tile(np.arange(int(sim / period)), n) * period
    ch = rng.integers(0, CHANNELS, t.size); sf = c.sf_up[dev]; p = c.up[dev]
    dur = np.array([toa(payload + MAC, f) if f else 0 for f in sf]); k = np.argsort(t)
    t, ch, sf, p, dur, dev = t[k], ch[k], sf[k], p[k], dur[k], dev[k]
    ok = np.zeros(t.size, bool); paths = []
    for i in range(t.size):
        if sf[i] == 0 or p[i] < SENS_GW[sf[i]]: continue
        paths = [e for e in paths if e > t[i]]
        if len(paths) >= PATHS: continue
        paths.append(t[i] + dur[i])
        lo = np.searchsorted(t, t[i] - 3.0); hi = np.searchsorted(t, t[i] + dur[i])
        j = np.arange(lo, hi); j = j[(j != i) & (ch[j] == ch[i]) & (sf[j] > 0) & (t[j] + dur[j] > t[i])]
        ov = np.minimum(t[j] + dur[j], t[i] + dur[i]) - np.maximum(t[j], t[i])
        ok[i] = survives(p[i], sf[i], dur[i], p[j], sf[j], ov)
    return dict(sent=int(np.sum(sf > 0)), received=int(ok.sum()), sf=[int(np.sum(c.sf_up == f)) for f in SF])


def fading_ok(rng, mean_dbm, sens):
    return mean_dbm + 10 * np.log10(rng.exponential(1.0, np.shape(mean_dbm))) >= sens


def session(c, rng, idx, sf, img, scheme, t0, cap=4.0):
    """One Class C multicast session for the devices idx, which share downlink data rate sf.
    The gateway sends unicast frames of the per-device exchange first and coded fragments otherwise,
    one frame per duty-cycle slot. Devices send their uplinks at their own data rate and channel."""
    m = idx.size; per = MAXPL[sf] - FRAG_HDR; k = math.ceil(img / per)
    fdur = toa(per + FRAG_HDR + MAC, sf, crc=0); need = k + rng.geometric(0.5, m) - 1
    got = np.zeros(m, int); dec = np.full(m, np.inf); keyed = np.full(m, np.inf); conf = np.full(m, np.inf)
    ttx = np.zeros(m); tx_end = np.full(m, -1.0); nxt = np.zeros(m); act = []
    dl_frames = {"puf": frames(MSG["m2"], sf), "pufmm": frames(MSG_MM["m2"], sf), "kw": frames(MSG["key"], sf), "plain": []}[scheme]
    if scheme == "pufmm": k += math.ceil(116 / per)          # signed manifest, multicast once per session
    have = np.zeros((m, max(len(dl_frames), 1)), bool); queue = []; ev = []; seq = 0
    stage = np.zeros(m, int)                    # puf: 0 m1, 1 wait m2, 2 m3, 3 done; kw: 1 wait key, 2 ack, 3 done
    pos = np.zeros(m, int); fails = np.zeros(m, int); queued = set()
    spread = 60 + 0.5 * k * fdur / DC_GW        # first uplinks spread over half of the expected session

    def push(i, t, failed=False):
        nonlocal seq
        back = rng.uniform(0, min(600.0, 10.0 * 2 ** min(fails[i], 6))) if failed else rng.uniform(0, 5)
        heapq.heappush(ev, (max(t, nxt[i]) + back, seq, i)); seq += 1

    def enqueue(i, js, t_ok):
        nonlocal seq
        for j in js:                              # downlink not before the device's uplink has ended
            if (i, j) not in queued: queued.add((i, j)); heapq.heappush(queue, (t_ok, seq, i, j)); seq += 1

    if scheme in ("puf", "pufmm"):
        for i in range(m): push(i, t0 + rng.uniform(0, spread))
    elif scheme == "kw":
        stage[:] = 1
        for i in range(m): enqueue(i, range(len(dl_frames)), t0)
    else:
        stage[:] = 3; keyed[:] = t0; conf[:] = t0
    t = t0; sent = 0; air = 0.0
    while True:
        pending_dec = dec == np.inf
        if not pending_dec.any() and not queue and (stage == 3).all(): break
        if sent >= cap * k and not queue and not ev: break
        # gateway transmission at t: a due unicast frame first, otherwise a coded fragment
        if queue and queue[0][0] <= t:
            _, _, i, j = heapq.heappop(queue); queued.discard((i, j)); d = toa(dl_frames[j], sf, crc=0)
            if not (tx_end[i] > t) and fading_ok(rng, c.dn[idx[i]], SENS_DEV[sf]):
                have[i, j] = True
                if have[i].all() and keyed[i] == np.inf:
                    keyed[i] = t + d; stage[i] = 2; pos[i] = 0; push(i, t + d)
            elif stage[i] == 1:
                fails[i] += 1
                if fails[i] > GIVE_UP: stage[i] = 3
                else: push(i, t + d)                 # the device asks again for the missing frame
        elif pending_dec.any() and sent < cap * k:
            d = fdur; sent += 1
            rx = fading_ok(rng, c.dn[idx], SENS_DEV[sf]) & pending_dec & ~(tx_end > t)
            got += rx; fin = pending_dec & (got >= need); dec[fin] = t + d
        else:
            d = 0.0
            if not ev and not queue: break           # nothing left that could make progress
        nxt_ev = min(ev[0][0] if ev else np.inf, queue[0][0] if queue else np.inf)
        air += d; t_next = t + d / DC_GW if d else max(nxt_ev, t) + 1e-6
        # device uplinks before the next gateway transmission
        while ev and ev[0][0] < t_next:
            u, _, i = heapq.heappop(ev); g = idx[i]; usf = int(c.sf_up[g])
            if stage[i] == 0: f = frames(MSG["m1"], usf)[pos[i]]
            elif stage[i] == 2 and scheme in ("puf", "pufmm"): f = frames(MSG["m3"], usf)[pos[i]]
            else: f = MAC                            # request for missing frames, or acknowledgement
            dur = toa(f, usf); ttx[i] += dur; nxt[i] = u + dur / DC_UP; tx_end[i] = u + dur
            p = c.up[g] + 10 * math.log10(rng.exponential())
            busy_gw = queue or pending_dec.any()           # the gateway transmits again at t_next
            ok = p >= SENS_GW[usf] and not (busy_gw and u + dur > t_next) and not (u < t + d)
            if ok:
                P, F, O, busy = c.bg.interferers(u, dur)
                act = [a for a in act if a[1] > u - 3]
                for a in act:
                    if a[0] < u + dur and u < a[1] and rng.random() < 1 / CHANNELS:
                        P.append(a[2]); F.append(a[3]); O.append(min(a[1], u + dur) - max(a[0], u)); busy += a[0] <= u
                ok = busy < PATHS and survives(p, usf, dur, P, F, O)
            act.append((u, u + dur, p, usf))
            if not ok:
                fails[i] += 1
                if fails[i] > GIVE_UP: stage[i] = 3       # the device abandons this session
                else: push(i, u + dur, failed=True)
                continue
            fails[i] = 0
            if stage[i] in (0, 2) and f != MAC:
                nf = len(frames(MSG["m1" if stage[i] == 0 else "m3"], usf)); pos[i] += 1
                if pos[i] < nf: push(i, u + dur); continue
                pos[i] = 0
                if stage[i] == 0:
                    stage[i] = 1; enqueue(i, range(len(dl_frames)), u + dur + 1.0)
                else:
                    stage[i] = 3; conf[i] = u + dur
            elif stage[i] == 1:                       # request: resend the frames still missing
                enqueue(i, np.where(~have[i])[0].tolist(), u + dur + 1.0)
            elif stage[i] == 2 and scheme == "kw":
                stage[i] = 3; conf[i] = u + dur
        t = t_next
    listen = np.minimum(np.maximum(dec, keyed), t) - t0
    return dict(dec=dec, keyed=keyed, conf=conf, ttx=ttx, listen=listen, air=air, end=t)


def distribute(c, rng, img, scheme, t0=0.0):
    """All sessions, fastest data rate first. Per-device metrics over the covered devices."""
    n = c.n; out = {key: np.full(n, np.nan) for key in ("dec", "keyed", "conf", "ttx", "listen")}
    t = t0; air = 0.0
    for sf in sorted(set(c.sf_dn[c.covered].tolist())):
        idx = np.where(c.covered & (c.sf_dn == sf))[0]
        r = session(c, rng, idx, sf, img, scheme, t)
        for key in out: out[key][idx] = r[key]
        t = r["end"]; air += r["air"]
    done = np.maximum(np.maximum(out["dec"], out["keyed"]), out["conf"])
    return dict(done=done, end=t, air=air, energy=energy_mj(out["ttx"], out["listen"]), **out)


def unicast_images(c, rng, img, t0=0.0):
    """Per-device encrypted images: each device receives its own coded fragments in Class C,
    device after device at the gateway duty limit, and listens only during its own transfer."""
    n = c.n; done = np.full(n, np.nan); listen = np.full(n, np.nan); t = t0; air = 0.0
    for i in rng.permutation(np.where(c.covered)[0]):
        sf = int(c.sf_dn[i]); per = MAXPL[sf] - FRAG_HDR; k = math.ceil(img / per)
        dur = toa(per + FRAG_HDR + MAC, sf, crc=0)
        p = max(float(np.mean(fading_ok(rng, np.full(4000, c.dn[i]), SENS_DEV[sf]))), 1e-3)
        need = k + int(rng.geometric(0.5)) - 1; sent = need + int(rng.negative_binomial(need, p))
        air += sent * dur; listen[i] = sent * dur / DC_GW; t += listen[i]; done[i] = t
    return dict(done=done, end=t, air=air, energy=energy_mj(np.zeros(n), listen), listen=listen)


def energy_mj(ttx, listen):
    return (np.asarray(ttx) * I_TX + np.asarray(listen) * I_RX) * VDD * 1e3



def link_sf(p, sens, margin=ADR_MARGIN):
    f = sf_rule(p, sens, margin)
    return int(f) if f else 0


def mobile(n, rng, img, scheme, speed=10.0, road=8000.0, offset=1000.0, sf_mc=8, passes=30, sigma=SIGMA):
    """A gateway on a vehicle drives back and forth along a road; devices sit beside it. The gateway
    multicasts coded fragments at sf_mc whenever it has no unicast frame due, at its duty limit.
    Devices that hear it send their uplinks in its idle time. Exchanges and fragments that are
    interrupted by leaving the range resume on a later pass. Returns completion time per device."""
    x = rng.uniform(0, road, n); y = rng.uniform(30, offset, n); sh = rng.normal(0, sigma, n)
    msg = MSG_MM if scheme == "pufmm" else MSG
    per = MAXPL[sf_mc] - FRAG_HDR; k = math.ceil(img / per); fdur = toa(per + FRAG_HDR + MAC, sf_mc, crc=0)
    need = k + rng.geometric(0.5, n) - 1; got = np.zeros(n, int)
    stage = np.zeros(n, int)             # 0 hello/m1, 1 waiting for downlink frames, 2 m3/ack, 3 done
    if scheme == "plain": stage[:] = 3
    dl_n = {"puf": None, "pufmm": None, "kw": None, "unicast": None}
    have = {}; queue = []; nxt = np.zeros(n); done = np.full(n, np.inf); t = 0.0; seq = 0
    own = np.zeros(n, int)               # unicast: own fragments received
    period = 2 * road / speed; t_end = passes * period

    def pos(t):
        ph = (t % period) / period
        return road * (2 * ph if ph < 0.5 else 2 - 2 * ph)

    def power(t, p_tx):
        d = np.hypot(np.hypot(x - pos(t), y), 1.0)
        return p_tx - (PL1 + 10 * GAMMA * np.log10(d) + sh)

    while t < t_end and not np.all(np.isfinite(done)):
        dn = power(t, P_GW)
        # gateway: a unicast frame for a device that is currently reachable, else a fragment
        d = 0.0
        while queue:
            i, j, fsf = queue[0]
            if link_sf(dn[i], SENS_DEV, 0) == 0: queue.pop(0); continue      # out of range: drop, re-requested later
            queue.pop(0); d = toa(fsf, link_sf(dn[i], SENS_DEV) or 12, crc=0)
            if fading_ok(rng, dn[i], SENS_DEV[link_sf(dn[i], SENS_DEV) or 12]):
                if scheme == "unicast":
                    own[i] += 1
                    if own[i] >= need[i]: done[i] = t + d; stage[i] = 3
                    elif j == 0: queue.insert(0, (i, 0, fsf))                    # finish this device first
                else:
                    have[i].discard(j)
                    if not have[i]: stage[i] = 2
            break
        if d == 0.0 and np.any(np.isfinite(done) == False):
            d = fdur; inr = np.isinf(done) & (got < need)
            got += fading_ok(rng, dn, SENS_DEV[sf_mc]) & inr
            fin = (got >= need) & (stage == 3) & np.isinf(done); done[fin] = t + d
        # devices in range use the idle time for their uplinks
        idle = d / DC_GW - d; up = power(t + d, P_DEV); acts = []
        want = (stage != 3) | ((scheme == "unicast") & np.isinf(done) & (stage == 0))
        cand = np.where(want & (up >= SENS_GW[12]) & (nxt <= t + d) & (rng.random(n) < 0.3))[0]
        for i in cand:
            usf = link_sf(up[i], SENS_GW, 6.0) or 12
            if stage[i] == 0 and scheme in ("puf", "pufmm"): f = frames(msg["m1"], usf)
            elif stage[i] == 2 and scheme in ("puf", "pufmm"): f = frames(msg["m3"], usf)
            else: f = [MAC]
            dur = sum(toa(b, usf) for b in f)
            if dur > idle: continue
            u = t + d + rng.uniform(0, idle - dur); nxt[i] = u + dur / DC_UP
            acts.append((u, u + dur, up[i] + 10 * math.log10(rng.exponential()), usf, rng.integers(0, CHANNELS), i))
        for a in acts:
            P = [b[2] for b in acts if b is not a and b[4] == a[4] and b[0] < a[1] and a[0] < b[1]]
            F = [b[3] for b in acts if b is not a and b[4] == a[4] and b[0] < a[1] and a[0] < b[1]]
            O = [min(a[1], b[1]) - max(a[0], b[0]) for b in acts if b is not a and b[4] == a[4] and b[0] < a[1] and a[0] < b[1]]
            if a[2] < SENS_GW[a[3]] or not survives(a[2], a[3], a[1] - a[0], P, F, O): continue
            i = a[5]
            if scheme == "unicast":
                if not any(q[0] == i for q in queue): queue.append((i, 0, per + FRAG_HDR + MAC))
                continue
            if stage[i] in (0, 1):
                fr = frames(msg["m2"] if scheme != "kw" else msg["key"], link_sf(dn[i], SENS_DEV) or 12)
                if stage[i] == 0: have[i] = set(range(len(fr))); stage[i] = 1
                for j in sorted(have[i]):
                    if not any(q[0] == i and q[1] == j for q in queue): queue.append((i, j, fr[min(j, len(fr) - 1)]))
            elif stage[i] == 2:
                stage[i] = 3
                if got[i] >= need[i]: done[i] = a[1]
        t += d / DC_GW if d else 1.0
    return dict(done=done, period=period, t_end=t)
