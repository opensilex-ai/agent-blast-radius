"""Build the light-theme frogs and the tray icons from the four dark hero SVGs.

    python3 scripts/mascot_assets.py

The dark heroes in assets/mascot/ are the finished artwork (Silex neon frog) and are not
edited. This writes, next to them:
  frog-light-{state}.svg   for light backgrounds: darker tube, faint glow, dark eyes
  tray-{dark|light}-{state}-{16|32|64}.png and @2x   menu bar / tray icons
Tray icons are simplified: outline colour, how full the body is, and the eye shape tell
the states apart, readable at 16px. Needs Pillow; the app itself needs nothing.
"""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw

DIR = Path(__file__).resolve().parent.parent / "assets" / "mascot"
STATES = ["safe", "scan", "warn", "high"]
DARK = {  # tube, glow, core (from the art's colour table)
    "safe": ("#46FFB0", "#2BFF9C", "#E9FFF5"),
    "scan": ("#46FFB0", "#2BFF9C", "#E9FFF5"),
    "warn": ("#FFC53D", "#FFB020", "#FFF4D6"),
    "high": ("#FF4D5E", "#FF2A3D", "#FFE3E6"),
}
LIGHT = {  # tube, body, eyes
    "safe": ("#00A870", "#EDFFF6", "#0B2A1E"),
    "scan": ("#00A870", "#EDFFF6", "#0B2A1E"),
    "warn": ("#C27400", "#FFF6E3", "#0B2A1E"),
    "high": ("#E0243A", "#FFECEE", "#0B2A1E"),
}
BODY = "M100 54 C118 54 129 24 143 24 C159 24 170 46 170 66 C170 86 160 98 160 112 C160 128 172 138 172 158 C172 180 136 182 100 182 C64 182 28 180 28 158 C28 138 40 128 40 112 C40 98 30 86 30 66 C30 46 41 24 57 24 C71 24 82 54 100 54Z"


def light_svg(state):
    tube, glow, core = DARK[state]
    ltube, body, eye = LIGHT[state]
    s = (DIR / f"frog-dark-{state}.svg").read_text(encoding="utf-8")
    s = re.sub(r"<metadata>.*?</metadata>", "", s, flags=re.S)  # provenance belongs to the dark original
    s = s.replace(' xmlns:c2pa="http://c2pa.org/manifest"', "")
    s = re.sub(r'aria-label="[^"]*"', f'aria-label="Neon frog, {state}"', s)

    def glow_tag(m):  # glow layers: same shapes, tube colour, barely there
        t = m.group(0)
        t = re.sub(r'(stroke|fill)="#[0-9A-Fa-f]{6}"', lambda c: f'{c.group(1)}="{ltube}"', t)
        t = re.sub(r'stroke-opacity="[0-9.]+"', 'stroke-opacity="0.16"', t)
        if 'fill="' + ltube in t and "fill-opacity" not in t:
            t = t.replace("<path", '<path fill-opacity="0.14"', 1).replace("<ellipse", '<ellipse fill-opacity="0.14"', 1)
        return t
    s = re.sub(r"<[^>]*filter=\"url\(#fgl\)\"[^>]*>", glow_tag, s)
    # eyes: the pale eye shapes go dark; pupils go light
    s = re.sub(r'(<ellipse cx="(?:60|140)" cy="64"[^>]*fill=")' + core, r"\g<1>" + eye, s)
    s = re.sub(r'(<path d="M(?:49|129) [^"]*"[^>]*fill=")' + core, r"\g<1>" + eye, s)
    s = s.replace('fill="#07110D" fill-opacity="0.55"', 'fill="#FFFFFF" fill-opacity="0.9"')
    # body: a solid light fill instead of a tinted glass
    s = re.sub(r'(<linearGradient id="ffg".*?</linearGradient>)',
               lambda m: re.sub(r'stop-color="[^"]+" stop-opacity="[0-9.]+"', f'stop-color="{body}" stop-opacity="1"', m.group(1)), s, flags=re.S)
    s = s.replace(f'stroke="{core}" stroke-width="1.2"', 'stroke="#FFFFFF" stroke-opacity="0.85" stroke-width="1.2"')
    s = s.replace('stroke="#07110D"', 'stroke="#FFFFFF"').replace('fill="#07110D"', 'fill="#FFFFFF"')
    s = s.replace('fill-opacity="0.34"', 'fill-opacity="0.22"')
    for c in (core, glow, tube):
        s = s.replace(c, ltube)
    (DIR / f"frog-light-{state}.svg").write_text(s, encoding="utf-8")


