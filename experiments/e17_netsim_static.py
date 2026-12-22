"""E17: firmware distribution in a single-gateway LoRaWAN cell (lorasim.py, cross-checked against
ns-3 in e16). Schemes: signed plaintext multicast (no confidentiality, lower bound), SUIT key wrap
(provisioned device key), PUF-SFAD, PUF-SFAD with manifest multicast, and per-device encrypted
images (the PUF-bound designs of the related work). Three sweeps: fleet size, image size and the
background traffic load. Each point is the mean over independent placements (10 seeds, 5 at 10000
devices); every scheme sees the same placements, so differences between schemes are paired."""
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from common import save
import lorasim as L

SCHEMES = ("plain", "kw", "puf", "pufmm", "unicast")
RADIUS = 5000.0

def run(args):
    sweep, n, img, bg, scheme, seed = args
    c = L.Cell(n, RADIUS, np.random.default_rng(seed), bg_period=bg)
    rng = np.random.default_rng(10_000 + seed)
    r = L.unicast_images(c, rng, img) if scheme == "unicast" else L.distribute(c, rng, img, scheme)
    cv = c.covered; d = r["done"][cv]; fin = np.isfinite(d)
    return dict(sweep=sweep, n=n, img=img, bg=bg, scheme=scheme, seed=seed, covered=float(cv.mean()),
                completed=float(fin.mean()), fleet_h=float(np.max(d[fin]) / 3600) if fin.any() else None,
                p50_h=float(np.median(d[fin]) / 3600), p95_h=float(np.percentile(d[fin], 95) / 3600),
                energy_j=float(np.nanmean(r["energy"][cv]) / 1e3), energy_p95_j=float(np.nanpercentile(r["energy"][cv], 95) / 1e3),
                gw_air_s=float(r["air"]), tx_s=float(np.nanmean(r["ttx"][cv])) if "ttx" in r else 0.0,
                sf_up=[int(np.sum(c.sf_up[cv] == f)) for f in L.SF], sf_dn=[int(np.sum(c.sf_dn[cv] == f)) for f in L.SF])

jobs = []
for n in (100, 300, 1000, 3000, 10000):
    for sc in SCHEMES:
        for seed in range(5 if n == 10000 else 10): jobs.append(("size", n, 65536, 600.0, sc, seed))
for img in (16384, 262144):
    for sc in SCHEMES:
        for seed in range(10): jobs.append(("image", 1000, img, 600.0, sc, seed))
for bg in (60.0, 3600.0):
    for sc in SCHEMES:
        for seed in range(10): jobs.append(("load", 1000, 65536, bg, sc, seed))
jobs.sort(key=lambda j: -j[1])                       # largest first for load balance
with ProcessPoolExecutor(max_workers=6) as ex:
    rows = list(ex.map(run, jobs))
summary = {}
for r in rows:
    key = f'{r["sweep"]}|{r["n"]}|{r["img"]}|{int(r["bg"])}|{r["scheme"]}'
    summary.setdefault(key, []).append(r)
agg = []
for key, rs in summary.items():
    sweep, n, img, bg, sc = key.split("|")
    f = lambda k: [x[k] for x in rs if x[k] is not None]
    agg.append(dict(sweep=sweep, n=int(n), img=int(img), bg=int(bg), scheme=sc, runs=len(rs),
                    **{k: float(np.mean(f(k))) for k in ("fleet_h", "p50_h", "p95_h", "energy_j", "energy_p95_j", "gw_air_s", "tx_s", "completed", "covered")},
                    fleet_h_sd=float(np.std(f("fleet_h"))), energy_j_sd=float(np.std(f("energy_j")))))
for a in sorted(agg, key=lambda a: (a["sweep"], a["n"], a["img"], a["bg"], a["scheme"])):
    print(f'{a["sweep"]:5s} n={a["n"]:5d} img={a["img"]:6d} bg={a["bg"]:4d} {a["scheme"]:7s} fleet {a["fleet_h"]:9.2f} h  p95 {a["p95_h"]:9.2f} h  E {a["energy_j"]:8.1f} J  done {a["completed"]:.4f}')
save("e17_netsim_static", dict(radius=RADIUS, rows=rows, agg=agg))
