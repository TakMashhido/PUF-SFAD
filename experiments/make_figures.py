"""All data figures, drawn at final IEEE column width (3.45 in) with text >= 7.5 pt."""
import matplotlib; matplotlib.use("pdf")
import matplotlib.pyplot as plt, numpy as np
from scipy.stats import binom, norm
from common import *
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 8.5, "axes.labelsize": 8.5,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.5, "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": .7, "pdf.fonttype": 42, "legend.frameon": False, "figure.constrained_layout.use": True})
BL, OR, GR, PU, GY = "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#6B6B6B"
R = lambda n: json.loads((RESULTS / f"{n}.json").read_text())
def out(fig, n): fig.savefig(FIGS / f"{n}.pdf"); plt.close(fig)
z, e3 = np.load(RESULTS / "e1_arrays.npz"), np.load(RESULTS / "e3_arrays.npz")

b0 = np.unpackbits(np.load(DATA / "sram.npz")["bits"][0, 0, FIRST:FIRST + 2048]).reshape(128, 128)
fig, ax = plt.subplots(1, 2, figsize=(3.45, 1.95), width_ratios=[1, 1.25])
ax[0].imshow(b0, cmap="gray_r", interpolation="nearest"); ax[0].set(xlabel="Cell (mod 128)", ylabel="Row", xticks=[0, 64, 127], yticks=[0, 64, 127]); ax[0].set_title("(a) Power-up state", fontsize=8.5)
ph = z["phase"]; m = ph.mean(0); ax[1].fill_between(range(64), np.quantile(ph, .1, 0), np.quantile(ph, .9, 0), color=BL, alpha=.2, lw=0, label="10–90% of boards")
ax[1].plot(m, color=BL, lw=1.4, label="mean, 84 boards"); ax[1].axhline(.5, color=GY, ls=":", lw=.9)
ax[1].set(xlabel="Cell address (mod 64)", ylabel="Fraction of ones", ylim=(0, 1.32), xticks=[0, 16, 32, 48, 63], yticks=[0, .5, 1]); ax[1].legend(loc="upper right"); ax[1].set_title("(b) Bias by position", fontsize=8.5); out(fig, "f_silicon")

fig, ax = plt.subplots(figsize=(3.45, 1.9)); bins = np.linspace(0, .56, 85)
ax.hist(z["intra"].ravel(), bins, color=GR, label="within a board (raw)", density=True); ax.hist(z["inter"], bins, color=OR, alpha=.75, label="between boards (raw)", density=True)
ax.hist(z["e_inter"], bins, color=BL, alpha=.8, label="between boards (selected)", density=True)
ax.set_yscale("log"); ax.set(xlabel="Fractional Hamming distance", ylabel="Density (log scale)", ylim=(.05, 900)); ax.legend(loc="upper left", ncol=1); out(fig, "f_hd")

fig, ax = plt.subplots(1, 2, figsize=(3.45, 1.75), sharey=True)
for a, d, t in ((ax[0], z["raw_acf"], "(a) Raw cells"), (ax[1], z["edp_acf"], "(b) Selected bits")):
    d = d[:32, :32].copy(); d[0, 0] = np.nan; im = a.imshow(d, cmap="RdBu_r", vmin=-.4, vmax=.4, interpolation="nearest", origin="lower"); a.set_title(t, fontsize=8.5); a.set(xlabel="Column lag", xticks=[0, 16, 31], yticks=[0, 16, 31])
ax[0].set_ylabel("Row lag"); fig.colorbar(im, ax=ax, label="Autocorrelation", shrink=.95); out(fig, "f_acf")

e = R("e3_helper_attack"); dev = np.abs(e3["bias"] - .5).mean(1) + .5; ok = e3["ok"] > 0
fig, ax = plt.subplots(figsize=(3.45, 1.85))
ax.scatter(dev[ok], e3["acc"][ok], s=15, marker="o", color=OR, label=f"root key recovered ({ok.sum()} boards)"); ax.scatter(dev[~ok], e3["acc"][~ok], s=17, marker="x", color=BL, lw=1, label=f"not recovered ({(~ok).sum()} boards)")
ax.set(xlabel="Mean cell bias of the board", ylabel="Code bits read\nfrom helper data", ylim=(.9, 1.005)); ax.legend(loc="lower right"); out(fig, "f_helper_attack")

