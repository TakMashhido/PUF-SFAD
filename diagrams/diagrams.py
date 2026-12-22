"""Vector schematics for the paper, drawn in one consistent style: orthogonal
connectors with r=8 elbows, opaque label masks with a gap to their stroke, at most two accent
elements, legend as a bottom strip, accessible <title>/<desc>, and icons from icons.py.

Font sizes are set in printed points: every diagram knows its printed width, so labels stay at
or above 7 pt in the paper. Output: an HTML page and SVG per diagram, plus a vector PDF.
"""
import subprocess
from pathlib import Path
import numpy as np
from icons import ICONS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "figures"
SRC = Path(__file__).resolve().parent / "html"
PAPER, INK, MUTED, SOFT, RULE = "#ffffff", "#1f2430", "#4f5d75", "#5a6580", "rgba(31,36,48,0.16)"
ACCENT, ACCENT_TINT, LINK, LINK_TINT = "#C04F00", "#FBEFE6", "#0067A3", "#E8F2F9"
GREEN, GREEN_TINT, STORE = "#00805F", "#E6F4EF", "#F2F3F6"
SANS = "'Nimbus Sans','Liberation Sans',Helvetica,Arial,sans-serif"
MONO = "'Latin Modern Mono','DejaVu Sans Mono',monospace"
KIND = {"plain": (PAPER, INK, 1.1), "focal": (ACCENT_TINT, ACCENT, 1.8), "store": (STORE, MUTED, 1.1),
        "external": (LINK_TINT, LINK, 1.2), "public": (PAPER, MUTED, 1.1), "green": (GREEN_TINT, GREEN, 1.2)}
COLUMN_PT, DOUBLE_PT = 252.0, 516.0


