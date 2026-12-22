"""E18: a vehicle-mounted gateway drives back and forth along an 8 km road with devices up to 1 km
beside it (lorasim.mobile). Image 32 KiB, multicast at SF8. Fraction of devices updated against
the number of passes, for three vehicle speeds."""
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from common import save
import lorasim as L

SCHEMES = ("plain", "kw", "puf", "pufmm", "unicast"); N, IMG, PASSES = 300, 32768, 30

def run(args):
    scheme, speed, seed = args
    r = L.mobile(N, np.random.default_rng(seed), IMG, scheme, speed=speed, passes=PASSES)
    return dict(scheme=scheme, speed=speed, seed=seed, passes=(r["done"] / r["period"]).tolist())

jobs = [(sc, v, s) for sc in SCHEMES for v in (5.0, 10.0, 20.0) for s in range(5)]
jobs.sort(key=lambda j: j[0] != "unicast")
with ProcessPoolExecutor(max_workers=6) as ex:
    rows = list(ex.map(run, jobs))
grid = np.linspace(0, PASSES, 301); agg = []
for sc in SCHEMES:
    for v in (5.0, 10.0, 20.0):
        P = np.array([r["passes"] for r in rows if r["scheme"] == sc and r["speed"] == v])
        frac = [(P <= g).mean() for g in grid]
        fin = P[np.isfinite(P)]
        agg.append(dict(scheme=sc, speed=v, frac=frac, done=float(np.isfinite(P).mean()),
                        p50=float(np.median(fin)) if fin.size else None, p95=float(np.percentile(fin, 95)) if fin.size else None))
        print(f"{sc:7s} v={v:4.0f} m/s  updated {np.isfinite(P).mean():.3f}  p50 {agg[-1]['p50']}  p95 {agg[-1]['p95']} passes")
save("e18_netsim_mobile", dict(n=N, img=IMG, passes=PASSES, road=8000, offset=1000, grid=grid.tolist(), agg=agg, rows=rows))
