"""Build the animated README pictures from real scans.

    python docs/art/make_animated.py

Every picture is drawn from what `agent-blast-radius` finds in the bundled demo
or an example folder: the same agents, servers, kinds of access, approval
states, score and findings. Only the look and the motion are added.

docs/art/blast-radius-story.svg
    The demo, told in six steps that loop: the agents, the servers they use,
    the kinds of access they reach, which of those need no approval, one
    prompt-injection path from the top finding, then the score. The frog
    scans while the story runs and turns to the colour of the score at the end.
docs/art/wheel-<name>.svg
    A "blast radius" wheel: twelve slices, one per kind of access. The farther
    a slice reaches, the less the agent asks: full length means no approval,
    middle means pre-approved and narrow, short means it asks first, empty
    means not reachable. The score rises in the middle like water.
docs/art/graph-demo.svg
    The full graph that the tool itself draws, building up line by line.

The look follows the SILEX frog (docs/art/frog/, the desktop assistant's
mascot): a dark grid, neon lines, green for "asks first", amber for
pre-approved and red for "no approval". Approval state is also told by line
style, slice length and words, never by colour alone. A dark card reads on
GitHub's light and dark themes alike.

Everything is plain SVG with CSS and SMIL inside the file, so GitHub and PyPI
play it in an <img> tag with no script. Readers who ask their system for less
motion see the finished picture.
"""

from __future__ import annotations

import html
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "docs" / "art"
sys.path.insert(0, str(ROOT / "src"))

from agent_blast_radius.analyze import EXFIL_ORDER, INPUT_ORDER, PRIVATE_ORDER, _pick  # noqa: E402
from agent_blast_radius.model import CAPABILITIES, grade  # noqa: E402
from agent_blast_radius.render import _n, _pairs, _state  # noqa: E402
from agent_blast_radius.scan import scan  # noqa: E402

# Palette, from the frog's dark theme.
BG, GRID = "#07110D", "#46FFB0"
INK, MUTED, FAINT, HAIR, PANEL = "#E9FFF5", "#86A99A", "#2E4A3F", "#1B2E26", "#0C1A15"
GREEN, AMBER, RED = "#46FFB0", "#FFC53D", "#FF4D5E"
GREEN_SOFT, AMBER_SOFT, RED_SOFT = "#B6FFDD", "#FFE3A0", "#FFB3BA"
FONT = "Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
E = html.escape

SHORT = {
    "shell": "Shell", "fs_write": "Write files", "fs_read": "Read files", "secrets": "Credentials",
    "code_host": "Code hosting", "messaging": "Messages", "data_store": "Databases", "docs": "Docs",
    "cloud": "Cloud", "payments": "Money", "browser": "Browser", "network": "Network",
}

BASE_CSS = """
.up{animation:up .7s cubic-bezier(.2,.7,.2,1) both}
.pop{animation:pop .55s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box;transform-origin:center}
.fade{animation:fade .8s ease-out both}
.star{animation:star 5s ease-in-out infinite both}
@keyframes up{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.94)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes star{0%,100%{opacity:.1}50%{opacity:.7}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.flow,.motion{display:none}}
"""


def at(t: float) -> str:
    return f'style="animation-delay:{t:.2f}s"'


def risk_of(score: int) -> str:
    return "high" if score >= 50 else "warn" if score >= 25 else "safe"


def score_colour(score: int) -> str:
    return {"high": RED, "warn": AMBER, "safe": GREEN}[risk_of(score)]


def state_style(st: str):
    """line colour, box fill, tag colour, line width, tag, dashed."""
    if st == "open":
        return RED, "#241015", RED_SOFT, 2.4, "no approval", False
    if st == "limited":
        return AMBER, "#231c0b", AMBER_SOFT, 2.0, "limited", False
    return GREEN, PANEL, GREEN_SOFT, 1.5, "asks first", True


def bezier_len(x1, y1, x2, y2) -> float:
    mx, pts = (x1 + x2) / 2, []
    for k in range(41):
        t = k / 40
        u = 1 - t
        pts.append((u**3 * x1 + 3 * u * u * t * mx + 3 * u * t * t * mx + t**3 * x2,
                    u**3 * y1 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y2))
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def curve(x1, y1, x2, y2) -> str:
    mx = (x1 + x2) / 2
    return f"M{x1},{y1:.1f} C{mx},{y1:.1f} {mx},{y2:.1f} {x2},{y2:.1f}"


def frog(state: str, x: float, y: float, w: float, extra: str = "") -> str:
    """The SILEX frog, nested as its own <svg>; its CSS animation comes with it."""
    src = (ART / "frog" / f"frog-dark-{state}.svg").read_text(encoding="utf-8")
    src = re.sub(r"<metadata>.*?</metadata>", "", src, flags=re.S)
    src = re.sub(r'\s+xmlns:c2pa="[^"]*"', "", src)
    src = re.sub(r'\s(width|height|role|aria-label)="[^"]*"', "", src.split(">", 1)[0], count=4) + ">" + src.split(">", 1)[1]
    for old in set(re.findall(r'id="([^"]+)"', src)):  # two frogs in one file must not share ids
        src = re.sub(rf'(id="|url\(#|href="#){re.escape(old)}([")])', rf"\g<1>{state}-{old}\g<2>", src)
    h = w * 420 / 440
    src = src.replace("<svg ", f'<svg x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" ', 1)
    return f"<g {extra}>" + src.replace("\n", "") + "</g>"