r = R("e5c_reliability"); h = np.load(RESULTS / "e5c_hist.npy"); mc = r["monte_carlo"]
fig, ax = plt.subplots(1, 2, figsize=(3.45, 1.95)); k = np.arange(50)
ax[0].bar(k, np.where(h[:50] > 0, h[:50] / h.sum(), np.nan), color=GR, width=.9); ax[0].axvline(42.5, color=OR, ls="--", lw=1.1); ax[0].text(41.3, .2, "$t=42$", color=OR, ha="right", fontsize=8)
ax[0].set_yscale("log"); ax[0].set(xlabel="Errors per 255-bit word", ylabel="Fraction of words", ylim=(5e-6, .6), xticks=[0, 20, 40]); ax[0].set_title("(a) 84 boards", fontsize=8.5)
p = np.linspace(.03, .23, 200); an = -np.expm1(4 * np.log1p(-binom.sf(42, 255, p))); ax[1].plot(p * 100, an, color=GY, lw=1, label="analytic")
x = np.array([(q["p"] * 100, q["rate"], q["lo"], q["hi"]) for q in mc if q["failures"]]).T; ax[1].errorbar(x[0], x[1], yerr=[x[1] - x[2], x[3] - x[1]], fmt="o", ms=3, color=BL, lw=.9, capsize=1.5, label="simulated")
u = np.array([(q["p"] * 100, q["hi"]) for q in mc if not q["failures"]]).T; ax[1].plot(u[0], u[1], "v", ms=3.5, color=BL, mfc="none", label="0 failures (bound)")
ax[1].set_yscale("log"); ax[1].set(xlabel="Selected-bit error rate (%)", ylabel="Key failure rate", ylim=(1e-8, 3), xticks=[5, 10, 15, 20]); ax[1].set_title("(b) Waterfall", fontsize=8.5); out(fig, "f_reliability")

c = R("e7_cycles"); names = {"m0": "Cortex-M0+", "m3": "Cortex-M3", "m4": "Cortex-M4"}; U, Bs = c["update"], c["base"]
parts = {}
for q in names:
    fe, ec = Bs[q]["fe_masked"], Bs[q]["ecdsa_verify"]; tot = U[q]["boot"] + U[q]["m1"] + U[q]["m2"] + U[q]["image"] + U[q]["m3"]
    parts[q] = dict(fe=U[q]["boot"], ake=U[q]["m1"] + U[q]["m2"] - ec + U[q]["m3"], sig=ec, image=U[q]["image"], total=tot)
fig, ax = plt.subplots(figsize=(3.45, 1.75)); left = np.zeros(3); yy = np.arange(3)[::-1]
for key, lab, col, hat in (("image", "image decrypt + hash", BL, ""), ("ake", "key exchange", OR, "///"), ("sig", "vendor signature", GR, "..."), ("fe", "key regeneration", PU, "xxx")):
    v = np.array([parts[q][key] / 1e6 for q in names]); ax.barh(yy, v, left=left, color=col, hatch=hat, edgecolor="white", lw=.4, height=.62, label=lab); left += v
for y, q in zip(yy, names): ax.text(parts[q]["total"] / 1e6 + 2, y, f"{parts[q]['total']/1e6:.1f}", va="center", fontsize=8)
ax.set_yticks(yy, names.values()); ax.set(xlabel="Million cycles, 256 KiB image", xlim=(0, 190)); ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(.42, 1), columnspacing=1, handlelength=1.6); out(fig, "f_cost")

