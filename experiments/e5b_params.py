"""E5b: entropy-aware code selection. For every BCH(255,k,t) and block count B:
  residual entropy  B * (k - (1-h)*255)            (chain rule)
  h is the SP 800-90B IID-track rate, which applies because the selected bits pass the IID
  permutation, chi-square and LRS tests; h_needed is the lowest rate that still leaves 128 bits.
  failure           1 - (1 - Pr[Bin(255,p) > t])^B
"""
import re, numpy as np
from scipy.stats import binom
from common import *
CODES = [(171,11),(163,12),(155,13),(147,14),(139,15),(131,18),(123,19),(115,21),(107,22),(99,23),(91,25),(87,26),(79,27),(71,29),(63,30),(55,31),(47,42)]
h = {}
for f in sorted(SP90B.glob("90b_noniid_*.txt")):
    h[f.stem[11:]] = float(re.search(r"H_original: ([\d.]+)", f.read_text())[1])
iid, verdict = {}, {}                       # every IID-track sample at the chosen stride
files = sorted(SP90B.glob("90b_iid_edp_*.txt")) + sorted(SP90B.glob(f"90b_rep_*_L{LAG}*.txt"))
for f in files:
    x = f.read_text(); iid[f.stem] = float(re.search(r"H_original: ([\d.]+)", x)[1])
    verdict[f.stem] = x.count("** Passed") == 3
rate, rate_non = min(iid.values()), min(v for k, v in h.items() if k.startswith("edp"))
M = json.loads((RESULTS / "e5_model.json").read_text())
p_mean, p_worst = M["measured"]["E5"]["ber_mean"], M["measured"]["E5"]["ber_worst_device_readout"]
p_75 = M["sweep"][1]["E5"]["ber_mean"]; p_75w = M["sweep"][1]["E5"]["ber_worst"]; p_10 = M["sweep"][2]["E5"]["ber_mean"]
fail = lambda B, t, p: -np.expm1(B * np.log1p(-binom.sf(t, 255, p)))
rows = []
for k, t in CODES:
    per = k - (1 - rate) * 255
    if per <= 0: continue
    B = int(np.ceil(128 / per)) + (k == 47)      # one spare block for the selected code
    rows.append(dict(k=k, t=t, blocks=B, bits=255 * B, residual_iid=B * per, residual_noniid=max(0, B * (k - (1 - rate_non) * 255)),
                     h_needed=1 - (k - 128 / B) / 255,
                     cells_typical=255 * B / M["measured"]["E5"]["yield_mean"],
                     fail_mean=fail(B, t, p_mean), fail_worst=fail(B, t, p_worst), fail_raw7_5=fail(B, t, p_75),
                     fail_raw7_5_worst=fail(B, t, p_75w), fail_raw10=fail(B, t, p_10)))
# claimed configuration of the original manuscript, for the reviewers' question
orig = dict(code="BCH(255,63)", t=30, t_over_n=30 / 255, single_block_entropy_cap=63,
            fail_at_10_02=fail(1, 30, .1002), fail_at_16_67=fail(1, 30, .1667), fail_at_21_5=fail(1, 30, .215))
save("e5b_params", dict(h_noniid=h, h_iid=iid, iid_verdicts=verdict, iid_passed=sum(verdict.values()), iid_samples=len(verdict), rate_iid=rate, rate_noniid=rate_non, p=dict(mean=p_mean, worst=p_worst, raw7_5=p_75, raw7_5_worst=p_75w, raw10=p_10), codes=rows, original=orig))