def flatten(d, steps=24):
    tok = re.findall(r"[MCZ]|-?[0-9.]+", d)
    pts, i, cur = [], 0, None
    while i < len(tok):
        t = tok[i]
        if t == "M":
            cur = (float(tok[i + 1]), float(tok[i + 2])); pts.append(cur); i += 3
        elif t == "C":
            p1, p2, p3 = [(float(tok[i + 1 + 2 * k]), float(tok[i + 2 + 2 * k])) for k in range(3)]
            for n in range(1, steps + 1):
                u = n / steps
                pts.append(tuple((1 - u) ** 3 * cur[j] + 3 * (1 - u) ** 2 * u * p1[j] + 3 * (1 - u) * u * u * p2[j] + u ** 3 * p3[j] for j in (0, 1)))
            cur = p3; i += 7
        else:
            i += 1
    return pts


def hexrgb(h, a=255):
    return tuple(int(h[k:k + 2], 16) for k in (1, 3, 5)) + (a,)


def tray(theme, state, size):
    S = 8  # supersample
    W = size * S
    box = (16, 16, 184, 190)  # body bounds in art units, padded
    sc = W / max(box[2] - box[0], box[3] - box[1])
    ox = (W - (box[2] - box[0]) * sc) / 2 - box[0] * sc
    oy = (W - (box[3] - box[1]) * sc) / 2 - box[1] * sc
    P = lambda x, y: (ox + x * sc, oy + y * sc)
    if theme == "dark":
        tube, eye = DARK[state][0], DARK[state][2]
        fill = hexrgb(DARK[state][0], 150)
    else:
        tube = LIGHT[state][0]
        eye = "#2A0006" if state == "high" else LIGHT[state][2]
        fill = hexrgb(LIGHT[state][0], 120)
    body = [P(x, y) for x, y in flatten(BODY)]
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # how full: safe and scan empty, warn half, high full
    level = {"safe": None, "scan": None, "warn": 112, "high": 46}[state]
    if level is not None:
        mask = Image.new("L", (W, W), 0)
        ImageDraw.Draw(mask).polygon(body, fill=255)
        cut = Image.new("L", (W, W), 0)
        ImageDraw.Draw(cut).rectangle((0, P(0, level)[1], W, W), fill=255)
        layer = Image.new("RGBA", (W, W), fill)
        img.paste(layer, (0, 0), Image.fromarray(__import__("numpy").minimum(__import__("numpy").asarray(mask), __import__("numpy").asarray(cut))))
    d = ImageDraw.Draw(img)
    lw = max(int(sc * (15 if size <= 16 else 11)), 2)
    d.line(body + [body[0]], fill=hexrgb(tube), width=lw, joint="curve")
    # eyes, drawn a little bigger than the art so they survive 16px
    k = 1.35
    for cx in (60, 140):
        cy = 66
        if state in ("safe", "scan"):
            d.ellipse((*P(cx - 11 * k, cy - 15 * k), *P(cx + 11 * k, cy + 15 * k)), fill=hexrgb(eye))
        elif state == "warn":  # half-closed: the lower half of an oval
            d.pieslice((*P(cx - 12 * k, cy - 12 * k), *P(cx + 12 * k, cy + 12 * k)), 0, 180, fill=hexrgb(eye))
        else:  # angry: slanted top edge
            inner = 1 if cx == 60 else -1
            pts = [P(cx - 12 * k, cy - (2 if inner > 0 else 12) * k), P(cx + 12 * k, cy - (12 if inner > 0 else 2) * k)]
            pts += [P(cx + 12 * k * math.cos(a), cy + 12 * k * math.sin(a)) for a in [i * math.pi / 12 for i in range(0, 13)]]
            d.polygon(pts, fill=hexrgb(eye))
    if state == "scan":  # a thick sweep needle from the mouth
        a = math.radians(-50)
        c = P(100, 112)
        r = 66 * sc
        d.line((c, (c[0] + r * math.cos(a), c[1] + r * math.sin(a))), fill=hexrgb(tube), width=lw)
        d.ellipse((c[0] - lw, c[1] - lw, c[0] + lw, c[1] + lw), fill=hexrgb(tube))
    return img.resize((size, size), Image.LANCZOS)


def main():
    for st in STATES:
        light_svg(st)
    for theme in ("dark", "light"):
        for st in STATES:
            for size in (16, 32, 64):
                tray(theme, st, size).save(DIR / f"tray-{theme}-{st}-{size}.png")
                tray(theme, st, size * 2).save(DIR / f"tray-{theme}-{st}-{size}@2x.png")
    print("wrote", len(list(DIR.iterdir())), "files in", DIR)


if __name__ == "__main__":
    main()
