"""Draw the README pictures from real scans.

    python docs/art/readme_art.py

Nothing here is typed in by hand: agents, servers, kinds of access, approval
states, scores and terminal text all come from running the tool on its bundled
demo and on examples/acme-api.

    demo       `silex-blast-radius --demo` with its real output, read in three steps, then
               the text turns into the desktop frog and a click opens the app's panel
    reach      the same scan as a map: agents, their tools, and what each tool can reach
    story      the same scan in five short scenes (not in the README now)
    compare    examples/acme-api before and after the fixes the tool suggests, as two scores and what changed
    badge-*    the three facts under the title

demo, reach, story and compare come in four files each: a wide one for desktop, a
narrow one laid out for phones, and a dark version of both for GitHub's dark
theme. The README picks one with <picture>.

The wheel is the score. Each slice is one kind of access, as wide as its weight
in the score. Its area is the factor the score uses: full with no approval,
half if pre-approved for a narrow scope, a fifth if it asks first. So the filled
share of the wheel is the score out of 100.

Every file is plain SVG with CSS animation inside: no script, no web font, no
outside request, so GitHub plays it in an <img>. Text is drawn as letter shapes
(glyphs.json), which look the same everywhere. Readers who ask for less motion
get the finished picture.
"""

from __future__ import annotations

import base64
import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "docs" / "art"
sys.path.insert(0, str(ROOT / "src"))

from agent_blast_radius import render  # noqa: E402
from agent_blast_radius.analyze import EXFIL_ORDER, INPUT_ORDER, PRIVATE_ORDER, _pick  # noqa: E402
from agent_blast_radius.model import WEIGHTS, CAPABILITIES, _factor, grade  # noqa: E402
from agent_blast_radius.scan import scan  # noqa: E402

E = html.escape
GLYPHS = json.loads((ART / "glyphs.json").read_text(encoding="utf-8"))

# Silex's colours. White ground with a lavender light at the top, violet and blue for the brand, red for
# high risk only. The dark set keeps the hues.
THEMES = {
    "light": dict(bg="#FFFFFF", ink="#1F1D33", label="#25223A", body="#4A4466", mute="#5D577A", hair="#DFDAF2", line="#E7E5F2", soft="#F7F5FD", slot="#F3F1FB", track="#EAE6F5",
                  desk="#EEEAFD", ring="#CBC5E0", arrow="#605880", outer="#FEFDFF", halo="#EFE9FD", halo_o=1, never="#5B3FA8", asks="#9DA8BE",
                  risk="#8E1230", score="#A02843", number="#262244", risk_mark="#F47576", risk_fill="#FDEDF1", warn="#6B3F04", warn_mark="#F5BE62", good="#0A5238", beam="#6FD3B4"),
    "dark": dict(bg="#0D1117", ink="#F1EFF6", label="#E4E0EC", body="#B6B0C4", mute="#A09AB0", hair="#2C2A38", line="#252332", soft="#171622", slot="#1A1926", track="#272536",
                 desk="#151422", ring="#444056", arrow="#8A859A", outer="#11111C", halo="#7D5FD0", halo_o=.24, never="#BBA6EC", asks="#5B5670",
                 risk="#F598A6", score="#F598A6", number="#F1EFF6", risk_mark="#F47576", risk_fill="#2B1A24", warn="#F0C67E", warn_mark="#F5BE62", good="#93DFC4", beam="#6FD3B4"),
}
# The material: a pearl sheen. Each block runs through these stops from its upper left to its lower
# right, a lilac corner, a cream band, the hue, then a cooler end. One block per answer to "does it
# ask?", red for high risk, and tints for buttons and badges. Then the words on it and its border.
AT = (.05, .13, .19, .27, .35, .45, .56, .67, .76, .86, 1)
PEARL = {
    "free": ("#F4DEFA", "#F9EAF5", "#FEF4E9", "#FEE5CD", "#FDDAC6", "#FAD0C6", "#FCCCC0", "#F9BFB5", "#F7BFBC", "#F4C5D0", "#F9D8DC"),
    "some": ("#F0E1F5", "#F8F0EA", "#FEF8DC", "#FEEDC2", "#FDE5B9", "#FCE2B8", "#FEE5B8", "#FEDAA4", "#FED5A2", "#FED9BD", "#FEE4CE"),
    "asks": ("#E6E9FD", "#E9F4FA", "#ECFBF1", "#D8F6E5", "#CBF1E2", "#C6EEE6", "#BEEDDE", "#B1E8D8", "#AFE7D9", "#BEE9E6", "#D3F1EC"),
    "high": ("#F1DDFB", "#F8E6F4", "#FDEBEA", "#FCD6D8", "#FABFC6", "#F7A9B4", "#F594A2", "#F1859A", "#EE8FAA", "#EDA9C6", "#F3C6DA"),
    "violet": ("#E6E6FE", "#EFEDFE", "#F5F0FE", "#EADFFD", "#DCCDFB", "#D2C0F9", "#CDBAF8", "#C5B4F8", "#C2BCF9", "#C8CEFB", "#DADFFC"),
    "blue": ("#EDE5FE", "#EEEEFE", "#ECF5FE", "#DDEBFE", "#CBE0FD", "#C0D8FC", "#B8D2FB", "#B0CCFA", "#B2D4F8", "#BFE2F6", "#D3EDF6"),
}
INK = {"free": "#6E2207", "some": "#6B3F04", "asks": "#0A5238", "high": "#560518", "violet": "#4B2F96", "blue": "#244787"}
EDGE = {"free": "#F58F86", "some": "#F3B45C", "asks": "#62CDB0", "high": "#F0607C", "violet": "#A98BF2", "blue": "#7FA8F2"}
# Dark mode: the same blocks, a touch dimmer. Buttons and badges turn deep instead, with pale words.
DEEP = {"violet": (("#2B2650", "#3A2F6A", "#4C3D85", "#3B3A78"), "#E0D5FC"), "blue": (("#25294F", "#27406B", "#2F5288", "#2A5272"), "#D2E2FC"),
        "green": (("#24304A", "#1E4A44", "#28604F", "#25565C"), "#C9F3E3")}
# Score bars: along the bar, from the hue to a paler neighbour.
BAR = {"high": ("#F47576", "#F6AAB1"), "brand": ("#AB75FA", "#80A7FA"), "low": ("#62D0AE", "#A5E8D2"), "moderate": ("#F7BC58", "#FDDD9F")}
# Small loose pieces: the packed terminal rows and the puff.
BITS = ("#C9A6FB", "#9DB9FB", "#FBB7A6", "#A5E8D2", "#F3B5DB", "#FDD68F")
LABEL = {
    "shell": "Shell", "fs_write": "Write files", "fs_read": "Read files", "secrets": "Credentials", "code_host": "Code hosts",
    "messaging": "Messages", "data_store": "Databases", "docs": "Docs", "cloud": "Cloud", "payments": "Payments",
    "browser": "Browser", "network": "Network",
}
AGENT = {"claude-code": "Claude Code", "codex": "Codex", "cursor": "Cursor"}
EASE = "cubic-bezier(.3,0,.1,1)"


