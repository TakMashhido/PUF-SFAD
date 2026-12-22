"""Network-simulation figures, macros and table for the TMC manuscript (e16, e17, e18)."""
import matplotlib; matplotlib.use("pdf")
import matplotlib.pyplot as plt, numpy as np
from scipy import stats
from common import *
import lorasim as L

P_FRAME = float(np.exp(-10 ** -1))   # Rayleigh frame success at the 10 dB session-rate margin

def dl_air(scheme, sf):
    """Airtime of the per-device downlink of a scheme at session rate sf (s)."""
    b = {"kw": L.MSG["key"], "puf": L.MSG["m2"], "pufmm": L.MSG_MM["m2"]}.get(scheme, 0)
    return sum(L.toa(f, sf, crc=0) for f in L.frames(b, sf)) if b else 0.0

def model_dt(scheme, sf_counts):
    """First-order model: extra fleet time over plaintext multicast = per-device downlink airtime,
    stretched by the gateway duty cycle and by retransmissions of lost frames (h)."""
    return sum(n * dl_air(scheme, f) for f, n in zip(L.SF, sf_counts)) / L.DC_GW / P_FRAME / 3600

def ci95(x):
    x = np.asarray(x, float); return float(x.mean()), float(stats.t.ppf(.975, x.size - 1) * x.std(ddof=1) / np.sqrt(x.size))
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 8.5, "axes.labelsize": 8.5,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": .7, "pdf.fonttype": 42, "legend.frameon": False, "figure.constrained_layout.use": True})
BL, OR, GR, PU, GY, RD = "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#6B6B6B", "#B2182B"
R = lambda n: json.loads((RESULTS / f"{n}.json").read_text())
def out(fig, n): fig.savefig(FIGS / f"{n}.pdf"); plt.close(fig)
STY = {"unicast": (RD, "s", "-", "per-device images"), "plain": (GY, "o", ":", "plaintext multicast"),
       "kw": (PU, "D", "--", "SUIT key wrap"), "puf": (OR, "^", "-", "PUF-SFAD"), "pufmm": (BL, "v", "-", "PUF-SFAD-MM")}
ORDER = ("unicast", "puf", "pufmm", "kw", "plain")
mac = {}

# --- e16: cross-check against ns-3
if not (RESULTS / "e16_ns3_check.json").exists():
    print("e16 not yet available"); mac["NsMaxDiff"] = "??"; mac["NsPdrTen"] = "??"
else:
  c = R("e16_ns3_check"); fig, ax = plt.subplots(figsize=(3.45, 2.15))
  for sh, col, lab in ((False, BL, "no shadowing"), (True, OR, "shadowing $\\sigma$ = 4 dB")):
      rr = sorted([r for r in c["rows"] if r["shadowing"] == sh], key=lambda r: r["n"]); n = [r["n"] for r in rr]
      ax.errorbar(n, [r["ns3"] for r in rr], yerr=[r["ns3_sd"] for r in rr], fmt="o", color=col, ms=4, mfc="white", capsize=2, lw=.9, label=f"ns-3, {lab}")
      ax.plot(n, [r["ours"] for r in rr], color=col, lw=1.2, label=f"this simulator, {lab}")
  ax.set_xscale("log"); ax.set(xlabel="Devices in the cell", ylabel="Uplink delivery ratio", ylim=(.5, 1.02))
  ax.legend(loc="lower left"); out(fig, "f_ns3")
  mac["NsMaxDiff"] = f'{100 * c["max_abs_diff"]:.1f}'
  mac["NsPdrTen"] = f'{100 * [r for r in c["rows"] if r["n"] == 10000 and not r["shadowing"]][0]["ns3"]:.1f}\\%'

# --- e17: static cell
s = R("e17_netsim_static")["agg"]
def get(sw, sc, key, n=None, img=65536, bg=600):
    return [a for a in s if a["sweep"] == sw and a["scheme"] == sc and a["img"] == img and a["bg"] == bg and (n is None or a["n"] == n)]