def paper(W: int, H: int, seed: str, zones) -> list[str]:
    """Dark card with the frog's grid, a soft glow and seeded neon dust in the given open zones."""
    o = ["<defs>",
         f'<pattern id="grid" width="26" height="26" patternUnits="userSpaceOnUse"><path d="M26 0H0V26" fill="none" '
         f'stroke="{GRID}" stroke-opacity=".055" stroke-width="1"/></pattern>',
         f'<radialGradient id="glowA" cx="90%" cy="0%" r="60%"><stop offset="0" stop-color="#2BFF9C" stop-opacity=".16"/>'
         f'<stop offset="1" stop-color="#2BFF9C" stop-opacity="0"/></radialGradient>',
         f'<radialGradient id="glowB" cx="0%" cy="100%" r="50%"><stop offset="0" stop-color="#2BFF9C" stop-opacity=".07"/>'
         f'<stop offset="1" stop-color="#2BFF9C" stop-opacity="0"/></radialGradient>',
         '<filter id="neon" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3" result="b"/>'
         '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
         "</defs>",
         f'<rect width="{W}" height="{H}" rx="20" fill="{BG}"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="url(#grid)"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="url(#glowA)"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="url(#glowB)"/>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="19.5" fill="none" stroke="{HAIR}"/>']
    rng = random.Random(seed)
    stars = []
    for i in range(60):
        x0, x1, y0, y1 = zones[i % len(zones)]
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        r = rng.choice([0.7, 0.9, 1.1, 1.4, 1.8])
        stars.append(f'<circle class="star" cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{GREEN}" '
                     f'style="animation-delay:{rng.uniform(0, 5):.2f}s;animation-duration:{rng.uniform(3.5, 7):.1f}s"/>')
    o.append('<g>' + "".join(stars) + "</g>")
    return o


def odometer(score: int, x: float, y: float, size: int, cls: str, delay_attr: str, clip_id: str, colour: str,
             anchor: str = "end", steps: int = 8) -> tuple[str, str]:
    """A column of numbers that counts up to the real score. Returns (defs, markup)."""
    gap = int(size * 1.2)
    vals = [round(score * i / steps) for i in range(steps + 1)]
    w = size * 2.4
    x0 = x - w if anchor == "end" else x - w / 2 if anchor == "middle" else x
    defs = f'<clipPath id="{clip_id}"><rect x="{x0:.0f}" y="{y - size:.0f}" width="{w + 6:.0f}" height="{size * 1.25:.0f}"/></clipPath>'
    col = "".join(f'<text x="{x}" y="{y - (steps - i) * gap}" font-size="{size}" font-weight="800" fill="{colour}" '
                  f'text-anchor="{anchor}" letter-spacing="-1">{v}</text>' for i, v in enumerate(vals))
    css = (f".{cls}{{animation:{cls} 1.3s steps({steps},end) both}}"
           f"@keyframes {cls}{{from{{transform:translateY({steps * gap}px)}}to{{transform:none}}}}")
    return defs, f'<style>{css}</style><g clip-path="url(#{clip_id})"><g class="{cls}" {delay_attr}>{col}</g></g>'


def svg_open(W, H, label) -> list[str]:
    return [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" '
            f'width="{W}" height="{H}" font-family="{FONT}" role="img" aria-label="{E(label)}">',
            f"<title>{E(label)}</title>"]


def flow_dot(pid: str, colour: str, r: float, dur: float, begin: float, op: float = 1) -> str:
    return (f'<circle r="{r}" fill="{colour}" opacity="0"><set attributeName="opacity" to="{op}" begin="{begin:.2f}s"/>'
            f'<animateMotion dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite" keyPoints="0;1" keyTimes="0;1" '
            f'calcMode="spline" keySplines=".45 0 .25 1"><mpath xlink:href="#{pid}"/></animateMotion></circle>')