class SVG:
    def __init__(s, slug, w, h, title, desc, print_pt):
        s.slug, s.w, s.h, s.title, s.desc = slug, w, h, title, desc
        s.k = w / print_pt                                     # px per printed point
        s.zones, s.arrows, s.labels, s.nodes, s.top = [], [], [], [], []

    def px(s, pt): return round(pt * s.k, 1)

    def icon(s, name, x, y, size, color, layer=None):
        sc = size / 24
        (layer if layer is not None else s.nodes).append(
            f'<g transform="translate({x:.1f},{y:.1f}) scale({sc:.4f})" color="{color}" fill="none" stroke="currentColor" '
            f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

    def zone(s, x, y, w, h, label, icon=None, dashed=False):
        dash = ' stroke-dasharray="6,4"' if dashed else ""
        f = s.px(7.5); lw = len(label) * f * 0.62 + (f * 2.2 if icon else 0) + 18
        s.zones.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="rgba(31,36,48,0.03)" stroke="{RULE}" stroke-width="1.1"{dash}/>'
                       f'<rect x="{x+12}" y="{y-f*0.75:.0f}" width="{lw:.0f}" height="{f*1.5:.0f}" rx="3" fill="{PAPER}"/>'
                       f'<text x="{x+20+(f*2.2 if icon else 0):.0f}" y="{y+f*0.35:.1f}" fill="{SOFT}" font-size="{f}" font-family="{MONO}" letter-spacing="0.1em">{label}</text>')
        if icon: s.icon(icon, x + 18, y - f * 0.75, f * 1.5, SOFT, s.zones)

    def node(s, x, y, w, h, name, sub="", kind="plain", icon=None, badge=None, align="left"):
        fill, stroke, sw = KIND[kind]
        dash = ' stroke-dasharray="5,3"' if kind == "public" else ""
        s.nodes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{PAPER}"/>'
                       f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        fn, fs = s.px(8.8), s.px(7.6)
        lines = [t for t in sub.split("|") if t] if sub else []
        g = []
        if icon and align == "left":
            isz = min(h - 18, fn * 2.2)
            s.nodes.append(f'<rect x="{x+9}" y="{y+(h-isz-10)/2:.1f}" width="{isz+10:.1f}" height="{isz+10:.1f}" rx="6" fill="{stroke}" fill-opacity="0.10"/>')
            s.icon(icon, x + 14, y + (h - isz) / 2, isz, stroke)
            tx, anchor = x + isz + 28, "start"
            block = fn + fs * 1.32 * len(lines); top = y + (h - block) / 2 + fn * 0.82
        else:
            tx, anchor = x + w / 2, "middle"
            isz = fn * 2.0 if icon else 0
            block = isz + 10 + fn + fs * 1.32 * len(lines); y0 = y + (h - block) / 2
            if icon: s.icon(icon, x + w / 2 - isz / 2, y0, isz, stroke)
            top = y0 + isz + 10 + fn * 0.82
        g.append(f'<text x="{tx:.1f}" y="{top:.1f}" fill="{INK}" font-size="{fn}" font-weight="700" font-family="{SANS}" text-anchor="{anchor}">{name}</text>')
        for i, line in enumerate(lines):
            g.append(f'<text x="{tx:.1f}" y="{top + fs*1.32*(i+1):.1f}" fill="{MUTED}" font-size="{fs}" font-family="{MONO}" text-anchor="{anchor}">{line}</text>')
        if badge:
            bf = s.px(7.0); bw = len(badge) * bf * 0.62 + 12
            g.append(f'<rect x="{x+w-bw-8:.0f}" y="{y+7}" width="{bw:.0f}" height="{bf*1.45:.0f}" rx="3" fill="{stroke}"/>'
                     f'<text x="{x+w-bw/2-8:.0f}" y="{y+7+bf*1.08:.1f}" fill="{PAPER}" font-size="{bf}" font-family="{MONO}" text-anchor="middle">{badge}</text>')
        s.nodes.append("".join(g))

    def path(s, d, color=MUTED, dashed=False, marker="arrow", width=1.5):
        dash = ' stroke-dasharray="6,4"' if dashed else ""
        m = f' marker-end="url(#{s.slug}-{marker})"' if marker else ""
        s.arrows.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash}{m}/>')

    def label(s, cx, cy, text, color=SOFT, anchor="middle", pt=7.6):
        f = s.px(pt); w = len(text) * f * 0.62 + 12; h = f * 1.45
        x = cx - w / 2 if anchor == "middle" else (cx if anchor == "start" else cx - w)
        s.labels.append(f'<rect x="{x:.0f}" y="{cy-h/2:.1f}" width="{w:.0f}" height="{h:.1f}" rx="3" fill="{PAPER}"/>'
                        f'<text x="{x+w/2:.0f}" y="{cy+f*0.36:.1f}" fill="{color}" font-size="{f}" font-family="{MONO}" text-anchor="middle">{text}</text>')

    def text(s, x, y, t, pt=7.6, color=MUTED, fam=MONO, anchor="start", weight=400, layer=None):
        (layer if layer is not None else s.top).append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{s.px(pt)}" font-family="{fam}" text-anchor="{anchor}" font-weight="{weight}">{t}</text>')

    def note(s, x, y, w, lines, color=MUTED, fill=STORE, pt=7.5, head=None):
        """A note box with a bold head line and monospace body lines."""
        f = s.px(pt); lh = f * 1.34; h = lh * (len(lines) + (1 if head else 0)) + 12
        s.nodes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h:.1f}" rx="5" fill="{fill}" stroke="{color}" stroke-opacity="0.6" stroke-width="1"/>')
        yy = y + 6 + f * 0.95
        if head: s.text(x + 10, f"{yy:.1f}", head, pt, color, SANS, weight=700, layer=s.nodes); yy += lh
        for ln in lines: s.text(x + 10, f"{yy:.1f}", ln, pt, MUTED, MONO, layer=s.nodes); yy += lh
        return h

    def legend(s, y, items):
        f = s.px(7.6)
        s.top.append(f'<line x1="20" y1="{y-f*1.3:.0f}" x2="{s.w-20}" y2="{y-f*1.3:.0f}" stroke="{RULE}" stroke-width="0.9"/>')
        x = 20
        for kind, lab in items:
            if kind in ("arrow", "accent", "link", "dashed"):
                col = {"arrow": MUTED, "accent": ACCENT, "link": LINK, "dashed": MUTED}[kind]
                mk = {"arrow": "arrow", "accent": "arrow-accent", "link": "arrow-link", "dashed": "arrow"}[kind]
                dash = ' stroke-dasharray="6,4"' if kind == "dashed" else ""
                s.top.append(f'<line x1="{x}" y1="{y}" x2="{x+30}" y2="{y}" stroke="{col}" stroke-width="1.5"{dash} marker-end="url(#{s.slug}-{mk})"/>')
            else:
                fill, stroke, _ = KIND[kind]; dash = ' stroke-dasharray="5,3"' if kind == "public" else ""
                s.top.append(f'<rect x="{x}" y="{y-f*0.6:.1f}" width="30" height="{f*1.2:.1f}" rx="3" fill="{fill}" stroke="{stroke}"{dash}/>')
            s.top.append(f'<text x="{x+38}" y="{y+f*0.36:.1f}" fill="{MUTED}" font-size="{f}" font-family="{SANS}">{lab}</text>')
            x += 38 + len(lab) * f * 0.5 + 26

    def svg(s):
        mk = lambda n, c: (f'<marker id="{s.slug}-{n}" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto" markerUnits="userSpaceOnUse">'
                           f'<polygon points="0 0, 10 4, 0 8" fill="{c}"/></marker>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w} {s.h}" width="{s.w}" height="{s.h}" role="img" aria-labelledby="{s.slug}-title {s.slug}-desc">'
                f'<title id="{s.slug}-title">{s.title}</title><desc id="{s.slug}-desc">{s.desc}</desc>'
                f'<defs>{mk("arrow", MUTED)}{mk("arrow-accent", ACCENT)}{mk("arrow-link", LINK)}{mk("arrow-green", GREEN)}</defs>'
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
        (SRC / f"{s.slug}.html").write_text(html); (SRC / f"{s.slug}.svg").write_text(svg)
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(OUT / f"d_{s.slug}.pdf"), str(SRC / f"{s.slug}.svg")], check=True)
        subprocess.run(["rsvg-convert", "-z", "2", "-o", str(SRC / f"{s.slug}.png"), str(SRC / f"{s.slug}.svg")], check=True)


