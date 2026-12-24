"""Draw the README pictures from real scans.

    python docs/art/readme_art.py

Nothing here is typed in by hand: agents, servers, kinds of access, approval
states, scores and terminal text all come from running the tool on its bundled
demo and on the two example folders.

    demo       `agent-blast-radius --demo` prints its real output, the desktop frog
               swallows it, and a click on the frog opens the app's panel
    story      the same scan in five short scenes
    compare    examples/yolo shrinking to examples/claude-code-hardened
    badge-*    the four facts under the title

demo, story and compare come in four files each: a wide one for desktop, a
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

# Neutrals, one blue in two strengths for "acts without asking", and red only where
# the point is the risk itself: the leak path, a high score, a high finding.
THEMES = {
    "light": dict(bg="#FFFFFF", ink="#0F172A", body="#475467", mute="#667085", hair="#E4E7EC", soft="#F7F8FA", ring="#CDD3DD",
                  slice="#C3CDDC", never="#173F7A", limited="#8FB2E0", limited_ink="#4671AC", asks="#B9C2D0", dim="#EDF0F4",
                  risk="#C4244B", good="#00805A", ghost="#E8EEF7"),
    "dark": dict(bg="#0D1117", ink="#F0F3F8", body="#A9B4C2", mute="#8D98A7", hair="#2A313B", soft="#151B23", ring="#3A434F",
                 slice="#4A5667", never="#5E9BEF", limited="#2F5A94", limited_ink="#84AEE6", asks="#465162", dim="#1C232C",
                 risk="#F0567A", good="#3CCB93", ghost="#18222F"),
}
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
        """frames: (seconds, css). Everything shares one clock, so scenes stay in step."""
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

    def svg(self, frame: bool = True) -> str:
        c, W, H = self.c, self.W, self.H
        defs = "".join(f'<path id="{g}" d="{d}"/>' for g, d in sorted(self.used.items()))
        css = "".join(self.rules) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}.mo{display:none}}" if self.rules else ""
        box = (f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="11.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>' if frame else "")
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

    def pie(self, cap: str) -> str:
        a, b = self.span[cap]
        (x0, y0), (x1, y1) = self.pt(a, self.R), self.pt(b, self.R)
        return f"M0 0L{x0:.2f} {y0:.2f}A{self.R} {self.R} 0 0 1 {x1:.2f} {y1:.2f}Z"

    def open(self) -> str:
        return f'<g transform="translate({self.cx} {self.cy})">'

    def rings(self, only_outer: bool = False) -> str:
        c = self.a.c
        s = f'<circle r="{self.R}" fill="none" stroke="{c["ring"]}"/>'
        for f in () if only_outer else (.2, .5):
            s += f'<circle r="{self.radius(f) - 1.2:.1f}" fill="none" stroke="{c["ring"]}" stroke-dasharray="1.5 3.5" stroke-linecap="round"/>'
        return s

    def spokes(self) -> str:
        c, s = self.a.c, ""
        for a, _b in self.span.values():
            (x0, y0), (x1, y1) = self.pt(a, self.r0), self.pt(a, self.R + 1)
            s += f"M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}"
        return f'<path d="{s}" stroke="{c["bg"]}" stroke-width="2.5"/>'

    def hub(self) -> str:
        c = self.a.c
        return f'<circle r="{self.r0:.1f}" fill="{c["bg"]}"/><circle r="{self.r0 - 1:.1f}" fill="none" stroke="{c["ring"]}"/>'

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


# ---------------------------------------------------------------- data
def factors(result) -> dict[str, float]:
    out = {c: 0.0 for c in CAPABILITIES}
    for e in result.edges:
        out[e.capability] = max(out[e.capability], _factor(e))
    return out


def state_colour(c: dict, f: float) -> str:
    return c["never"] if f >= 1 else c["limited"] if f >= .5 else c["asks"]


def data():
    demo = ROOT / "src" / "agent_blast_radius" / "demo" / "home"
    ex = ROOT / "examples"
    return dict(demo=scan(demo, demo / "work" / "acme-api"), yolo=scan(ex / "yolo", ex / "yolo"),
                hard=scan(ex / "claude-code-hardened", ex / "claude-code-hardened"))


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
    head(2, f"{full + part} of them", "never ask you.")
    sw = lambda col: f'<rect x="-6" y="-6" width="12" height="12" rx="3" fill="{col}"/>'  # noqa: E731
    rows(2, [("No approval needed", str(full), c["ink"], sw(c["never"])), ("Pre-approved, narrow scope", str(part), c["ink"], sw(c["limited"])),
             ("Asks you first", str(asks), c["ink"], sw(c["asks"]))])
    # 4 why it matters
    head(3, "One Slack message", "can leak your .env.")
    num = lambda k: (f'<circle r="9" fill="{c["risk"]}"/>' + A.text(0, 4, str(k), 11, c["bg"], "s", "middle"))  # noqa: E731
    rows(3, [("Slack text comes in", "no approval", c["risk"], num(1)), (".env is read", "no approval", c["risk"], num(2)),
             ("curl sends it out", "no approval", c["risk"], num(3))], 1.0, .95)
    # 5 the number
    head(4, "Blast radius", f"{score} of 100, ")
    A.add(f"<g {A.show(T[4] + .15, P, 8)}>" + A.text(x0 + A.width(f"{score} of 100, ", hs, "d", -.018), hy + hl, grade(score), hs, c["risk"], "d", track=-.018) + "</g>")
    para(4, ["The filled share of the wheel is the score.", f"{s['edges_with_source']} of {s['edges']} grants cite their config file."])

    # the wheel ------------------------------------------------------
    spin = 'opacity="1" ' + A.anim([(0, "transform:rotate(-60deg)"), (.4, "transform:rotate(-20deg)"), (T[1] - .2, "transform:rotate(330deg)"), (T[1] + .3, "transform:rotate(360deg)"), (P, "transform:rotate(360deg)")], "linear")
    R, r0 = wheel.R, wheel.r0
    A.add(wheel.open(), wheel.rings())
    # a quiet scan light during the first scene
    turn = A.anim([(0, "transform:rotate(-60deg);opacity:0"), (.4, "transform:rotate(-20deg);opacity:1"), (T[1] - .2, "transform:rotate(330deg);opacity:1"),
                   (T[1] + .3, "transform:rotate(360deg);opacity:0"), (P, "transform:rotate(360deg);opacity:0")], "linear")
    beam = ""
    for k in range(1, 13):  # wedges on top of each other, so there is no seam between them
        u, v = wheel.pt(math.radians(-90 - 5 * k), R)
        beam += f'<path d="M0 0L{u:.1f} {v:.1f}A{R} {R} 0 0 1 0 {-R}Z"/>'
    beam = f'<g fill="{c["good"]}" fill-opacity=".022">{beam}</g>'
    A.add(f'<g class="mo"><g opacity="0" {turn}>{beam}<path d="M0 0V{-R}" stroke="{c["good"]}" stroke-opacity=".7"/></g></g>')
    # one dot per server, on the inner ring, until the slices grow over them
    dots = ""
    for k in range(s["mcp_servers"]):
        x, y = wheel.pt(-math.pi / 2 + 2 * math.pi * k / s["mcp_servers"], wheel.radius(.5))
        dots += f'<g {A.show(.7 + .12 * k, T[1] + .5)}><circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{c["ink"]}"/></g>'
    A.add(f'<g class="mo">{dots}</g>')
    path_caps = [e.capability for e in legs]
    for i, (cap, f) in enumerate(fac.items()):
        if not f:
            continue
        k2, k3 = wheel.radius(.2) / R, wheel.radius(f) / R
        g, rcol = T[1] + .35 + .1 * i, state_colour(c, f)
        t3 = T[2] + .5 + .07 * i
        lit = c["risk"] if cap in path_caps else c["dim"]
        ang = A.anim([(0, f"transform:scale(0);fill:{c['slice']}"), (g, f"transform:scale(0);fill:{c['slice']}"),
                      (g + .7, f"transform:scale({k2:.4f});fill:{c['slice']}"), (t3, f"transform:scale({k2:.4f});fill:{c['slice']}"),
                      (t3 + .8, f"transform:scale({k3:.4f});fill:{rcol}"), (T[3] + .1, f"transform:scale({k3:.4f});fill:{rcol}"),
                      (T[3] + .7, f"transform:scale({k3:.4f});fill:{lit}"), (T[4] + .1, f"transform:scale({k3:.4f});fill:{lit}"),
                      (T[4] + .8, f"transform:scale({k3:.4f});fill:{rcol}"), (P - .3, f"transform:scale({k3:.4f});fill:{rcol};opacity:1"),
                      (P, f"transform:scale({k3:.4f});fill:{rcol};opacity:0")])
        A.add(f'<path d="{wheel.pie(cap)}" fill="{rcol}" transform="scale({k3:.4f})" {ang}/>')
    A.add(f'<g {A.show(T[1] + .2, P, 0, .2)}>{wheel.spokes()}</g>', wheel.rings(True), wheel.hub())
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
    fr = Frog(A, theme)
    k = r0 * 1.72 / 220  # its mouth sits where the scan light starts
    A.add(f'<g {A.show(0, T[1] + .45, 0, .3)}><g transform="translate({-104 * k:.1f} {-107 * k:.1f}) scale({k:.3f})">{fr.draw("scan", beam=spin)}</g></g>')
    A.add(A.count(0, ny, 0, reached, ns, T[1] + .5, T[2] + .45, 1.4, 11))
    A.add(f'<g {A.show(T[2] + .5, T[3], 0, .4)}>' + A.text(0, ny, str(full + part), ns, c["ink"], "d", "middle", -.02) + "</g>")
    A.add(A.count(0, ny, 0, score, ns, T[4] + .3, P, 1.1, 12))
    A.add("</g>")
    p, q, k = Frog.at(306, 92, 84) if narrow else Frog.at(98, 372, 108)
    A.add(f'<g {A.show(T[4] + .5, P, 0, .5)}><g transform="translate({p:.1f} {q:.1f}) scale({k:.3f})">{fr.draw("high", water=A.anim([(0, "transform:translateY(112px)"), (T[4] + .5, "transform:translateY(112px)"), (T[4] + 1.8, "transform:none"), (P, "transform:none")]))}</g></g>')
    A.progress(x0, py, T, 40 if not narrow else 58.4)
    return A.svg()


# ---------------------------------------------------------------- before and after
def compare(d, theme: str, narrow: bool) -> str:
    y, h = d["yolo"], d["hard"]
    sy, sh = y.summary(), h.summary()
    fy, fh = factors(y), factors(h)
    P = 12.0
    title = (f"The same wheel for two example configs. examples/yolo, approvals off: {sy['score']} of 100, {sy['capabilities_without_approval']} kinds of access "
             f"without asking. examples/claude-code-hardened: {sh['score']} of 100, {sh['capabilities_without_approval']} without asking.")
    if narrow:
        A = Art(360, 640, theme, title, P)
        R, ls, gap, hs = 88, 11.5, 11, 18
        spots = [(180, 186, 40), (180, 500, 354)]
    else:
        A = Art(880, 446, theme, title, P)
        R, ls, gap, hs = 116, 13, 14, 22
        spots = [(232, 262, 52), (648, 262, 52)]
    c = A.c
    names = ["Approvals off", "Locked down"]
    subs = [f"{s['capabilities_without_approval']} of {len(CAPABILITIES)} kinds of access never ask" for s in (sy, sh)]
    t0 = 3.6  # the right wheel starts to shrink
    for i, ((cx, cy, ty), fac, s) in enumerate(zip(spots, (fy, fh), (sy, sh))):
        w = Wheel(A, cx, cy, R)
        head = lambda k: (A.text(cx, ty, names[k], hs, c["ink"], "d", "middle", -.012)  # noqa: B023,E731
                          + A.text(cx, ty + hs + 2, subs[k], 13 if narrow else 14.5, c["body"], "r", "middle"))  # noqa: B023
        if i == 0:
            A.add(f"<g>{head(0)}</g>")
        else:  # starts as the same setup, then becomes the locked-down one
            A.add(f'<g {A.show(0, t0, 0, .01)}>{head(0)}</g>', f"<g {A.show(t0, P, 5)}>{head(1)}</g>")
        A.add(w.open(), w.rings())
        for k, cap in enumerate(CAPABILITIES):
            a, b = w.radius(fy[cap]) / R, w.radius(fac[cap]) / R
            ca, cb = state_colour(c, fy[cap]), state_colour(c, fac[cap])
            g = .2 + .06 * k
            if i == 0:
                if not a:
                    continue
                an = A.anim([(0, "transform:scale(0);opacity:1"), (g, "transform:scale(0)"), (g + .8, f"transform:scale({a:.4f})"),
                             (P - .4, f"transform:scale({a:.4f});opacity:1"), (P, f"transform:scale({a:.4f});opacity:0")])
                A.add(f'<path d="{w.pie(cap)}" fill="{ca}" transform="scale({a:.4f})" {an}/>')
                continue
            if a:  # the ghost of the wheel on the left
                A.add(f'<path d="{w.pie(cap)}" fill="{c["ghost"]}" transform="scale({a:.4f})" {A.anim([(0, "opacity:0"), (t0, "opacity:0"), (t0 + .1, "opacity:1"), (P - .4, "opacity:1"), (P, "opacity:0")])}/>')
            if not (a or b):
                continue
            tt = t0 + .06 * k
            col = cb if b else ca
            an = A.anim([(0, f"transform:scale(0);fill:{ca};opacity:1"), (g, f"transform:scale(0);fill:{ca}"), (g + .8, f"transform:scale({a:.4f});fill:{ca}"),
                         (tt, f"transform:scale({a:.4f});fill:{ca}"), (tt + 1.3, f"transform:scale({b:.4f});fill:{col}"),
                         (P - .4, f"transform:scale({b:.4f});fill:{col};opacity:1"), (P, f"transform:scale({b:.4f});fill:{col};opacity:0")])
            A.add(f'<path d="{w.pie(cap)}" fill="{col}" transform="scale({b:.4f})" {an}/>')
        A.add(w.spokes(), w.rings(True), w.hub(), w.labels(ls, gap))
        ns = w.r0 * .92
        if i == 0:
            A.add(A.count(0, ns * .36, 0, sy["score"], ns, .3, P, 1.1, 10))
        else:
            A.add(f'<g {A.show(.3, t0 + .05, 0, .5)}>' + A.text(0, ns * .36, str(sy["score"]), ns, c["ink"], "d", "middle", -.02) + "</g>")
            A.add(A.count(0, ns * .36, sy["score"], sh["score"], ns, t0 + .1, P, 1.4, 12))
        A.add("</g>")
    if narrow:
        A.add(f'<path d="M20 {314.5}H340" stroke="{c["hair"]}"/>')
    else:
        A.add(f'<path d="M440.5 40V{A.H - 40}" stroke="{c["hair"]}"/>')
    return A.svg()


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


class Frog:
    """The desktop app's own frog art (desktop/assets/mascot), cut into parts we can move."""

    def __init__(self, art: Art, theme: str):
        self.a, self.theme, self.seen = art, theme, set()

    def draw(self, state: str, beam: str = "", water: str = "", pupils: str = "") -> str:
        """One state in the art's own 220 x 210 space. beam, water and pupils are motion attributes."""
        svg = (ROOT / "desktop" / "assets" / "mascot" / f"frog-{self.theme}-{state}.svg").read_text(encoding="utf-8")
        defs = re.search(r"<defs>(.*?)</defs>", svg, re.S)[1]
        body = svg[svg.index("</style>") + 8:svg.rindex("</svg>")]
        # blurred glows cost phones a lot: faint ones go, strong ones become a wide pale line
        def glow(m):
            tag = m[0]
            if 'stroke-opacity="0.75"' not in tag:
                return ""
            return tag.replace(' filter="url(#fgl)"', "").replace('stroke-opacity="0.75"', 'stroke-opacity="0.2"')
        body = re.sub(r'<(ellipse|path|circle)\b[^>]*filter="url\(#fgl\)"[^>]*></\1>', glow, body)
        body = re.sub(r'<rect class="sheen".*?</rect>', "", body)
        body = re.sub(r'<path [^>]*stroke="(#00E5FF|#FF2A9D|#FF00[0-9A-F]{2})"[^>]*></path>', "", body)  # the app's glitch lines, too busy on a page
        if state == "high":
            body = body.replace('fill="url(#flowg)" opacity="0.5"', 'fill="url(#flowg)" opacity="0.22"')
        rise = re.search(r'<path d="M-10 (\d+) Q.*?</path><path d="M-10 \1 Q.*?</path>', body, re.S)
        if rise and water:
            body = body.replace(rise[0], f"<g {water}>{rise[0]}</g>")
        scanning = state == "scan"
        body = re.sub(r'class="rd-\w+" opacity="\d"', beam or f'opacity="{int(scanning)}"', body)
        body = re.sub(r'class="mo-\w+"', "", body)
        body = body.replace('class="pupil"', pupils).replace('class="eyeball"', "").replace('class="flow"', "")
        body = re.sub(r'class="stretch[^"]*"', "", body)
        name = f"{self.theme[0]}{state[0:2]}"
        ids = {"fc": "fc", "ffg": f"{name}g", "fsg": f"{name}s", "flowg": f"{name}f"}
        keep = ""
        for old, new in ids.items():
            body = body.replace(f"url(#{old})", f"url(#{new})")
            part = re.search(rf'<(linearGradient|clipPath) id="{old}".*?</\1>', defs, re.S)
            if part and f"url(#{new})" in body and new not in self.seen:
                self.seen.add(new)
                keep += part[0].replace(f'id="{old}"', f'id="{new}"')
        body = re.sub(r"\s*\n\s*", "", body)
        body = re.sub(r"></(path|ellipse|circle|line|rect|stop)>", "/>", body)
        return (f"<defs>{keep}</defs>" if keep else "") + body

    @staticmethod
    def at(cx: float, base: float, w: float) -> tuple[float, float, float]:
        """Where to put the art so it stands on `base`, centred on `cx`, `w` wide."""
        k = w / 220
        return cx - 100 * k, base - 192 * k, k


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


