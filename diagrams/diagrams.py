"""Vector schematics for the paper, following the diagram-design conventions: orthogonal
connectors with r=8 elbows, opaque label masks with a 6-10 px gap, nodes on a 4 px grid,
at most two accent elements, legend as a bottom strip, and an accessible <title>/<desc>.

Each diagram is written as a self-contained HTML page (inline SVG) plus a vector PDF for LaTeX.
Skin: paper-matched tokens (the Okabe-Ito hues used by the data figures).
"""
import subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "results" / "figures"
SRC = Path(__file__).resolve().parent / "html"
PAPER, INK, MUTED, SOFT, RULE = "#ffffff", "#1f2430", "#4f5d75", "#5a6580", "rgba(31,36,48,0.14)"
ACCENT, ACCENT_TINT, LINK, LINK_TINT = "#C04F00", "rgba(213,94,0,0.07)", "#0067A3", "rgba(0,114,178,0.06)"
SANS, MONO = "'Nimbus Sans','Liberation Sans',Helvetica,Arial,sans-serif", "'Latin Modern Mono','DejaVu Sans Mono',monospace"
STORE = "rgba(31,36,48,0.04)"


class SVG:
    def __init__(s, slug, w, h, title, desc):
        s.slug, s.w, s.h, s.title, s.desc = slug, w, h, title, desc
        s.zones, s.arrows, s.labels, s.nodes, s.top = [], [], [], [], []

    def zone(s, x, y, w, h, label, dashed=False):
        dash = ' stroke-dasharray="5,4"' if dashed else ""
        lw = len(label) * 6.6 + 16
        s.zones.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="rgba(31,36,48,0.025)" stroke="{RULE}" stroke-width="1"{dash}/>'
                       f'<rect x="{x+12}" y="{y-7}" width="{lw:.0f}" height="14" rx="2" fill="{PAPER}"/>'
                       f'<text x="{x+12+lw/2:.0f}" y="{y+4}" fill="{SOFT}" font-size="10" font-family="{MONO}" text-anchor="middle" letter-spacing="0.12em">{label}</text>')

    def node(s, x, y, w, h, name, sub="", tag="", kind="plain"):
        fill, stroke, sw = {"plain": (PAPER, INK, 1), "focal": (ACCENT_TINT, ACCENT, 1.6), "store": (STORE, MUTED, 1),
                            "external": (LINK_TINT, LINK, 1), "public": (PAPER, MUTED, 1)}[kind]
        dash = ' stroke-dasharray="4,3"' if kind == "public" else ""
        g = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{PAPER}"/>',
             f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>']
        lines = [t for t in sub.split("|") if t] if sub else []
        block = 15 + 14 * len(lines) + (20 if tag else 0)
        top = y + (h - block) / 2
        if tag:
            tw = len(tag) * 6.4 + 10
            g.append(f'<rect x="{x+w/2-tw/2:.0f}" y="{top:.0f}" width="{tw:.0f}" height="14" rx="2" fill="none" stroke="{stroke}" stroke-opacity="0.5" stroke-width="0.8"/>'
                     f'<text x="{x+w/2}" y="{top+10.5:.0f}" fill="{stroke}" font-size="9.5" font-family="{MONO}" text-anchor="middle" letter-spacing="0.08em">{tag}</text>')
            top += 20
        g.append(f'<text x="{x+w/2}" y="{top+12:.0f}" fill="{INK}" font-size="14.5" font-weight="700" font-family="{SANS}" text-anchor="middle">{name}</text>')
        for i, line in enumerate(lines):
            g.append(f'<text x="{x+w/2}" y="{top+28+14*i:.0f}" fill="{MUTED}" font-size="12" font-family="{MONO}" text-anchor="middle">{line}</text>')
        s.nodes.append("".join(g))

    def path(s, d, color=MUTED, dashed=False, marker="arrow", width=1.4):
        dash = ' stroke-dasharray="5,4"' if dashed else ""
        m = f' marker-end="url(#{s.slug}-{marker})"' if marker else ""
        s.arrows.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash}{m}/>')

    def label(s, cx, cy, text, color=SOFT, anchor="middle"):
        w = len(text) * 6.9 + 10
        x = cx - w / 2 if anchor == "middle" else (cx if anchor == "start" else cx - w)
        s.labels.append(f'<rect x="{x:.0f}" y="{cy-8}" width="{w:.0f}" height="15" rx="2" fill="{PAPER}"/>'
                        f'<text x="{x+w/2:.0f}" y="{cy+3.5}" fill="{color}" font-size="11" font-family="{MONO}" text-anchor="middle" letter-spacing="0.05em">{text}</text>')

    def text(s, x, y, t, size=12, color=MUTED, fam=MONO, anchor="start"):
        s.top.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-family="{fam}" text-anchor="{anchor}">{t}</text>')

    def legend(s, y, items):
        s.top.append(f'<line x1="20" y1="{y-16}" x2="{s.w-20}" y2="{y-16}" stroke="{RULE}" stroke-width="0.8"/>')
        x = 20
        for kind, lab in items:
            if kind in ("arrow", "accent", "link", "dashed"):
                col = {"arrow": MUTED, "accent": ACCENT, "link": LINK, "dashed": MUTED}[kind]
                mk = {"arrow": "arrow", "accent": "arrow-accent", "link": "arrow-link", "dashed": "arrow"}[kind]
                dash = ' stroke-dasharray="5,4"' if kind == "dashed" else ""
                s.top.append(f'<line x1="{x}" y1="{y}" x2="{x+26}" y2="{y}" stroke="{col}" stroke-width="1.4"{dash} marker-end="url(#{s.slug}-{mk})"/>')
            else:
                fill, stroke = {"focal": (ACCENT_TINT, ACCENT), "public": (PAPER, MUTED), "store": (STORE, MUTED), "external": (LINK_TINT, LINK)}[kind]
                dash = ' stroke-dasharray="4,3"' if kind == "public" else ""
                s.top.append(f'<rect x="{x}" y="{y-7}" width="26" height="14" rx="3" fill="{fill}" stroke="{stroke}"{dash}/>')
            s.top.append(f'<text x="{x+34}" y="{y+4}" fill="{MUTED}" font-size="12" font-family="{SANS}">{lab}</text>')
            x += 34 + len(lab) * 6.2 + 22

    def svg(s):
        mk = lambda n, c: (f'<marker id="{s.slug}-{n}" markerWidth="9" markerHeight="7" refX="8" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
                           f'<polygon points="0 0, 9 3.5, 0 7" fill="{c}"/></marker>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}" role="img" aria-labelledby="{s.slug}-title {s.slug}-desc">'
                f'<title id="{s.slug}-title">{s.title}</title><desc id="{s.slug}-desc">{s.desc}</desc>'
                f'<defs>{mk("arrow", MUTED)}{mk("arrow-accent", ACCENT)}{mk("arrow-link", LINK)}</defs>'
                f'<rect width="100%" height="100%" fill="{PAPER}"/>'
                + "".join(s.zones + s.arrows + s.labels + s.nodes + s.top) + "</svg>")

    def save(s):
        SRC.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
        svg = s.svg()
        html = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{s.title}</title>'
                f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{{margin:0;background:{PAPER};font-family:{SANS}}}'
                f'main{{max-width:{s.w+48}px;margin:24px auto;padding:0 24px}}h1{{font-family:"TeX Gyre Termes",serif;font-weight:400;font-size:1.6rem;color:{INK}}}'
                f'.wrap{{overflow-x:auto}}.wrap svg{{min-width:{s.w}px;height:auto}}</style></head><body><main>'
                f'<h1>{s.title}</h1><div class="wrap">{svg}</div></main></body></html>')
        (SRC / f"{s.slug}.html").write_text(html)
        (SRC / f"{s.slug}.svg").write_text(svg)
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(OUT / f"d_{s.slug}.pdf"), str(SRC / f"{s.slug}.svg")], check=True)
        subprocess.run(["rsvg-convert", "-z", "2", "-o", str(SRC / f"{s.slug}.png"), str(SRC / f"{s.slug}.svg")], check=True)