# ---------------------------------------------------------------- drawing
class Art:
    """One SVG file: its letters, its keyframes and its markup."""

    def __init__(self, W: int, H: int, theme: str, title: str, period: float = 0):
        self.W, self.H, self.c, self.title, self.P = W, H, THEMES[theme], title, period
        self.used: dict[str, str] = {}
        self.images: dict[str, str] = {}
        self.rules: list[str] = []
        self.names: dict[str, str] = {}
        self.o: list[str] = []

    def add(self, *s: str) -> None:
        self.o.extend(s)

    # text ------------------------------------------------------------
    @staticmethod
    def width(s: str, size: float, font: str = "r", track: float = 0) -> float:
        f = GLYPHS[font]
        n = sum(f["adv"][ch] for ch in s) + sum(f["kern"].get(s[i:i + 2], 0) for i in range(len(s) - 1))
        return n * size / 1000 + track * size * len(s)

    def text(self, x: float, y: float, s: str, size: float, fill: str, font: str = "r", anchor: str = "start", track: float = 0) -> str:
        f = GLYPHS[font]
        w = self.width(s, size, font, track)
        x -= w if anchor == "end" else w / 2 if anchor == "middle" else 0
        k, pen, parts = size / 1000, 0.0, []
        for i, ch in enumerate(s):
            if ch in f["path"]:
                gid = f"{font}{ord(ch):x}"
                self.used[gid] = f["path"][ch]
                parts.append(f'<use href="#{gid}" x="{round(pen)}"/>')
            pen += f["adv"][ch] + f["kern"].get(s[i:i + 2], 0) + track * 1000
        return f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.4g})" fill="{fill}">{"".join(parts)}</g>'

    # motion ----------------------------------------------------------
    def anim(self, frames, ease: str = EASE) -> str:
        """frames: (seconds, css). Everything shares one clock, so scenes stay in step.
        Frames that stop early hold their last value; frames past the end are dropped."""
        frames = [*frames, (self.P, frames[-1][1])] if frames[-1][0] < self.P else frames
        frames = frames[:next(i for i, f in enumerate(frames) if f[0] >= self.P) + 1] if max(f[0] for f in frames) > self.P else frames
        body = "".join(f"{min(100, max(0, t / self.P * 100)):.2f}%{{{css}}}" for t, css in frames)
        key = body + ease
        if key not in self.names:
            self.names[key] = f"a{len(self.names)}"
            self.rules.append(f"@keyframes {self.names[key]}{{{body}}}"
                              f".{self.names[key]}{{animation:{self.names[key]} {self.P:g}s {ease} infinite}}")
        return f'class="{self.names[key]}"'

    def loop(self, body: str, seconds: float, ease: str = "ease-in-out") -> str:
        """A small motion on its own clock, such as a hop."""
        name = f"l{len(self.rules)}"
        self.rules.append(f"@keyframes {name}{{{body}}}.{name}{{animation:{name} {seconds:g}s {ease} infinite}}")
        return f'class="{name}"'

    def show(self, t0: float, t1: float, rise: float = 0, fade: float = .45, still: bool | None = None) -> str:
        """Visible between t0 and t1. `still` says whether it belongs in the still picture for
        readers who turn motion off; by default that is the end of the loop."""
        off, on = f"opacity:0;transform:translateY({rise}px)" if rise else "opacity:0", "opacity:1;transform:none" if rise else "opacity:1"
        out = "opacity:0;transform:none" if rise else "opacity:0"
        fr = [(0, off), (t0, off), (t0 + fade, on), (t1 - .3, on), (t1, out), (self.P, out)]
        keep = t1 >= self.P - .01 if still is None else still
        return ("" if keep else 'opacity="0" ') + self.anim(fr)

    def comes(self, t: float, dur: float = .45, off: str = "opacity:0", on: str = "opacity:1") -> str:
        """Arrives at time t and stays for the long rest, then steps back just before the loop."""
        return self.anim([(0, off), (t, off), (t + dur, on), (self.P - .7, on), (self.P - .1, off), (self.P, off)])

    def goes(self, t: float, dur: float = .3) -> str:
        """The reverse: there at the start, gone from time t. Not in the still picture."""
        return 'opacity="0" ' + self.comes(t, dur, "opacity:1", "opacity:0")

    def drawn(self, t: float, dur: float) -> str:
        """A line drawn from its start at time t."""
        return 'pathLength="1" stroke-dasharray="1 1" ' + self.comes(t, dur, "stroke-dashoffset:1", "stroke-dashoffset:0")

    def ticks(self, x: float, y: float, runs, size: float, fill: str, anchor: str = "start") -> str:
        """A score that runs through (start, seconds, from, to), one number at a time. The last one stays."""
        steps = [(runs[0][2], 0.0)]
        for t, dur, a, b in runs:
            steps += [(v, t + dur * (i + 1) / abs(b - a)) for i, v in enumerate(range(a, b, 1 if b > a else -1)[1:] if abs(b - a) > 1 else [])] + [(b, t + dur)]
        out = []
        for i, (v, t) in enumerate(steps):
            end = steps[i + 1][1] if i + 1 < len(steps) else self.P - .4
            fr = [(0, "opacity:1"), (end, "opacity:0"), (self.P - .4, "opacity:1"), (self.P, "opacity:1")] if not i else [(0, "opacity:0"), (t, "opacity:1"), (end, "opacity:0"), (self.P, "opacity:0")]
            out.append(f'<g {"" if i + 1 == len(steps) else chr(111) + "pacity=" + chr(34) + "0" + chr(34) + " "}{self.anim(fr, "steps(1,end)")}>' + self.text(x, y, str(v), size, fill, "h", anchor, -.044) + "</g>")
        return "".join(out)

    def svg(self, frame: bool = True, card: float = 0) -> str:
        c, W, H = self.c, self.W, self.H
        defs = "".join(f'<path id="{g}" d="{d}"/>' for g, d in sorted(self.used.items())) + "".join(self.images.values())
        css = "".join(self.rules) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}.mo{display:none}}" if self.rules else ""
        box = (f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="{card * .083 if card else 11.5:.1f}" fill="{"url(#outer)" if card else c["bg"]}" stroke="{c["hair"]}"/>' if frame else "")
        if card:  # the card: white, with a faint violet light at the top, `card` pixels deep
            defs += (f'<linearGradient id="outer" x2="1" y2="1"><stop offset=".72" stop-color="{c["bg"]}"/><stop offset="1" stop-color="{c["outer"]}"/></linearGradient>'
                     f'<radialGradient id="halo" cx=".68" cy="0" r=".95"><stop stop-color="{c["halo"]}" stop-opacity="{c["halo_o"]}"/><stop offset=".4" stop-color="{c["halo"]}" stop-opacity="{c["halo_o"] * .5:.2f}"/><stop offset="1" stop-color="{c["halo"]}" stop-opacity="0"/></radialGradient>')
            box += f'<rect x="1" y="1" width="{W - 2}" height="{card}" rx="{card * .083 - .5:.1f}" fill="url(#halo)"/>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img">'
                f"<title>{E(self.title)}</title>" + (f"<style>{css}</style>" if css else "") + f"<defs>{defs}</defs>{box}"
                + "\n".join(self.o) + "</svg>\n")

    # small parts -----------------------------------------------------
    def progress(self, x: float, y: float, cuts: list[float], seg: float = 40) -> None:
        """One short bar per scene; the current one fills."""
        c = self.c
        for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
            xx = x + i * (seg + 6)
            fill = self.anim([(0, "transform:scaleX(0)"), (a, "transform:scaleX(0)"), (b, "transform:scaleX(1)"),
                              (self.P - .01, "transform:scaleX(1)"), (self.P, "transform:scaleX(0)")], "linear")
            self.add(f'<g class="mo"><rect x="{xx}" y="{y}" width="{seg}" height="2.5" rx="1.25" fill="{c["hair"]}"/>'
                     f'<g transform="translate({xx} {y})"><rect {fill} width="{seg}" height="2.5" rx="1.25" fill="{c["ink"]}"/></g></g>')

    def count(self, x: float, y: float, a: int, b: int, size: float, t0: float, t1: float, dur: float = 1.0, steps: int = 9,
              start: float | None = None) -> str:
        """A number that runs from a to b and stays."""
        vals = list(dict.fromkeys(round(a + (b - a) * (1 - (1 - i / steps) ** 2)) for i in range(steps + 1)))
        d, out = dur / max(1, len(vals) - 1), []
        for i, v in enumerate(vals):
            s = t0 + i * d if i else (t0 if start is None else start)
            e = t0 + (i + 1) * d if i < len(vals) - 1 else t1
            last = i == len(vals) - 1
            if last:
                fr = [(0, "opacity:0"), (s, "opacity:0"), (s + .01, "opacity:1"), (e - .3, "opacity:1"), (e, "opacity:0"), (self.P, "opacity:0")]
            else:
                fr = [(0, "opacity:0"), (s, "opacity:0"), (s + .01, "opacity:1"), (e, "opacity:1"), (e + .01, "opacity:0"), (self.P, "opacity:0")]
            keep = last and t1 >= self.P - .01
            out.append(f'<g {"" if keep else chr(111) + "pacity=" + chr(34) + "0" + chr(34) + " "}{self.anim(fr, "linear")}>'
                       + self.text(x, y, str(v), size, self.c["ink"], "d", "middle", -.02) + "</g>")
        return "".join(out)


class Wheel:
    """Twelve slices around a centre. Angle is weight, area is how freely the agent can act."""

    def __init__(self, art: Art, cx: float, cy: float, R: float, hole: float = .34):
        self.a, self.cx, self.cy, self.R, self.r0 = art, cx, cy, R, R * hole
        total, at = sum(WEIGHTS.values()), -math.pi / 2
        self.span = {}
        for cap in CAPABILITIES:
            w = 2 * math.pi * WEIGHTS[cap] / total
            self.span[cap] = (at, at + w)
            at += w

    def radius(self, factor: float) -> float:
        return math.sqrt(self.r0**2 + factor * (self.R**2 - self.r0**2)) if factor else 0

    def mid(self, cap: str) -> float:
        return sum(self.span[cap]) / 2

    def pt(self, ang: float, r: float) -> tuple[float, float]:
        return r * math.cos(ang), r * math.sin(ang)

    def piece(self, cap: str, low: float, high: float, gap: float = 2.6, corner: float = 4) -> str:
        """The part of a slice between two radii as a soft-cornered piece, half a gap in from each spoke."""
        return piece(*self.span[cap], low, high, gap, corner)

    def open(self) -> str:
        return f'<g transform="translate({self.cx} {self.cy})">'

    def slots(self) -> str:
        """The empty tray: twelve full-size places, so what is not filled can be read as well."""
        return f'<path d="{"".join(self.piece(cap, self.r0 + 3, self.R) for cap in CAPABILITIES)}" fill="{self.a.c["slot"]}"/>'

    def hub(self) -> str:
        c = self.a.c
        return f'<circle r="{self.r0 - 1:.1f}" fill="{c["bg"]}" stroke="{c["ring"]}"/>'

    def labels(self, size: float, gap: float, colour=None, caps=None) -> str:
        """Labels sit around the wheel, in the wheel's own coordinates."""
        out = ""
        for cap in caps or CAPABILITIES:
            m = self.mid(cap)
            x, y = self.pt(m, self.R + gap)
            cos = math.cos(m)
            anchor = "middle" if abs(cos) < .22 else "start" if cos > 0 else "end"
            y += size * .36 + (math.sin(m) * size * .35 if abs(cos) < .6 else 0)
            col = colour(cap) if colour else self.a.c["body"]
            out += self.a.text(x, y, LABEL[cap], size, col, "m", anchor)
        return out


def piece(a: float, b: float, r: float, R: float, gap: float, corner: float) -> str:
    """A ring segment from angle a to b and radius r to R. The sides run parallel to the spokes, so the
    gap is even from hub to rim, and every corner is a true arc that touches both of its edges."""
    d, h = gap / 2, math.sin((b - a) / 2)
    fit = lambda rad, s: (rad * h - d) / (1 + s * h)  # noqa: E731  largest corner that fits the width here
    q1 = min(corner, (R - r) / 2, max(.5, fit(R, 1)))
    q0 = min(corner * .8, (R - r) / 2, fit(r, -1))
    if q0 < 2:  # a very thin slice starts a little further out, with a round tip as wide as it can be
        starts = [(q, (d + q) / h - q) for q in (2, 1.5, 1.1, .8, .5)]
        q0, r = next((x for x in starts if x[1] <= r + .4 * (R - r)), starts[-1])
        r = max(r, starts[-1][1])
        q1 = min(q1, (R - r) / 2)
    out = []
    for rad, q, s in ((r, q0, 1), (R, q1, -1)):  # corner centres, then where they touch the side and the arc
        m, v = rad + s * q, d + q
        out.append((math.sqrt(m * m - v * v), math.asin(min(1, v / m)), rad, q))
    pt = lambda ang, x, y=0: f"{x * math.cos(ang) - y * math.sin(ang):.1f} {x * math.sin(ang) + y * math.cos(ang):.1f}"  # noqa: E731
    (u0, t0, _, _), (u1, t1, _, _) = out
    return (f"M{pt(a, u0, d)}L{pt(a, u1, d)}A{q1:.1f} {q1:.1f} 0 0 1 {pt(a + t1, R)}A{R:.1f} {R:.1f} 0 0 1 {pt(b - t1, R)}A{q1:.1f} {q1:.1f} 0 0 1 {pt(b, u1, -d)}"
            f"L{pt(b, u0, -d)}A{q0:.1f} {q0:.1f} 0 0 1 {pt(b - t0, r)}A{r:.1f} {r:.1f} 0 0 0 {pt(a + t0, r)}A{q0:.1f} {q0:.1f} 0 0 1 {pt(a, u0, d)}Z")


class Gel:
    """The material, drawn. The colour runs in one slanted gradient, as the light does on pearl, with a
    thin border of the same hue and a pale line inside it. It is solid, so the words stay readable."""

    def __init__(self, art: Art):
        self.a, self.light, self.o = art, art.c["bg"] == "#FFFFFF", []

    def stops(self, kind: str) -> list[tuple[float, str]]:
        kind = "asks" if kind == "green" and self.light else kind
        if not self.light and kind in DEEP:
            return list(zip((0, .35, .75, 1), DEEP[kind][0]))
        return list(zip(AT, PEARL[kind] if self.light else (mix(s, "#0D1117", .05) for s in PEARL[kind])))

    def ink(self, kind: str) -> str:
        return DEEP[kind][1] if not self.light and kind in DEEP else INK["asks" if kind == "green" else kind]

    def edge(self, kind: str) -> str:
        return EDGE["asks" if kind == "green" else kind]

    def fill(self, kind: str) -> str:
        if f"g-{kind}" not in self.a.images:
            stops = "".join(f'<stop offset="{o}" stop-color="{s}"/>' for o, s in self.stops(kind))
            self.a.images[f"g-{kind}"] = f'<linearGradient id="g-{kind}" x1="0" y1="0" x2="1.16" y2=".76">{stops}</linearGradient>'
        return f"url(#g-{kind})"

    def slice(self, a: float, b: float, r: float, R: float, kind: str, motion: str = "") -> None:
        """A piece of the wheel."""
        inner = (f'<path d="{piece(a, b, r + 1.3, R - 1.3, 5.2, 3)}" fill="none" stroke="#fff" stroke-opacity="{.55 if self.light else .3}" stroke-width=".9"/>' if (b - a) * R > 20 else "")
        self.o.append(f'<g {motion}><path d="{piece(a, b, r, R, 2.6, 4)}" fill="{self.fill(kind)}" stroke="{self.edge(kind)}" stroke-opacity="{.5 if self.light else .3}" stroke-width=".9"/>{inner}</g>')

    def box(self, x: float, y: float, w: float, h: float, rx: float, kind: str, motion: str = "", shadow: bool = False) -> str:
        """A label. The shadow is a shape of its own, so the browser never blurs the label with it."""
        fill, edge = self.fill(kind), self.edge(kind)
        at = lambda i: f'x="{x + i:.1f}" y="{y + i:.1f}" width="{w - 2 * i:.1f}" height="{h - 2 * i:.1f}" rx="{rx - i:.1f}"'  # noqa: E731
        under = ""
        if shadow:
            self.a.images["blur"] = '<filter id="blur" x="-.1" y="-.5" width="1.2" height="2"><feGaussianBlur stdDeviation="3.2"/></filter>'
            under = f'<rect x="{x + 2:.1f}" y="{y + 3:.1f}" width="{w - 4:.1f}" height="{h}" rx="{rx}" fill="{edge if self.light else "#000"}" fill-opacity="{.16 if self.light else .35}" filter="url(#blur)"/>'
        return (f'<g {motion}>{under}<rect {at(0)} fill="{fill}" stroke="{edge}" stroke-opacity="{.24 if self.light else .3}" stroke-width=".9"/>'
                f'<rect {at(1.3)} fill="none" stroke="#fff" stroke-opacity="{.3 if self.light else .2}" stroke-width=".9"/>'
                f'<path d="M{x + rx + 1:.1f} {y + 1.4:.1f}H{x + w - rx - 1:.1f}" stroke="#fff" stroke-opacity="{.75 if self.light else .35}" stroke-width="1" stroke-linecap="round"/></g>')

    def bar(self, x: float, y: float, w: float, h: float, kind: str, motion: str = "") -> str:
        """The filled part of a score bar."""
        a, b = BAR[kind]
        self.a.images[f"b-{kind}"] = f'<linearGradient id="b-{kind}" x2="1" y2=".15"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
        return f'<g {motion}><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="url(#b-{kind})"/></g>'


# ---------------------------------------------------------------- data
def factors(result) -> dict[str, float]:
    out = {c: 0.0 for c in CAPABILITIES}
    for e in result.edges:
        out[e.capability] = max(out[e.capability], _factor(e))
    return out


def mix(a: str, b: str, t: float) -> str:
    """Colour a with a share t of colour b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02X}" for i in (1, 3, 5))


def data():
    demo = ROOT / "src" / "agent_blast_radius" / "demo" / "home"
    ex = ROOT / "examples" / "acme-api"
    return dict(demo=scan(demo, demo / "work" / "acme-api"), before=scan(ex / "before", ex / "before" / "work" / "acme-api"),
                after=scan(ex / "after", ex / "after" / "work" / "acme-api"))


# ---------------------------------------------------------------- the story
def story(d, theme: str, narrow: bool) -> str:
    r = d["demo"]
    s, fac = r.summary(), factors(r)
    score, reached = s["score"], s["capabilities_reached"]
    full = sum(f >= 1 for f in fac.values())
    part = sum(f == .5 for f in fac.values())
    asks = sum(f == .2 for f in fac.values())
    assert full + part == s["capabilities_without_approval"] and full + part + asks == reached
    # the path behind the top finding, picked by the same rule as ABR001
    top = next(f for f in r.findings if f.id == "ABR001")
    free = [e for e in r.edges if e.agent == top.agent and not e.gated]
    a = _pick(free, INPUT_ORDER)
    b = _pick(free, PRIVATE_ORDER, (a,))
    z = _pick(free, EXFIL_ORDER, (a, b))
    legs = [a, b, z]
    assert (a.via, z.capability) == ("slack", "network") and ".env" in b.detail and "curl" in z.detail

    T = [0, 3.8, 7.6, 12.0, 17.8, 23.0]
    P = T[-1]
    title = (f"What the demo's AI agents can reach: {s['agents']} agents and {s['mcp_servers']} MCP servers reach {reached} of "
             f"{len(CAPABILITIES)} kinds of access, {full + part} without asking. One Slack message can leak .env. Blast radius score {score} of 100, {grade(score)}.")
    if narrow:
        A = Art(360, 520, theme, title, P)
        x0, x1, hy, hs, hl, ty, row, ts = 20, 340, 45, 26, 31, 98, 31, 13.5
        wheel = Wheel(A, 180, 361, 96)
        ls, gap, py = 11.5, 11, 497
    else:
        A = Art(880, 470, theme, title, P)
        x0, x1, hy, hs, hl, ty, row, ts = 48, 372, 122, 36, 43, 196, 42, 15.5
        wheel = Wheel(A, 628, 235, 150)
        ls, gap, py = 14, 15, 398
    c = A.c

    def head(i: int, *lines: str) -> None:
        A.add(f"<g {A.show(T[i] + (.15 if i else 0), T[i + 1], 8)}>"
              + "".join(A.text(x0, hy + hl * k, ln, hs, c["ink"], "d", track=-.018) for k, ln in enumerate(lines)) + "</g>")

    def rows(i: int, items, start: float = .6, step: float = .25) -> None:
        """items: (left, right, colour of right, mark svg or '')"""
        for k, (left, right, col, mark) in enumerate(items):
            y = ty + row * (k + 1)
            line = f'<path d="M{x0} {y - row + .5}H{x1}" stroke="{c["hair"]}"/>' if k == 0 else ""
            line += f'<path d="M{x0} {y + .5}H{x1}" stroke="{c["hair"]}"/>'
            tx = x0 + (24 if mark else 0)
            A.add(f"<g {A.show(T[i] + start + step * k, T[i + 1], 6)}>{line}"
                  + (f'<g transform="translate({x0 + 7} {y - row / 2})">{mark}</g>' if mark else "")
                  + A.text(tx, y - row / 2 + ts * .36, left, ts, c["ink"], "m")
                  + A.text(x1, y - row / 2 + ts * .36, right, ts, col, "m", "end") + "</g>")

    def para(i: int, lines, start: float = .6) -> None:
        A.add(f"<g {A.show(T[i] + start, T[i + 1], 6)}>"
              + "".join(A.text(x0, ty + row * .5 + ts * 1.55 * k, ln, ts + .5, c["body"]) for k, ln in enumerate(lines)) + "</g>")

    # 1 what is installed
    head(0, f"{s['agents']} agents,", f"{s['mcp_servers']} MCP servers")
    per = [(ag, sum(v.agent == ag for v in r.servers)) for ag in r.agents]
    rows(0, [(AGENT[ag], f"{n} server" + ("s" if n != 1 else ""), c["body"], "") for ag, n in per])
    # 2 what they reach
    head(1, f"They reach {reached} of", f"{len(CAPABILITIES)} kinds of access.")
    para(1, ["Each slice is one kind of access.", "A wider slice weighs more in the score."])
    # 3 what needs no approval
    head(2, f"{full + part} of them can run", "without asking.")
    gel = Gel(A)
    words = [("free", "Never asks", full), ("some", "Partly open", part), ("asks", "Asks first", asks)]
    bh, gapy, fs = (27, 6, 13.5) if narrow else (36, 9, 15.5)
    for k, (kind, text, n) in enumerate(words):  # the labels name the colours, so the wheel needs no legend
        ink = gel.ink(kind)
        y = ty - (3 if narrow else 0) + (bh + gapy) * k
        A.add(f"<g {A.show(T[2] + .6 + .25 * k, T[3], 6)}>" + gel.box(x0, y, x1 - x0, bh, 9, kind)
              + A.text(x0 + 13, y + bh / 2 + fs * .36, text, fs, ink, "h") + A.text(x1 - 13, y + bh / 2 + fs * .36, str(n), fs, ink, "h", "end") + "</g>")
    # 4 why it matters
    head(3, "One Slack message", "can leak your .env.")
    num = lambda k: (f'<circle r="9" fill="{c["risk"]}"/>' + A.text(0, 4, str(k), 11, c["bg"], "s", "middle"))  # noqa: E731
    rows(3, [("Slack text comes in", "no approval", c["risk"], num(1)), (".env is read", "no approval", c["risk"], num(2)),
             ("curl sends it out", "no approval", c["risk"], num(3))], 1.0, .95)
    # 5 the number
    head(4, "Blast radius", f"{score} of 100, ")
    A.add(f"<g {A.show(T[4] + .15, P, 8)}>" + A.text(x0 + A.width(f"{score} of 100, ", hs, "d", -.018), hy + hl, grade(score), hs, c["risk"], "d", track=-.018) + "</g>")
    para(4, ["The filled share of the wheel is the score."])
    y, small, tags = ty + row * .5 + (14 if narrow else 18), 12, ""
    x = x0
    for kind, text, _n in words:
        bw = A.width(text, small, "h") + 20
        tags += gel.box(x, y, bw, 24, 7, kind) + A.text(x + bw / 2, y + 16.4, text, small, gel.ink(kind), "h", "middle")
        x += bw + 7
    A.add(f"<g {A.show(T[4] + .75, P, 6)}>{tags}</g>")

    # the wheel ------------------------------------------------------
    R, r0 = wheel.R, wheel.r0
    scan = 'opacity="0" ' + A.anim([(0, "opacity:1"), (T[1] + .1, "opacity:1"), (T[1] + .6, "opacity:0"), (P, "opacity:0")])
    A.add(wheel.open(), f'<g class="mo"><circle r="{wheel.R}" fill="none" stroke="{c["ring"]}" {scan}/></g>')
    # a quiet scan light during the first scene
    turn = A.anim([(0, "transform:rotate(-60deg);opacity:0"), (.4, "transform:rotate(-20deg);opacity:1"), (T[1] - .2, "transform:rotate(330deg);opacity:1"),
                   (T[1] + .3, "transform:rotate(360deg);opacity:0"), (P, "transform:rotate(360deg);opacity:0")], "linear")
    beam = ""
    for k in range(1, 13):  # wedges on top of each other, so there is no seam between them
        u, v = wheel.pt(math.radians(-90 - 5 * k), R)
        beam += f'<path d="M0 0L{u:.1f} {v:.1f}A{R} {R} 0 0 1 0 {-R}Z"/>'
    beam = f'<g fill="{c["beam"]}" fill-opacity=".022">{beam}</g>'
    A.add(f'<g class="mo"><g opacity="0" {turn}>{beam}<path d="M0 0V{-R}" stroke="{c["beam"]}" stroke-opacity=".7"/></g></g>')
    # one dot per server, on the inner ring, until the slices grow over them
    dots = ""
    for k in range(s["mcp_servers"]):
        x, y = wheel.pt(-math.pi / 2 + 2 * math.pi * k / s["mcp_servers"], wheel.radius(.5))
        dots += f'<g {A.show(.7 + .12 * k, T[1] + .5)}><circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BAR["brand"][0]}"/></g>'
    A.add(f'<g class="mo">{dots}</g>')
    path_caps = [e.capability for e in legs]
    A.add(f'<g {A.show(T[1] + .1, P, 0, .5)}>{wheel.slots()}</g>')
    base = r0 + 3
    for i, (cap, f) in enumerate(fac.items()):
        if not f:
            continue
        # a small piece says "within reach"; it then grows to how freely the agent can use it
        low, top = wheel.radius(.2), wheel.radius(f)
        g, t3, k = T[1] + .35 + .1 * i, T[2] + .5 + .07 * i, low / top
        gel.slice(*wheel.span[cap], base, low, "violet", 'opacity="0" ' + A.anim(
            [(0, "opacity:0;transform:scale(.4)"), (g, "opacity:0;transform:scale(.4)"), (g + .4, "opacity:1;transform:scale(1.03)"),
             (g + .7, "opacity:1;transform:scale(1)"), (t3 + .15, "opacity:1;transform:scale(1)"), (t3 + .4, "opacity:0;transform:scale(1)")]))
        hot = cap in path_caps
        faint = "opacity:0" if hot else "opacity:.16"
        on, big = "opacity:1;transform:scale(1)", f"opacity:0;transform:scale({k:.3f})"
        gel.slice(*wheel.span[cap], base, top, "free" if f >= 1 else "some" if f >= .5 else "asks", A.anim(
            [(0, big), (t3, big), (t3 + .5, "opacity:1;transform:scale(1.02)"), (t3 + .8, on), (T[3] + .1, on),
             (T[3] + .7, f"{faint};transform:scale(1)"), (T[4] + .1, f"{faint};transform:scale(1)"), (T[4] + .7, on), (P - .3, on), (P, "opacity:0;transform:scale(1)")]))
        if hot:  # the three pieces on the path turn red
            gel.slice(*wheel.span[cap], base, top, "high", 'opacity="0" ' + A.anim(
                [(0, "opacity:0"), (T[3] + .1, "opacity:0"), (T[3] + .5, "opacity:1"), (T[4] + .1, "opacity:1"), (T[4] + .8, "opacity:0")]))
    A.add(*gel.o, wheel.hub())
    # labels: all of them, then only the three on the path, then all again
    lab_all = A.anim([(0, "opacity:0"), (T[1] + .5, "opacity:0"), (T[1] + 1.3, "opacity:1"), (T[3], "opacity:1"), (T[3] + .5, "opacity:.28"),
                      (T[4] + .1, "opacity:.28"), (T[4] + .7, "opacity:1"), (P - .3, "opacity:1"), (P, "opacity:0")])
    rest = [k for k in CAPABILITIES if k not in path_caps]
    A.add(f"<g {lab_all}>{wheel.labels(ls, gap, None, rest)}</g>")
    A.add(f"<g {A.show(T[1] + .5, P, 0, .8)}>{wheel.labels(ls, gap, None, path_caps)}</g>")
    # the way the data leaves
    pts = [wheel.pt(wheel.mid(k), R * .7) for k in path_caps]
    flow = ""
    for k in range(2):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        qx, qy = (ax + bx) * .16, (ay + by) * .16
        L = 2 * R
        t = T[3] + 1.35 + .95 * k
        dr = A.anim([(0, f"stroke-dashoffset:{L:.0f}"), (t, f"stroke-dashoffset:{L:.0f}"), (t + .8, "stroke-dashoffset:0"), (P, "stroke-dashoffset:0")])
        dd = f"M{ax:.1f} {ay:.1f}Q{qx:.1f} {qy:.1f} {bx:.1f} {by:.1f}"
        flow += (f'<path d="{dd}" fill="none" stroke="{c["bg"]}" stroke-width="7" stroke-dasharray="{L:.0f}" {dr}/>'
                 f'<path d="{dd}" fill="none" stroke="{c["risk"]}" stroke-width="2.5" stroke-dasharray="{L:.0f}" {dr}/>')
    nr = 11 if narrow else 14
    for k, (x, y) in enumerate(pts):
        flow += (f'<g {A.show(T[3] + 1.0 + .95 * k, T[4])}><circle cx="{x:.1f}" cy="{y:.1f}" r="{nr}" fill="{c["bg"]}" stroke="{c["risk"]}" stroke-width="2.5"/>'
                 + A.text(x, y + nr * .36, str(k + 1), nr, c["risk"], "s", "middle") + "</g>")
    A.add(f'<g opacity="0" {A.anim([(0, "opacity:0"), (T[3] + .5, "opacity:0"), (T[3] + .9, "opacity:1"), (T[4] - .3, "opacity:1"), (T[4], "opacity:0"), (P, "opacity:0")])}>{flow}</g>')
    # the number in the middle
    ns = r0 * .92
    ny = ns * .36
    pet = Mascot(A)
    k = r0 * 1.32 / 330
    A.add(f'<g {A.show(0, T[1] + .45, 0, .3)}><g transform="translate({-183 * k:.1f} {-212 * k:.1f}) scale({k:.3f})">{pet.calm()}</g></g>')
    A.add(A.count(0, ny, 0, reached, ns, T[1] + .5, T[2] + .45, 1.4, 11))
    A.add(f'<g {A.show(T[2] + .5, T[3], 0, .4)}>' + A.text(0, ny, str(full + part), ns, c["ink"], "d", "middle", -.02) + "</g>")
    A.add(A.count(0, ny, 0, score, ns, T[4] + .3, P, 1.1, 12))
    A.add("</g>")
    p, q, k = Mascot.at(304, 84, 62) if narrow else Mascot.at(86, 372, 70)
    A.add(f'<g {A.show(T[4] + .5, P, 0, .5)}><g transform="translate({p:.1f} {q:.1f}) scale({k:.3f})">{pet.high(c["bg"])}</g></g>')
    A.progress(x0, py, T, 40 if not narrow else 58.4)
    return A.svg(card=150 if narrow else 190)


# ---------------------------------------------------------------- before and after
def answer(result, cap: str) -> tuple[str, str]:
    """(kind of answer, words) for one kind of access. A narrow pre-approval names the command it covers."""
    f = factors(result)[cap]
    if f >= 1:
        return "free", "Never asks"
    if f < .5:
        return "asks", "Asks first"
    open_ = {m for e in result.edges if e.capability == cap and not e.gated for m in re.findall(r"Bash\(([^:)]+)", e.detail)}
    assert len(open_) == 1  # more than one would need other words
    return "some", f"Asks, except {open_.pop()}"


def compare(d, theme: str, narrow: bool) -> str:
    """One setup before and after the tool's own fixes. Readable without the text around it: the two
    scores, then only the kinds of access that changed, in words, with what matters most first. The right
    side starts as a copy of the left. Each fix then turns one row and takes the score down with it."""
    y, h = d["before"], d["after"]
    sy, sh = y.summary(), h.summary()
    assert (y.agents, len(y.servers)) == (h.agents, len(h.servers))  # nothing was uninstalled
    fy, fh = factors(y), factors(h)
    changed = sorted((k for k in CAPABILITIES if fy[k] != fh[k]), key=lambda k: -(fy[k] - fh[k]) * WEIGHTS[k])
    assert all(fy[k] > fh[k] for k in changed)
    total, same, free = len(CAPABILITIES), len(CAPABILITIES) - len(changed), sh["capabilities_without_approval"]
    words = {k: (answer(y, k), answer(h, k)) for k in changed}
    title = (f"The same setup before and after the fixes agent-blast-radius suggests. Score {sy['score']} to {sh['score']} of 100, high-risk findings {sy['findings']['high']} to {sh['findings']['high']}. "
             + " ".join(f"{LABEL[k]}: {a[1]}, then {b[1][0].lower() + b[1][1:]}." for k, (a, b) in words.items())
             + f" The other {same} kinds of access did not change, and {free} of {total} can still run without asking.")
    P, first, each = 17.0, 1.3, .95  # whole loop, the first fix, and the time each one takes
    turn = [first + each * i for i in range(len(changed))]
    settled = turn[-1] + .55
    if narrow:
        A = Art(360, 520, theme, title, P)
        cols, w, big, fs, ph, left, right = (18, 192), 150, 54, 13.5, 36, 18, 342
        y_name, y_num, y_bar, y_find, y_line, row0, step = 34, 85, 101, 128, 150, 180, 70
    else:  # the design's own layout
        A = Art(1072, 564, theme, title, P)
        cols, w, big, fs, ph, left, right = (311, 694), 312, 68, 16.3, 43, 38, 1006
        y_name, y_num, y_bar, y_find, y_line, row0, step = 40, 105, 125, 160, 193, 218, 62
    c = A.c
    gel, under, over = Gel(A), [], []
    mid = (cols[0] + w + cols[1]) / 2

    def arrow(y: float, half: float, col: str) -> None:
        k = 4 if narrow else 5
        over.append(f'<path d="M{mid - half:.1f} {y:.1f}H{mid + half:.1f}m-{k}-{k}l{k} {k}l-{k} {k}" fill="none" stroke="{col}" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"/>')

    # the two scores
    if not narrow:
        for i, ln in enumerate(("Same setup,", "fixes applied")):
            over.append(A.text(left, 63 + 31 * i, ln, 25, c["ink"], "h"))
        over.append(A.text(left, 126, f"{sh['agents']} agents · {sh['mcp_servers']} MCP servers", 15, c["mute"]))
    # the score after each fix, by the tool's own formula
    left_open = dict(fy)
    path = [sy["score"]]
    for k in changed:
        left_open[k] = fh[k]
        path.append(round(100 * sum(WEIGHTS[q] * v for q, v in left_open.items()) / sum(WEIGHTS.values())))
    assert path[-1] == sh["score"]
    fs2 = 13.5 if narrow else 16
    for x, name, s in zip(cols, ("Before", "After"), (sy, sh)):
        n = s["findings"]["high"]
        over.append(A.text(x, y_name, name, 13.5 if narrow else 15.5, c["mute"]))
        over.append(A.text(x + (74 if narrow else 94), y_num - (1 if narrow else 2), "/ 100", 13.5 if narrow else 17, c["mute"]))
        under.append(f'<rect x="{x}" y="{y_bar}" width="{w}" height="9" rx="4.5" fill="{c["track"]}"/>')
        if n:
            over += [A.text(x - 1, y_num, str(s["score"]), big, c["score"], "h", track=-.044), A.text(x, y_find, f"{n} high-risk findings", fs2, c["risk"], "h")]
            under.append(gel.bar(x, y_bar, w * s["score"] / 100, 9, "high"))
            continue
        # the right side: the number runs down, the bar follows, and red leaves with the last high-risk finding
        runs = [(t, .55, a, b) for t, a, b in zip(turn, path, path[1:])]
        over.append(f'<g {A.comes(settled - .3, .3, "color:" + c["score"], "color:" + c["number"])} color="{c["number"]}">' + A.ticks(x - 1, y_num, runs, big, "currentColor") + "</g>")
        size = lambda v: f"transform:scaleX({v / sh['score']:.3f})"  # noqa: E731
        shrink = [(0, size(path[0]))]
        for t, a, b in zip(turn, path, path[1:]):
            shrink += [(t, size(a)), (t + .55, size(b))]
        shrink += [(P - .7, size(path[-1])), (P - .1, size(path[0])), (P, size(path[0]))]
        under.append(f'<g transform="translate({x} 0)"><g {A.anim(shrink)}>' + gel.bar(0, y_bar, w * s["score"] / 100, 9, "brand")
                     + f"<g {A.goes(settled - .3)}>" + gel.bar(0, y_bar, w * s["score"] / 100, 9, "high") + "</g></g></g>")
        over += [f"<g {A.goes(settled - .3, .2)}>" + A.text(x, y_find, f"{sy['findings']['high']} high-risk findings", fs2, c["risk"], "h") + "</g>",
                 f"<g {A.comes(settled - .05, .3)}>" + A.text(x, y_find, f"{n} high-risk findings", fs2, c["good"], "h") + "</g>"]
    arrow(y_name - 5 if narrow else 84, 6 if narrow else 12.5, c["arrow"])
    # what changed
    over.append(f'<path d="M{left} {y_line}H{right}" stroke="{c["line"]}"/>')
    for i, k in enumerate(changed):
        ry = row0 + step * i
        py = ry + 9 if narrow else ry
        over.append(A.text(left, ry, LABEL[k], 14.5, c["label"], "m") if narrow else A.text(left, ry + 28, LABEL[k], 18, c["label"], "r"))
        (x0, x1), ((was, text0), (now, text1)), t = cols, words[k], turn[i]
        write = lambda x, text, kind: A.text(x + w / 2, py + ph / 2 + fs * .36, text, fs - (.8 if narrow else 0), gel.ink(kind), "h", "middle")  # noqa: B023,E731
        under += [gel.box(x0, py, w, ph, 9, was, shadow=True), gel.box(x1, py, w, ph, 9, now, shadow=True), f"<g {A.goes(t, .55)}>" + gel.box(x1, py, w, ph, 9, was, shadow=True) + "</g>"]
        over += [write(x0, text0, was), f"<g {A.goes(t, .22)}>" + write(x1, text0, was) + "</g>", f"<g {A.comes(t + .25, .3)}>" + write(x1, text1, now) + "</g>"]
        over.append(f'<g {A.comes(t - .15, .3, "opacity:.25")}>')
        arrow(py + ph / 2, 6 if narrow else 9, c["arrow"])
        over.append("</g>")
    # what did not
    ny = 462 if narrow else 475
    over.append(f'<path d="M{left} {ny}H{right}" stroke="{c["line"]}"/>')
    ny, gap, ns = (ny + 23, 20, 13) if narrow else (ny + 37, 22, 15)
    over += [A.text(left, ny, f"The other {same} kinds of access did not change.", ns, c["mute"]), A.text(left, ny + gap, f"{free} of {total} can still run without asking.", ns, c["ink"], "r")]
    A.add(*under, *over)
    return A.svg(card=150 if narrow else 204)


# ---------------------------------------------------------------- the map
STATE = {"free": "Never asks", "some": "Sometimes asks", "asks": "Asks first"}


def links(result) -> dict[tuple[str, str, str], str]:
    """(agent, tool, kind of access) -> state, the freest one when a tool has several grants."""
    best: dict[tuple[str, str, str], float] = {}
    for e in result.edges:
        k = (e.agent, e.via, e.capability)
        best[k] = max(best.get(k, 0), _factor(e))
    return {k: "free" if f >= 1 else "asks" if f < .5 else "some" for k, f in best.items()}


def reach(d, theme: str, narrow: bool) -> str:
    """Agents on the left, the tools they hold in the middle, what those can reach on the right.
    Every name is there from the start. The lines run out from the agents, each kind of access takes its
    colour when its line arrives, then the score and the findings follow. After that it rests."""
    r = d["demo"]
    P = 20.0
    s, fac, edges = r.summary(), factors(r), links(r)
    agents, highs = r.agents, [f for f in r.findings if f.severity == "high" and not f.suppressed]
    tools = sorted({(a, v) for a, v, _ in edges}, key=lambda t: (agents.index(t[0]), t[1] != "builtin", t[1]))
    caps = [k for k in CAPABILITIES if fac[k]]
    state = {k: "free" if fac[k] >= 1 else "asks" if fac[k] < .5 else "some" for k in caps}
    by = {st: [LABEL[k] for k in caps if state[k] == st] for st in STATE}
    total, free = len(CAPABILITIES), s["capabilities_without_approval"]
    title = (f"What the agents in the example setup can reach. {', '.join(AGENT[a] for a in agents)} hold {len(tools)} tools, {s['mcp_servers']} of them MCP servers, and those reach {len(caps)} of {total} kinds of access. "
             + " ".join(f"{STATE[st]}: {', '.join(v)}." for st, v in by.items()) + f" Score {s['score']} of 100, {grade(s['score'])}.")
    sub = [f"{free} of {total} kinds of access without asking you", f"{len(caps)} reachable · {len(agents)} agents · {s['mcp_servers']} MCP servers"]
    risks = [(AGENT[f.agent], f.title, f.evidence[0].file) for f in highs]
    y_agent: dict[str, float] = {}
    y_tool: dict[tuple[str, str], float] = {}
    if narrow:  # each agent heads its own tools; the access sits right of them
        wrapped = [lines_of(t, 12.5, "r", 324) for _, t, _ in risks]
        top, x1, w1, x2, w2, h1, h2 = 172, 32, 96, 212, 130, 25, 38
        y: float = top
        for a in agents:
            y_agent[a], y = y + 14, y + 42
            for t in (t for t in tools if t[0] == a):
                y_tool[t], y = y + h1 / 2, y + 30
            y += 12
        end = y - 17
        step = (end - top - h2) / (len(caps) - 1)
        y_cap = {k: top + h2 / 2 + step * i for i, k in enumerate(caps)}
        y_key = end + 34
        y_risk = y_key + 94
        H = round(y_risk + 8 + sum(22 + 17 * len(w) + 9 for w in wrapped))
        A = Art(360, H, theme, title, P)
    else:
        top, pitch, x0, w0, x1, w1, x2, w2, h1, h2 = 174, 37, 38, 136, 244, 208, 648, 266, 28, 31
        for i, t in enumerate(tools):
            y_tool[t] = top + pitch * (i + .5)
        for a in agents:
            own = [y_tool[t] for t in tools if t[0] == a]
            y_agent[a] = (own[0] + own[-1]) / 2
        end = top + pitch * len(tools)
        y_cap = {k: top + (end - top) * (i + .5) / len(caps) for i, k in enumerate(caps)}
        y_key = end + 34
        y_risk = y_key + 62
        A = Art(1072, round(y_risk + 28 * len(risks) + 28), theme, title, P)
    c, gel, light = A.c, Gel(A), theme == "light"
    line = {"free": "#EC7468" if light else "#F0897D", "some": "#E5A03C" if light else "#E9B25E", "asks": "#55BD9F" if light else "#5DB99E"}
    word = {k: gel.ink(k) if light else mix(PEARL[k][7], "#FFFFFF", .1) for k in STATE}
    pen = lambda st: f'stroke="{line[st]}" ' + ('stroke-width="1.4" stroke-dasharray="4.5 4"' if st == "asks" else 'stroke-width="2.1"')  # noqa: E731

    # clock
    t_agent = {a: .2 + .35 * i for i, a in enumerate(agents)}
    t_tool = {t: t_agent[t[0]] + .75 + .05 * i for i, t in enumerate(tools)}
    starts = {"asks": 1.9, "some": 2.5, "free": 2.8}
    t_line = {}
    for st, t0 in starts.items():
        for i, k in enumerate(sorted((k for k in edges if edges[k] == st), key=lambda k: (y_tool[k[:2]], y_cap[k[2]]))):
            t_line[k] = t0 + .055 * i
    run = .8
    t_cap = {k: min(t_line[e] for e in edges if e[2] == k and edges[e] == state[k]) + run - .2 for k in caps}
    t_score = max(t_line.values()) + run - .3
    t_risk = t_score + .9
    # heading and score
    if narrow:
        A.add(A.text(18, 38, "What your AI", 21, c["ink"], "h"), A.text(18, 63, "agents can reach", 21, c["ink"], "h"),
              A.text(18, 91, sub[0], 13, c["ink"], "m"), A.text(18, 111, sub[1], 12.5, c["mute"]),
              A.ticks(342, 54, [(t_score, 1.1, 0, s["score"])], 46, c["score"], "end"), A.text(342 - A.width(f", {grade(s['score'])}", 12.5), 72, "/ 100", 12.5, c["mute"], "r", "end"), f"<g {A.comes(t_score + 1, .3)}>" + A.text(342, 72, f", {grade(s['score'])}", 12.5, c["mute"], "r", "end") + "</g>")
        A.add(A.text(18, 154, "Agents and tools", 12.5, c["mute"]), A.text(x2, 154, "What they reach", 12.5, c["mute"]))
    else:
        A.add(A.text(38, 58, "What your AI agents can reach", 27, c["ink"], "h"),
              A.text(38, 90, " · ".join(sub), 16.5, c["body"]),
              A.ticks(1034 - A.width(" / 100", 17) - 6, 74, [(t_score, 1.1, 0, s["score"])], 58, c["score"], "end"), A.text(1034, 72, "/ 100", 17, c["mute"], "r", "end"),
              A.text(1034 - A.width(f", {grade(s['score'])}", 14.5), 98, "blast radius", 14.5, c["mute"], "r", "end"), f"<g {A.comes(t_score + 1, .3)}>" + A.text(1034, 98, f", {grade(s['score'])}", 14.5, c["mute"], "r", "end") + "</g>",
              f'<path d="M38 122H1034" stroke="{c["line"]}"/>')
        for x, name in ((x0, "Agents"), (x1, "Their tools and MCP servers"), (x2, "What those can reach")):
            A.add(A.text(x, 154, name, 14.5, c["mute"]))
    # from agent to tool
    for a, v in tools:
        y0, y = y_agent[a], y_tool[a, v]
        A.add(f'<path d="M{x1 - 8} {y0 + 14}V{y - 6:.1f}q0 6 6 6h2" fill="none" stroke="{c["ring"]}" stroke-width="1.3" {A.drawn(t_tool[a, v] - .6, .6)}/>' if narrow else
              f'<path d="M{x0 + w0} {y0:.1f}C{x0 + w0 + 42} {y0:.1f} {x1 - 42} {y:.1f} {x1} {y:.1f}" fill="none" stroke="{c["ring"]}" stroke-width="1.3" {A.drawn(t_tool[a, v] - .6, .6)}/>')
    # from tool to access: every line gets its own place on both boxes, so lines never lie on each other
    order = lambda ks, at: {k: i - (len(ks) - 1) / 2 for i, k in enumerate(sorted(ks, key=at))}  # noqa: E731
    out = {t: order([k for k in edges if k[:2] == t], lambda k: y_cap[k[2]]) for t in tools}
    into = {k: order([e for e in edges if e[2] == k], lambda e: y_tool[e[:2]]) for k in caps}
    gleams: list[str] = []
    for st in ("asks", "some", "free"):
        for k in (k for k in edges if edges[k] == st):
            a, b = x1 + w1, x2
            ya, yb = y_tool[k[:2]] + out[k[:2]][k] * 3.3, y_cap[k[2]] + into[k[2]][k] * (5 if narrow else 4.4)
            path = f'd="M{a} {ya:.1f}C{a + (b - a) * .5:.1f} {ya:.1f} {a + (b - a) * .5:.1f} {yb:.1f} {b} {yb:.1f}" fill="none"'
            t = t_line[k]
            if st == "asks":  # already dashed, so it fades in
                A.add(f"<path {path} {pen(st)} {A.comes(t, run)}/>")
                continue
            draw = A.drawn(t, run)
            A.add(f'<path {path} stroke="{c["bg"]}" stroke-width="4.2" {draw}/>', f"<path {path} {pen(st)} {draw}/>")
            if st == "free":  # while it rests, a faint light runs along the lines that never ask
                w = t_risk + 2.2 + .13 * caps.index(k[2])
                gleam = A.anim([(0, "stroke-dashoffset:.08"), (w, "stroke-dashoffset:.08"), (w + 2.6, "stroke-dashoffset:-1"), (w + 5.4, "stroke-dashoffset:-1"), (w + 5.41, "stroke-dashoffset:.08"), (w + 8, "stroke-dashoffset:-1"), (P, "stroke-dashoffset:-1")], "ease-in-out")
                gleams.append(f'<path {path} stroke="#fff" stroke-opacity="{.6 if light else .45}" stroke-width="2.1" pathLength="1" stroke-dasharray=".08 2" stroke-dashoffset="1.5" {gleam}/>')
    A.add(f'<g class="mo">{"".join(gleams)}</g>')
    # boxes
    for a in agents:
        y = y_agent[a]
        A.add(f'<g {A.comes(t_agent[a], .5, "opacity:.3")}>')
        if narrow:
            A.add(gel.box(18, y - 14, 110, 28, 9, "violet"), A.text(28, y + 4.6, AGENT[a], 13, gel.ink("violet"), "h"))
        else:
            A.add(gel.box(x0, y - 21, w0, 42, 11, "violet", shadow=True), A.text(x0 + w0 / 2, y + 5.8, AGENT[a], 16.3, gel.ink("violet"), "h", "middle"))
        A.add("</g>")
    for a, v in tools:
        y, name = y_tool[a, v], "built-in tools" if v == "builtin" else v
        A.add(f'<g {A.comes(t_tool[a, v] - .1, .4, "opacity:.45")}>', f'<rect x="{x1}" y="{y - h1 / 2:.1f}" width="{w1}" height="{h1}" rx="7" fill="{c["soft"]}" stroke="{c["hair"]}"/>',
              A.text(x1 + (8 if narrow else 12), y + (4.2 if narrow else 5.2), name, 12 if narrow else 14.8, c["label"], "m"))
        if not narrow:
            A.add(A.text(x1 + w1 - 11, y + 4.6, AGENT[a], 12.5, c["mute"], "r", "end"))
        A.add("</g>")
    for k in caps:
        y, st = y_cap[k], state[k]
        name = (lambda ink: A.text(x2 + 11, y - 2.6, LABEL[k], 13, ink, "h")) if narrow else (lambda ink: A.text(x2 + 13, y + 5.2, CAPABILITIES[k], 14.6, ink, "s"))  # noqa: B023
        word_at = A.text(x2 + 11, y + 11.8, STATE[st], 11.5, gel.ink(st)) if narrow else A.text(x2 + w2 + 11, y + 5, STATE[st], 14, word[st], "m")
        A.add(f'<rect x="{x2}" y="{y - h2 / 2:.1f}" width="{w2}" height="{h2}" rx="8" fill="{c["soft"]}" stroke="{c["hair"]}"/>', f"<g {A.goes(t_cap[k], .4)}>{name(c['mute'])}</g>",
              f"<g {A.comes(t_cap[k], .4)}>{gel.box(x2, y - h2 / 2, w2, h2, 8, st, shadow=True)}{name(gel.ink(st))}{word_at}</g>")
    # key
    x = 18 if narrow else 38
    for i, (st, text) in enumerate(zip(STATE, ("runs without asking you", "pre-approved for a narrow scope", "asks you first"))):
        yy = y_key + (19 * i if narrow else 0)
        size = 12.5 if narrow else 14
        A.add(f'<path d="M{x} {yy - 4.5:.1f}h28" fill="none" {pen(st)}/>', A.text(x + 37, yy, text, size, c["mute"]))
        x += 0 if narrow else 37 + A.width(text, size) + 34
    # the worst of it
    left, right = (18, 342) if narrow else (38, 1034)
    A.add(f'<path d="M{left} {y_risk - 32:.1f}H{right}" stroke="{c["line"]}"/>', '<g ' + A.comes(t_risk - .2, .45, "opacity:.3") + '>' + A.text(left, y_risk, f"{len(highs)} high-risk findings", 14 if narrow else 16, c["risk"], "h") + "</g>")
    y = y_risk + (24 if narrow else 30)
    wide = max(A.width(a, 14.8, "s") for a, _, _ in risks) + 18
    for i, (a, text, file) in enumerate(risks):
        A.add(f'<g {A.comes(t_risk + .22 * i, .45, "opacity:.3")}>')
        if narrow:
            A.add(A.text(left, y, a, 12.5, c["ink"], "s"), *(A.text(left, y + 17 * (j + 1), ln, 12.5, c["body"]) for j, ln in enumerate(wrapped[i])))
            y += 22 + 17 * len(wrapped[i]) + 5
        else:
            A.add(A.text(left, y, a, 14.8, c["ink"], "s"), A.text(left + wide, y, text, 14.8, c["body"]), A.text(right, y, file, 13.5, c["mute"], "r", "end"))
            y += 28
        A.add("</g>")
    return A.svg(card=150 if narrow else 210)


# ---------------------------------------------------------------- the terminal
ANSI = re.compile(r"\x1b\[([\d;]*)m")


def spans(line: str):
    """Split a line of the tool's coloured output into (text, ansi code)."""
    out, code, pos = [], "0", 0
    for m in ANSI.finditer(line):
        if m.start() > pos:
            out.append((line[pos:m.start()], code))
        code, pos = m.group(1) or "0", m.end()
    if pos < len(line):
        out.append((line[pos:], code))
    return out


def wrap(sp, cols: int, clip: bool):
    """Break one coloured line at spaces to fit, or cut it at the edge."""
    cells = [(ch, code) for t, code in sp for ch in t]
    if clip:
        return [cells[:cols]]
    text, rows, indent = "".join(ch for ch, _ in cells), [], 0
    while len(cells) > cols:
        cut = text.rfind(" ", indent + 1, cols + 1)
        cut = cut if cut > indent + 8 else cols
        rows.append(cells[:cut])
        lead = 9 if text.startswith("         ") else 0
        cells = [(" ", "0")] * lead + cells[cut:][1 if text[cut:cut + 1] == " " else 0:]
        text, indent = "".join(ch for ch, _ in cells), lead
    return rows + [cells]


class Mascot:
    """The Silex mascot, from its own animation (mascot/, cut by build_mascot.py). The frog never
    changes: risk is only the status dot at its lower right, coral with an exclamation mark for high."""

    W, H = 384, 432  # one frame, with the body standing at y = 368 and centred on x = 183
    MID = (183, 215)
    STEPS = 15
    DOT = (269, 317, 41)  # centre and radius of the status dot

    def __init__(self, art: Art):
        self.a = art

    def _image(self, name: str, wide: int = 1) -> str:
        if name not in self.a.images:
            data = base64.b64encode((ART / "mascot" / f"{name}.webp").read_bytes()).decode()
            self.a.images[name] = f'<image id="{name}" width="{self.W * wide}" height="{self.H}" preserveAspectRatio="none" href="data:image/webp;base64,{data}"/>'
        return f'<use href="#{name}"/>'

    def calm(self) -> str:
        return self._image("calm")

    def dot(self, ground: str, motion: str = "") -> str:
        """The dot for high risk. `ground` is what is behind the frog: it shows as a thin gap round the dot."""
        x, y, r = self.DOT
        self.a.images["dot"] = '<linearGradient id="dot" x2="0" y2="1"><stop stop-color="#FF8A82"/><stop offset="1" stop-color="#E85358"/></linearGradient>'
        return (f'<g transform="translate({x} {y})"><g {motion}><circle r="{r + 8}" fill="{ground}"/><circle r="{r}" fill="url(#dot)"/>'
                f'<path d="M0 -16V1M0 20V20.1" stroke="#fff" stroke-width="12" stroke-linecap="round"/></g></g>')

    def high(self, ground: str) -> str:
        return self.calm() + self.dot(ground)

    def morph(self, t: float, dur: float) -> str:
        """Cloud to ball to frog, played once from time t."""
        n = self.STEPS
        fr = [(0, "transform:none")] + [(t + dur * i / n, f"transform:translateX({-self.W * i}px)") for i in range(1, n)]
        return f'<svg width="{self.W}" height="{self.H}" viewBox="0 0 {self.W} {self.H}"><g {self.a.anim(fr, "steps(1,end)")}>{self._image("morph", n)}</g></svg>'

    def tray(self, x: float, y: float, size: float, high: bool) -> str:
        """The menu bar icon. At this size the dot is plain."""
        if "tray" not in self.a.images:
            data = base64.b64encode((ART / "mascot" / "tray.webp").read_bytes()).decode()
            self.a.images["tray"] = f'<image id="tray" width="96" height="96" href="data:image/webp;base64,{data}"/>'
        dot = f'<circle cx="68" cy="70" r="24" fill="{self.a.c["bg"]}"/><circle cx="68" cy="70" r="18" fill="#F0696B"/>' if high else ""
        return f'<g transform="translate({x} {y}) scale({size / 96:.4f})"><use href="#tray"/>{dot}</g>'

    @staticmethod
    def at(cx: float, base: float, w: float) -> tuple[float, float, float]:
        """Where to put it so it stands on `base`, centred on `cx`, its body `w` wide."""
        k = w / 282
        return cx - 183 * k, base - 368 * k, k


def strings() -> dict[str, str]:
    """Words shown by the desktop app, read from its own string table."""
    js = (ROOT / "desktop" / "ui" / "i18n.js").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for key, text in re.findall(r'^\s*(\w+): "([^"\\]*)",?$', js, re.M):
        out.setdefault(key, text)  # the panel's words come before the menu's
    return out


def lines_of(s: str, size: float, font: str, width: float) -> list[str]:
    out = [""]
    for word in s.split():
        trial = f"{out[-1]} {word}".strip()
        if Art.width(trial, size, font) > width and out[-1]:
            out.append(word)
        else:
            out[-1] = trial
    return out


def panel(A: Art, r, w: float, h: float, t: float, end: float) -> str:
    """The panel for scan `r`: the desktop app's layout and words in Silex's colours. A design preview,
    the app itself is still dark with a neon frog. Fills in from time t."""
    L, c, s = strings(), A.c, r.summary()
    score, pad = s["score"], 18
    rank = {"high": 0, "medium": 1, "low": 2}
    findings = sorted(r.findings, key=lambda f: rank[f.severity])
    pond = 184
    o = [f'<clipPath id="pc"><rect width="{w}" height="{h}" rx="14"/></clipPath><g clip-path="url(#pc)">',
         f'<rect width="{w}" height="{h}" fill="{c["bg"]}"/><rect width="{w}" height="{pond}" fill="{c["risk_fill"]}"/>']
    fx, fy, k = Mascot.at(76, 122, 88)
    o.append(f'<path d="M0 {pond}H{w}" stroke="{c["risk_mark"]}" stroke-opacity=".45"/><g transform="translate({fx:.1f} {fy:.1f}) scale({k:.3f})">{Mascot(A).high(c["risk_fill"])}</g>')
    x = 148
    o.append(A.text(x, 38, L["scoreLine"], 13, c["mute"]))
    ink, A.c = A.c, {**A.c, "ink": c["risk"]}
    big = A.width(str(score), 58, "d", -.02)
    o.append(A.count(x + big / 2, 90, 0, score, 58, t, end, 1.1, 12))
    A.c = ink
    o.append(A.text(x + big + 7, 90, "/100", 15, c["mute"]))
    o.append(A.text(x, 114, grade(score), 14, c["risk"], "s") + A.text(x + A.width(grade(score), 14, "s"), 114, f", {L['firstScan']}", 14, c["mute"]))
    # the score as a water level
    tw = w - 2 * pad
    levels = {"low": c["good"], "moderate": c["warn"], "high": c["risk"], "critical": c["risk"]}
    q, gel = tw / 4, Gel(A)
    for i, (g, tint) in enumerate(levels.items()):  # four parts, filled as far as the score goes
        part, bx, bw = min(1, max(0, score / 25 - i)), pad + q * i + (1 if i else 0), q - (1 if i in (0, 3) else 2)
        o.append(f'<clipPath id="pt{i}"><rect x="{bx:.1f}" y="146" width="{bw:.1f}" height="12" rx="6"/></clipPath><rect x="{bx:.1f}" y="146" width="{bw:.1f}" height="12" rx="6" fill="{c["bg"]}" fill-opacity=".75"/>')
        if part:
            t0, t1 = (t + 1.2 * min(score, 25 * k) / score for k in (i, i + 1))
            grow = A.anim([(0, f"transform:translateX({-bw:.0f}px)"), (t0, f"transform:translateX({-bw:.0f}px)"), (t1, "transform:none")], "linear")
            o.append(f'<g clip-path="url(#pt{i})">{gel.bar(bx, 146, bw * part, 12, g, grow)}</g>')
        o.append(A.text(pad + q * (i + .5), 174, g, 11, tint, "s" if g == grade(score) else "r", "middle"))
    n = s["agents"]
    o.append(A.text(pad, pond + 24, "acme-api", 13, c["ink"], "s") + A.text(w - pad, pond + 24, "scanned just now", 12.5, c["mute"], "r", "end"))
    o.append(A.text(pad, pond + 43, f"{n} agent{'s' if n != 1 else ''}, {s['capabilities_without_approval']} of {len(CAPABILITIES)} kinds of access without asking", 12.5, c["mute"]))
    y = pond + 60
    o.append(A.text(pad, y + 14, f"{len(findings)} to fix", 14, c["ink"], "s"))
    y += 24
    foot = h - 50
    o.append(f'<clipPath id="pl"><rect y="{y}" width="{w}" height="{foot - y}"/></clipPath><g clip-path="url(#pl)">')
    top = y
    rows, i = "", 0
    while y < foot and i < len(findings):
        f = findings[i]
        col, mark = {"high": (c["risk"], c["risk_mark"]), "medium": (c["warn"], c["warn_mark"]), "low": (c["mute"], c["asks"])}[f.severity]
        tl = lines_of(L[f.id], 13, "s", tw - 70)
        rh = 17 * len(tl) + 30
        g = f'<rect x="{pad}" y="{y + 8}" width="3" height="{rh - 16}" rx="1.5" fill="{mark}"/>'
        if i:
            g += f'<path d="M{pad} {y}H{w - pad}" stroke="{c["hair"]}"/>'
        g += "".join(A.text(pad + 14, y + 20 + 17 * j, ln, 13, c["ink"], "s") for j, ln in enumerate(tl))
        g += A.text(w - pad - 12, y + 20, f.severity, 11.5, col, "s", "end")
        g += A.text(pad + 14, y + 20 + 17 * len(tl), f"{f.agent}, {f.evidence[0].file}", 12, c["mute"])
        rows += f"<g {A.show(t + .7 + .16 * i, end, 8, .4, still=True)}>{g}</g>"
        y, i = y + rh, i + 1
    o.append(f'<rect x="{pad + .5}" y="{top + .5}" width="{tw - 1}" height="{y - top}" rx="12" fill="{c["bg"]}" stroke="{c["hair"]}"/>{rows}</g>')
    o.append(f'<rect y="{foot}" width="{w}" height="50" fill="{c["bg"]}"/><path d="M0 {foot}H{w}" stroke="{c["hair"]}"/>')
    b1, b2 = A.width(L["fullReport"], 13, "s") + 24, A.width(L["rescan"], 13, "s") + 24
    o.append(f'<rect x="{pad}" y="{foot + 10}" width="{b1:.1f}" height="29" rx="8" fill="none"/>' + gel.box(pad, foot + 10, b1, 29, 8, "violet") + A.text(pad + 12, foot + 29, L["fullReport"], 13, gel.ink("violet"), "s"))
    o.append(f'<rect x="{pad + b1 + 8:.1f}" y="{foot + 10}" width="{b2:.1f}" height="29" rx="8" fill="{c["soft"]}" stroke="{c["hair"]}"/>' + A.text(pad + b1 + 20, foot + 29, L["rescan"], 13, c["ink"], "s"))
    if w > 360:
        o.append(A.text(w - pad, foot + 29, L["local"], 12, c["mute"], "r", "end"))
    o.append(f'</g><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="{c["ring"]}"/>')
    return "".join(o)


def terminal(A: Art, d, narrow: bool) -> tuple:
    """The full-frame terminal: the tool's real output, read in three steps. Returns what is on
    screen at the end, so the next scene can pick it up from there."""
    out = render.terminal(d["demo"], color=True).split("\n")
    out += ["Wrote blast-radius.svg and blast-radius.html (demo data)", "Posting it? Add --share to hide paths, hosts and names."]
    P = 19.0
    cmd = "silex-blast-radius --demo"
    if narrow:
        pad, size, lh, bar, foot = 14, 11, 17, 34, 62
    else:
        pad, size, lh, bar, foot = 26, 12, 21, 42, 56
    c, cw = A.c, size * .6
    cols = int((A.W - 2 * pad) / cw)
    grants = {f"  {t}" for t in ("limited", "asks first", "no approval")}
    say = {"no approval": Gel(A).ink("free"), "limited": Gel(A).ink("some"), "asks first": Gel(A).ink("asks")} if c["bg"] == "#FFFFFF" else {"no approval": "#FBBBA9", "limited": "#FDD68F", "asks first": "#A5E8D2"}
    colour = {"0": c["body"], "1": c["ink"], "31": say["no approval"], "1;31": c["risk"], "33": say["limited"], "1;33": say["limited"], "90": c["mute"], "32": c["good"], "1;32": c["good"]}
    rows, src = [], []
    for i, line in enumerate(out):
        plain = ANSI.sub("", line)
        for row in wrap(spans(line), cols, any(plain.startswith(g) for g in grants)):
            rows.append(row)
            src.append(i)
    plain_rows = ["".join(ch for ch, _ in r) for r in rows]
    first = lambda t: next(i for i, p in enumerate(plain_rows) if t in p)  # noqa: E731
    i_score, i_agent, i_find = first("Blast radius score"), plain_rows.index("claude-code"), plain_rows.index("Findings")
    i_fix, i_next = first("fix:"), next(i for i, p in enumerate(plain_rows) if i > first("fix:") and "ABR001" in p)

    i_block = plain_rows.index("", i_agent)  # the first agent's block ends here
    bottom = A.H - foot
    y0 = bar + (24 if narrow else 30)  # baseline of the prompt line
    lead = 2  # prompt and a blank line
    vis = int((bottom - y0) / lh)
    # clock
    t_type, t_out = .5, 2.5
    t_rows = 5.2
    t_scroll, t_find = 10.0, 11.6
    assert i_find + lead > vis
    shift = -(i_find + lead) * lh

    # window
    A.add(f'<path d="M.5 {bar}V12A11.5 11.5 0 0 1 12 .5H{A.W - 12}A11.5 11.5 0 0 1 {A.W - .5} 12V{bar}Z" fill="{c["soft"]}" stroke="{c["hair"]}"/>')
    for k in range(3):
        A.add(f'<circle cx="{pad + 4 + 16 * k}" cy="{bar / 2 + .5}" r="4.5" fill="none" stroke="{c["ring"]}" stroke-width="1.5"/>')
    A.add(A.text(A.W / 2, bar / 2 + 4.5, "acme-api", 12.5, c["mute"], "m", "middle"))
    A.add(f'<defs><clipPath id="v"><rect x="1" y="{bar + 1}" width="{A.W - 2}" height="{bottom - bar - 1}"/></clipPath>'
          f'<linearGradient id="f" x2="0" y2="1"><stop stop-color="{c["bg"]}" stop-opacity="0"/><stop offset="1" stop-color="{c["bg"]}"/></linearGradient>'
          f'<linearGradient id="e"><stop stop-color="{c["bg"]}" stop-opacity="0"/><stop offset="1" stop-color="{c["bg"]}"/></linearGradient></defs>')
    scroll = A.anim([(0, "transform:none"), (t_scroll, "transform:none"), (t_find, f"transform:translateY({shift}px)"), (P - .02, f"transform:translateY({shift}px)"), (P, "transform:none")])
    A.add(f'<g clip-path="url(#v)"><g {scroll}>')

    def y_of(i: int) -> float:
        return y0 + (i + lead) * lh

    def band(a: int, b: int, t0: float, t1: float) -> str:
        return (f'<rect opacity="0" {A.anim([(0, "opacity:0"), (t0, "opacity:0"), (t0 + .4, "opacity:1"), (t1, "opacity:1"), (t1 + .4, "opacity:0"), (P, "opacity:0")])} '
                f'x="{pad - 10}" y="{y_of(a) - lh * .72 - 1:.1f}" width="{A.W - 2 * pad + 20}" height="{(b - a + 1) * lh + 1:.1f}" rx="6" fill="{c["risk"]}" fill-opacity=".08"/>')

    A.add(band(i_score, i_agent - 2, 3.0, t_rows - .4))
    green = c["good"]
    A.add(f'<rect opacity="0" {A.anim([(0, "opacity:0"), (t_find + 2.6, "opacity:0"), (t_find + 3.0, "opacity:1"), (P - .4, "opacity:1"), (P, "opacity:0")])} '
          f'x="{pad - 10}" y="{y_of(i_fix) - lh * .72 - 1:.1f}" width="{A.W - 2 * pad + 20}" height="{(i_next - i_fix) * lh + 1:.1f}" rx="6" fill="{green}" fill-opacity=".09"/>')
    # prompt, typed one letter at a time
    A.add(A.text(pad, y0, "$", size, c["good"], "b"))
    for k, ch in enumerate(cmd):
        if ch != " ":
            t = t_type + k * .06
            A.add(f'<g {A.anim([(0, "opacity:0"), (t, "opacity:0"), (t + .01, "opacity:1"), (P - .02, "opacity:1"), (P, "opacity:0")], "linear")}>'
                  + A.text(pad + (k + 2) * cw, y0, ch, size, c["ink"], "b") + "</g>")
    # cursor
    tcur = [(0, "opacity:1;transform:none"), (t_type, "opacity:1;transform:none")]
    end = t_type + len(cmd) * .06
    tcur += [(end, f"opacity:1;transform:translateX({len(cmd) * cw:.1f}px)"), (t_out - .02, f"opacity:1;transform:translateX({len(cmd) * cw:.1f}px)"), (t_out, "opacity:0"), (P - .02, "opacity:0"), (P, "opacity:1;transform:none")]
    A.add(f'<rect class="mo {A.anim(tcur, "linear")[7:-1]}" x="{pad + 2 * cw:.1f}" y="{y0 - size * .85:.1f}" width="{cw:.1f}" height="{size * 1.1:.1f}" fill="{c["ink"]}" fill-opacity=".8"/>')
    # output
    for i, row in enumerate(rows):
        if not plain_rows[i].strip() or i > i_find + vis + 1:
            continue
        if i < i_agent:
            t = t_out + .12 * i
        elif i < i_block:
            t = t_rows + .16 * (i - i_agent)
        else:
            t = t_scroll - .4
        g, x = "", 0
        while x < len(row):
            code, e = row[x][1], x
            while e < len(row) and row[e][1] == code:
                e += 1
            run = "".join(ch for ch, _ in row[x:e])
            if "↳" in run:  # not in the typeface: drawn by hand
                q = x + run.index("↳")
                ax, ay = pad + q * cw, y_of(i)
                g += (f'<path d="M{ax + 1.2:.1f} {ay - size * .7:.1f}V{ay - size * .28:.1f}H{ax + cw:.1f}m-2.6-2.4l2.6 2.4l-2.6 2.4" fill="none" stroke="{colour[code]}" stroke-width="1.1"/>')
                run = run.replace("↳", " ")
            if run.strip():
                bold = code.startswith("1") or run.strip() in ("HIGH", "MEDIUM", "LOW")
                lpad = len(run) - len(run.lstrip())
                col = c["risk"] if run.strip() == "HIGH" else say.get(run.strip(), colour[code])
                g += A.text(pad + (x + lpad) * cw, y_of(i), run.strip(), size, col, "b" if bold else "c")
            x = e
        # rows above the findings leave once they have scrolled away, which also saves drawing them
        A.add(f"<g {A.show(t, t_find + .3 if i < i_find else P, 0, .25, still=True)}>{g}</g>")
    A.add("</g>")
    # one finding at a time: the rest of the list steps back
    A.add(f'<g clip-path="url(#v)"><rect opacity="0" {A.anim([(0, "opacity:0"), (t_find, "opacity:0"), (t_find + .7, "opacity:1"), (P - .4, "opacity:1"), (P, "opacity:0")])} '
          f'x="1" y="{y_of(i_next) + shift - lh * .72:.1f}" width="{A.W - 2}" height="{A.H}" fill="{c["bg"]}" fill-opacity=".72"/></g>')
    if narrow:  # grant lines run past the edge of a phone; say so with a fade
        A.add(f'<rect x="{A.W - 27}" y="{y_of(i_agent):.1f}" width="26" height="{bottom - y_of(i_agent):.1f}" fill="url(#e)" {A.anim([(0, "opacity:0"), (t_rows, "opacity:0"), (t_rows + .3, "opacity:1"), (t_scroll, "opacity:1"), (t_scroll + .8, "opacity:0"), (P, "opacity:0")])} opacity="0"/>')
    A.add(f'<rect x="1" y="{bottom - 34}" width="{A.W - 2}" height="34" fill="url(#f)"/></g>')
    # what to look at, one line at a time
    A.add(f'<path d="M.5 {bottom}H{A.W - .5}" stroke="{c["hair"]}"/>')
    cuts = [0, t_rows - .3, t_scroll + .6, P]
    caps = ["One command. Nothing leaves your machine.", "What each agent can do, and whether it asks.", "Each risk, where it comes from, and the fix."]
    for k, t in enumerate(caps):
        A.add(f"<g {A.show(cuts[k] + (.1 if k else 0), cuts[k + 1], 5, still=k == 1)}>" + A.text(pad, bottom + (28 if narrow else foot / 2 + 5), t, 13.5 if narrow else 15, c["ink"], "m") + "</g>")
    seg = 104 if narrow else 40
    A.progress(pad if narrow else A.W - pad - 3 * seg - 12, bottom + (44 if narrow else foot / 2 - 1), cuts, seg)
    seen = [(rows[i], pad, y_of(i) + shift, i >= i_next) for i in range(i_find, len(rows)) if y_of(i) + shift < bottom + lh * .3 and plain_rows[i].strip()]
    band_at = (pad - 10, y_of(i_fix) + shift - lh * .72 - 1, A.W - 2 * pad + 20, (i_next - i_fix) * lh + 1)
    return seen, band_at, colour, size, lh, bar, foot


def row_art(A: Art, row, size: float, colour: dict) -> str:
    """One terminal row, drawn from x = 0 on its baseline."""
    cw, g, x = size * .6, "", 0
    while x < len(row):
        code, e = row[x][1], x
        while e < len(row) and row[e][1] == code:
            e += 1
        run = "".join(ch for ch, _ in row[x:e])
        if "↳" in run:
            ax = (x + run.index("↳")) * cw
            g += (f'<path d="M{ax + 1.2:.1f} {-size * .7:.1f}V{-size * .28:.1f}H{ax + cw:.1f}m-2.6-2.4l2.6 2.4l-2.6 2.4" fill="none" stroke="{colour[code]}" stroke-width="1.1"/>')
            run = run.replace("↳", " ")
        if run.strip():
            bold = code.startswith("1") or run.strip() in ("HIGH", "MEDIUM", "LOW")
            g += A.text((x + len(run) - len(run.lstrip())) * cw, 0, run.strip(), size, A.c["risk"] if run.strip() == "HIGH" else colour[code], "b" if bold else "c")
        x = e
    return g


def demo(d, theme: str, narrow: bool) -> str:
    """First the full-frame terminal, start to finish. Then its text packs together and, with a puff,
    becomes the frog on the desktop. A click on the frog opens the app's panel."""
    r = d["demo"]
    s, L = r.summary(), strings()
    P, S = 33.0, 18.6  # whole loop, and where the terminal scene hands over
    title = (f"silex-blast-radius --demo runs in a terminal: blast radius score {s['score']} of 100, every kind of access each agent has, and the findings with their fixes. "
             f"Then the text packs together and puffs into a small cloud that becomes the Silex frog on a desktop. A click on the frog opens its panel: {s['score']} of 100, {grade(s['score'])}, and what to fix.")
    A = Art(360, 470, theme, title, P) if narrow else Art(880, 520, theme, title, P)
    c = A.c

    # the desktop waits behind the terminal
    foot = 62 if narrow else 56
    stage = A.H - foot
    after = A.anim([(0, "opacity:0"), (S, "opacity:0"), (S + .01, "opacity:1"), (P - .5, "opacity:1"), (P, "opacity:0")], "linear")
    A.add(f'<g {after}><clipPath id="ds"><path d="M1 {stage}V12A11 11 0 0 1 12 1H{A.W - 12}A11 11 0 0 1 {A.W - 1} 12V{stage}Z"/></clipPath><g clip-path="url(#ds)">'
          f'<rect width="{A.W}" height="{stage}" fill="{c["desk"]}"/><rect width="{A.W}" height="26" fill="{c["bg"]}"/><path d="M0 26.5H{A.W}" stroke="{c["hair"]}"/>')
    for x, w in ((14, 12), (36, 34), (78, 26), (112, 30)):
        A.add(f'<rect x="{x}" y="10" width="{w}" height="6" rx="3" fill="{c["ring"]}"/>')
    slot = len(A.o)  # the terminal is drawn before the frog scene but sits on top of the desktop
    A.add("")
    start = len(A.o)
    A.add(f'<g opacity="0" {A.anim([(0, "opacity:1"), (S, "opacity:1"), (S + .01, "opacity:0"), (P - .5, "opacity:0"), (P, "opacity:1")], "linear")}>'
          f'<rect x="1" y="1" width="{A.W - 2}" height="{A.H - 2}" rx="11" fill="{c["bg"]}"/>')
    seen, band, colour, size, lh, bar, _foot = terminal(A, d, narrow)
    A.add("</g>")
    term, A.o = A.o[start:], A.o[:slot]

    # frog: in the middle when it appears, then to the side for the click
    if narrow:
        F = [(180, 372, 170), (240, 378, 132)]
        pan, note, bub = (16, 30, 390, 442, .84), (24, 38, 312), (24, 116)
    else:
        F = [(440, 418, 206), (740, 426, 146)]
        pan, note, bub = (120, 31, 526, 462, .92), (520, 42, 336), (152, 150)
    spots = [Mascot.at(*f) for f in F]
    fx, fy, k = spots[0]
    mx, my = fx + Mascot.MID[0] * k, fy + Mascot.MID[1] * k
    t_pack, t_go, shut = S + .75, S + 1.05, S + 1.62
    t_frog = shut + 1.05  # the cloud has become the frog
    t_red = t_frog + .95
    t_say = t_red + .8
    t_side, click = t_say + 2.6, t_say + 3.7

    # the terminal's own window closes in around the text
    cx, cy = A.W / 2, stage / 2 + 6
    mini = lambda q, o: f"opacity:{o};transform:translate({cx * (1 - q):.1f}px,{cy * (1 - q):.1f}px) scale({q})"  # noqa: E731
    box = A.anim([(0, mini(1, 1)), (S, mini(1, 1)), (S + .55, mini(.6, 1)), (t_go - .1, mini(.34, 0)), (P, mini(.34, 0))], "cubic-bezier(.5,0,.3,1)")
    A.add(f'<g opacity="0" {box}><rect x=".5" y=".5" width="{A.W - 1}" height="{stage - .5}" rx="11.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>'
          f'<path d="M.5 {bar}V12A11.5 11.5 0 0 1 12 .5H{A.W - 12}A11.5 11.5 0 0 1 {A.W - .5} 12V{bar}Z" fill="{c["soft"]}" stroke="{c["hair"]}"/>'
          + "".join(f'<circle cx="{(14 if narrow else 26) + 4 + 16 * i}" cy="{bar / 2 + .5}" r="4.5" fill="none" stroke="{c["ring"]}" stroke-width="1.5"/>' for i in range(3))
          + A.text(A.W / 2, bar / 2 + 4.5, "acme-api", 12.5, c["mute"], "m", "middle")
          + f'<g {A.anim([(0, "opacity:1"), (S, "opacity:1"), (S + .3, "opacity:0"), (P, "opacity:0")])}><rect x="{band[0]}" y="{band[1]:.1f}" width="{band[2]}" height="{band[3]:.1f}" rx="6" fill="{c["good"]}" fill-opacity=".09"/></g></g>')
    # every row on screen: shrink with the window, pack into a solid block, vanish into one point
    n, cw = len(seen), size * .6
    for i, (row, X, Y, dim) in enumerate(seen):
        plain = "".join(ch for ch, _ in row)
        lead = len(plain) - len(plain.lstrip())
        soft = BITS
        tone = c["risk_mark"] if "HIGH" in plain or "loop" in plain else c["beam"] if "fix:" in plain or row[-1][1] == "32" else soft[i % len(soft)]
        w = (len(plain.rstrip()) - lead) * cw
        dy = i - (n - 1) / 2
        to = lambda u, v, sx, sy, o=1: f"opacity:{o};transform:translate({u - X:.1f}px,{v - Y:.1f}px) scale({sx},{sy})"  # noqa: B023,E731
        q = .6
        near = to(cx + (X - cx) * q, cy + (Y - cy) * q, q, q)
        block = to(mx - (lead * cw + w / 2) * .42, my + dy * lh * .2 + size * .16, .42, .42)
        go = t_go + .014 * (n / 2 - abs(dy))  # the outside goes first
        a = A.anim([(0, "opacity:0;transform:none"), (S, "opacity:0;transform:none"), (S + .01, "opacity:1;transform:none"), (S + .55, near), (t_go - .05, block), (go, block),
                    (go + .34, to(mx, my, .02, .1)), (go + .35, to(mx, my, .02, .1, 0)), (P, "opacity:0;transform:none")], "cubic-bezier(.5,0,.3,1)")
        lit = A.anim([(0, "opacity:.28"), (S, "opacity:.28"), (S + .4, "opacity:1"), (P, "opacity:1")]) if dim else ""
        solid = A.anim([(0, "opacity:0"), (t_pack - .15, "opacity:0"), (t_go - .05, "opacity:1"), (P, "opacity:1")], "linear")
        A.add(f'<g transform="translate({X} {Y:.1f})"><g opacity="0" {a}><g {lit}>{row_art(A, row, size, colour)}</g>'
              f'<rect x="{lead * cw:.1f}" y="{-size * .8:.1f}" width="{w:.1f}" height="{size:.1f}" rx="{size / 2:.1f}" fill="{tone}" opacity="0" {solid}/></g></g>')

    # menu bar: the app's tray frog shows up with it, then the score
    pet = Mascot(A)
    A.add(f'<g {A.show(t_frog, t_red + .3)}>' + pet.tray(A.W - 60, 2, 23, False) + "</g>")
    A.add(f'<g {A.show(t_red + .1, P, still=True)}>' + pet.tray(A.W - 60, 2, 23, True) + A.text(A.W - 14, 17.5, str(s["score"]), 12, c["ink"], "s", "end") + "</g>")

    # a cloud pops out of that point and turns into the frog, which checks what it swallowed
    def put(p) -> str:
        return f"transform:translate({p[0]:.1f}px,{p[1]:.1f}px) scale({p[2]:.3f})"

    move = A.anim([(0, put(spots[0])), (t_side, put(spots[0])), (t_side + .7, put(spots[1])), (P - .02, put(spots[1])), (P, put(spots[0]))])
    sq = lambda a, b: f"transform:translate(183px,215px) scale({a},{b}) translate(-183px,-215px)"  # noqa: E731
    born = A.anim([(0, "opacity:0;" + sq(.02, .02)), (shut - .12, "opacity:0;" + sq(.02, .02)), (shut - .1, "opacity:1;" + sq(.05, .05)), (shut + .16, "opacity:1;" + sq(1.2, 1.14)), (shut + .34, "opacity:1;" + sq(.92, .95)),
                   (shut + .5, "opacity:1;" + sq(1.04, 1.03)), (shut + .66, "opacity:1;" + sq(1, 1)), (P, "opacity:1;" + sq(1, 1))], "ease-in-out")
    p = spots[1]
    cloud = A.anim([(0, "opacity:1"), (t_frog, "opacity:1"), (t_frog + .01, "opacity:0")], "linear")
    calm = A.anim([(0, "opacity:0"), (t_frog, "opacity:0"), (t_frog + .01, "opacity:1")], "linear")
    pop = A.anim([(0, "opacity:0;transform:scale(.2)"), (t_red, "opacity:0;transform:scale(.2)"), (t_red + .25, "opacity:1;transform:scale(1.25)"), (t_red + .4, "opacity:1;transform:scale(1)")])
    hop = A.loop("0%,60%,100%{transform:translate(183px,368px) scale(1,1) translate(-183px,-368px)}66%{transform:translate(183px,368px) scale(1.03,.96) translate(-183px,-368px)}"
                 "76%{transform:translate(183px,350px) scale(.985,1.02) translate(-183px,-368px)}88%{transform:translate(183px,368px) scale(1.02,.98) translate(-183px,-368px)}", 2.6, "cubic-bezier(.3,.7,.4,1)")
    # the check: a light runs once round the frog
    R = 208
    turn = A.anim([(0, "opacity:0;transform:rotate(-90deg)"), (t_frog, "opacity:0;transform:rotate(-90deg)"), (t_frog + .15, "opacity:1;transform:rotate(-60deg)"), (t_red - .1, "opacity:1;transform:rotate(250deg)"),
                   (t_red + .1, "opacity:0;transform:rotate(290deg)")], "linear")
    track = A.anim([(0, "opacity:0"), (t_frog, "opacity:0"), (t_frog + .2, "opacity:1"), (t_red - .1, "opacity:1"), (t_red + .1, "opacity:0")], "linear")
    scan = (f'<g class="mo" transform="translate(183 208)"><circle r="{R}" fill="none" stroke="{c["ring"]}" stroke-width="2.5" opacity="0" {track}/>'
            f'<g opacity="0" {turn}><path d="M{R} 0A{R} {R} 0 0 0 {R * math.cos(1.1):.1f} {-R * math.sin(1.1):.1f}" fill="none" stroke="{BAR["brand"][0]}" stroke-width="7" stroke-linecap="round"/></g></g>')
    puff = f'<circle r="60" fill="none" stroke="{c["ring"]}" stroke-width="3" opacity="0" ' + A.anim([(0, "opacity:0;transform:scale(.2)"), (shut - .1, "opacity:0;transform:scale(.2)"), (shut - .05, "opacity:1;transform:scale(.3)"), (shut + .5, "opacity:0;transform:scale(2.2)"), (P, "opacity:0;transform:scale(.2)")], "ease-out") + "/>"
    for j in range(14):
        ang = 2 * math.pi * j / 14 + .2
        f0, f1 = (f"translate({q * math.cos(ang):.0f}px,{q * math.sin(ang):.0f}px)" for q in (24, 134 + 16 * (j % 3)))
        puff += (f'<circle r="{3 + j % 3}" fill="{BITS[j % 6]}" opacity="0" '
                 + A.anim([(0, f"opacity:0;transform:{f0}"), (shut - .08, f"opacity:0;transform:{f0}"), (shut - .03, f"opacity:1;transform:{f0}"), (shut + .5, f"opacity:0;transform:{f1} scale(.4)"), (P, f"opacity:0;transform:{f0}")], "ease-out") + "/>")
    A.add(f'<g transform="translate({p[0]:.1f} {p[1]:.1f}) scale({p[2]:.3f})" {move}><g class="mo"><g transform="translate(183 215) scale(1.5)">{puff}</g></g><g {born}>{scan}<g class="mo"><g {cloud}>{pet.morph(shut + .1, t_frog - shut - .1)}</g></g>'
          f'<g {hop}><g {calm}>{pet.calm()}</g>{pet.dot(c["desk"], pop)}</g></g>'
          + "</g>")

    # what the app says when a scan finds high risk: a bubble and a system notification
    bx, by = bub
    bw = A.width(L["attention"], 15, "s") + 28
    tone = c["risk_mark"]
    A.add(f'<g {A.show(t_say, t_side + .1, 6, .3)}><rect x="{bx}" y="{by}" width="{bw:.1f}" height="38" rx="16" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5"/>'
          f'<path d="M{bx + bw - 40:.1f} {by + 37.2}l8 9l8-9" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5" stroke-linejoin="round"/>' + A.text(bx + 14, by + 24.5, L["attention"], 15, c["ink"], "s") + "</g>")
    nx, ny, nw = note
    highs = s["findings"]["high"]
    A.add(f'<g {A.show(t_say + .3, t_side + .1, -8, .4)}><rect x="{nx}" y="{ny + 2}" width="{nw}" height="64" rx="14" fill="#000" fill-opacity=".06"/><rect x="{nx + .5}" y="{ny + .5}" width="{nw - 1}" height="63" rx="13.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>'
          f'<g transform="translate({nx + 7} {ny + 10}) scale(.105)">{pet.high(c["bg"])}</g>'
          + A.text(nx + 56, ny + 27, f"Blast radius {s['score']} ({grade(s['score'])})", 14, c["ink"], "s") + A.text(nx + 56, ny + 47, f"{highs} high-risk findings. Click to see the fixes.", 11.8 if narrow else 13, c["body"]) + "</g>")

    # the click, and the panel it opens
    fx, fy, k = spots[1]
    tx, ty = fx + 200 * k, fy + 215 * k
    ptr = A.anim([(0, "opacity:0;transform:translate(60px,60px)"), (click - 1.1, "opacity:0;transform:translate(60px,60px)"), (click - .9, "opacity:1;transform:translate(48px,48px)"), (click - .2, "opacity:1;transform:none"),
                  (click - .08, "opacity:1;transform:scale(.84)"), (click + .1, "opacity:1;transform:none"), (click + (.2 if narrow else 1.2), "opacity:1;transform:none"), (click + (.4 if narrow else 1.5), "opacity:0;transform:none"), (P, "opacity:0;transform:translate(60px,60px)")])
    px, py, pw, ph, z = pan
    ox, oy = (tx - px) / z, (ty - py) / z  # it grows out of the click
    sc = lambda q: f"transform:translate({ox:.0f}px,{oy:.0f}px) scale({q}) translate({-ox:.0f}px,{-oy:.0f}px)"  # noqa: E731
    grow = A.anim([(0, "opacity:0;" + sc(.05)), (click + .05, "opacity:0;" + sc(.05)), (click + .15, "opacity:1;" + sc(.3)), (click + .42, "opacity:1;" + sc(1.03)), (click + .6, "opacity:1;" + sc(1)), (P, "opacity:1;" + sc(1))], "cubic-bezier(.3,.1,.3,1)")
    A.add(f'<g transform="translate({px} {py}) scale({z})"><g {grow}><rect x="-3" y="4" width="{pw + 6}" height="{ph + 3}" rx="17" fill="#000" fill-opacity=".08"/>{panel(A, r, pw, ph, click + .22, P + 1)}</g></g>')
    ring = A.anim([(0, "opacity:0;transform:scale(.3)"), (click - .05, "opacity:0;transform:scale(.3)"), (click, "opacity:.9;transform:scale(.4)"), (click + .45, "opacity:0;transform:scale(1.7)"), (P, "opacity:0;transform:scale(.3)")], "ease-out")
    A.add(f'<g class="mo" transform="translate({tx:.1f} {ty:.1f})"><circle r="20" fill="none" stroke="{c["ink"]}" stroke-width="2" opacity="0" {ring}/><g opacity="0" {ptr}>'
          f'<path d="M0 0V21L5.4 16.2L9 24.4L12.9 22.7L9.4 14.8H16.4Z" fill="#1B2033" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></g></g>')
    A.add("</g>")

    # the caption bar carries on
    A.add(f'<path d="M.5 {stage}H{A.W - .5}" stroke="{c["hair"]}"/>')
    T = [S, t_red + .2, click - .5, P]
    for i, t in enumerate(("Now all of it fits in one frog.", "It sits on your desktop and watches.", "Click it: the score, and what to fix.")):
        A.add(f"<g {A.show(T[i] + .1, T[i + 1], 5)}>" + A.text(14 if narrow else 26, stage + (28 if narrow else foot / 2 + 5), t, 13.5 if narrow else 15, c["ink"], "m") + "</g>")
    seg = 104 if narrow else 40
    A.progress(14 if narrow else A.W - 26 - 3 * seg - 12, stage + (44 if narrow else foot / 2 - 1), T, seg)
    A.add("</g>", *term)
    return A.svg()


# ---------------------------------------------------------------- badges
BADGES = {"license": ("License", "Apache-2.0", "violet"), "dependencies": ("Dependencies", "0", "green"), "network": ("Network calls", "0", "blue")}


def badge(theme: str, left: str, right: str, tint: str) -> str:
    size, H = 12, 26
    wl, wr = Art.width(left, size, "r"), Art.width(right, size, "s")
    W = math.ceil(wl + wr + 36)
    A = Art(W, H, theme, f"{left}: {right}")
    c = A.c
    gel, x = Gel(A), 10 + wl + 8
    A.add(f'<path d="M{x:.1f} .5H{W - 6.5}a6 6 0 0 1 6 6V{H - 6.5}a6 6 0 0 1 -6 6H{x:.1f}Z" fill="{gel.fill(tint)}"/><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="none" stroke="{gel.edge(tint)}" stroke-opacity=".6"/>',
          A.text(10, 17.3, left, size, c["mute"]), A.text(x + 8, 17.3, right, size, gel.ink(tint), "s"))
    return A.svg(frame=False)


# ---------------------------------------------------------------- build
def build() -> dict[str, str]:
    """File name -> SVG text, for every picture."""
    d, out = data(), {}
    for theme, tail in (("light", ""), ("dark", "-dark")):
        for name, fn in (("demo", demo), ("reach", reach), ("story", story), ("compare", compare)):
            out[f"{name}{tail}.svg"] = fn(d, theme, False)
            out[f"{name}-narrow{tail}.svg"] = fn(d, theme, True)
        for name, (left, right, tint) in BADGES.items():
            out[f"badge-{name}{tail}.svg"] = badge(theme, left, right, tint)
    return out


def main() -> None:
    for name, text in build().items():
        (ART / name).write_text(text, encoding="utf-8")
        print(f"docs/art/{name}  {len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