rows17 = R("e17_netsim_static")["rows"]
def paired(sw, n, sc, img=65536, bg=600.0, key="fleet_h"):
    base = {r["seed"]: r for r in rows17 if r["sweep"] == sw and r["n"] == n and r["img"] == img and r["bg"] == bg and r["scheme"] == "kw"}
    oth = {r["seed"]: r for r in rows17 if r["sweep"] == sw and r["n"] == n and r["img"] == img and r["bg"] == bg and r["scheme"] == sc}
    return ci95([100 * (oth[k][key] / base[k][key] - 1) for k in sorted(base)])
fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.3), width_ratios=[1.05, 1, 1])
ns = sorted({r["n"] for r in rows17 if r["sweep"] == "size"})
for sc in ORDER:
    col, mk, ls, lab = STY[sc]; rr = sorted(get("size", sc, None), key=lambda a: a["n"]); n = [a["n"] for a in rr]
    ax[0].errorbar(n, [a["fleet_h"] for a in rr], yerr=[a["fleet_h_sd"] for a in rr], color=col, marker=mk, ls=ls, ms=3.4, lw=1.2, capsize=1.5, label=lab)
    ax[2].errorbar(n, [a["energy_j"] for a in rr], yerr=[a["energy_j_sd"] for a in rr], color=col, marker=mk, ls=ls, ms=3.4, lw=1.2, capsize=1.5)
for sc in ("kw", "puf", "pufmm"):
    col, mk, ls, lab = STY[sc]; sim, err, mod = [], [], []
    for n in ns:
        pl = {r["seed"]: r["fleet_h"] for r in rows17 if r["sweep"] == "size" and r["n"] == n and r["scheme"] == "plain"}
        rr = [r for r in rows17 if r["sweep"] == "size" and r["n"] == n and r["scheme"] == sc]
        m_, h_ = ci95([r["fleet_h"] - pl[r["seed"]] for r in rr]); sim.append(m_); err.append(h_)
        mod.append(np.mean([model_dt(sc, r["sf_dn"]) for r in rr]))
    ax[1].errorbar(ns, sim, yerr=err, color=col, marker=mk, ls="none", ms=3.6, capsize=1.5, lw=1)
    ax[1].plot(ns, mod, color=col, ls=(0, (1, 1.4)), lw=1.6)
ax[1].plot([], [], color="k", marker="o", ls="none", ms=3.4, label="simulation, 95% CI"); ax[1].plot([], [], color="k", ls=(0, (1, 1.4)), lw=1.6, label="first-order model")
ax[0].set(xscale="log", yscale="log", xlabel="Devices in the cell", ylabel="Time to update the fleet (h)"); ax[0].set_title("(a) Fleet completion time", fontsize=8.5)
ax[1].set(xscale="log", yscale="log", xlabel="Devices in the cell", ylabel="Extra time over plaintext (h)"); ax[1].set_title("(b) Cost of the exchange", fontsize=8.5)
ax[2].set(xscale="log", xlabel="Devices in the cell", ylabel="Radio energy per device (J)"); ax[2].set_title("(c) Device radio energy", fontsize=8.5)
ax[0].legend(loc="upper left", ncol=1, fontsize=6.6); ax[1].legend(loc="upper left", fontsize=6.6); out(fig, "f_netscale")
for n in (1000, 10000):
    v = {sc: get("size", sc, None, n)[0] for sc in STY}; tag = "K" if n == 1000 else "TK"
    for sc in STY: mac[f"Sc{tag}{sc.capitalize()}"] = f'{v[sc]["fleet_h"]:.1f}'
    for sc in STY: mac[f"En{tag}{sc.capitalize()}"] = f'{v[sc]["energy_j"]:.0f}'
    mac[f"Sc{tag}OverKw"] = f'{100 * (v["puf"]["fleet_h"] / v["kw"]["fleet_h"] - 1):.0f}\\%'
    mac[f"Sc{tag}MmOverKw"] = f'{100 * (v["pufmm"]["fleet_h"] / v["kw"]["fleet_h"] - 1):.0f}\\%'
    mac[f"Sc{tag}GainUni"] = f'{v["unicast"]["fleet_h"] / v["pufmm"]["fleet_h"]:.0f}'
    mac[f"Sc{tag}UniDays"] = f'{v["unicast"]["fleet_h"] / 24:.0f}'