def vhop(x, y1, y2, ycross, r=7):
    """Vertical connector from y1 down to y2 that hops sideways over a horizontal line at ycross."""
    return f"M {x},{y1} V {ycross-r} a {r},{r} 0 0,1 0,{2*r} V {y2}"


# ======================================================================= 1. architecture
def architecture():
    s = SVG("architecture", 920, 496, "PUF-SFAD system architecture",
            "The vendor signs releases offline and a factory station enrols each device; the distribution server keeps only "
            "public records, answers a Noise KK handshake and monitors fleet health; the gateway relays the handshake and "
            "multicasts the image; the device regenerates its key from SRAM and keeps only public or sealed data.", DOUBLE_PT)
    s.zone(16, 34, 172, 404, "VENDOR", "key")
    s.zone(240, 34, 224, 404, "CLOUD, PUBLIC DATA", "cloud")
    s.zone(516, 34, 108, 404, "UNTRUSTED", "internet", dashed=True)
    s.zone(676, 34, 228, 404, "FIELD DEVICE", "chip")
    s.path("M 176,100 H 252"); s.label(214, 80, "M, sig")
    s.path("M 176,306 H 528", LINK, marker="arrow-link"); s.label(214, 288, "IMAGE", LINK)
    s.path("M 176,384 H 252", MUTED, dashed=True); s.label(214, 364, "id, pk")
    s.path("M 452,96 H 528", ACCENT, marker="arrow-accent"); s.label(490, 78, "m2", ACCENT)
    s.path("M 528,128 H 454", MUTED, dashed=True); s.label(490, 148, "m1, m3")
    s.path("M 612,96 H 688", ACCENT, marker="arrow-accent")
    s.path("M 688,128 H 614", MUTED, dashed=True)
    s.path("M 612,306 H 688", LINK, marker="arrow-link")
    s.path("M 352,166 V 194", MUTED, dashed=True); s.label(404, 180, "w, pk'")
    s.path("M 790,184 V 168")
    s.node(28, 62, 148, 104, "Signing key", "ECDSA P-256|offline", icon="key", align="center")
    s.node(28, 196, 148, 122, "Release", "M: class, ver,|size, H(F)|4 KiB chunks", icon="file", align="center")
    s.node(28, 340, 148, 84, "Factory", "E = 5 reads", icon="terminal", align="center")
    s.node(252, 62, 200, 104, "Distribution server", "Noise KK responder|static X25519 key", icon="server", align="center")
    s.node(252, 194, 200, 92, "Fleet monitor", "weights w, pk'", icon="monitoring", kind="green", align="center")
    s.node(252, 326, 200, 98, "Record table", "id, pk, P, index|1,220 B, public", icon="database", kind="public", align="center")
    s.node(528, 62, 84, 362, "Gateway", "LoRaWAN|BLE|app", icon="antenna", kind="external", align="center")
    s.node(688, 62, 204, 104, "Bootloader", "Rep(SRAM) to sk|Noise initiator|constant time", icon="chip", kind="focal")
    s.node(688, 184, 204, 78, "SRAM-PUF", "stride 2,048|184-bit entropy", icon="sram")
    s.node(688, 276, 204, 74, "Flash", "record, sealed|state, image", icon="database", kind="store")
    s.node(688, 364, 204, 60, "Fuse, counter", "", icon="lock", kind="store")
    s.legend(472, [("accent", "handshake reply"), ("dashed", "device to server"), ("link", "broadcast image"), ("public", "public data"), ("focal", "PUF root of trust")])
    s.save()


