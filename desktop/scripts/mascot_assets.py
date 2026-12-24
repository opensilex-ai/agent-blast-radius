"""Build the app's frogs and tray icons from the four dark hero SVGs.

    python3 scripts/mascot_assets.py

assets/mascot/source/ holds the finished artwork (Silex neon frog), unchanged. This writes
into assets/mascot/:
  frog-dark-{state}.svg    the artwork plus a little more life: eyes that look around
                           (and follow the scan light while scanning) and, now and then,
                           a stretch of the whole body
  frog-light-{state}.svg   the same for light backgrounds: darker tube, faint glow, dark
                           eyes, neon colours flowing through the body, and a sheen
                           that sweeps across now and then so it reads on white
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
LIGHT = {  # tube, body tint (neon, so the body reads on white), eyes
    "safe": ("#00A870", "#46FFB0", "#0B2A1E"),
    "scan": ("#00A870", "#46FFB0", "#0B2A1E"),
    "warn": ("#C27400", "#FFC53D", "#0B2A1E"),
    "high": ("#E0243A", "#FF4D5E", "#0B2A1E"),
}
SRC = DIR / "source"
# Light theme: colours that flow slowly through the body, plus a sheen that sweeps across now
# and then, so the glass looks lit from inside rather than flat.
FLOW = {
    "safe": ("#5CF2FF", "#46FFB0", "#B4FF5A"),
    "scan": ("#5CF2FF", "#46FFB0", "#B4FF5A"),
    "warn": ("#FFE45C", "#FFC53D", "#FF9440"),
    "high": ("#FF8A98", "#FF4D5E", "#FF4FB8"),
}
FLOW_CSS = """
.flow { animation: flow 9s linear infinite; }
@keyframes flow { from { transform: translate(0, 0); } to { transform: translate(-160px, -160px); } }
.sheen { animation: sheen 7s ease-in-out infinite; }
@keyframes sheen { 0% { transform: translateX(-260px); } 45%, 100% { transform: translateX(260px); } }
@media (prefers-reduced-motion: reduce) { .flow, .sheen { animation: none; } }
"""

# Extra motion, added to every frog. Eyes: pupils wander and roll (safe), track the
# sweep (scan), or the half-closed eyes glance side to side (warn, high). Body: an
# elastic stretch now and then. All of it stops under prefers-reduced-motion.
MOTION = """
.stretch { transform-box: fill-box; transform-origin: 50% 100%; animation: stretch 11s ease-in-out infinite; }
@keyframes stretch {
 0%, 74%, 100% { transform: none; }
 77% { transform: scale(0.96, 1.06); }
 80.5% { transform: scale(1.045, 0.94); }
 84% { transform: scale(0.985, 1.02); }
 87% { transform: none; }
}
.pupil { animation: look 9s ease-in-out infinite; }
@keyframes look {
 0%, 8% { transform: translate(0, 0); }
 12%, 24% { transform: translate(-6px, 4px); }
 28%, 40% { transform: translate(2px, 6px); }
 44% { transform: translate(-4px, 9px); }
 48% { transform: translate(-7px, 4px); }
 52% { transform: translate(-3px, -1px); }
 56% { transform: translate(2px, 1px); }
 60% { transform: translate(-1px, 7px); }
 64%, 100% { transform: translate(0, 0); }
}
.eyeball { transform-box: fill-box; transform-origin: 50% 50%; animation: glance 9s ease-in-out infinite; }
@keyframes glance {
 0%, 8% { transform: translate(0, 0); }
 12%, 24% { transform: translate(-1.6px, 0.6px); }
 28%, 40% { transform: translate(1.2px, 1px); }
 44%, 60% { transform: translate(-0.8px, 0.8px); }
 64%, 100% { transform: translate(0, 0); }
}
.lids .eyeball { animation-name: glance-lids; }
@keyframes glance-lids {
 0%, 10% { transform: translateX(0); }
 14%, 30% { transform: translateX(-3.5px); }
 34%, 50% { transform: translateX(3.5px); }
 54%, 100% { transform: translateX(0); }
}
.scan .pupil { animation: track 2s linear infinite; }
@keyframes track {
 0% { transform: translate(-6px, 2px); }
 25% { transform: translate(-3px, -5px); }
 50% { transform: translate(4px, -3px); }
 75% { transform: translate(2px, 6px); }
 100% { transform: translate(-6px, 2px); }
}
@media (prefers-reduced-motion: reduce) { .stretch, .pupil, .eyeball { animation: none; } }
"""


def add_motion(s, state):
    # pupils (safe, scan) and eyes
    s = re.sub(r'<circle (cx="(?:63|65|143|145)" cy="58" r="3.4")', r'<circle class="pupil" \1', s)
    s = re.sub(r'<(ellipse|path) ((?:[a-z-]+="[^"]*" )*?(?:cx="(?:60|140)" cy="64"|d="M(?:49|129) ))', r'<\1 class="eyeball" \2', s)
    s = s.replace("</style>", MOTION + "</style>", 1)
    # everything drawn goes in one group that can stretch
    s = re.sub(r"(</style>)", r'\1<g class="stretch' + (" lids" if state in ("warn", "high") else "") + (" scan" if state == "scan" else "") + '">', s, count=1)
    s = s.replace("<metadata>", "</g><metadata>", 1) if "<metadata>" in s else s.replace("</svg>", "</g></svg>")
    return s


def dark_svg(state):
    s = (SRC / f"frog-dark-{state}.svg").read_text(encoding="utf-8")
    s = re.sub(r"<metadata>.*?</metadata>", "", s, flags=re.S)  # provenance stays with the unchanged source file
    s = s.replace(' xmlns:c2pa="http://c2pa.org/manifest"', "")
    s = re.sub(r'aria-label="[^"]*"', f'aria-label="Neon frog, {state}"', s)
    (DIR / f"frog-dark-{state}.svg").write_text(add_motion(s, state), encoding="utf-8")
BODY = "M100 54 C118 54 129 24 143 24 C159 24 170 46 170 66 C170 86 160 98 160 112 C160 128 172 138 172 158 C172 180 136 182 100 182 C64 182 28 180 28 158 C28 138 40 128 40 112 C40 98 30 86 30 66 C30 46 41 24 57 24 C71 24 82 54 100 54Z"


def light_svg(state):
    tube, glow, core = DARK[state]
    ltube, body, eye = LIGHT[state]
    s = (SRC / f"frog-dark-{state}.svg").read_text(encoding="utf-8")
    s = re.sub(r"<metadata>.*?</metadata>", "", s, flags=re.S)  # provenance stays with the unchanged source file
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
    # body: a clearly tinted neon glass, stronger at the top, so it reads on white
    def tint(m):
        g = m.group(1)
        g = re.sub(r'(<stop offset="0") stop-color="[^"]+" stop-opacity="[0-9.]+"', rf'\1 stop-color="{body}" stop-opacity="0.42"', g)
        g = re.sub(r'(<stop offset="1") stop-color="[^"]+" stop-opacity="[0-9.]+"', rf'\1 stop-color="{body}" stop-opacity="0.26"', g)
        return g
    s = re.sub(r'(<linearGradient id="ffg".*?</linearGradient>)', tint, s, flags=re.S)
    a, b, c = FLOW[state]
    stops = "".join(f'<stop offset="{o}" stop-color="{col}"></stop>' for o, col in ((0, a), (0.33, b), (0.66, c), (1, a)))
    s = s.replace("</defs>", f'<linearGradient id="flowg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="160" y2="160" spreadMethod="repeat">{stops}</linearGradient>'
                  '<linearGradient id="sheeng" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0"></stop>'
                  '<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.75"></stop><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"></stop></linearGradient></defs>', 1)
    # the flowing colour and the sheen sit inside the body, under the grid and the outline
    s = s.replace('fill="url(#ffg)"></path>', 'fill="url(#ffg)"></path><g clip-path="url(#fc)"><rect class="flow" x="-460" y="-460" width="960" height="960" fill="url(#flowg)" opacity="0.5"></rect>'
                  '<rect class="sheen" x="40" y="-20" width="60" height="240" fill="url(#sheeng)" transform="skewX(-18)"></rect></g>', 1)
    s = s.replace("</style>", FLOW_CSS + "</style>", 1)
    s = s.replace(f'stroke="{core}" stroke-width="1.2"', 'stroke="#FFFFFF" stroke-opacity="0.85" stroke-width="1.2"')
    s = s.replace('stroke="#07110D"', 'stroke="#FFFFFF"').replace('fill="#07110D"', 'fill="#FFFFFF"')
    s = s.replace('fill-opacity="0.34"', 'fill-opacity="0.22"')
    for c in (core, glow, tube):
        s = s.replace(c, ltube)
    s = s.replace(f'stop-color="{ltube}" stop-opacity="0.42"', f'stop-color="{body}" stop-opacity="0.42"').replace(f'stop-color="{ltube}" stop-opacity="0.26"', f'stop-color="{body}" stop-opacity="0.26"')
    (DIR / f"frog-light-{state}.svg").write_text(add_motion(s, state), encoding="utf-8")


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
        dark_svg(st)
        light_svg(st)
    for theme in ("dark", "light"):
        for st in STATES:
            for size in (16, 32, 64):
                tray(theme, st, size).save(DIR / f"tray-{theme}-{st}-{size}.png")
                tray(theme, st, size * 2).save(DIR / f"tray-{theme}-{st}-{size}@2x.png")
    print("wrote", len(list(DIR.iterdir())), "files in", DIR)


if __name__ == "__main__":
    main()