# the app's panel is dark on every desktop (desktop/ui/popup.css)
PANEL = dict(bg="#07110D", panel="#0B1914", panel2="#0F211A", line="#1A3529", ink="#DDF3E8", muted="#7FA494", red="#FF4D5E", core="#FFE3E6", water="#8F1B27",
             pond="#1B0E10", green="#46FFB0", on_green="#052014")


def panel(A: Art, r, w: float, h: float, t: float, end: float) -> str:
    """The app's panel for scan `r`, drawn from its own layout, words and colours. Fills in from time t."""
    L, c, s = strings(), PANEL, r.summary()
    score, pad = s["score"], 18
    rank = {"high": 0, "medium": 1, "low": 2}
    findings = sorted(r.findings, key=lambda f: rank[f.severity])
    art = Frog(A, "dark")
    pond = 184
    o = [f'<clipPath id="pc"><rect width="{w}" height="{h}" rx="14"/></clipPath><g clip-path="url(#pc)">',
         f'<rect width="{w}" height="{h}" fill="{c["bg"]}"/><rect width="{w}" height="{pond}" fill="{c["pond"]}"/>']
    grid = "".join(f"M{x} 0V{pond}" for x in range(14, int(w), 14)) + "".join(f"M0 {y}H{w}" for y in range(14, pond, 14))
    o.append(f'<path d="{grid}" stroke="{c["red"]}" stroke-opacity=".08"/><path d="M0 {pond}H{w}" stroke="{c["red"]}" stroke-opacity=".4"/>')
    fx, fy, k = Frog.at(72, 134, 122)
    o.append(f'<g transform="translate({fx:.1f} {fy:.1f}) scale({k:.3f})">{art.draw("high")}</g>')
    x = 148
    o.append(A.text(x, 38, L["scoreLine"], 13, c["muted"]))
    ink, A.c = A.c, {**A.c, "ink": c["core"]}
    big = A.width(str(score), 58, "d", -.02)
    o.append(A.count(x + big / 2, 90, 0, score, 58, t, end, 1.1, 12))
    A.c = ink
    o.append(A.text(x + big + 7, 90, "/100", 15, c["muted"]))
    o.append(A.text(x, 114, grade(score), 14, c["red"], "s") + A.text(x + A.width(grade(score), 14, "s"), 114, f", {L['firstScan']}", 14, c["muted"]))
    # the score as a water level
    tw = w - 2 * pad
    fill = A.anim([(0, "transform:scaleX(0)"), (t, "transform:scaleX(0)"), (t + 1.2, "transform:scaleX(1)"), (A.P, "transform:scaleX(1)")])
    o.append(f'<clipPath id="pt"><rect x="{pad}" y="146" width="{tw}" height="12" rx="6"/></clipPath><g clip-path="url(#pt)">'
             f'<g transform="translate({pad} 146)"><rect {fill} width="{tw * score / 100:.1f}" height="12" fill="{c["water"]}"/></g></g>'
             f'<rect x="{pad}" y="146" width="{tw}" height="12" rx="6" fill="none" stroke="{c["red"]}" stroke-width="1.5"/>')
    for i, g in enumerate(("low", "moderate", "high", "critical")):
        if i:
            o.append(f'<path d="M{pad + tw * i / 4:.1f} 147V157" stroke="{c["red"]}" stroke-opacity=".5"/>')
        o.append(A.text(pad + tw * (i + .5) / 4, 173, g, 11, c["core"] if g == grade(score) else c["muted"], "m" if g == grade(score) else "r", "middle"))
    n = s["agents"]
    o.append(A.text(pad, pond + 24, "acme-api", 13, c["ink"], "s") + A.text(w - pad, pond + 24, "scanned just now", 12.5, c["muted"], "r", "end"))
    o.append(A.text(pad, pond + 43, f"{n} agent{'s' if n != 1 else ''}, {s['capabilities_without_approval']} of {len(CAPABILITIES)} kinds of access without asking", 12.5, c["muted"]))
    y = pond + 60
    o.append(A.text(pad, y + 14, f"{len(findings)} to fix", 14, c["ink"], "s"))
    y += 24
    foot = h - 50
    o.append(f'<clipPath id="pl"><rect y="{y}" width="{w}" height="{foot - y}"/></clipPath><g clip-path="url(#pl)">')
    top = y
    rows, i = "", 0
    while y < foot and i < len(findings):
        f = findings[i]
        col = {"high": c["red"], "medium": "#FFC53D", "low": c["muted"]}[f.severity]
        tl = lines_of(L[f.id], 13, "s", tw - 70)
        rh = 17 * len(tl) + 30
        g = f'<rect x="{pad}" y="{y + 8}" width="3" height="{rh - 16}" rx="1.5" fill="{col}"/>'
        if i:
            g += f'<path d="M{pad} {y}H{w - pad}" stroke="{c["line"]}"/>'
        g += "".join(A.text(pad + 14, y + 20 + 17 * j, ln, 13, c["ink"], "s") for j, ln in enumerate(tl))
        g += A.text(w - pad - 12, y + 20, f.severity, 11.5, col, "s", "end")
        g += A.text(pad + 14, y + 20 + 17 * len(tl), f"{f.agent}, {f.evidence[0].file}", 12, c["muted"])
        rows += f"<g {A.show(t + .7 + .16 * i, end, 8, .4, still=True)}>{g}</g>"
        y, i = y + rh, i + 1
    o.append(f'<rect x="{pad + .5}" y="{top + .5}" width="{tw - 1}" height="{y - top}" rx="12" fill="{c["panel"]}" stroke="{c["line"]}"/>{rows}</g>')
    o.append(f'<rect y="{foot}" width="{w}" height="50" fill="{c["bg"]}"/><path d="M0 {foot}H{w}" stroke="{c["line"]}"/>')
    b1, b2 = A.width(L["fullReport"], 13, "s") + 24, A.width(L["rescan"], 13, "s") + 24
    o.append(f'<rect x="{pad}" y="{foot + 10}" width="{b1:.1f}" height="29" rx="8" fill="{c["green"]}"/>' + A.text(pad + 12, foot + 29, L["fullReport"], 13, c["on_green"], "s"))
    o.append(f'<rect x="{pad + b1 + 8:.1f}" y="{foot + 10}" width="{b2:.1f}" height="29" rx="8" fill="{c["panel2"]}" stroke="{c["line"]}"/>' + A.text(pad + b1 + 20, foot + 29, L["rescan"], 13, c["ink"], "s"))
    if w > 360:
        o.append(A.text(w - pad, foot + 29, L["local"], 12, c["muted"], "r", "end"))
    o.append(f'</g><rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="none" stroke="{c["red"]}" stroke-opacity=".35"/>')
    return "".join(o)