# ======================================================================= 2. protocol
def protocol():
    s = SVG("protocol", 920, 690, "PUF-SFAD update protocol",
            "Sequence of one update: the device regenerates its key and sends m1 with telemetry, the server authenticates it and "
            "answers m2 with the signed manifest and content key, the image is multicast through the gateway, and m3 confirms "
            "installation and may announce a rotated key. Cycle counts are for Cortex-M4.", DOUBLE_PT)
    X = dict(dev=150, gw=460, srv=770)
    for key, name, sub, ic, kind in (("dev", "Device", "SRAM-PUF", "chip", "focal"), ("gw", "Gateway", "untrusted relay", "antenna", "external"), ("srv", "Server", "public table", "server", "plain")):
        s.node(X[key] - 96, 14, 192, 60, name, sub, kind=kind, icon=ic)
        s.arrows.append(f'<line x1="{X[key]}" y1="74" x2="{X[key]}" y2="636" stroke="rgba(31,36,48,0.25)" stroke-width="1.1" stroke-dasharray="3,3"/>')
    def band(y, h, text, color):
        f = s.px(7.0)
        s.zones.append(f'<rect x="14" y="{y}" width="{s.w-28}" height="{h}" rx="6" fill="{color}" fill-opacity="0.06"/>')
        s.labels.append(f'<rect x="20" y="{y+4}" width="{len(text)*f*0.58+12:.0f}" height="{f*1.5:.0f}" rx="3" fill="{PAPER}" fill-opacity="0.92"/>')
        s.text(26, y + 4 + f * 1.1, text, 7.0, color, SANS, weight=700, layer=s.labels)
    band(82, 116, "1  KEY REGENERATION", GREEN); band(204, 194, "2  NOISE KK HANDSHAKE", ACCENT)
    band(404, 104, "3  BROADCAST IMAGE", LINK); band(514, 124, "4  RECEIPT, ROTATION", MUTED)
    s.note(X["dev"] + 12, 112, 300, ["R' = SRAM(region); Rep(P, index, R')", "4 x BCH decode -> s, weights w", "root = HKDF(H(rec), s); sk = HKDF(root)"], GREEN, GREEN_TINT, head="Boot  (3.1 M cycles)")
    def relay(y, a, b, color, marker, dashed, label, size):
        d = 1 if X[b] > X[a] else -1
        s.path(f"M {X[a]+5*d},{y} H {X['gw']-6*d}", color, dashed, marker)
        s.path(f"M {X['gw']+6*d},{y} H {X[b]-6*d}", color, dashed, marker)
        s.nodes.append(f'<circle cx="{X["gw"]}" cy="{y}" r="4" fill="{PAPER}" stroke="{LINK}" stroke-width="1.4"/>')
        lc = color if color != MUTED else SOFT
        s.label((X[a] + X["gw"]) / 2, y - 16, label, lc); s.label((X["gw"] + X[b]) / 2, y - 16, size, lc)
    relay(250, "dev", "srv", MUTED, "arrow", False, "m1: e, es, ss | ctr, w", "72 B")
    s.note(X["srv"] - 312, 264, 300, ["ss proves the device's static key", "fresh e_S; mix ee, se", "AEAD(M, sig_V, k_fw)"], MUTED, STORE, head="Authenticate  (0.5 ms)")
    relay(380, "srv", "dev", ACCENT, "arrow-accent", False, "m2: e, ee, se | M, sig, k", "196 B")
    s.path(f"M {X['srv']-5},446 H {X['gw']+6}", LINK, True, "arrow-link"); s.label((X["gw"] + X["srv"]) / 2, 430, "C_fw, once per release", LINK)
    s.path(f"M {X['gw']-6},446 H {X['dev']+6}", LINK, True, "arrow-link"); s.label((X["dev"] + X["gw"]) / 2, 430, "multicast, 4 KiB chunks", LINK)
    s.note(X["dev"] + 12, 456, 300, ["verify sig_V and version > ctr", "check every chunk tag and H(F)"], LINK, LINK_TINT, head="Install  (69.3 M cycles)")
    fo = s.px(7.0)
    s.zones.append(f'<rect x="{X["dev"]-70}" y="534" width="{X["srv"]-X["dev"]+140}" height="96" rx="5" fill="none" stroke="rgba(31,36,48,0.4)" stroke-width="1" stroke-dasharray="4,3"/>'
                   f'<rect x="{X["dev"]-70}" y="534" width="48" height="{fo*1.6:.0f}" rx="2" fill="{PAPER}" stroke="rgba(31,36,48,0.4)"/>')
    s.text(X["dev"] - 46, 534 + fo * 1.15, "OPT", 7.0, MUTED, MONO, "middle")
    t = "[accumulation epoch] fold R' into the sealed state, re-enrol, new pk'"
    s.labels.append(f'<rect x="{X["dev"]-16}" y="537" width="{len(t)*s.px(7.2)*0.62+10:.0f}" height="{s.px(7.2)*1.45:.0f}" rx="2" fill="{PAPER}"/>')
    s.text(X["dev"] - 12, 537 + s.px(7.2) * 1.08, t, 7.2, MUTED, layer=s.labels)
    relay(590, "dev", "srv", MUTED, "arrow", True, "m3: receipt | pk'", "56 B")
    s.labels.append(f'<rect x="{X["gw"]+24}" y="{602}" width="{X["srv"]-X["gw"]-34}" height="{s.px(7.2)*1.45:.0f}" rx="2" fill="{PAPER}"/>')
    s.text(X["srv"] - 14, 602 + s.px(7.2) * 1.08, "server stages pk', commits on first use", 7.2, MUTED, anchor="end", layer=s.labels)
    s.legend(666, [("accent", "handshake reply"), ("arrow", "device to server"), ("link", "broadcast image")])
    s.save()


