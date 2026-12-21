"""E14: industrial distribution at fleet scale. LoRaWAN airtime follows the Semtech SX127x
time-on-air formula (AN1200.13); EU868 1% duty cycle. Compared: per-device encrypted images
(earlier design, unicast to every device) versus one multicast image plus a per-device handshake."""
import math, numpy as np
from common import *
def toa(pl, sf, bw=125e3, cr=1, preamble=8, crc=1, ih=0):
    de = 1 if (sf >= 11 and bw == 125e3) else 0; ts = 2 ** sf / bw
    n = 8 + max(math.ceil((8 * pl - 4 * sf + 28 + 16 * crc - 20 * ih) / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preamble + 4.25) * ts + n * ts
DR = {"DR5 (SF7)": (7, 242), "DR3 (SF9)": (9, 115), "DR0 (SF12)": (12, 51)}   # EU868 max application payload
MAC = 13; FRAG_HDR = 3                                       # LoRaWAN MAC overhead, fragmentation header
def transfer(nbytes, sf, maxpl):
    per = maxpl - FRAG_HDR; frames = math.ceil(nbytes / per)
    return frames, frames * toa(per + FRAG_HDR + MAC, sf)
out = dict(rows=[])
for img in (65536, 262144):
    for name, (sf, mp) in DR.items():
        fr, air = transfer(img + img // 4096 * 16, sf, mp)
        hs = sum(toa(min(x, mp) + MAC, sf) * math.ceil(x / mp) for x in (72, 196, 24))
        for n in (1, 100, 1000, 10000):
            old = n * air; new = air + n * hs
            out["rows"].append(dict(image=img, dr=name, devices=n, frames_per_image=fr, image_airtime_s=air, handshake_airtime_s=hs,
                                    unicast_airtime_h=old / 3600, multicast_airtime_h=new / 3600, gain=old / new,
                                    unicast_dutycycle_days=old / .01 / 86400, multicast_dutycycle_days=new / .01 / 86400))
save("e14_fleet", out)