# comparison of schemes composed from component measurements of the same build
comp = {}
for q in names:
    x = Bs[q]; img, sha, ec, dh = x["image_gcm_hash"], x["sha256_image"], x["ecdsa_verify"], x["x25519"]
    rfe = x["fe_masked"] - 4 * x["bch_decode"]                      # masked reproduction without its four decodings (keeps one encoding per block)
    comp[q] = dict(signed_plaintext=ec + sha, suit_aeskw=ec + x["aes_kw"] + img, suit_esdh=ec + dh + x["hkdf"] + x["aes_kw"] + img,
                   nonce_hkdf=x["fe_plain"] + x["hkdf"] + img, reverse_fe=parts[q]["total"] - parts[q]["fe"] + rfe, ours=parts[q]["total"],
                   decoder=4 * x["bch_decode"], decoder_share=4 * x["bch_decode"] / parts[q]["total"], fe_share=parts[q]["fe"] / parts[q]["total"])
save("e9_comparison", dict(parts=parts, schemes=comp, ms=dict(m0=parts["m0"]["total"] / 133e3, m3=parts["m3"]["total"] / 32e3, m4=parts["m4"]["total"] / 64e3),
     energy_mJ_stm32l152_datasheet={k: v * 195e-6 / 1e6 * 3.0 * 1e3 for k, v in comp["m3"].items() if "share" not in k}))

# ============================================================ TII composite figures
W2 = 7.16                                                     # IEEE two-column text width (in)
# --- real silicon: power-up image, positional bias, Hamming distances
fig, ax = plt.subplots(1, 3, figsize=(W2, 1.95), width_ratios=[0.8, 1.1, 1.45])
ax[0].imshow(b0, cmap="gray_r", interpolation="nearest"); ax[0].set(xlabel="Cell (mod 128)", ylabel="Row", xticks=[0, 64, 127], yticks=[0, 64, 127]); ax[0].set_title("(a) One board, power-up", fontsize=8.5)
ax[1].fill_between(range(64), np.quantile(ph, .1, 0), np.quantile(ph, .9, 0), color=BL, alpha=.2, lw=0, label="10–90% of boards")
ax[1].plot(m, color=BL, lw=1.4, label="mean, 84 boards"); ax[1].axhline(.5, color=GY, ls=":", lw=.9)
ax[1].set(xlabel="Cell address (mod 64)", ylabel="Fraction of ones", ylim=(0, 1.32), xticks=[0, 16, 32, 48, 63], yticks=[0, .5, 1]); ax[1].legend(loc="upper right"); ax[1].set_title("(b) Bias by position", fontsize=8.5)
ax[2].hist(z["intra"].ravel(), bins, color=GR, label="within board (raw)", density=True); ax[2].hist(z["inter"], bins, color=OR, alpha=.75, label="between boards (raw)", density=True)
ax[2].hist(z["e_inter"], bins, color=BL, alpha=.85, label="between boards (selected)", density=True)
ax[2].set_yscale("log"); ax[2].set(xlabel="Fractional Hamming distance", ylabel="Density", ylim=(.05, 2000)); ax[2].legend(loc="upper left"); ax[2].set_title("(c) Uniqueness and noise", fontsize=8.5)
out(fig, "f_silicon3")

