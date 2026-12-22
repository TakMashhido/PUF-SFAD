"""E19: sensitivity of the cost of device binding to the channel and cell assumptions of e17.
1000 devices, 64 KiB image; one factor varied at a time around the base setting (session-rate
margin 10 dB, shadowing sigma 4 dB, cell radius 5 km). Ten placements per setting, shared by all
schemes, so the overhead of each scheme over key wrapping is a paired difference per placement."""
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy import stats
from common import save
import lorasim as L

SCHEMES = ("plain", "kw", "puf", "pufmm"); SEEDS = range(10)
SETTINGS = {"base": dict(), "margin 5 dB": dict(margin=5.0), "margin 15 dB": dict(margin=15.0),
            "sigma 0 dB": dict(sigma=0.0), "sigma 8 dB": dict(sigma=8.0),
            "radius 3 km": dict(radius=3000.0), "radius 7 km": dict(radius=7000.0)}

def run(args):
    name, scheme, seed = args; p = dict(radius=5000.0, sigma=L.SIGMA, margin=L.ADR_MARGIN) | SETTINGS[name]
    c = L.Cell(1000, p["radius"], np.random.default_rng(seed), sigma=p["sigma"], margin=p["margin"])
    r = L.distribute(c, np.random.default_rng(10_000 + seed), 65536, scheme)
    d = r["done"][c.covered]; fin = np.isfinite(d)
    return dict(setting=name, scheme=scheme, seed=seed, fleet_h=float(np.max(d[fin]) / 3600), completed=float(fin.mean()),
                covered=float(c.covered.mean()), energy_j=float(np.nanmean(r["energy"][c.covered]) / 1e3),
                sf_dn=[int(np.sum(c.sf_dn[c.covered] == f)) for f in L.SF])

def ci(x):
    x = np.asarray(x); h = stats.t.ppf(.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x)); return float(x.mean()), float(h)

jobs = [(n, s, k) for n in SETTINGS for s in SCHEMES for k in SEEDS]
with ProcessPoolExecutor(max_workers=6) as ex:
    rows = list(ex.map(run, jobs))
agg = []
for n in SETTINGS:
    get = lambda s: {r["seed"]: r for r in rows if r["setting"] == n and r["scheme"] == s}
    kw = get("kw"); out = dict(setting=n, kw_h=ci([kw[k]["fleet_h"] for k in SEEDS]), covered=float(np.mean([kw[k]["covered"] for k in SEEDS])))
    for s in ("plain", "puf", "pufmm"):
        g = get(s); out[s] = ci([100 * (g[k]["fleet_h"] / kw[k]["fleet_h"] - 1) for k in SEEDS])   # paired, percent
        out[s + "_energy"] = ci([100 * (g[k]["energy_j"] / kw[k]["energy_j"] - 1) for k in SEEDS])
    agg.append(out)
    print(f'{n:13s} KW {out["kw_h"][0]:6.2f}+-{out["kw_h"][1]:.2f} h  PUF {out["puf"][0]:+5.1f}+-{out["puf"][1]:.1f}%  '
          f'MM {out["pufmm"][0]:+5.1f}+-{out["pufmm"][1]:.1f}%  plain {out["plain"][0]:+5.1f}%  covered {out["covered"]:.3f}')
save("e19_netsim_sensitivity", dict(rows=rows, agg=agg))