# ======================================================================= 1. architecture
def architecture():
    s = SVG("architecture", 880, 392, "PUF-SFAD system architecture",
            "The vendor signs releases offline; the distribution server keeps only public enrolment records, "
            "multicasts one encrypted image and runs a per-device Noise KK handshake through an untrusted gateway; "
            "the device regenerates its static key from SRAM and keeps only public or sealed data in flash.")
    s.zone(20, 28, 196, 288, "VENDOR, OFFLINE")
    s.zone(236, 28, 228, 288, "CLOUD, PUBLIC DATA")
    s.zone(484, 28, 132, 288, "UNTRUSTED", dashed=True)
    s.zone(636, 28, 224, 288, "FIELD DEVICE")
    # connectors (drawn before nodes)
    s.path("M 196,100 H 256"); s.label(226, 80, "SIGN")
    s.path("M 196,236 H 256"); s.label(226, 216, "SEAL 1x")
    s.path("M 118,140 V 192")
    s.path("M 440,92 H 504", ACCENT, marker="arrow-accent"); s.label(472, 72, "m2")
    s.path("M 504,116 H 444", MUTED, dashed=True); s.label(472, 136, "m1, m3")
    s.path("M 440,236 H 504", LINK, marker="arrow-link"); s.label(472, 216, "IMAGE")
    s.path("M 596,92 H 656", ACCENT, marker="arrow-accent")
    s.path("M 656,116 H 600", MUTED, dashed=True)
    s.path("M 596,236 H 656", LINK, marker="arrow-link")
    s.path("M 748,144 V 192", MUTED, dashed=True); s.label(788, 168, "STATE", anchor="middle")
    s.path("M 348,144 V 192", MUTED, dashed=True)
    # nodes
    s.node(40, 60, 156, 80, "Signing key", "ECDSA P-256", tag="ROOT")
    s.node(40, 196, 156, 80, "Release", "manifest, H(F)", tag="BUILD")
    s.node(256, 60, 184, 84, "Distribution server", "Noise KK responder", tag="SERVER")
    s.node(256, 196, 184, 80, "Record table", "id, pk, helper", tag="PUBLIC", kind="public")
    s.node(504, 60, 92, 216, "Gateway", "LoRaWAN|BLE, app", tag="RELAY", kind="external")
    s.node(656, 60, 184, 84, "Bootloader", "Rep(SRAM) -> sk", tag="PUF", kind="focal")
    s.node(656, 196, 184, 80, "Flash", "record, sealed state", tag="NVM", kind="store")
    s.legend(364, [("accent", "handshake reply"), ("dashed", "device to server"), ("link", "broadcast image"), ("public", "public data"), ("focal", "PUF root of trust")])
    s.save()