def demo(d, theme: str, narrow: bool) -> str:
    """The terminal's output is pulled into the desktop frog; a click on the frog opens the panel."""
    r = d["demo"]
    s, L = r.summary(), strings()
    P, cmd = 19.0, "agent-blast-radius --demo"
    T = [0, 4.7, 7.2, 10.9, P]
    title = (f"A terminal runs {cmd} and prints every permission. The text is pulled into the SILEX frog, which turns red on the desktop. "
             f"A click opens its panel: blast radius {s['score']} of 100, {grade(s['score'])}, and what to fix.")
    if narrow:
        A = Art(360, 640, theme, title, P)
        foot, size, lh, win = 62, 10, 15, (12, 40, 336, 336)
        F = [(278, 556, 130), (180, 470, 250), (286, 567, 100)]
        pan, note, bub = (16, 34, 328, 447), (24, 40, 312), (26, 196)
    else:
        A = Art(880, 556, theme, title, P)
        foot, size, lh, win = 56, 9.6, 15, (24, 44, 700, 440)
        F = [(802, 482, 140), (440, 462, 290), (734, 474, 196)]
        pan, note, bub = (124, 37, 484, 452), (520, 44, 336), (160, 186)
    c, stage = A.c, A.H - foot
    dark = theme == "dark"

    # the desktop
    A.add(f'<clipPath id="ds"><path d="M1 {stage}V12A11 11 0 0 1 12 1H{A.W - 12}A11 11 0 0 1 {A.W - 1} 12V{stage}Z"/></clipPath><g clip-path="url(#ds)">'
          f'<rect width="{A.W}" height="{stage}" fill="{c["soft"]}"/><rect width="{A.W}" height="26" fill="{c["bg"]}"/><path d="M0 26.5H{A.W}" stroke="{c["hair"]}"/>')
    for x, w in ((14, 12), (36, 34), (78, 26), (112, 30)):
        A.add(f'<rect x="{x}" y="10" width="{w}" height="6" rx="3" fill="{c["ring"]}"/>')
    # menu bar: the app's tray frog, with the score next to it once it is known
    body = re.search(r'<clipPath id="fc"><path d="([^"]+)"', (ROOT / "desktop/assets/mascot/frog-light-safe.svg").read_text(encoding="utf-8"))[1]
    t_full = 6.9
    tray = lambda col, extra: (f'<g {extra}><g transform="translate({A.W - 52} 4) scale(.088)"><path d="{body}" fill="none" stroke="{col}" stroke-width="16"/></g>')  # noqa: E731
    A.add(tray(c["good"], A.anim([(0, "opacity:1"), (t_full, "opacity:1"), (t_full + .3, "opacity:0"), (P - .6, "opacity:0"), (P - .2, "opacity:1"), (P, "opacity:1")]) + ' opacity="0"') + "</g>")
    A.add(tray(c["risk"], A.show(t_full, P - .3, still=True)) + A.text(A.W - 14, 17.5, str(s["score"]), 12, c["ink"], "s", "end") + "</g>")

    # the terminal window and its rows
    out = render.terminal(r, color=True).split("\n")
    wx, wy, ww, wh = win
    pad, cw = 16, size * .6
    cols = int((ww - 2 * pad) / cw)
    colour = {"0": c["body"], "1": c["ink"], "31": c["never"], "1;31": c["risk"], "33": c["limited_ink"], "1;33": c["limited_ink"], "90": c["mute"], "32": c["good"], "1;32": c["good"]}
    grants = tuple(f"  {t}" for t in ("limited", "asks first", "no approval"))
    rows = [[(ch, "p" if i == 0 else "1") for i, ch in enumerate("$ " + cmd)], []]
    for line in out:
        rows += wrap(spans(line), cols, ANSI.sub("", line).startswith(grants))
    y0 = wy + 34 + 18
    rows = rows[:int((wy + wh - 8 - y0) / lh) + 1]
    # frog positions, and where its mouth is while it eats
    spots = [Frog.at(*f) for f in F]
    fx, fy, k = spots[0]
    mx, my = fx + 104 * k, fy + 107 * k
    t_squeeze, t_go = T[1], T[1] + 1.0
    shut = t_go + 1.15
    # window: tightens around the text, then is pulled in last
    cx, cy = wx + ww / 2, wy + wh / 2
    mini = lambda q, o: f"opacity:{o};transform:translate({cx * (1 - q):.1f}px,{cy * (1 - q):.1f}px) scale({q})"  # noqa: E731
    boxed = A.anim([(0, mini(1, 1)), (t_squeeze + .1, mini(1, 1)), (t_squeeze + .55, mini(.56, 1)), (t_go - .12, mini(.24, 0)), (P - .5, mini(.24, 0)), (P - .49, mini(1, 0)), (P, mini(1, 1))], "cubic-bezier(.45,0,.4,1)")
    shadow = f'<rect x="{wx}" y="{wy + 3}" width="{ww}" height="{wh}" rx="10" fill="{c["ink"] if not dark else "#000"}" fill-opacity=".05"/>'
    A.add(f'<g opacity="0" {boxed}>{shadow}<rect x="{wx + .5}" y="{wy + .5}" width="{ww - 1}" height="{wh - 1}" rx="9.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>'
          f'<path d="M{wx} {wy + 28.5}H{wx + ww}" stroke="{c["hair"]}"/>' + "".join(f'<circle cx="{wx + 18 + 14 * i}" cy="{wy + 14.5}" r="4" fill="none" stroke="{c["ring"]}" stroke-width="1.4"/>' for i in range(3))
          + A.text(cx, wy + 18.5, "acme-api", 11.5, c["mute"], "m", "middle") + "</g>")
    mid = (len(rows) - 1) / 2
    for i, row in enumerate(rows):
        if not "".join(ch for ch, _ in row).strip():
            continue
        g, x = "", 0
        while x < len(row):
            code, e = row[x][1], x
            while e < len(row) and row[e][1] == code:
                e += 1
            run = "".join(ch for ch, _ in row[x:e])
            if run.strip():
                lp = len(run) - len(run.lstrip())
                g += A.text((x + lp) * cw, 0, run.strip(), size, c["good"] if code == "p" else colour[code], "b" if code[0] in "1p" else "c")
            x = e
        X, Y = wx + pad, y0 + i * lh
        t_in = .5 if i == 0 else 1.7 + .055 * i
        # 1 tighten into a small block, 2 fly to the mouth, nearest rows first
        bx, by = cx - ww * .24, cy + (i - mid) * lh * .5
        qx, qy = cx - ww * .19, cy + (i - mid) * lh * .27
        go = t_go + .022 * (len(rows) - 1 - i) * (28 / len(rows))
        far = (qx + (mx - qx) * .5, qy + (my - qy) * .3)
        to = lambda u, v, sx, sy, o=1: f"opacity:{o};transform:translate({u - X:.1f}px,{v - Y:.1f}px) scale({sx},{sy})"  # noqa: B023,E731
        a = A.anim([(0, "opacity:0;transform:none"), (t_in, "opacity:0;transform:none"), (t_in + .12, "opacity:1;transform:none"), (t_squeeze + .1, "opacity:1;transform:none"),
                    (t_squeeze + .55, to(bx, by, .5, .5)), (t_go - .1, to(qx, qy, .4, .4)), (go, to(qx, qy, .4, .4)), (go + .22, to(*far, .34, .5)),
                    (go + .4, to(mx - 5, my, .03, .3)), (go + .41, to(mx - 5, my, .03, .3, 0)), (P - .01, "opacity:0;transform:none"), (P, "opacity:0;transform:none")], "cubic-bezier(.45,0,.4,1)")
        # squeezed text packs into a solid bar, so the stream stays visible in flight
        plain = "".join(ch for ch, _ in row)
        tone = c["risk"] if "score" in plain else c["never"] if "no approval" in plain else c["limited"] if "limited" in plain else c["slice"]
        lead = len(plain) - len(plain.lstrip())
        bar = (f'<rect x="{lead * cw:.1f}" y="{-size * .8:.1f}" width="{(len(plain.rstrip()) - lead) * cw:.1f}" height="{size:.1f}" rx="{size / 2:.1f}" fill="{tone}" opacity="0" '
               + A.anim([(0, "opacity:0"), (t_squeeze + .5, "opacity:0"), (t_go - .1, "opacity:1"), (P - .02, "opacity:1"), (P, "opacity:0")], "linear") + "/>")
        A.add(f'<g transform="translate({X} {Y:.1f})"><g opacity="0" {a}>{g}{bar}</g></g>')

    # the frog: watches the scan, swallows the text, fills up red
    def put(p) -> str:
        return f"transform:translate({p[0]:.1f}px,{p[1]:.1f}px) scale({p[2]:.3f})"

    t_side = T[3] - 1.3
    move = A.anim([(0, put(spots[0])), (t_full, put(spots[0])), (t_full + .8, put(spots[1])), (t_side, put(spots[1])), (t_side + .7, put(spots[2])),
                   (P - 1.0, put(spots[2])), (P - .3, put(spots[0])), (P, put(spots[0]))])
    sq = lambda a, b: f"transform:translate(100px,186px) scale({a},{b}) translate(-100px,-186px)"  # noqa: E731
    gulp = A.anim([(0, sq(1, 1)), (t_go + .3, sq(1, 1)), (t_go + .55, sq(.94, 1.07)), (t_go + .85, sq(1.08, .95)), (shut, sq(1.2, .84)), (shut + .16, sq(.9, 1.13)),
                   (shut + .34, sq(1.06, .95)), (shut + .5, sq(1, 1)), (P, sq(1, 1))], "ease-in-out")
    p = spots[2]
    A.add(f'<g transform="translate({p[0]:.1f} {p[1]:.1f}) scale({p[2]:.3f})" {move}><g {gulp}>')
    art = Frog(A, theme)
    beam = 'opacity="1" ' + A.loop("from{transform:rotate(0)}to{transform:rotate(360deg)}", 2, "linear")
    calm = A.anim([(0, "opacity:1"), (shut - .32, "opacity:1"), (shut - .12, "opacity:0"), (P - .9, "opacity:0"), (P - .3, "opacity:1"), (P, "opacity:1")])
    hot = A.anim([(0, "opacity:0"), (shut - .36, "opacity:0"), (shut - .18, "opacity:1"), (P - .9, "opacity:1"), (P - .3, "opacity:0"), (P, "opacity:0")])
    fillup = A.anim([(0, "transform:translateY(112px)"), (shut - .3, "transform:translateY(112px)"), (shut + .8, "transform:none"), (P, "transform:none")])
    hop = A.loop("0%,60%,100%{transform:translate(100px,186px) scale(1,1) translate(-100px,-186px)}66%{transform:translate(100px,186px) scale(1.05,.93) translate(-100px,-186px)}"
                 "76%{transform:translate(100px,168px) scale(.97,1.04) translate(-100px,-186px)}88%{transform:translate(100px,186px) scale(1.03,.96) translate(-100px,-186px)}", 2.4, "cubic-bezier(.3,.7,.4,1)")
    look = A.anim([(0, "transform:translate(-5px,3px)"), (2, "transform:translate(-7px,-1px)"), (4, "transform:translate(-6px,6px)"), (5, "transform:translate(-7px,2px)"), (P, "transform:translate(-5px,3px)")], "ease-in-out")
    A.add(f'<g opacity="0" {calm}>{art.draw("scan", beam=beam, pupils=look)}</g>')
    A.add(f'<g {hot}><g {hop}>{art.draw("high", water=fillup)}</g></g></g>')
    # the puff
    puff = f'<circle r="60" fill="none" stroke="{c["ring"]}" stroke-width="3" opacity="0" ' + A.anim([(0, "opacity:0;transform:scale(.4)"), (shut, "opacity:0;transform:scale(.4)"), (shut + .05, "opacity:1;transform:scale(.6)"), (shut + .5, "opacity:0;transform:scale(2.1)"), (P, "opacity:0;transform:scale(.4)")], "ease-out") + "/>"
    for j in range(12):
        ang = 2 * math.pi * j / 12 + .2
        q0, q1 = 70, 128 + 14 * (j % 3)
        f0, f1 = (f"translate({q * math.cos(ang):.0f}px,{q * math.sin(ang):.0f}px)" for q in (q0, q1))
        puff += (f'<circle r="{3 + j % 3}" fill="{c["never"] if j % 3 else c["risk"]}" opacity="0" '
                 + A.anim([(0, f"opacity:0;transform:{f0}"), (shut, f"opacity:0;transform:{f0}"), (shut + .06, f"opacity:1;transform:{f0}"), (shut + .55, f"opacity:0;transform:{f1} scale(.4)"), (P, f"opacity:0;transform:{f0}")], "ease-out") + "/>")
    A.add(f'<g class="mo"><g transform="translate(100 107)">{puff}</g></g></g>')

    # what the app says when a scan finds high risk: a bubble and a system notification
    t_say = T[2] + .75
    bx, by = bub
    bw = A.width(L["attention"], 15, "s") + 28
    tone = c["risk"]
    A.add(f'<g {A.show(t_say, t_side, 6, .3)}><rect x="{bx}" y="{by}" width="{bw:.1f}" height="38" rx="16" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5"/>'
          f'<path d="M{bx + bw - 40:.1f} {by + 37.2}l8 9l8-9" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5" stroke-linejoin="round"/>' + A.text(bx + 14, by + 24.5, L["attention"], 15, c["ink"], "s") + "</g>")
    nx, ny, nw = note
    highs = s["findings"]["high"]
    A.add(f'<g {A.show(t_say + .35, t_side, -8, .4)}><rect x="{nx}" y="{ny + 2}" width="{nw}" height="64" rx="14" fill="#000" fill-opacity=".06"/><rect x="{nx + .5}" y="{ny + .5}" width="{nw - 1}" height="63" rx="13.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>'
          f'<g transform="translate({nx + 11} {ny + 12}) scale(.2)"><path d="{body}" fill="none" stroke="{tone}" stroke-width="13"/><ellipse cx="62" cy="70" rx="12" ry="14" fill="{tone}"/><ellipse cx="138" cy="70" rx="12" ry="14" fill="{tone}"/></g>'
          + A.text(nx + 56, ny + 27, f"Blast radius {s['score']} ({grade(s['score'])})", 14, c["ink"], "s") + A.text(nx + 56, ny + 47, f"{highs} high-risk findings. Click to see the fixes.", 11.8 if narrow else 13, c["body"]) + "</g>")

    # the click, and the panel it opens
    click = T[3]
    fx, fy, k = spots[2]
    tx, ty = fx + 118 * k, fy + 128 * k
    ptr = A.anim([(0, "opacity:0;transform:translate(60px,70px)"), (click - 1.1, "opacity:0;transform:translate(60px,70px)"), (click - .9, "opacity:1;transform:translate(48px,56px)"), (click - .2, "opacity:1;transform:none"),
                  (click - .08, "opacity:1;transform:scale(.84)"), (click + .1, "opacity:1;transform:none"), (click + 1.2, "opacity:1;transform:none"), (click + 1.5, "opacity:0;transform:none"), (P, "opacity:0;transform:translate(60px,70px)")])
    pop = P - 1.1
    px, py, pw, ph = pan
    ox, oy = (pw + 20, ph - 90) if not narrow else (pw - 60, ph + 30)
    sc = lambda q: f"transform:translate({ox}px,{oy}px) scale({q}) translate({-ox}px,{-oy}px)"  # noqa: E731
    grow = A.anim([(0, "opacity:0;" + sc(.05)), (click + .05, "opacity:0;" + sc(.05)), (click + .15, "opacity:1;" + sc(.3)), (click + .42, "opacity:1;" + sc(1.035)), (click + .6, "opacity:1;" + sc(1)),
                   (pop, "opacity:1;" + sc(1)), (pop + .3, "opacity:0;" + sc(.4)), (P, "opacity:0;" + sc(.05))], "cubic-bezier(.3,.1,.3,1)")
    A.add(f'<g transform="translate({px} {py})"><g {grow}><rect x="-3" y="4" width="{pw + 6}" height="{ph + 3}" rx="17" fill="#000" fill-opacity=".08"/>{panel(A, r, pw, ph, click + .22, P)}</g></g>')
    ring = A.anim([(0, "opacity:0;transform:scale(.3)"), (click - .05, "opacity:0;transform:scale(.3)"), (click, "opacity:.9;transform:scale(.4)"), (click + .45, "opacity:0;transform:scale(1.7)"), (P, "opacity:0;transform:scale(.3)")], "ease-out")
    A.add(f'<g class="mo" transform="translate({tx:.1f} {ty:.1f})"><circle r="20" fill="none" stroke="{c["ink"]}" stroke-width="2" opacity="0" {ring}/><g opacity="0" {ptr}>'
          f'<path d="M0 0V21L5.4 16.2L9 24.4L12.9 22.7L9.4 14.8H16.4Z" fill="#0F172A" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></g></g>')
    A.add("</g>")

    # one line about each scene
    A.add(f'<path d="M.5 {stage}.5H{A.W - .5}" stroke="{c["hair"]}"/>')
    for i, t in enumerate(("A scan prints every permission.", "All of it goes into the frog.", "It sits on your desktop and watches.", "Click it: the score, and what to fix.")):
        A.add(f"<g {A.show(T[i] + (.1 if i else 0), T[i + 1], 5)}>" + A.text(18 if narrow else 28, stage + (28 if narrow else 34), t, 15 if narrow else 17, c["ink"], "s") + "</g>")
    seg = 76.5 if narrow else 40
    A.progress(18 if narrow else A.W - 28 - 4 * seg - 18, stage + (44 if narrow else 27), T, seg)
    return A.svg()