# ---------------------------------------------------------------- layout
class Layout:
    """The same layout as render.svg, so every picture matches the tool's own graph."""

    def __init__(self, result):
        self.r = result
        self.pairs = _pairs(result)
        agents = result.agents
        vias: list[tuple[str, str]] = []
        for a in agents:
            for (ag, via, _cap) in self.pairs:
                if ag == a and (ag, via) not in vias:
                    vias.append((ag, via))
        vias.sort(key=lambda t: (agents.index(t[0]), t[1] != "builtin", t[1]))
        self.agents, self.vias = agents, vias
        self.caps = [c for c in CAPABILITIES if any(k[2] == c for k in self.pairs)]
        self.cap_state = {c: _state([e for e in result.edges if e.capability == c]) for c in self.caps}
        self.W, self.top, self.row = 1300, 150, 34
        self.n = max(len(vias), len(self.caps), len(agents) * 2, 6)
        self.highs = [f for f in result.findings if f.severity == "high"][:3]
        self.graph_bottom = self.top + self.n * self.row
        self.x_agent, self.x_via, self.x_cap = 40, 430, 880
        self.wa, self.wv, self.wc = 220, 230, 290

        def ys(count):
            step = self.n * self.row / max(count, 1)
            return [self.top + step * (i + 0.5) for i in range(count)]

        self.ya = dict(zip(agents, ys(len(agents))))
        self.yv = dict(zip(vias, ys(len(vias))))
        self.yc = dict(zip(self.caps, ys(len(self.caps))))
        self.s = result.summary()

    def link1(self, ag, via):
        return self.x_agent + self.wa, self.ya[ag], self.x_via, self.yv[(ag, via)]

    def link2(self, ag, via, cap):
        return self.x_via + self.wv, self.yv[(ag, via)], self.x_cap, self.yc[cap]

    def dash(self) -> int:
        lens = [bezier_len(*self.link1(*v)) for v in self.vias] + [bezier_len(*self.link2(*k)) for k in self.pairs]
        return math.ceil(max(lens)) + 4

    def agent_node(self, a, extra=""):
        y, x, wa = self.ya[a], self.x_agent, self.wa
        return (f'<g {extra}><rect x="{x}" y="{y-19:.1f}" width="{wa}" height="38" rx="19" fill="#0E2019" '
                f'stroke="{GREEN}" stroke-opacity=".55" stroke-width="1.4"/>'
                f'<text x="{x + wa/2 - 6}" y="{y+6:.1f}" font-size="16" font-weight="600" fill="{INK}" text-anchor="middle">{E(a)}</text>'
                f'<circle cx="{x + wa - 20}" cy="{y:.1f}" r="6.5" fill="none" stroke="{GREEN}" stroke-width="1.4"/>'
                f'<circle cx="{x + wa - 20}" cy="{y:.1f}" r="2.6" fill="{GREEN}"/></g>')

    def via_node(self, ag, via, extra=""):
        y = self.yv[(ag, via)]
        label = "built-in tools" if via == "builtin" else via
        side = (f'<text x="{self.x_via+self.wv-12}" y="{y+5:.1f}" font-size="11" fill="{MUTED}" text-anchor="end">{E(ag)}</text>'
                if len(self.agents) > 1 else "")
        return (f'<g {extra}><rect x="{self.x_via}" y="{y-14:.1f}" width="{self.wv}" height="28" rx="8" fill="{PANEL}" '
                f'stroke="#21392F"/><circle cx="{self.x_via+13}" cy="{y:.1f}" r="2.4" fill="{GREEN}" opacity=".8"/>'
                f'<text x="{self.x_via+24}" y="{y+5:.1f}" font-size="14" fill="{INK}">{E(label[:24])}</text>{side}</g>')

    def cap_node(self, cap, st, extra="", tag=True):
        y = self.yc[cap]
        line, fill, txt, _w, label, _d = state_style(st)
        stroke, sw, fw = (line, 1.6, 600) if st != "asks" else ("#2A4A3D", 1, 400)
        out = (f'<g {extra}><rect x="{self.x_cap}" y="{y-15:.1f}" width="{self.wc}" height="30" rx="8" fill="{fill}" '
               f'stroke="{stroke}" stroke-width="{sw}"/><text x="{self.x_cap+12}" y="{y+5:.1f}" font-size="14" font-weight="{fw}" '
               f'fill="{INK}">{E(CAPABILITIES[cap])}</text>')
        if tag:
            out += (f'<text x="{self.x_cap+self.wc+12}" y="{y+5:.1f}" font-size="12" font-weight="{fw}" fill="{txt}">'
                    f"{label}</text>")
        return out + "</g>"

    def neutral_cap(self, cap, extra=""):
        y = self.yc[cap]
        return (f'<g {extra}><rect x="{self.x_cap}" y="{y-15:.1f}" width="{self.wc}" height="30" rx="8" fill="{PANEL}" '
                f'stroke="#21392F"/><text x="{self.x_cap+12}" y="{y+5:.1f}" font-size="14" fill="{INK}">{E(CAPABILITIES[cap])}</text></g>')

    def legend(self, H, extra=""):
        ly = H - 30
        return (f'<g {extra}>'
                f'<line x1="40" x2="70" y1="{ly}" y2="{ly}" stroke="{RED}" stroke-width="2.4"/><circle cx="55" cy="{ly}" r="2.8" fill="{RED}"/>'
                f'<text x="78" y="{ly+5}" font-size="12" fill="{MUTED}">used without asking</text>'
                f'<line x1="220" x2="250" y1="{ly}" y2="{ly}" stroke="{AMBER}" stroke-width="2"/>'
                f'<text x="258" y="{ly+5}" font-size="12" fill="{MUTED}">pre-approved, limited scope</text>'
                f'<line x1="430" x2="460" y1="{ly}" y2="{ly}" stroke="{GREEN}" stroke-opacity=".6" stroke-width="1.5" stroke-dasharray="5 4"/>'
                f'<text x="468" y="{ly+5}" font-size="12" fill="{MUTED}">asks you first</text>'
                f'<text x="{self.W-40}" y="{ly+5}" font-size="12" fill="{MUTED}" text-anchor="end">github.com/opensilex-ai/agent-blast-radius</text></g>')


def header(L: Layout, subtitle: bool = True) -> list[str]:
    s = L.s
    o = [f'<g class="up" {at(0)}><text x="40" y="58" font-size="30" font-weight="700" fill="{INK}" letter-spacing="-.4">'
         f"What your AI agents can reach</text></g>"]
    if subtitle:
        o.append(f'<g class="up" {at(.15)}><text x="40" y="96" font-size="19" fill="{INK}"><tspan font-weight="700" fill="{RED}">'
                 f'{s["capabilities_without_approval"]}</tspan> of {len(CAPABILITIES)} kinds of access without asking you · '
                 f'{s["capabilities_reached"]} reachable · {_n(s["agents"], "agent")} · {_n(s["mcp_servers"], "MCP server")}</text></g>')
    o.append(f'<g class="up" {at(.3)}><text x="40" y="124" font-size="13" fill="{MUTED}">'
             f"Every line traces to a config file and key. Generated locally by agent-blast-radius.</text></g>")
    return o


def risks(L: Layout, cls: str, t0: float) -> list[str]:
    o = []
    if not L.highs:
        return o
    y0 = L.graph_bottom + 40
    o.append(f'<g {cls} {at(t0)}><text x="40" y="{y0}" font-size="15" font-weight="700" fill="{RED}">Top risks</text></g>')
    for i, f in enumerate(L.highs):
        ev = E(str(f.evidence[0]) if f.evidence else "")
        o.append(f'<g {cls} {at(t0 + .12 * (i + 1))}><text x="40" y="{y0 + 26 * (i + 1)}" font-size="14" fill="{INK}">'
                 f'<tspan font-weight="600">{E(f.agent)}</tspan> · {E(f.title)} <tspan fill="{MUTED}" font-size="12">'
                 f"{E(f.id)} · {ev}</tspan></text></g>")
    return o