# ======================================================================= 2. sequence
def sequence():
    s = SVG("protocol", 480, 548, "PUF-SFAD update protocol",
            "The device regenerates its static key and sends m1 with telemetry; the server answers m2 with the signed manifest "
            "and content key; the image arrives by broadcast; m3 confirms installation and may announce a rotated key.")
    D, S = 96, 384
    for cx, name, sub in ((D, "Device", "SRAM-PUF"), (S, "Server", "public table")):
        s.node(cx - 72, 16, 144, 56, name, sub)
        s.arrows.append(f'<line x1="{cx}" y1="72" x2="{cx}" y2="500" stroke="rgba(31,36,48,0.22)" stroke-width="1" stroke-dasharray="3,3"/>')
    s.nodes.append(f'<rect x="{D-4}" y="88" width="8" height="404" fill="rgba(31,36,48,0.06)" stroke="{MUTED}" stroke-width="0.8"/>')
    s.nodes.append(f'<rect x="{S-4}" y="156" width="8" height="292" fill="rgba(31,36,48,0.06)" stroke="{MUTED}" stroke-width="0.8"/>')
    def selfmsg(y, t1, t2=""):
        s.path(f"M {D+4},{y} H {D+28} Q {D+36},{y} {D+36},{y+8} V {y+12} Q {D+36},{y+20} {D+28},{y+20} H {D+6}")
        s.text(D + 46, y + 8, t1, 12, INK)
        if t2: s.text(D + 46, y + 23, t2, 11.5, MUTED)
    selfmsg(96, "Rep(SRAM, P) gives root, sk", "and decoder weights w")
    s.path(f"M {D+4},164 H {S-6}"); s.label((D + S) / 2, 146, "m1: e, es, ss | ctr, w")
    s.path(f"M {S-4},212 H {D+6}", ACCENT, marker="arrow-accent"); s.label((D + S) / 2, 194, "m2: e, ee, se | M, sig, k", color=ACCENT)
    s.path(f"M {S-4},260 H {D+6}", LINK, dashed=True, marker="arrow-link"); s.label((D + S) / 2, 242, "image (broadcast)", color=LINK)
    selfmsg(280, "verify sig, version > ctr", "decrypt chunks, check H(F)")
    s.zones.append(f'<rect x="{D-60}" y="332" width="{S-D+84}" height="140" rx="4" fill="rgba(31,36,48,0.02)" stroke="rgba(31,36,48,0.22)" stroke-width="1"/>'
                   f'<rect x="{D-60}" y="332" width="44" height="18" rx="2" fill="{PAPER}" stroke="rgba(31,36,48,0.22)"/>'
                   f'<text x="{D-38}" y="345" fill="{MUTED}" font-size="10" font-family="{MONO}" text-anchor="middle" letter-spacing="0.1em">OPT</text>')
    s.text(D + 26, 346, "[accumulation epoch]", 11.5, MUTED)
    selfmsg(360, "fold readout into sealed state", "re-enrol: new record, pk'")
    s.path(f"M {D+4},436 H {S-6}"); s.label((D + S) / 2, 418, "m3: receipt | pk'")
    s.text((D + S) / 2, 464, "server commits pk' on first use", 11.5, MUTED, anchor="middle")
    s.legend(528, [("accent", "handshake reply"), ("link", "broadcast"), ("arrow", "device to server")])
    s.save()


