"""Draw the README pictures from real scans.

    python docs/art/readme_art.py

Nothing here is typed in by hand: agents, servers, kinds of access, approval
states, scores and terminal text all come from running the tool on its bundled
demo and on the two example folders.

    story      the demo in five short scenes
    terminal   `agent-blast-radius --demo`, with the tool's real output
    compare    examples/yolo shrinking to examples/claude-code-hardened
    badge-*    the four facts under the title

story, terminal and compare come in four files each: a wide one for desktop, a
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
    R, r0 = wheel.R, wheel.r0
    A.add(wheel.open(), wheel.rings())
    # a quiet scan light during the first scene
    turn = A.anim([(0, "transform:rotate(-60deg);opacity:0"), (.4, "transform:rotate(-20deg);opacity:1"), (T[1] - .2, "transform:rotate(330deg);opacity:1"),
                   (T[1] + .3, "transform:rotate(360deg);opacity:0"), (P, "transform:rotate(360deg);opacity:0")], "linear")
    beam = ""
    for k in range(1, 13):  # wedges on top of each other, so there is no seam between them
        u, v = wheel.pt(math.radians(-90 - 5 * k), R)
        beam += f'<path d="M0 0L{u:.1f} {v:.1f}A{R} {R} 0 0 1 0 {-R}Z"/>'
    beam = f'<g fill="{c["ink"]}" fill-opacity=".012">{beam}</g>'
    A.add(f'<g class="mo"><g opacity="0" {turn}>{beam}<path d="M0 0V{-R}" stroke="{c["ink"]}" stroke-opacity=".45"/></g></g>')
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
    A.add(A.count(0, ny, 0, s["mcp_servers"], ns, .6, T[1] + .4, 1.1, 9))
    A.add(A.count(0, ny, 0, reached, ns, T[1] + .5, T[2] + .45, 1.4, 11))
    A.add(f'<g {A.show(T[2] + .5, T[3], 0, .4)}>' + A.text(0, ny, str(full + part), ns, c["ink"], "d", "middle", -.02) + "</g>")
    A.add(A.count(0, ny, 0, score, ns, T[4] + .3, P, 1.1, 12))
    A.add("</g>")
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


def terminal(d, theme: str, narrow: bool) -> str:
    out = render.terminal(d["demo"], color=True).split("\n")
    out += ["Wrote blast-radius.svg and blast-radius.html (demo data)", "Posting it? Add --share to hide project paths and custom server names."]
    P = 19.0
    cmd = "agent-blast-radius --demo"
    s = d["demo"].summary()
    title = f"Running {cmd} in a terminal: blast radius score {s['score']} of 100, every kind of access each agent has, and the findings with their fixes."
    if narrow:
        A, pad, size, lh, bar, foot = Art(360, 470, theme, title, P), 14, 11, 17, 34, 62
    else:
        A, pad, size, lh, bar, foot = Art(880, 520, theme, title, P), 26, 12, 21, 42, 56
    c, cw = A.c, size * .6
    cols = int((A.W - 2 * pad) / cw)
    grants = {f"  {t}" for t in ("limited", "asks first", "no approval")}
    colour = {"0": c["body"], "1": c["ink"], "31": c["never"], "1;31": c["risk"], "33": c["limited_ink"], "1;33": c["limited_ink"], "90": c["mute"], "32": c["good"], "1;32": c["good"]}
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
                col = c["risk"] if run.strip() == "HIGH" else colour[code]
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


def frog(theme: str) -> str:
    """The SILEX frog from the desktop app, standing still: one moving picture at a time."""
    svg = (ROOT / "desktop" / "assets" / "mascot" / f"frog-{theme}-safe.svg").read_text(encoding="utf-8")
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    svg = re.sub(r"<style>.*?</style>", "<style>.rd-safe{opacity:0}</style>", svg, flags=re.S)
    return re.sub(r'aria-label="[^"]*"', 'aria-label="SILEX frog"', svg)


# ---------------------------------------------------------------- build
def build() -> dict[str, str]:
    """File name -> SVG text, for every picture."""
    d, out = data(), {}
    for theme, tail in (("light", ""), ("dark", "-dark")):
        for name, fn in (("story", story), ("terminal", terminal), ("compare", compare)):
            out[f"{name}{tail}.svg"] = fn(d, theme, False)
            out[f"{name}-narrow{tail}.svg"] = fn(d, theme, True)
        out[f"frog{tail}.svg"] = frog(theme)
        for name, (left, right) in BADGES.items():
            out[f"badge-{name}{tail}.svg"] = badge(theme, left, right)
    return out


def main() -> None:
    for name, text in build().items():
        (ART / name).write_text(text, encoding="utf-8")
        print(f"docs/art/{name}  {len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
