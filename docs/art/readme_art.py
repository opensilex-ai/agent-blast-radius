"""Draw the README pictures from real scans.

    python docs/art/readme_art.py

Nothing here is typed in by hand: agents, servers, kinds of access, approval
states, scores and terminal text all come from running the tool on its bundled
demo and on examples/acme-api.

    demo       `agent-blast-radius --demo` with its real output, read in three steps, then
               the text turns into the desktop frog and a click opens the app's panel
    story      the same scan in five short scenes
    compare    examples/acme-api before and after the fixes the tool suggests, a still picture
    badge-*    the three facts under the title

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
# The charts wear Silex's colours, as flat fills: the violet family for "acts without asking",
# slate for "asks first", red for risk. From SILEX-UI-Color-Tokens.css: inks and accents.
CHART = {
    "light": dict(slice="#C9CFDD", never="#624A9F", limited="#A68BE3", asks="#9DA8BE", dim="#F0F2F7", ring="#C9CFDD", hair="#E4E7F0",
                  body="#4B5670", mute="#4B5670", risk="#922E41", good="#2C6952", ghost="#F2ECFC", beam="#75B79D"),
    "dark": dict(slice="#4B5670", never="#A68BE3", limited="#624A9F", asks="#4B5670", dim="#1C212B", ring="#3D4557", hair="#2A303D",
                 body="#B4BCCD", mute="#9DA8BE", risk="#E07F8C", good="#75B79D", ghost="#1F1B2E", beam="#75B79D"),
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
        A.c = {**A.c, **CHART[theme]}
        wheel = Wheel(A, 180, 361, 96)
        ls, gap, py = 11.5, 11, 497
    else:
        A = Art(880, 470, theme, title, P)
        x0, x1, hy, hs, hl, ty, row, ts = 48, 372, 122, 36, 43, 196, 42, 15.5
        A.c = {**A.c, **CHART[theme]}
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
    beam = f'<g fill="{c["beam"]}" fill-opacity=".022">{beam}</g>'
    A.add(f'<g class="mo"><g opacity="0" {turn}>{beam}<path d="M0 0V{-R}" stroke="{c["beam"]}" stroke-opacity=".7"/></g></g>')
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
    """One setup before and after the tool's own fixes. A still picture: it is the proof, so it should
    read at a glance. The pale shape behind the right wheel is the wheel on the left."""
    y, h = d["before"], d["after"]
    sy, sh = y.summary(), h.summary()
    assert (y.agents, len(y.servers)) == (h.agents, len(h.servers))  # nothing was uninstalled
    fy, fh = factors(y), factors(h)
    title = (f"The same setup, {sy['agents']} agents and {sy['mcp_servers']} MCP servers, before and after applying the fixes agent-blast-radius suggests. "
             + " ".join(f"{n}: {s['score']} of 100, {s['capabilities_without_approval']} of {len(CAPABILITIES)} kinds of access without asking, {s['findings']['high']} high-risk findings."
                        for n, s in (("Before", sy), ("After", sh))))
    if narrow:
        A = Art(360, 752, theme, title)
        R, ls, gap, hs, spots = 88, 11.5, 11, 20, [(180, 206, 40), (180, 552, 386)]
    else:
        A = Art(880, 508, theme, title)
        R, ls, gap, hs, spots = 116, 13, 14, 24, [(232, 286, 56), (648, 286, 56)]
    c = A.c = {**A.c, **CHART[theme]}
    for name, (cx, cy, ty), fac, s in zip(("Before", "After"), spots, (fy, fh), (sy, sh)):
        w, n = Wheel(A, cx, cy, R), s["findings"]["high"]
        A.add(A.text(cx, ty, name, hs, c["ink"], "d", "middle", -.012),
              A.text(cx, ty + hs + 2, f"{s['capabilities_without_approval']} of {len(CAPABILITIES)} kinds of access never ask", 13 if narrow else 14.5, c["body"], "r", "middle"),
              A.text(cx, ty + hs + (21 if narrow else 24), f"{n} high-risk findings", 13 if narrow else 14.5, c["risk"] if n else c["good"], "m", "middle"))
        A.add(w.open(), w.rings())
        for cap in CAPABILITIES:
            a, b = w.radius(fy[cap]) / R, w.radius(fac[cap]) / R
            if a > b:  # what the fixes took away
                A.add(f'<path d="{w.pie(cap)}" fill="{c["ghost"]}" transform="scale({a:.4f})"/>')
            if b:
                A.add(f'<path d="{w.pie(cap)}" fill="{state_colour(c, fac[cap])}" transform="scale({b:.4f})"/>')
        A.add(w.spokes(), w.rings(True), w.hub(), w.labels(ls, gap))
        ns = w.r0 * .92
        A.add(A.text(0, ns * .36, str(s["score"]), ns, c["ink"], "d", "middle", -.02), "</g>")
    A.add(f'<path d="M20 344.5H340" stroke="{c["hair"]}"/>' if narrow else f'<path d="M440.5 40V{A.H - 78}" stroke="{c["hair"]}"/>')
    keys = [("No approval needed", c["never"]), ("Pre-approved, narrow" + ("" if narrow else " scope"), c["limited"]), ("Asks you first", c["asks"]), ("Closed by the fixes", c["ghost"])]
    size, x = 12 if narrow else 13.5, 0
    if not narrow:
        x = (A.W - sum(A.width(t, size) + 19 for t, _ in keys) - 28 * 3) / 2
    for i, (t, col) in enumerate(keys):
        px, py = ((20, 172)[i % 2], A.H - 48 + 22 * (i // 2)) if narrow else (x, A.H - 36)
        A.add(f'<rect x="{px:.1f}" y="{py}" width="12" height="12" rx="3" fill="{col}"' + (f' stroke="{c["limited"]}"' if i == 3 else "") + "/>", A.text(px + 19, py + 10.4, t, size, c["body"]))
        x += A.width(t, size) + 19 + 28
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


def terminal(A: Art, d, narrow: bool) -> tuple:
    """The full-frame terminal: the tool's real output, read in three steps. Returns what is on
    screen at the end, so the next scene can pick it up from there."""
    out = render.terminal(d["demo"], color=True).split("\n")
    out += ["Wrote blast-radius.svg and blast-radius.html (demo data)", "Posting it? Add --share to hide project paths and custom server names."]
    P = 19.0
    cmd = "agent-blast-radius --demo"
    if narrow:
        pad, size, lh, bar, foot = 14, 11, 17, 34, 62
    else:
        pad, size, lh, bar, foot = 26, 12, 21, 42, 56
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
    title = (f"agent-blast-radius --demo runs in a terminal: blast radius score {s['score']} of 100, every kind of access each agent has, and the findings with their fixes. "
             f"Then the text packs together and turns into the SILEX frog on a desktop. A click on the frog opens its panel: {s['score']} of 100, {grade(s['score'])}, and what to fix.")
    A = Art(360, 470, theme, title, P) if narrow else Art(880, 520, theme, title, P)
    c = A.c

    # the desktop waits behind the terminal
    foot = 62 if narrow else 56
    stage = A.H - foot
    after = A.anim([(0, "opacity:0"), (S, "opacity:0"), (S + .01, "opacity:1"), (P - .5, "opacity:1"), (P, "opacity:0")], "linear")
    A.add(f'<g {after}><clipPath id="ds"><path d="M1 {stage}V12A11 11 0 0 1 12 1H{A.W - 12}A11 11 0 0 1 {A.W - 1} 12V{stage}Z"/></clipPath><g clip-path="url(#ds)">'
          f'<rect width="{A.W}" height="{stage}" fill="{c["soft"]}"/><rect width="{A.W}" height="26" fill="{c["bg"]}"/><path d="M0 26.5H{A.W}" stroke="{c["hair"]}"/>')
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
        F = [(180, 384, 224), (236, 392, 180)]
        pan, note, bub = (16, 30, 390, 442, .84), (24, 38, 312), (24, 128)
    else:
        F = [(440, 440, 276), (734, 444, 190)]
        pan, note, bub = (120, 31, 526, 462, .92), (520, 42, 336), (166, 172)
    spots = [Frog.at(*f) for f in F]
    fx, fy, k = spots[0]
    mx, my = fx + 100 * k, fy + 107 * k
    t_pack, t_go, shut = S + .75, S + 1.05, S + 1.62
    t_red = shut + 1.0
    t_say = t_red + 1.1
    t_side, click = t_say + 2.9, t_say + 4.1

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
        tone = c["risk"] if "HIGH" in plain or "loop" in plain else c["good"] if "fix:" in plain or row[-1][1] == "32" else c["never"] if plain.strip() == "Findings" else c["slice"]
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
    body = re.search(r'<clipPath id="fc"><path d="([^"]+)"', (ROOT / "desktop/assets/mascot/frog-light-safe.svg").read_text(encoding="utf-8"))[1]
    tray = lambda col, extra: (f'<g {extra}><g transform="translate({A.W - 52} 4) scale(.088)"><path d="{body}" fill="none" stroke="{col}" stroke-width="16"/></g>')  # noqa: E731
    A.add(tray(c["good"], A.show(shut + .2, t_red + .3)) + "</g>")
    A.add(tray(c["risk"], A.show(t_red + .1, P, still=True)) + A.text(A.W - 14, 17.5, str(s["score"]), 12, c["ink"], "s", "end") + "</g>")

    # the frog pops out of that point, reads what it swallowed, and fills up red
    def put(p) -> str:
        return f"transform:translate({p[0]:.1f}px,{p[1]:.1f}px) scale({p[2]:.3f})"

    move = A.anim([(0, put(spots[0])), (t_side, put(spots[0])), (t_side + .7, put(spots[1])), (P - .02, put(spots[1])), (P, put(spots[0]))])
    sq = lambda a, b: f"transform:translate(100px,107px) scale({a},{b}) translate(-100px,-107px)"  # noqa: E731
    born = A.anim([(0, "opacity:0;" + sq(.02, .02)), (shut - .12, "opacity:0;" + sq(.02, .02)), (shut - .1, "opacity:1;" + sq(.05, .05)), (shut + .16, "opacity:1;" + sq(1.2, 1.14)), (shut + .34, "opacity:1;" + sq(.92, .95)),
                   (shut + .5, "opacity:1;" + sq(1.04, 1.03)), (shut + .66, "opacity:1;" + sq(1, 1)), (P, "opacity:1;" + sq(1, 1))], "ease-in-out")
    p = spots[1]
    art = Frog(A, theme)
    beam = 'opacity="1" ' + A.loop("from{transform:rotate(0)}to{transform:rotate(360deg)}", 1, "linear")
    calm = A.anim([(0, "opacity:1"), (t_red + .05, "opacity:1"), (t_red + .25, "opacity:0"), (P, "opacity:0")])
    hot = A.anim([(0, "opacity:0"), (t_red, "opacity:0"), (t_red + .2, "opacity:1"), (P, "opacity:1")])
    fillup = A.anim([(0, "transform:translateY(112px)"), (t_red + .05, "transform:translateY(112px)"), (t_red + 1.1, "transform:none"), (P, "transform:none")])
    hop = A.loop("0%,60%,100%{transform:translate(100px,186px) scale(1,1) translate(-100px,-186px)}66%{transform:translate(100px,186px) scale(1.05,.93) translate(-100px,-186px)}"
                 "76%{transform:translate(100px,168px) scale(.97,1.04) translate(-100px,-186px)}88%{transform:translate(100px,186px) scale(1.03,.96) translate(-100px,-186px)}", 2.4, "cubic-bezier(.3,.7,.4,1)")
    A.add(f'<g transform="translate({p[0]:.1f} {p[1]:.1f}) scale({p[2]:.3f})" {move}><g {born}><g opacity="0" {calm}>{art.draw("scan", beam=beam)}</g><g {hot}><g {hop}>{art.draw("high", water=fillup)}</g></g></g>')
    puff = f'<circle r="60" fill="none" stroke="{c["ring"]}" stroke-width="3" opacity="0" ' + A.anim([(0, "opacity:0;transform:scale(.2)"), (shut - .1, "opacity:0;transform:scale(.2)"), (shut - .05, "opacity:1;transform:scale(.3)"), (shut + .5, "opacity:0;transform:scale(2.2)"), (P, "opacity:0;transform:scale(.2)")], "ease-out") + "/>"
    for j in range(14):
        ang = 2 * math.pi * j / 14 + .2
        f0, f1 = (f"translate({q * math.cos(ang):.0f}px,{q * math.sin(ang):.0f}px)" for q in (24, 134 + 16 * (j % 3)))
        puff += (f'<circle r="{3 + j % 3}" fill="{(c["never"], c["limited"], c["risk"])[j % 3]}" opacity="0" '
                 + A.anim([(0, f"opacity:0;transform:{f0}"), (shut - .08, f"opacity:0;transform:{f0}"), (shut - .03, f"opacity:1;transform:{f0}"), (shut + .5, f"opacity:0;transform:{f1} scale(.4)"), (P, f"opacity:0;transform:{f0}")], "ease-out") + "/>")
    A.add(f'<g class="mo"><g transform="translate(100 107)">{puff}</g></g></g>')

    # what the app says when a scan finds high risk: a bubble and a system notification
    bx, by = bub
    bw = A.width(L["attention"], 15, "s") + 28
    tone = c["risk"]
    A.add(f'<g {A.show(t_say, t_side + .1, 6, .3)}><rect x="{bx}" y="{by}" width="{bw:.1f}" height="38" rx="16" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5"/>'
          f'<path d="M{bx + bw - 40:.1f} {by + 37.2}l8 9l8-9" fill="{c["bg"]}" stroke="{tone}" stroke-width="1.5" stroke-linejoin="round"/>' + A.text(bx + 14, by + 24.5, L["attention"], 15, c["ink"], "s") + "</g>")
    nx, ny, nw = note
    highs = s["findings"]["high"]
    A.add(f'<g {A.show(t_say + .3, t_side + .1, -8, .4)}><rect x="{nx}" y="{ny + 2}" width="{nw}" height="64" rx="14" fill="#000" fill-opacity=".06"/><rect x="{nx + .5}" y="{ny + .5}" width="{nw - 1}" height="63" rx="13.5" fill="{c["bg"]}" stroke="{c["hair"]}"/>'
          f'<g transform="translate({nx + 11} {ny + 12}) scale(.2)"><path d="{body}" fill="none" stroke="{tone}" stroke-width="13"/><ellipse cx="62" cy="70" rx="12" ry="14" fill="{tone}"/><ellipse cx="138" cy="70" rx="12" ry="14" fill="{tone}"/></g>'
          + A.text(nx + 56, ny + 27, f"Blast radius {s['score']} ({grade(s['score'])})", 14, c["ink"], "s") + A.text(nx + 56, ny + 47, f"{highs} high-risk findings. Click to see the fixes.", 11.8 if narrow else 13, c["body"]) + "</g>")

    # the click, and the panel it opens
    fx, fy, k = spots[1]
    tx, ty = fx + 118 * k, fy + 128 * k
    ptr = A.anim([(0, "opacity:0;transform:translate(60px,60px)"), (click - 1.1, "opacity:0;transform:translate(60px,60px)"), (click - .9, "opacity:1;transform:translate(48px,48px)"), (click - .2, "opacity:1;transform:none"),
                  (click - .08, "opacity:1;transform:scale(.84)"), (click + .1, "opacity:1;transform:none"), (click + (.2 if narrow else 1.2), "opacity:1;transform:none"), (click + (.4 if narrow else 1.5), "opacity:0;transform:none"), (P, "opacity:0;transform:translate(60px,60px)")])
    px, py, pw, ph, z = pan
    ox, oy = (tx - px) / z, (ty - py) / z  # it grows out of the click
    sc = lambda q: f"transform:translate({ox:.0f}px,{oy:.0f}px) scale({q}) translate({-ox:.0f}px,{-oy:.0f}px)"  # noqa: E731
    grow = A.anim([(0, "opacity:0;" + sc(.05)), (click + .05, "opacity:0;" + sc(.05)), (click + .15, "opacity:1;" + sc(.3)), (click + .42, "opacity:1;" + sc(1.03)), (click + .6, "opacity:1;" + sc(1)), (P, "opacity:1;" + sc(1))], "cubic-bezier(.3,.1,.3,1)")
    A.add(f'<g transform="translate({px} {py}) scale({z})"><g {grow}><rect x="-3" y="4" width="{pw + 6}" height="{ph + 3}" rx="17" fill="#000" fill-opacity=".08"/>{panel(A, r, pw, ph, click + .22, P + 1)}</g></g>')
    ring = A.anim([(0, "opacity:0;transform:scale(.3)"), (click - .05, "opacity:0;transform:scale(.3)"), (click, "opacity:.9;transform:scale(.4)"), (click + .45, "opacity:0;transform:scale(1.7)"), (P, "opacity:0;transform:scale(.3)")], "ease-out")
    A.add(f'<g class="mo" transform="translate({tx:.1f} {ty:.1f})"><circle r="20" fill="none" stroke="{c["ink"]}" stroke-width="2" opacity="0" {ring}/><g opacity="0" {ptr}>'
          f'<path d="M0 0V21L5.4 16.2L9 24.4L12.9 22.7L9.4 14.8H16.4Z" fill="#0F172A" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></g></g>')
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
BADGES = {"license": ("License", "Apache-2.0"), "dependencies": ("Dependencies", "0"), "network": ("Network calls", "0")}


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