# ======================================================================= 3. pipeline
def pipeline():
    s = SVG("pipeline", 880, 292, "Key regeneration from biased SRAM",
            "SRAM cells are paired at a stride chosen by family calibration, stable complementary pairs are selected, the selected "
            "bits are corrected with four BCH(255,47,42) blocks against public helper data, and HKDF bound to the record yields "
            "the static X25519 key; field readouts refine the selection through a sealed state.")
    xs = [20, 196, 372, 548, 724]; w, y, h = 136, 28, 100
    for i in range(4): s.path(f"M {xs[i]+w},{y+h/2} H {xs[i+1]}", ACCENT if i == 3 else MUTED, marker="arrow-accent" if i == 3 else "arrow")
    s.node(xs[0], y, w, h, "SRAM cells", "power-up state|78% / 20% ones", tag="PHYSICAL")
    s.node(xs[1], y, w, h, "Stride pairing", "L = 2048 cells|24-board calib.", tag="CALIBRATE")
    s.node(xs[2], y, w, h, "Stable pairs", "x != x' every|readout, keep x", tag="SELECT")
    s.node(xs[3], y, w, h, "Code offset", "BCH(255,47,42)|4 blocks", tag="CORRECT")
    s.node(xs[4], y, w, h, "Static key", "HKDF, KCV|X25519 sk", tag="DERIVE", kind="focal")
    s.path(f"M 476,{y+h} V 196", MUTED, dashed=True); s.label(520, 164, "INDEX")
    s.path(f"M {xs[3]+w/2},{y+h} V 196", MUTED, dashed=True); s.label(xs[3] + w / 2 + 34, 164, "P")
    s.node(452, 196, 232, 48, "Public record", kind="public")
    s.path("M 156,220 H 196")
    s.node(20, 196, 136, 48, "Field readouts", kind="store")
    s.path(f"M 332,220 H 396 Q 404,220 404,212 V {y+h}", MUTED, dashed=True); s.label(364, 204, "REFINE")
    s.node(196, 196, 136, 48, "Sealed state", kind="store")
    s.legend(276, [("accent", "secret derivation"), ("dashed", "public or sealed output"), ("public", "public"), ("store", "flash"), ("focal", "regenerated key")])
    s.save()


# ======================================================================= 4. lifecycle
def lifecycle():
    s = SVG("lifecycle", 480, 404, "Device lifecycle",
            "A device starts on the legacy signed path; enrolment blows a one-time fuse that permanently selects the PUF path; "
            "field updates accumulate stability evidence and a health trigger re-enrols and rotates the static key.")
    s.path("M 168,60 H 288"); s.label(228, 42, "ENROL")
    s.path("M 360,88 V 152", ACCENT, marker="arrow-accent"); s.label(400, 120, "FUSE")
    s.path("M 96,88 V 152", MUTED, dashed=True); s.label(136, 120, "SIGNED")
    s.path("M 360,208 V 256 Q 360,264 352,264 H 192 Q 184,264 184,272 V 284"); s.label(272, 248, "UPDATE")
    s.path("M 256,304 H 320"); s.label(288, 286, "w > t/2")
    s.path("M 320,328 H 258", MUTED, dashed=True); s.label(288, 346, "NEW KEY")
    s.node(24, 32, 144, 56, "Manufactured", "legacy firmware")
    s.node(288, 32, 144, 56, "Enrolled", "factory E = 5")
    s.node(24, 152, 144, 56, "Legacy update", "signed plaintext", kind="public")
    s.node(288, 152, 144, 56, "PUF path", "fuse blown", kind="focal")
    s.node(112, 288, 144, 56, "Field update", "accumulate", kind="store")
    s.node(320, 288, 144, 56, "Re-enrol", "rotate pk")
    s.legend(388, [("accent", "irreversible"), ("dashed", "legacy or return"), ("focal", "permanent state")])
    s.save()


if __name__ == "__main__":
    for f in (architecture, sequence, pipeline, lifecycle): f()
    print("written", sorted(p.name for p in OUT.glob("d_*.pdf")))