for n, tag in ((100, "H"), (1000, "K"), (10000, "TK")):
    for sc, nm in (("puf", "Puf"), ("pufmm", "Mm")):
        m_, h_ = paired("size", n, sc); mac[f"Ci{tag}{nm}"] = f"{m_:.1f}\\,\\%\\,$\\pm$\\,{h_:.1f}"
mac["SeedsSmall"] = str(len({r["seed"] for r in rows17 if r["sweep"] == "size" and r["n"] == 1000})); mac["SeedsLarge"] = str(len({r["seed"] for r in rows17 if r["sweep"] == "size" and r["n"] == 10000}))
v100 = {sc: get("size", sc, None, 100)[0] for sc in STY}
mac["ScHOverKw"] = f'{100 * (v100["puf"]["fleet_h"] / v100["kw"]["fleet_h"] - 1):.1f}\\%'
cov = get("size", "puf", None, 1000)[0]["covered"]; mac["ScCovered"] = f"{100 * cov:.1f}\\%"
# table: image size and background load at 1000 devices
rows = []
for lab, sw, img, bg in (("16 KiB image", "image", 16384, 600), ("64 KiB image", "size", 65536, 600), ("256 KiB image", "image", 262144, 600),
                         ("load: uplink every 60 s", "load", 65536, 60), ("load: uplink every 1 h", "load", 65536, 3600)):
    v = {sc: [a for a in s if a["sweep"] == sw and a["scheme"] == sc and a["img"] == img and a["bg"] == bg and a["n"] == 1000][0] for sc in STY}
    rows.append(f'{lab} & {v["unicast"]["fleet_h"]:.0f} & {v["kw"]["fleet_h"]:.1f} & {v["puf"]["fleet_h"]:.1f} & {v["pufmm"]["fleet_h"]:.1f} & '
                f'{100 * (v["pufmm"]["fleet_h"] / v["kw"]["fleet_h"] - 1):+.0f}\\% & {v["kw"]["energy_j"]:.0f} & {v["pufmm"]["energy_j"]:.0f} \\\\')
(RESULTS / "tab_netsim.tex").write_text("% generated by experiments/make_netfigures.py\n" + "\n".join(rows) + "\n")

# --- e18: mobile gateway
m = R("e18_netsim_mobile"); g = np.array(m["grid"]); fig, ax = plt.subplots(1, 2, figsize=(7.16, 2.2), width_ratios=[1.25, 1])
for sc in ORDER:
    col, mk, ls, lab = STY[sc]; a = [x for x in m["agg"] if x["scheme"] == sc and x["speed"] == 10.0][0]
    ax[0].plot(g, a["frac"], color=col, ls=ls, lw=1.3, label=lab)
ax[0].set(xlabel="Passes of the gateway vehicle (10 m/s)", ylabel="Fraction of devices updated", xlim=(0, 6), ylim=(0, 1.02))
ax[0].set_title("(a) Progress over passes", fontsize=8.5); ax[0].legend(loc="center right")
w = .17; sp = (5.0, 10.0, 20.0); xs = np.arange(3) * 1.3
for k, sc in enumerate(("plain", "kw", "pufmm", "puf", "unicast")):
    col, mk, ls, lab = STY[sc]; aa = [[x for x in m["agg"] if x["scheme"] == sc and x["speed"] == v][0] for v in sp]
    val = [a["p50"] if a["done"] >= .5 else np.nan for a in aa]
    ax[1].bar(xs + (k - 2) * w, [0 if np.isnan(x) else x for x in val], w, color=col, label=lab)
    if sc == "unicast":
        for j, a in enumerate(aa): ax[1].text(xs[j] + 2 * w, .08, f"{100 * a['done']:.0f}%", fontsize=6.5, ha="center", va="bottom", color=RD)
