"""E16: cross-check of the uplink model in lorasim.py against the ns-3 lorawan module (v0.4.0 on
ns-3.49). Same cell (5 km disc, one gateway), same traffic (20-byte uplink every 600 s, 2 periods),
same channel, with and without log-normal shadowing. Reports delivery ratio and SF mix from both."""
import os, subprocess, numpy as np
from concurrent.futures import ThreadPoolExecutor
from common import save, RESULTS
import lorasim as L

TOOLS = os.environ.get("PUFSFAD_TOOLS", os.path.expanduser("~/.local/share/pufsfad-tools"))
NS3 = os.path.join(TOOLS, "ns3/ns-3/build/scratch/ns3.49-pufsfad-uplink-optimized")   # built by scripts/setup_ns3.sh
LIB = os.path.dirname(NS3).replace("scratch", "lib")
SIZES, SEEDS = (100, 500, 1000, 2000, 5000, 10000), (1, 2, 3)

CACHE = RESULTS / "ns3_runs"; CACHE.mkdir(parents=True, exist_ok=True)

def ns3(n, seed, shadow):
    f = CACHE / f"n{n}_s{seed}_sh{int(shadow)}.txt"
    for _ in range(2):                                   # one retry if a run returns nothing
        if f.exists() and len(f.read_text().split()) >= 12: break
        r = subprocess.run([NS3, f"--nDevices={n}", "--sim=1200", f"--seed={seed}", f"--shadowing={int(shadow)}"],
                           capture_output=True, text=True, env=dict(os.environ, LD_LIBRARY_PATH=LIB), timeout=1800)
        f.write_text(r.stdout)
        if len(r.stdout.split()) < 12: print("ns-3 run failed", n, seed, shadow, r.returncode, r.stderr[-300:], flush=True)
    v = [float(x) for x in f.read_text().split()]
    return dict(n=n, seed=seed, shadowing=shadow, sent=v[4], received=v[5], sf=[int(x) for x in v[6:12]])

# ns-3's correlated shadowing exceeds the 16 GB of the test machine at 10000 devices, so the
# shadowed comparison stops at 5000 devices.
jobs = [(n, s, sh) for sh in (False, True) for n in SIZES for s in SEEDS if not (sh and n > 5000)]
with ThreadPoolExecutor(max_workers=6) as ex:
    ref = list(ex.map(lambda a: ns3(*a), jobs))
ours = []
for n, s, sh in jobs:
    r = L.validate_uplink(n, 5000, np.random.default_rng(1000 + s), sim=1200, sigma=L.SIGMA if sh else 0.0)
    ours.append(dict(n=n, seed=s, shadowing=sh, **r))
rows = []
for sh in (False, True):
    for n in SIZES:
        if sh and n > 5000: continue
        a = [r["received"] / r["sent"] for r in ref if r["n"] == n and r["shadowing"] == sh]
        b = [r["received"] / r["sent"] for r in ours if r["n"] == n and r["shadowing"] == sh]
        rows.append(dict(n=n, shadowing=sh, ns3=float(np.mean(a)), ns3_sd=float(np.std(a)), ours=float(np.mean(b)), ours_sd=float(np.std(b))))
        print(f"shadow={sh:d} n={n:6d}  ns-3 {np.mean(a):.4f}  lorasim {np.mean(b):.4f}")
err = [abs(r["ns3"] - r["ours"]) for r in rows]
print("max abs PDR difference", max(err))
save("e16_ns3_check", dict(rows=rows, ns3=ref, ours=ours, max_abs_diff=max(err)))