# ---------------------------------------------------------------- the full graph
def graph(result, label: str) -> str:
    L = Layout(result)
    W, s = L.W, L.s
    H = L.graph_bottom + 80 + (34 + 26 * len(L.highs) if L.highs else 0)
    score = s["score"]
    DASH = L.dash()
    T_AGENT, T_LINK1, T_VIA, T_LINK2, T_RISK, T_FLOW = 0.5, 0.9, 1.2, 1.9, 3.6, 4.0
    css = BASE_CSS + (f".draw{{stroke-dasharray:{DASH} {DASH};stroke-dashoffset:0;animation:draw 1.1s cubic-bezier(.4,0,.2,1) both}}"
                      f"@keyframes draw{{from{{stroke-dashoffset:{DASH}}}to{{stroke-dashoffset:0}}}}")
    o = svg_open(W, H, label) + [f"<style>{css}</style>"]
    o += paper(W, H, f"g{score}-{len(result.edges)}",
               [(700, W - 30, 130, 146), (1000, 1085, 22, 118), (1090 if L.highs else 560, W - 30, L.graph_bottom + 16, H - 50)])
    o += header(L)
    d, m = odometer(score, W - 88, 60, 44, "odo", at(0.2), "odoclip", score_colour(score))
    o += [f"<defs>{d}</defs>", m,
          f'<g class="fade" {at(.2)}><text x="{W-40}" y="60" font-size="20" fill="{MUTED}" text-anchor="end">/100</text>'
          f'<text x="{W-40}" y="86" font-size="13" fill="{MUTED}" text-anchor="end">blast radius score · {grade(score)}</text></g>']
    flows, hot = [], []
    for i, (ag, via) in enumerate(L.vias):
        pid = f"v{i}"
        o.append(f'<path id="{pid}" class="draw" d="{curve(*L.link1(ag, via))}" fill="none" stroke="{FAINT}" stroke-width="1.5" '
                 f'{at(T_LINK1 + 0.04 * i)}/>')
    arrive = {c: T_LINK2 + 0.09 * i for i, c in enumerate(L.caps)}
    for j, ((ag, via, cap), es) in enumerate(L.pairs.items()):
        st = _state(es)
        colr, _f, _t, w, _l, dashed = state_style(st)
        d = curve(*L.link2(ag, via, cap))
        t = arrive[cap] + 0.02 * (j % 5)
        pid = f"c{j}"
        if dashed:
            o.append(f'<path id="{pid}" class="fade" d="{d}" fill="none" stroke="{GREEN}" stroke-opacity=".5" stroke-width="1.5" '
                     f'stroke-dasharray="5 4" {at(t + .3)}/>')
            continue
        hot.append(f'<path id="{pid}" class="draw" d="{d}" fill="none" stroke="{colr}" stroke-width="{w}" stroke-opacity=".85" {at(t)}/>')
        flows.append(flow_dot(pid, INK, 2.4, 2.2 + (j % 4) * .35 if st == "open" else 3.6, T_FLOW + .5 + .17 * j, .9))
    o.append('<g filter="url(#neon)">' + "".join(hot) + "</g>")
    for i, a in enumerate(L.agents):
        o.append(L.agent_node(a, f'class="pop" {at(T_AGENT + .12 * i)}'))
    for i, v in enumerate(L.vias):
        o.append(L.via_node(*v, f'class="up" {at(T_VIA + .05 * i)}'))
    for cap in L.caps:
        o.append(L.cap_node(cap, L.cap_state[cap], f'class="pop" {at(arrive[cap] + .75)}'))
    o.append('<g class="flow">' + "".join(flows) + "</g>")
    o += risks(L, 'class="up"', T_RISK)
    o.append(L.legend(H, f'class="fade" {at(T_RISK + .2)}'))
    o.append("</svg>")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------- the story
class Timeline:
    """CSS keyframes on one shared loop, so the six steps stay in sync."""

    def __init__(self, period: float):
        self.P, self.rules, self.k = period, [], 0

    def anim(self, frames, ease: str = "ease-in-out") -> str:
        """frames: (seconds, {css property: value}). Returns a style attribute."""
        self.k += 1
        name = f"k{self.k}"
        body = "".join(f"{min(100, t / self.P * 100):.2f}%{{{';'.join(f'{p}:{v}' for p, v in props.items())}}}" for t, props in frames)
        self.rules.append(f"@keyframes {name}{{{body}}}")
        return f'style="animation:{name} {self.P}s {ease} infinite"'

    def show(self, t_in: float, t_out: float | None = None, lo: float = 0, hi: float = 1, fade: float = .45) -> str:
        """Visible from t_in to t_out (or to the end of the loop), faded in and out."""
        P = self.P
        end = P - .5 if t_out is None else t_out
        return self.anim([(0, {"opacity": lo}), (t_in, {"opacity": lo}), (t_in + fade, {"opacity": hi}),
                          (end, {"opacity": hi}), (min(end + fade, P), {"opacity": lo}), (P, {"opacity": lo})])

    def css(self) -> str:
        return "".join(self.rules)