ax[1].set_xticks(xs, [f"{v:.0f} m/s" for v in sp]); ax[1].set(ylabel="Median passes to update", ylim=(0, 4.2))
ax[1].text(xs[0] - 2.5 * w, 3.95, f"red: devices updated by per-device images within {m['passes']} passes", fontsize=6.5, color=RD, va="top"); ax[1].set_title("(b) Effect of vehicle speed", fontsize=8.5)
out(fig, "f_mobile")
for sc in STY:
    for v in (5.0, 10.0, 20.0):
        a = [x for x in m["agg"] if x["scheme"] == sc and x["speed"] == v][0]; t = {5.0: "Five", 10.0: "Ten", 20.0: "Twenty"}[v]
        mac[f"Mo{sc.capitalize()}{t}"] = f'{a["p50"]:.2f}' if a["p50"] is not None and a["done"] >= .5 else "--"
        mac[f"Mo{sc.capitalize()}{t}Done"] = f'{100 * a["done"]:.0f}\\%'
se = R("e19_netsim_sensitivity"); srows = []; expl = {"puf": [], "pufmm": [], "kw": []}
LAB = {"base": "base", "margin 5 dB": "session margin 5 dB", "margin 15 dB": "session margin 15 dB",
       "sigma 0 dB": "no shadowing", "sigma 8 dB": "shadowing $\\sigma$ 8 dB", "radius 3 km": "cell radius 3 km", "radius 7 km": "cell radius 7 km"}
for a in se["agg"]:
    st = a["setting"]; RR = {sc: {r["seed"]: r for r in se["rows"] if r["setting"] == st and r["scheme"] == sc} for sc in ("plain", "kw", "puf", "pufmm")}
    sim = {sc: np.mean([RR[sc][k]["fleet_h"] - RR["plain"][k]["fleet_h"] for k in RR["kw"]]) for sc in ("kw", "puf", "pufmm")}
    mod = {sc: np.mean([model_dt(sc, RR[sc][k]["sf_dn"]) for k in RR["kw"]]) for sc in ("kw", "puf", "pufmm")}
    for sc in expl: expl[sc].append(mod[sc] / sim[sc])
    srows.append(f'{LAB[st]} & {a["kw_h"][0]:.1f} & {a["puf"][0]:+.1f}\\,$\\pm$\\,{a["puf"][1]:.1f} & {a["pufmm"][0]:+.1f}\\,$\\pm$\\,{a["pufmm"][1]:.1f} & '
                 f'{sim["puf"]:.2f} & {mod["puf"]:.2f} & {sim["pufmm"]:.2f} & {mod["pufmm"]:.2f} \\\\')
    if st == "base":
        mac["ExpPufBase"] = f'{100 * mod["puf"] / sim["puf"]:.0f}\\%'; mac["ExpMmBase"] = f'{100 * mod["pufmm"] / sim["pufmm"]:.0f}\\%'; mac["ExpKwBase"] = f'{100 * mod["kw"] / sim["kw"]:.0f}\\%'
        mac["SeBaseKw"] = f'{a["kw_h"][0]:.1f}'; mac["SeBasePuf"] = f'{a["puf"][0]:.1f}\\%'; mac["SeBaseMm"] = f'{a["pufmm"][0]:.1f}\\%'
(RESULTS / "tab_sens.tex").write_text("% generated by experiments/make_netfigures.py\n" + "\n".join(srows) + "\n")
mac["ExpPufMin"] = f'{100 * min(expl["puf"]):.0f}\\%'; mac["ExpPufMax"] = f'{100 * max(expl["puf"]):.0f}\\%'
mac["ExpMmMin"] = f'{100 * min(expl["pufmm"]):.0f}\\%'; mac["ExpKwMin"] = f'{100 * min(expl["kw"]):.0f}\\%'; mac["ExpKwMax"] = f'{100 * max(expl["kw"]):.0f}\\%'
mac["SeRelMin"] = f'{min(a["pufmm"][0] for a in se["agg"]):.1f}\\%'; mac["SeRelMax"] = f'{max(a["pufmm"][0] for a in se["agg"]):.1f}\\%'
mac["PFrame"] = f"{P_FRAME:.3f}"
(RESULTS / "netnumbers.tex").write_text("% generated by experiments/make_netfigures.py; do not edit\n" + "".join(f"\\newcommand{{\\{a}}}{{{b}\\xspace}}\n" for a, b in mac.items()))
print("\n".join(f"{a} = {b}" for a, b in mac.items()))