# --- attacks and extractor ablation
ab = R("e11_ablation")["rows"]; short = ["Raw", "Dark-bit", "Von Neumann", "Layout-blind", "EDP, E=3", "EDP, E=5", "EDP+accum."]
fig, ax = plt.subplots(1, 3, figsize=(W2, 2.05), width_ratios=[1.15, 1, 1])
ax[0].scatter(dev[ok], e3["acc"][ok], s=13, marker="o", color=OR, label=f"key recovered ({ok.sum()})"); ax[0].scatter(dev[~ok], e3["acc"][~ok], s=15, marker="x", color=BL, lw=1, label=f"not recovered ({(~ok).sum()})")
ax[0].set(xlabel="Mean cell bias of the board", ylabel="Code bits read from P", ylim=(.9, 1.005)); ax[0].legend(loc="lower right"); ax[0].set_title("(a) Attack on Rep+RS offset", fontsize=8.5)
yy = np.arange(len(ab))[::-1]; ours = [r["name"].startswith("EDP") for r in ab]
acc = np.array([r["attack_acc"] for r in ab]); accmax = np.array([r["attack_acc_max"] for r in ab])
ax[1].barh(yy, acc * 100, color=[BL if o else GY for o in ours], height=.62); ax[1].scatter(accmax * 100, yy, marker="|", s=60, color="k", lw=1, zorder=3)
ax[1].axvline(50, color=OR, ls="--", lw=1); ax[1].set_yticks(yy, short); ax[1].set(xlabel="Attacker accuracy (%)", xlim=(45, 101)); ax[1].set_title("(b) Secret-bit prediction", fontsize=8.5)
kf = np.array([max(r["key_fail_worst"], 1e-30) for r in ab])
hop = -np.log2(np.clip(accmax, 1e-12, 1)); hres = np.maximum(0, 4 * (47 - (1 - hop) * 255))     # operational: worst-board guessing success
ax[2].barh(yy, -np.log10(kf), color=[BL if o else GY for o in ours], height=.62)
for y, h, k in zip(yy, hres, kf): ax[2].text(-np.log10(k) + .4, y, "0 bits" if h == 0 else f"{h:.0f} bits", va="center", fontsize=7, color=OR if h == 0 else "k")
ax[2].set_yticks(yy, []); ax[2].set(xlabel=r"$-\log_{10}$ key failure (worst board)", xlim=(0, 24)); ax[2].set_title("(c) Reliability; residual entropy", fontsize=8.5)
out(fig, "f_ablation")

# --- lifetime accumulation and fleet telemetry
lt = R("e12_lifetime"); tel = R("e13_telemetry"); Wt = np.load(RESULTS / "e13_weights.npy")
fig, ax = plt.subplots(1, 2, figsize=(W2, 2.0), width_ratios=[1.25, 1])
mE = [x["E"] for x in lt["measured"]]; mb = [x["ber_mean"] * 100 for x in lt["measured"]]; mw = [x["ber_worst"] * 100 for x in lt["measured"]]
dE = [x["E"] for x in lt["model"]]; db = [x["ber_mean"] * 100 for x in lt["model"]]; dw = [x["ber_worst"] * 100 for x in lt["model"]]
ax[0].plot(dE, db, color=BL, lw=1, ls="--", label="model, mean"); ax[0].plot(dE, dw, color=OR, lw=1, ls="--", label="model, worst board")
ax[0].plot(mE, mb, "o", color=BL, ms=4, label="measured, mean"); ax[0].plot(mE, mw, "s", color=OR, ms=3.5, label="measured, worst")
ax[0].axvspan(5.5, 8.5, color=GR, alpha=.12, lw=0); ax[0].text(6.9, 6.2, "in-field", ha="center", fontsize=7.5, color=GR); ax[0].axvline(5, color=GY, lw=.8, ls=":"); ax[0].text(4.8, 6.2, "factory", ha="right", fontsize=7.5, color=GY)
ax[0].set_xscale("log", base=2); ax[0].set_xticks([1, 2, 4, 8, 16, 32], ["1", "2", "4", "8", "16", "32"]); ax[0].set(xlabel="Accumulated readouts E", ylabel="Selected-bit error (%)", ylim=(0, 13.5))
ax[0].legend(loc="upper right", ncol=1, handlelength=1.6); ax[0].set_title("(a) Reliability improves with field use", fontsize=8.5)
labs = [d[5:] for d in tel["dates"]]; pos = np.arange(4)
bp = ax[1].boxplot([Wt[:, j] for j in range(4)], positions=pos, widths=.5, patch_artist=True, showfliers=False, medianprops=dict(color="k", lw=1))
for k, p in enumerate(bp["boxes"]): p.set(facecolor=OR if k == 3 else BL, alpha=.35, lw=.7)
jx = np.random.default_rng(1).uniform(-.18, .18, Wt.shape)
for j in range(4): ax[1].scatter(pos[j] + jx[:, j], Wt[:, j], s=3, color="k", alpha=.45, lw=0)
ax[1].axhline(tel["t"], color=OR, ls="--", lw=1); ax[1].text(3.35, tel["t"] - 3.5, f"t = {tel['t']}", ha="right", fontsize=7.5, color=OR)
ax[1].text(3, max(Wt[:, 3]) + 2.5, f"p = {tel['tests'][-1]['p_value']:.0e}", ha="center", fontsize=7.5)
ax[1].set_xticks(pos, labs); ax[1].set(xlabel="Update epoch (2022–23)", ylabel="Corrected bits per word", ylim=(0, 46)); ax[1].set_title("(b) Fleet health telemetry", fontsize=8.5)
out(fig, "f_lifetime")

