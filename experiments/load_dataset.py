"""Convert the public STM32L152RE SRAM readouts (Zenodo 7529513) to a packed array.

Output: data/sram.npz with
  bits  uint8 [device, readout, byte]   packed SRAM power-up state (big-endian bits)
  uid   device identifiers, t  acquisition dates, addr  block addresses
"""
import numpy as np, pandas as pd
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"

def main():
    d = pd.read_csv(DATA / "crps.csv")
    uid = np.array(sorted(d.uid.unique()))
    addr = np.array(sorted(d.address.unique(), key=lambda a: int(a, 16)))
    ui = {u: i for i, u in enumerate(uid)}
    ai = {a: i for i, a in enumerate(addr)}
    d = d.sort_values(["uid", "address", "created_at"], kind="stable")
    d["rep"] = d.groupby(["uid", "address"]).cumcount()
    n_rep = int(d.rep.max()) + 1
    out = np.zeros((len(uid), n_rep, len(addr), 512), np.uint8)
    seen = np.zeros((len(uid), n_rep, len(addr)), bool)
    for u, a, r, s in zip(d.uid, d.address, d.rep, d["data"]):
        out[ui[u], r, ai[a]] = np.fromstring(s, dtype=np.uint8, sep=",")
        seen[ui[u], r, ai[a]] = True
    assert seen.all(), f"missing blocks: {(~seen).sum()}"
    np.savez(DATA / "sram.npz", bits=out.reshape(len(uid), n_rep, -1), uid=uid,
             addr=addr, t=np.array(sorted(d.created_at.unique())))
    print(out.shape)

if __name__ == "__main__":
    main()