def story(result, label: str) -> str:
    L = Layout(result)
    W, s = L.W, L.s
    H = L.graph_bottom + 70
    score = s["score"]
    DASH = L.dash()
    P = 22.0
    tl = Timeline(P)
    C1, C2, C3, C4, C5, C6 = .3, 3.3, 6.3, 9.6, 13.4, 18.2

    # the path from the top finding: untrusted text in, private data, a way out (same rule as ABR001)
    path_agent = next((f.agent for f in result.findings if f.id == "ABR001"), None)
    legs = []
    if path_agent:
        open_ = [e for e in result.edges if e.agent == path_agent and not e.gated]
        a = _pick(open_, INPUT_ORDER)
        b = _pick(open_, PRIVATE_ORDER, (a,))
        c = _pick(open_, EXFIL_ORDER, (a, b))
        legs = [x for x in (a, b, c) if x]

    o = svg_open(W, H, label)
    style_at = len(o)
    o += paper(W, H, f"s{score}-{len(result.edges)}",
               [(700, 1000, 24, 70), (700, W - 30, 134, 146), (560, W - 30, L.graph_bottom + 14, H - 48)])
    o.append(f'<text x="40" y="58" font-size="30" font-weight="700" fill="{INK}" letter-spacing="-.4">What your AI agents can reach</text>')
    o.append(f'<text x="40" y="128" font-size="13" fill="{MUTED}">Every line traces to a config file and key. Generated locally by agent-blast-radius.</text>')

    def via_name(e):
        return "built-in tools" if e.via == "builtin" else e.via

    steps = [
        (C1, C2, f"{_n(s['agents'], 'agent')} on this machine"),
        (C2, C3, f"…using {_n(s['mcp_servers'], 'MCP server')} and their own built-in tools"),
        (C3, C4, f"Together they reach {s['capabilities_reached']} of {len(CAPABILITIES)} kinds of access"),
        (C4, C5, f"{s['capabilities_without_approval']} of them work without asking you"),
    ]
    if legs:
        steps.append((C5, C6, f"{path_agent}: text from {via_name(legs[0])} in, {SHORT[legs[1].capability].lower()} read, "
                              f"sent out by {SHORT[legs[2].capability].lower()}. Nothing asks first"))
    steps.append((C6, None, f"Blast radius {score}/100, {grade(score)}"))
    for k, (t0, t1, txt) in enumerate(steps):
        o.append(f'<g opacity="{1 if t1 is None else 0}" {tl.show(t0, t1)}><text x="40" y="96" font-size="20" fill="{INK}">'
                 f'<tspan font-weight="700" fill="{GREEN}">{k + 1}/{len(steps)}</tspan>  {E(txt)}</text></g>')

    # scan light: a green band sweeps across while each step builds
    sweep = tl.anim([(0, {"transform": "translateX(-260px)", "opacity": 0}),
                     *[fr for t in (C1, C2, C3) for fr in ((t, {"transform": "translateX(-260px)", "opacity": 0}),
                                                            (t + .05, {"opacity": 1}),
                                                            (t + 1.6, {"transform": f"translateX({W}px)", "opacity": 1}),
                                                            (t + 1.65, {"transform": "translateX(-260px)", "opacity": 0}))],
                     (P, {"transform": "translateX(-260px)", "opacity": 0})], ease="linear")
    o.append(f'<defs><linearGradient id="sweep" x1="0" x2="1"><stop offset="0" stop-color="{GREEN}" stop-opacity="0"/>'
             f'<stop offset=".85" stop-color="{GREEN}" stop-opacity=".10"/><stop offset="1" stop-color="{GREEN}" stop-opacity=".55"/>'
             f'</linearGradient><clipPath id="card"><rect width="{W}" height="{H}" rx="20"/></clipPath></defs>')

    # the frog: scanning until the score is in, then the colour of the score
    fw = 104
    fx, fy = W - fw - 30, 14
    o.append(frog("scan", fx, fy, fw, f'opacity="0" {tl.show(0, C4)}'))
    o.append(frog(risk_of(score), fx, fy, fw, tl.show(C4)))
    d, m = odometer(score, fx - 14, 60, 44, "odo", 'style="animation-delay:0s"', "odoclip", score_colour(score))
    o.append(f"<defs>{d}</defs>")
    o.append(f'<g {tl.show(C4)}>{m}<text x="{fx - 14}" y="86" font-size="13" fill="{MUTED}" text-anchor="end">'
             f'/100 · {grade(score)}</text></g>')

    dim = tl.anim([(0, {"opacity": 1}), (C5, {"opacity": 1}), (C5 + .5, {"opacity": .12}), (C6, {"opacity": .12}),
                   (C6 + .6, {"opacity": 1}), (P, {"opacity": 1})])
    o.append(f"<g {dim}>")
    flows, hot = [], []
    for i, (ag, via) in enumerate(L.vias):
        t = C2 + .1 + .05 * i
        st = tl.anim([(0, {"stroke-dashoffset": DASH, "opacity": 1}), (t, {"stroke-dashoffset": DASH}),
                      (t + 1.1, {"stroke-dashoffset": 0}), (P - .5, {"stroke-dashoffset": 0, "opacity": 1}), (P, {"opacity": 0})])
        o.append(f'<path d="{curve(*L.link1(ag, via))}" fill="none" stroke="{FAINT}" stroke-width="1.5" '
                 f'stroke-dasharray="{DASH} {DASH}" {st}/>')
    for j, ((ag, via, cap), es) in enumerate(L.pairs.items()):
        stt = _state(es)
        colr, _f, _t, w, _l, dashed = state_style(stt)
        dd = curve(*L.link2(ag, via, cap))
        t = C3 + .1 + .05 * L.caps.index(cap)
        draw = tl.anim([(0, {"stroke-dashoffset": DASH, "opacity": 1}), (t, {"stroke-dashoffset": DASH}),
                        (t + 1.1, {"stroke-dashoffset": 0}), (C4 + .6, {"opacity": 1}), (C4 + 1.1, {"opacity": 0}),
                        (P, {"opacity": 0, "stroke-dashoffset": 0})])
        o.append(f'<path d="{dd}" fill="none" stroke="{FAINT}" stroke-width="1.4" stroke-dasharray="{DASH} {DASH}" opacity="0" {draw}/>')
        if dashed:
            o.append(f'<path d="{dd}" fill="none" stroke="{GREEN}" stroke-opacity=".5" stroke-width="1.5" stroke-dasharray="5 4" '
                     f'{tl.show(C4 + .5)}/>')
        else:
            hot.append(f'<path id="c{j}" d="{dd}" fill="none" stroke="{colr}" stroke-width="{w}" stroke-opacity=".85"/>')
            flows.append(flow_dot(f"c{j}", INK, 2.4, 2.2 + (j % 4) * .35 if stt == "open" else 3.6, C4 + 1 + .13 * j, .9))
    o.append(f'<g filter="url(#neon)" {tl.show(C4 + .5)}>{"".join(hot)}</g>')
    o.append(f'<g class="flow" {tl.show(C4 + 1)}>{"".join(flows)}</g>')
    for i, a in enumerate(L.agents):
        o.append(L.agent_node(a, tl.show(C1 + .15 * i)))
    for i, v in enumerate(L.vias):
        o.append(L.via_node(*v, tl.show(C2 + .3 + .05 * i)))
    for i, cap in enumerate(L.caps):
        o.append(L.neutral_cap(cap, f'opacity="0" {tl.show(C3 + .9 + .06 * i, C4 + .9)}'))
        o.append(L.cap_node(cap, L.cap_state[cap], tl.show(C4 + .5 + .06 * i)))
    o.append(L.legend(H, tl.show(C4 + .8)))
    o.append("</g>")

    # the path, lit one leg at a time
    if legs:
        o.append(f'<g opacity="0" {tl.show(C5 + .2, C6)}>')
        o.append(L.agent_node(path_agent))
        lit, nodes, notes = [], [], []
        for k, e in enumerate(legs):
            t = C5 + .5 + 1.3 * k
            for dd in (curve(*L.link1(path_agent, e.via)), curve(*L.link2(path_agent, e.via, e.capability))):
                st = tl.anim([(0, {"stroke-dashoffset": DASH}), (t, {"stroke-dashoffset": DASH}), (t + .9, {"stroke-dashoffset": 0}),
                              (P, {"stroke-dashoffset": 0})])
                lit.append(f'<path d="{dd}" fill="none" stroke="{RED}" stroke-width="3.2" stroke-linecap="round" '
                           f'stroke-dasharray="{DASH} {DASH}" {st}/>')
            nodes.append(L.via_node(path_agent, e.via))
            nodes.append(L.cap_node(e.capability, "open", tag=False))
            word = ["text comes in", "private data", "way out"][k]
            y = L.yc[e.capability]
            bx = L.x_cap + L.wc + 12
            notes.append(f'<g opacity="0" {tl.show(t + .6, C6)}><circle cx="{bx + 11}" cy="{y:.1f}" r="11" fill="{RED}"/>'
                         f'<text x="{bx + 11}" y="{y + 4.5:.1f}" font-size="12" font-weight="700" fill="{BG}" text-anchor="middle">{k + 1}</text>'
                         f'<text x="{bx + 28}" y="{y + 5:.1f}" font-size="12" font-weight="600" fill="{RED_SOFT}">{word}</text></g>')
            notes.append(f'<g opacity="0" {tl.show(t + .7, C6)}><text x="{L.x_via + 4}" y="{L.yv[(path_agent, e.via)] + 30:.1f}" '
                         f'font-size="11" fill="{MUTED}">{E(e.detail[:44])}</text></g>')
        o.append('<g filter="url(#neon)">' + "".join(lit) + "</g>")
        o += nodes + notes
        o.append("</g>")

    o.append(f'<g class="motion" clip-path="url(#card)"><rect x="0" y="0" width="260" height="{H}" fill="url(#sweep)" '
             f'opacity="0" {sweep}/></g>')
    o.insert(style_at, f"<style>{BASE_CSS}{tl.css()}</style>")
    o.append("</svg>")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------- the wheel