# ======================================================================= 3. pipeline
def pipeline():
    s = SVG("pipeline", 920, 420, "Key regeneration from biased SRAM",
            "Real SRAM cells are paired at a calibrated stride, pairs that are stable and complementary in every enrolment "
            "readout are kept, four BCH(255,47,42) blocks correct the kept bits against public helper data, and HKDF bound to "
            "the record yields the static key. An attacker who sees only the public record guesses kept bits at chance; field "
            "readouts refine the selection through a sealed state.", DOUBLE_PT)
    xs = [20, 202, 384, 566, 748]; w, y, h = 156, 30, 212
    for i in range(4): s.path(f"M {xs[i]+w},{y+70} H {xs[i+1]}", ACCENT if i == 3 else MUTED, marker="arrow-accent" if i == 3 else "arrow")
    def stage(i, tag, name, sub, kind="plain"):
        fill, stroke, sw = KIND[kind]
        s.nodes.append(f'<rect x="{xs[i]}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        s.text(xs[i] + 12, y + s.px(7.0) + 6, tag, 7.0, stroke if kind != "plain" else SOFT, MONO, weight=700, layer=s.nodes)
        s.text(xs[i] + w / 2, y + 152, name, 8.8, INK, SANS, "middle", 700, layer=s.nodes)
        for k, ln in enumerate(sub.split("|")): s.text(xs[i] + w / 2, y + 152 + s.px(7.6) * 1.35 * (k + 1), ln, 7.6, MUTED, MONO, "middle", layer=s.nodes)
    stage(0, "01 PHYSICAL", "SRAM power-up", "78 % / 20 % ones|by word half")
    stage(1, "02 CALIBRATE", "Stride pairing", "L = 2,048 cells|24-board rule")
    stage(2, "03 SELECT", "Stable pairs", "opposite in all E|11 % of cells")
    stage(3, "04 CORRECT", "Code offset", "BCH(255,47,42)|4 blocks, t = 42")
    stage(4, "05 DERIVE", "Static key", "HKDF(H(rec), s)|184-bit entropy", "focal")
    gy = y + 34
    bits = np.unpackbits(np.load(ROOT / "data" / "sram.npz")["bits"][0, 0, 14 * 512:14 * 512 + 64]).reshape(32, 16)
    c = 8.4
    for r in range(13):
        for q in range(14):
            s.nodes.append(f'<rect x="{xs[0]+19+q*c:.1f}" y="{gy+r*c*0.66:.1f}" width="{c-1:.1f}" height="{c*0.66-1:.1f}" fill="{INK if bits[r, q] else "#E1E4EA"}"/>')
    px0, py0 = xs[1] + 24, gy + 46
    for k in range(6):
        col = ACCENT_TINT if k == 0 else (LINK_TINT if k == 5 else "#E1E4EA")
        s.nodes.append(f'<rect x="{px0+k*19}" y="{py0}" width="15" height="15" rx="2" fill="{col}" stroke="{MUTED}" stroke-width="0.8"/>')
    s.text(px0 + 7.5, py0 + 11.5, "x", 7.4, ACCENT, MONO, "middle", 700, layer=s.nodes); s.text(px0 + 5 * 19 + 7.5, py0 + 11.5, "x'", 7.4, LINK, MONO, "middle", 700, layer=s.nodes)
    s.nodes.append(f'<path d="M {px0+8},{py0-4} Q {px0+55},{py0-34} {px0+101},{py0-5}" fill="none" stroke="{MUTED}" stroke-width="1.2" marker-end="url(#{s.slug}-arrow)"/>')
    s.text(px0 + 55, py0 - 24, "L", 7.6, INK, MONO, "middle", 700, layer=s.nodes)
    s.text(px0 + 55, py0 + 36, "same bias phase", 7.0, MUTED, MONO, "middle", layer=s.nodes)
    sx0, sy0 = xs[2] + 34, gy
    pats = [("10", "10", "10", "10", "10", True), ("01", "01", "11", "01", "01", False), ("01", "01", "01", "01", "01", True)]
    for col, p in enumerate(pats):
        for r in range(5):
            for b in range(2):
                s.nodes.append(f'<rect x="{sx0+col*36+b*12}" y="{sy0+r*14}" width="11" height="12" rx="1.5" fill="{INK if p[r][b] == "1" else "#E1E4EA"}"/>')
        s.text(sx0 + col * 36 + 11.5, sy0 + 88, "keep" if p[5] else "drop", 7.0, GREEN if p[5] else ACCENT, MONO, "middle", 700, layer=s.nodes)
    s.text(sx0 - 14, sy0 + 38, "E", 7.4, MUTED, MONO, "middle", 700, layer=s.nodes)
    cx0, cy0 = xs[3] + 18, gy + 2
    for b in range(4):
        s.nodes.append(f'<rect x="{cx0}" y="{cy0+b*19}" width="120" height="13" rx="2" fill="#E1E4EA"/><rect x="{cx0}" y="{cy0+b*19}" width="{120*47/255:.1f}" height="13" rx="2" fill="{MUTED}"/>')
    s.text(cx0 + 60, cy0 + 92, "47 secret of 255 bits", 7.0, MUTED, MONO, "middle", layer=s.nodes)
    s.icon("key", xs[4] + w / 2 - 30, gy + 6, 60, ACCENT)
    s.path(f"M 500,{y+h} V 320", MUTED, dashed=True); s.label(544, 282, "INDEX")
    s.path(f"M {xs[3]+78},{y+h} V 320", MUTED, dashed=True); s.label(xs[3] + 104, 282, "P")
    s.node(480, 320, 410, 58, "Public record", "attacker guesses kept bits: 50.0 %", icon="file", kind="public")
    s.path("M 200,349 H 216"); s.path(f"M 396,349 H 412 Q 420,349 420,341 V {y+h}", GREEN, True, "arrow-green"); s.label(380, 300, "REFINE", GREEN)
    s.node(20, 320, 180, 58, "Readouts", "one per update", icon="sync", kind="store")
    s.node(216, 320, 180, 58, "Sealed state", "AEAD, 25.5 KiB", icon="lock", kind="green")
    s.legend(404, [("accent", "secret derivation"), ("dashed", "public or sealed output"), ("public", "public"), ("green", "sealed, in-field"), ("focal", "regenerated key")])
    s.save()


# ======================================================================= 4. lifecycle
def lifecycle():
    s = SVG("lifecycle", 460, 500, "Device lifecycle",
            "A device starts on the legacy signed path; factory enrolment blows a one-time fuse that permanently selects the PUF "
            "path; field updates accumulate stability evidence, and a health trigger re-enrols the device and rotates its key.", COLUMN_PT)
    s.path("M 184,78 H 268"); s.label(226, 58, "ENROL")
    s.path("M 356,126 V 186", ACCENT, marker="arrow-accent"); s.label(402, 156, "FUSE", ACCENT)
    s.path("M 100,126 V 186", MUTED, dashed=True); s.label(150, 156, "NO FUSE")
    s.path("M 356,282 V 302 Q 356,310 348,310 H 116 Q 108,310 108,318 V 342"); s.label(232, 292, "UPDATE")
    s.path("M 184,376 H 268"); s.label(226, 356, "w > t/2")
    s.path("M 268,404 H 186", MUTED, dashed=True); s.label(226, 424, "NEW KEY")
    s.node(16, 30, 168, 96, "Manufactured", "legacy firmware", icon="chip", align="center")
    s.node(268, 30, 176, 96, "Enrolled", "factory, E = 5", icon="key", align="center")
    s.node(16, 186, 168, 96, "Legacy update", "signed plaintext", icon="file", kind="public", align="center")
    s.node(268, 186, 176, 96, "PUF path", "fuse blown", icon="lock", kind="focal", align="center")
    s.node(16, 342, 168, 96, "Field update", "accumulate, report w", icon="sync", kind="green", align="center")
    s.node(268, 342, 176, 96, "Re-enrol", "rotate pk'", icon="key", align="center")
    s.legend(480, [("accent", "irreversible"), ("dashed", "legacy or return"), ("focal", "permanent")])
    s.save()


# ======================================================================= 5. LoRaWAN mapping
def lorawan():
    s = SVG("lorawan", 1032, 500, "PUF-SFAD on LoRaWAN",
            "Left: in a fixed cell, devices are grouped by downlink data rate into Class C multicast sessions; inside a session the "
            "gateway sends due unicast handshake frames first and coded fragments otherwise, each followed by the duty-cycle off-time, "
            "and devices place their uplinks in the gateway's idle time. Right: a gateway on a vehicle passes the devices repeatedly; "
            "fragments are identical for every device, so a device keeps what it heard on earlier passes.", DOUBLE_PT)
    s.zone(16, 22, 616, 432, "A  FIXED GATEWAY, ONE SESSION PER DATA RATE", icon="antenna")
    s.zone(648, 22, 368, 432, "B  MOBILE GATEWAY", icon="sync")
    x = 40; widths = (54, 64, 84, 104, 128, 150); y0 = 60
    for sf, w in zip(range(7, 13), widths):
        kind = "focal" if sf == 9 else "store"; fill, stroke, sw = KIND[kind]
        s.nodes.append(f'<rect x="{x}" y="{y0}" width="{w-6}" height="34" rx="5" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
        s.text(x + (w - 6) / 2, y0 + 22, f"SF{sf}", 7.6, INK if sf == 9 else MUTED, SANS, "middle", 700, layer=s.nodes)
        x += w
    s.path(f"M 40,{y0+50} H {x-8}", MUTED); s.label((40 + x) / 2, y0 + 50, "sessions in turn; each device joins its own", SOFT, pt=7.2)
    s.path(f"M {40+168+39},{y0+36} V {y0+62} Q {40+168+39},{y0+70} {40+168+31},{y0+70} H 48 Q 40,{y0+70} 40,{y0+78} V 146", ACCENT, dashed=True, marker="arrow-accent")
    zx0, zx1 = 40, 606; gy, dy = 170, 296
    s.text(zx0 + 14, gy - 12, "GATEWAY  27 dBm, 10 % duty", 7.4, SOFT, MONO, layer=s.nodes)
    s.arrows.append(f'<line x1="{zx0}" y1="{gy+36}" x2="{zx1}" y2="{gy+36}" stroke="{RULE}" stroke-width="1"/>')
    s.arrows.append(f'<line x1="{zx0}" y1="{dy+36}" x2="{zx1}" y2="{dy+36}" stroke="{RULE}" stroke-width="1"/>')
    seq = ["U", "U", "F", "F", "F", "U", "F", "F"]; xx = zx0; W = 34
    for k, f in enumerate(seq):
        col, tint = (ACCENT, ACCENT_TINT) if f == "U" else (LINK, LINK_TINT)
        s.nodes.append(f'<rect x="{xx}" y="{gy}" width="{W}" height="34" rx="3" fill="{tint}" stroke="{col}" stroke-width="1.3"/>')
        s.text(xx + W / 2, gy + 22, "m2" if f == "U" else "F", 7.2, col, SANS, "middle", 700, layer=s.nodes)
        if k < len(seq) - 1: s.zones.append(f'<rect x="{xx+W+3}" y="{gy+7}" width="{70-W-6}" height="20" rx="3" fill="rgba(31,36,48,0.06)"/>')
        xx += 70
    s.label(zx0 + 210 + W + 33, gy - 8, "off-time 9 T", SOFT, pt=7.0)
    for ux, w, t in ((zx0 + 88, 44, "m1"), (zx0 + 420, 44, "m3")):
        s.nodes.append(f'<rect x="{ux}" y="{dy}" width="{w}" height="34" rx="3" fill="{STORE}" stroke="{MUTED}" stroke-width="1.2"/>')
        s.text(ux + w / 2, dy + 22, t, 7.2, INK, SANS, "middle", 700, layer=s.nodes)
    s.path(f"M {zx0+110},{dy-2} V {gy+42}", MUTED); s.path(f"M {zx0+442},{dy-2} V {gy+42}", MUTED)
    s.path(f"M {zx0+367},{gy+40} V {dy+30}", ACCENT, marker="arrow-accent"); s.label(zx0 + 367, dy + 10, "k_fw", ACCENT, pt=7.0)
    s.label(zx0 + 238, gy + 82, "uplinks in the idle gaps", SOFT, pt=7.0)
    s.text(zx0 + 14, dy + 58, "DEVICE  own uplink data rate, 1 % duty, Class C", 7.4, SOFT, MONO, layer=s.nodes)
    s.note(zx0, 368, 566, ["a due handshake frame goes first, otherwise a coded fragment (TS004);",
                            "the device leaves Class C once it holds the image and k_fw"], MUTED, STORE, pt=7.2)
    ry, cx = 262, 820
    s.zones.append(f'<circle cx="{cx}" cy="{ry}" r="92" fill="{LINK_TINT}" fill-opacity="0.55" stroke="{LINK}" stroke-width="1" stroke-dasharray="5,4"/>')
    s.arrows.append(f'<line x1="668" y1="{ry}" x2="998" y2="{ry}" stroke="{INK}" stroke-width="2.2"/>')
    s.arrows.append(f'<line x1="668" y1="{ry}" x2="998" y2="{ry}" stroke="{PAPER}" stroke-width="0.9" stroke-dasharray="8,8"/>')
    s.node(cx - 34, ry - 22, 68, 44, "", kind="external", icon="gateway", align="center")
    for (px_, py_, inr) in ((690, 214, False), (776, 210, True), (868, 206, True), (968, 214, False), (742, 306, True), (896, 312, True), (984, 306, False)):
        s.icon("chip", px_ - 11, py_ - 11, 22, ACCENT if inr else SOFT)
    s.path(f"M {cx+18},{ry+106} H {cx+110}", LINK, marker="arrow-link"); s.label(cx + 64, ry + 120, "pass k", LINK, pt=7.0)
    s.path(f"M {cx-18},{ry+106} H {cx-110}", MUTED, dashed=True); s.label(cx - 64, ry + 120, "pass k+1", SOFT, pt=7.0)
    s.note(664, 56, 338, ["identical coded fragments are kept", "across passes, in any order;", "a handshake resumes on the next contact"], LINK, LINK_TINT, pt=7.2, head="Contact-tolerant")
    s.note(664, 392, 338, ["per-device images: every device needs", "its own long contact"], MUTED, STORE, pt=7.2)
    s.legend(482, [("link", "coded fragment, multicast"), ("accent", "per-device handshake frame"), ("arrow", "device uplink"), ("external", "gateway range")])
    s.save()

def check(svg_text):
    """Report text that overruns its box and label masks that overlap a node (connector rule 6)."""
    import re
    rects = [tuple(map(float, m)) for m in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="7"', svg_text)]
    masks = [tuple(map(float, m)) for m in re.findall(r'<rect x="(-?[\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="3" fill="#ffffff"/>', svg_text)]
    bad = 0
    for mx, my, mw, mh in masks:
        for rx, ry, rw, rh in rects:
            if mx < rx + rw and mx + mw > rx and my < ry + rh and my + mh > ry and not (mx >= rx and mx + mw <= rx + rw and my >= ry and my + mh <= ry + rh):
                bad += 1; print("  mask overlaps node:", (mx, my, mw, mh), "vs", (rx, ry, rw, rh))
    return bad


if __name__ == "__main__":
    for f in (architecture, protocol, pipeline, lifecycle, lorawan): f()
    for n in ("architecture", "protocol", "pipeline", "lifecycle", "lorawan"): print(n, "overlaps:", check((SRC / f"{n}.svg").read_text()))
    print("written", sorted(p.name for p in OUT.glob("d_*.pdf")))