# --- fleet-scale LoRaWAN distribution
fl = R("e14_fleet")["rows"]
fig, ax = plt.subplots(figsize=(3.45, 2.4))
from matplotlib.lines import Line2D
for dr, col, mk in (("DR5 (SF7)", BL, "o"), ("DR0 (SF12)", OR, "s")):
    rr = [r for r in fl if r["image"] == 262144 and r["dr"] == dr]; n = [r["devices"] for r in rr]
    ax.plot(n, [r["unicast_dutycycle_days"] for r in rr], marker=mk, color=col, lw=1.2, ms=3.5)
    ax.plot(n, [r["multicast_dutycycle_days"] for r in rr], marker=mk, color=col, lw=1.2, ms=3.5, ls="--", mfc="white")
    ax.plot(n, [r["keywrap_dutycycle_days"] for r in rr], marker=mk, color=col, lw=.9, ms=2.5, ls=":", alpha=.75)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set(xlabel="Devices in the fleet", ylabel="Gateway airtime at 1% duty (days)")
k = dict(color="k", lw=1.1)   # line style encodes the scheme, colour and marker encode the spreading factor
hs = [Line2D([], [], ls="-", **k), Line2D([], [], ls="--", **k), Line2D([], [], ls=":", **k),
      Line2D([], [], color=BL, marker="o", ls="", ms=4), Line2D([], [], color=OR, marker="s", ls="", ms=4)]
o = [0, 3, 1, 4, 2]   # column-major fill: schemes on the first row, spreading factors on the second
fig.legend([hs[i] for i in o], [["per-device image", "PUF-SFAD", "key-wrap bound", "SF7", "SF12"][i] for i in o], loc="outside upper center",
           ncol=3, fontsize=6.8, columnspacing=1.0, handlelength=2.2, labelspacing=.3); out(fig, "f_fleet")

# --- code design space: residual entropy versus worst-board failure under stress
cs = R("e5b_params")["codes"]
fig, ax = plt.subplots(figsize=(3.45, 2.3))
for c in cs:
    chosen = c["k"] == 47
    ax.scatter(c["residual_iid"], max(c["fail_raw10"], 1e-12), s=46 if chosen else 22, marker="*" if chosen else "o",
               color=OR if chosen else BL, edgecolor="k" if chosen else "none", lw=.5, zorder=3 if chosen else 2)
    if c["k"] in (171, 131, 99, 87, 71, 63, 47):
        ax.annotate(f'({c["k"]},{c["t"]})x{c["blocks"]}', (c["residual_iid"], max(c["fail_raw10"], 1e-12)), textcoords="offset points",
                    xytext=(5, -9) if c["k"] != 47 else (6, 4), fontsize=7, color=OR if chosen else "k")
ax.axvline(128, color=GY, ls="--", lw=.9); ax.text(130, 2e-5, "128-bit floor", fontsize=7, color=GY, rotation=90, va="bottom")
ax.set_yscale("log"); ax.set(xlabel="Residual min-entropy (bits)", ylabel="Key failure, raw BER 10 %", xlim=(120, 260), ylim=(1e-5, 2))
out(fig, "f_codes")