# ---------------------------------------------------------------- badges
BADGES = {"license": ("License", "Apache-2.0"), "python": ("Python", "3.11+"), "dependencies": ("Dependencies", "0"), "network": ("Network calls", "0")}


def badge(theme: str, left: str, right: str) -> str:
    size, H = 12, 26
    wl, wr = Art.width(left, size, "r"), Art.width(right, size, "s")
    W = math.ceil(wl + wr + 26)
    A = Art(W, H, theme, f"{left}: {right}")
    c = A.c
    A.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="{c["bg"]}" stroke="{c["ring"]}"/>',
          A.text(10, 17.3, left, size, c["mute"]), A.text(10 + wl + 6, 17.3, right, size, c["ink"], "s"))
    return A.svg(frame=False)


# ---------------------------------------------------------------- build
def build() -> dict[str, str]:
    """File name -> SVG text, for every picture."""
    d, out = data(), {}
    for theme, tail in (("light", ""), ("dark", "-dark")):
        for name, fn in (("demo", demo), ("story", story), ("compare", compare)):
            out[f"{name}{tail}.svg"] = fn(d, theme, False)
            out[f"{name}-narrow{tail}.svg"] = fn(d, theme, True)
        for name, (left, right) in BADGES.items():
            out[f"badge-{name}{tail}.svg"] = badge(theme, left, right)
    return out


def main() -> None:
    for name, text in build().items():
        (ART / name).write_text(text, encoding="utf-8")
        print(f"docs/art/{name}  {len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