def wheel(result, label: str, name: str) -> str:
    W, H = 700, 660
    cx, cy, r_in, R = 350, 322, 84, 214
    s = result.summary()
    score = s["score"]
    caps = list(CAPABILITIES)
    states = {c: (_state([e for e in result.edges if e.capability == c]) if any(e.capability == c for e in result.edges) else None)
              for c in caps}
    length = {"open": 1.0, "limited": .62, "asks": .32, None: 0}
    step = 2 * math.pi / len(caps)
    sweep_s = 2.4  # one turn of the scan light
    css = BASE_CSS + (
        f".sl{{animation:grow .7s cubic-bezier(.2,.8,.2,1) both;transform-origin:{cx}px {cy}px}}"
        "@keyframes grow{from{opacity:0;transform:scale(.45)}to{opacity:1;transform:none}}"
        f".scan{{animation:scan {sweep_s}s linear .3s 1 both;transform-origin:{cx}px {cy}px}}"
        "@keyframes scan{0%{opacity:0;transform:rotate(0)}6%{opacity:1}94%{opacity:1}100%{opacity:0;transform:rotate(360deg)}}"
        f".blast{{animation:blast 4.2s ease-out infinite;transform-origin:{cx}px {cy}px}}"
        f"@keyframes blast{{0%{{opacity:.5;transform:scale({r_in / R:.3f})}}70%{{opacity:0;transform:scale(1.05)}}100%{{opacity:0}}}}"
        ".wave{animation:wave 3s linear infinite}@keyframes wave{from{transform:translateX(0)}to{transform:translateX(-80px)}}"
        f".rise{{animation:rise 1.6s cubic-bezier(.3,.7,.2,1) .4s both}}@keyframes rise{{from{{transform:translateY({2 * (r_in - 8) * score / 100:.0f}px)}}to{{transform:none}}}}")
    o = svg_open(W, H, label) + [f"<style>{css}</style>"]
    o += paper(W, H, f"w{name}{score}", [(20, 140, 20, 130), (560, 680, 20, 130), (20, 140, 560, 610), (560, 680, 560, 610)])

    def pt(r, a):
        return cx + r * math.cos(a), cy + r * math.sin(a)

    for f in (.32, .62, 1.0):
        rr = r_in + (R - r_in) * f
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{rr:.1f}" fill="none" stroke="{GREEN}" stroke-opacity=".12" stroke-width="1" '
                 f'stroke-dasharray="2 5"/>')
    hot = []
    for i, c in enumerate(caps):
        a0, a1 = -math.pi / 2 + i * step + math.radians(1.8), -math.pi / 2 + (i + 1) * step - math.radians(1.8)
        am = (a0 + a1) / 2
        st = states[c]
        # each slice appears as the scan light passes it
        delay = .3 + sweep_s * (i + .5) / len(caps)
        if st:
            colr, fill, txt, _w, _l, dashed = state_style(st)
            rr = r_in + (R - r_in) * length[st]
            x0, y0 = pt(r_in, a0)
            x1, y1 = pt(rr, a0)
            x2, y2 = pt(rr, a1)
            x3, y3 = pt(r_in, a1)
            d = (f"M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f} A{rr:.1f},{rr:.1f} 0 0 1 {x2:.1f},{y2:.1f} "
                 f"L{x3:.1f},{y3:.1f} A{r_in},{r_in} 0 0 0 {x0:.1f},{y0:.1f} Z")
            if dashed:
                o.append(f'<path class="sl" d="{d}" fill="{GREEN}" fill-opacity=".08" stroke="{GREEN}" stroke-opacity=".7" '
                         f'stroke-width="1.2" stroke-dasharray="4 3" style="animation-delay:{delay:.2f}s"/>')
            else:
                hot.append(f'<path class="sl" d="{d}" fill="{colr}" fill-opacity="{.30 if st == "open" else .22}" stroke="{colr}" '
                           f'stroke-width="1.8" style="animation-delay:{delay:.2f}s"/>')
        else:
            txt = "#52705F"
            x0, y0 = pt(r_in + 4, am)
            x1, y1 = pt(R, am)
            o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{GREEN}" stroke-opacity=".12"/>')
        lx, ly = pt(R + 22, am)
        cosv = math.cos(am)
        anchor = "middle" if abs(cosv) < .25 else "start" if cosv > 0 else "end"
        ly += 8 if math.sin(am) > .5 else 0 if math.sin(am) > -.5 else -4
        o.append(f'<g class="fade" {at(delay)}><text x="{lx:.1f}" y="{ly + 5:.1f}" font-size="17" '
                 f'font-weight="{600 if st in ("open", "limited") else 400}" fill="{txt}" text-anchor="{anchor}">{SHORT[c]}</text></g>')
    o.append('<g filter="url(#neon)">' + "".join(hot) + "</g>")

    # scan light, one turn, like the frog's mouth
    a, b = pt(R + 10, -math.pi / 2), pt(R + 10, -math.pi / 2 - math.radians(80))
    o.append(f'<defs><linearGradient id="beam" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="{GREEN}" stop-opacity=".45"/>'
             f'<stop offset="1" stop-color="{GREEN}" stop-opacity="0"/></linearGradient></defs>')
    o.append(f'<path class="scan motion" d="M{cx},{cy} L{a[0]:.1f},{a[1]:.1f} A{R+10},{R+10} 0 0 0 {b[0]:.1f},{b[1]:.1f} Z" '
             f'fill="url(#beam)" opacity="0"/>')
    o.append(f'<circle class="blast" cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="{score_colour(score)}" stroke-width="2" '
             f'opacity="0" style="animation-delay:{sweep_s + .8:.1f}s"/>')

    # the score rises in the middle like water, in the colour of its level
    rc = r_in - 8
    col = score_colour(score)
    level = cy + rc - 2 * rc * score / 100
    wave = "".join(f" q20,-7 40,0 t40,0" for _ in range(8))
    o.append(f'<defs><clipPath id="pool"><circle cx="{cx}" cy="{cy}" r="{rc}"/></clipPath></defs>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{rc}" fill="{PANEL}" stroke="{col}" stroke-width="2" filter="url(#neon)"/>')
    o.append(f'<g clip-path="url(#pool)"><g class="rise"><g class="wave"><path d="M{cx - rc},{level:.1f}{wave} '
             f'V{cy + rc + 4} H{cx - rc} Z" fill="{col}" fill-opacity=".28"/></g></g></g>')
    dd, m = odometer(score, cx, cy + 16, 50, "odo", at(.3), "odoclip", INK, anchor="middle")
    o += [f"<defs>{dd}</defs>", m]
    o.append(f'<g class="fade" {at(.3)}><text x="{cx}" y="{cy + 40}" font-size="14" fill="{MUTED}" text-anchor="middle">/100 · {grade(score)}</text></g>')
    o.append(f'<g class="up" {at(sweep_s + .5)}><text x="{cx}" y="{H - 30}" font-size="19" fill="{INK}" text-anchor="middle">'
             f'{s["capabilities_without_approval"]} of 12 without asking · '
             f'{s["capabilities_reached"]} reachable</text></g>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------- the terminal
ANSI = {"31": RED, "33": AMBER, "32": GREEN, "90": MUTED}


def cli_lines(home, project) -> list[list[tuple[str, str, bool]]]:
    """What `agent-blast-radius --demo` prints, with its colours, as (text, colour, bold) runs per line."""
    import contextlib
    import io
    import os
    import tempfile

    from agent_blast_radius import cli, render

    result = scan(home, project)
    coloured = render.terminal(result, color=True)
    with tempfile.TemporaryDirectory() as tmp:  # the lines the CLI adds after the report
        buf = io.StringIO()
        old = os.getcwd()
        os.chdir(tmp)
        try:
            with contextlib.redirect_stdout(buf):
                cli.main(["--demo"])
        finally:
            os.chdir(old)
    plain = buf.getvalue().rstrip("\n").split("\n")
    tail = plain[len(render.terminal(result, color=False).split("\n")):]
    lines = []
    for raw in coloured.split("\n") + tail:
        runs, pos = [], 0
        for m in re.finditer(r"\033\[([0-9;]+)m(.*?)\033\[0m", raw):
            if m.start() > pos:
                runs.append((raw[pos:m.start()], INK, False))
            codes = m.group(1).split(";")
            runs.append((m.group(2), next((ANSI[c] for c in codes if c in ANSI), INK), "1" in codes))
            pos = m.end()
        if pos < len(raw):
            runs.append((raw[pos:], INK, False))
        lines.append(runs)
    return lines


def terminal(home, project, label: str, command: str = "agent-blast-radius --demo") -> str:
    cols, rows, lh, fs = 124, 24, 19, 13
    mono = "'JetBrains Mono','SFMono-Regular',Menlo,Consolas,'Liberation Mono','DejaVu Sans Mono',monospace"
    cw = fs * 0.6
    pad, bar = 24, 38
    W = int(pad * 2 + cols * cw) + 8
    H = bar + pad + rows * lh + pad
    # hard-wrap like a real terminal
    wrapped = []
    for runs in cli_lines(home, project):
        line, n = [], 0
        for text, col, bold in runs:
            while text:
                take = text[: cols - n]
                line.append((take, col, bold))
                n += len(take)
                text = text[len(take):]
                if n >= cols:
                    wrapped.append(line)
                    line, n = [], 0
        wrapped.append(line)
    total = len(wrapped) + 1  # +1: the prompt line
    P = 16.0
    tl = Timeline(P)
    T_TYPE, T_OUT = .6, 2.2
    per = .035  # seconds per printed line
    T_END = T_OUT + per * len(wrapped)
    T_UP0, T_UP1 = T_END + 2.2, T_END + 4.4

    def shift(i):  # scroll so that line i is the last visible row
        return max(0, i + 1 - rows) * lh

    bottom = shift(total - 1)
    frames = [(0, {"transform": "translateY(0)"}), (T_OUT, {"transform": "translateY(0)"})]
    for i in range(rows, total):
        frames.append((T_OUT + per * (i - 1), {"transform": f"translateY(-{shift(i)}px)"}))
    frames += [(T_UP0, {"transform": f"translateY(-{bottom}px)"}), (T_UP1, {"transform": "translateY(0)"}),
               (P, {"transform": "translateY(0)"})]
    scroll = tl.anim(frames, ease="ease-in-out")

    o = svg_open(W, H, label)
    style_at = len(o)
    o += paper(W, H, f"t{total}", [(W - 160, W - 20, 8, 30)])
    o.append(f'<rect x="0" y="0" width="{W}" height="{bar}" rx="20" fill="#0B1914"/><rect x="0" y="{bar - 20}" width="{W}" height="20" fill="#0B1914"/>'
             f'<line x1="0" x2="{W}" y1="{bar}" y2="{bar}" stroke="{HAIR}"/>')
    for k, c in enumerate((RED, AMBER, GREEN)):
        o.append(f'<circle cx="{24 + 20 * k}" cy="{bar / 2}" r="6" fill="{c}" fill-opacity=".75"/>')
    o.append(f'<text x="{W / 2}" y="{bar / 2 + 4.5}" font-size="13" fill="{MUTED}" text-anchor="middle">~/work/acme-api</text>')
    y0 = bar + pad + fs
    o.append(f'<defs><clipPath id="screen"><rect x="0" y="{bar + 8}" width="{W}" height="{H - bar - 16}"/></clipPath></defs>')
    tx0 = pad + 2 * cw
    span = len(command) * cw
    body = [f'<text x="{pad}" y="{y0}" font-size="{fs}" font-family="{mono}" fill="{GREEN}" font-weight="700">$</text>',
            f'<text x="{tx0:.1f}" y="{y0}" font-size="{fs}" font-family="{mono}" fill="{INK}">{E(command)}</text>']
    # typing: a cover in the terminal's colour slides off the command, with the cursor at its edge
    typing = tl.anim([(0, {"transform": "translateX(0)"}), (T_TYPE, {"transform": "translateX(0)"}),
                      (T_TYPE + 1.2, {"transform": f"translateX({span:.1f}px)"}), (P, {"transform": f"translateX({span:.1f}px)"})],
                     ease=f"steps({len(command)},end)")
    blink = tl.anim([(0, {"opacity": 1}), (T_OUT - .1, {"opacity": 1}), (T_OUT, {"opacity": 0}), (P, {"opacity": 0})])
    gone = tl.anim([(0, {"opacity": 1}), (T_TYPE + 1.25, {"opacity": 1}), (T_TYPE + 1.3, {"opacity": 0}), (P, {"opacity": 0})], ease="linear")
    body.append(f'<g transform="translate({span:.1f},0)" {typing}><g opacity="0" {gone}><rect x="{tx0:.1f}" y="{y0 - fs - 2}" '
                f'width="{span + cw:.1f}" height="{lh + 2}" fill="{BG}"/><rect x="{tx0:.1f}" y="{y0 - fs - 2}" width="{span + cw:.1f}" '
                f'height="{lh + 2}" fill="url(#grid)"/></g><rect x="{tx0:.1f}" y="{y0 - fs + 2}" width="{cw:.1f}" height="{fs + 3}" '
                f'fill="{GREEN}" opacity="0" {blink}/></g>')
    for i, line in enumerate(wrapped, start=1):
        if not line:
            continue
        t = T_OUT + per * (i - 1)
        spans = "".join(f'<tspan fill="{c}"{" font-weight=" + chr(34) + "700" + chr(34) if b else ""}>{E(tx)}</tspan>'
                        for tx, c, b in line)
        o_style = tl.anim([(0, {"opacity": 0}), (t, {"opacity": 0}), (t + .01, {"opacity": 1}), (P - .4, {"opacity": 1}),
                           (P, {"opacity": 0})], ease="linear")
        body.append(f'<text x="{pad}" y="{y0 + i * lh}" font-size="{fs}" font-family="{mono}" xml:space="preserve" {o_style}>{spans}</text>')
    o.append(f'<g clip-path="url(#screen)" font-family="{mono}"><g {scroll}>' + "".join(body) + "</g></g>")
    o.insert(style_at, f"<style>{BASE_CSS}{tl.css()}</style>")
    o.append("</svg>")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------- jobs
def jobs():
    demo = ROOT / "src" / "agent_blast_radius" / "demo"
    ex = ROOT / "examples"
    demo_args = (demo / "home", demo / "home" / "work" / "acme-api")
    return [
        ("blast-radius-story.svg", lambda r: story(r, "agent-blast-radius on the demo setup, step by step: three agents, "
                                                   "their MCP servers and built-in tools, the kinds of access they reach, "
                                                   "which need no approval, one prompt-injection path, and the score"), demo_args),
        ("terminal-demo.svg", lambda h, p: terminal(h, p, "agent-blast-radius --demo running in a terminal: "
                                                            "the score, every kind of access per agent, and the findings"), demo_args),
        ("graph-demo.svg", lambda r: graph(r, "agent-blast-radius graph of the demo setup"), demo_args),
        ("wheel-yolo.svg", lambda r: wheel(r, "Blast radius wheel for examples/yolo", "yolo"), (ex / "yolo",) * 2),
        ("wheel-claude-code-hardened.svg", lambda r: wheel(r, "Blast radius wheel for examples/claude-code-hardened", "hardened"),
         (ex / "claude-code-hardened",) * 2),
    ]


def render_job(job) -> str:
    name, fn, (home, project) = job
    if name.startswith("terminal"):
        return fn(home, project)
    return fn(scan(home, project))


def main() -> None:
    for job in jobs():
        (ART / job[0]).write_text(render_job(job), encoding="utf-8")
        print(f"wrote docs/art/{job[0]}")


if __name__ == "__main__":
    main()
