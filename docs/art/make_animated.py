"""Build the animated README pictures from real scans.

    python docs/art/make_animated.py

Writes docs/art/blast-radius-demo.svg, docs/art/example-yolo.svg and
docs/art/example-claude-code-hardened.svg. Each one is the same graph that
`agent-blast-radius` draws for the bundled demo or the example folder: same
agents, servers, kinds of access, colours of risk and top findings. Only the
look and the motion are new:

* the graph builds itself in about four seconds (agents, then servers, then
  every grant line, then the kinds of access they reach);
* afterwards, dots keep running along every grant that is used without
  asking (rose) or pre-approved (amber); grants that ask first stay still;
* everything is plain SVG with CSS and SMIL inside the file, so GitHub and
  PyPI play it in an <img> tag with no script, and readers who ask their
  system for reduced motion get the finished picture without movement.

The palette follows the SILEX site (opensilex.ai): white and pale lilac paper,
violet accents, fine stardust.
"""

from __future__ import annotations

import html
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from agent_blast_radius.model import CAPABILITIES, grade  # noqa: E402
from agent_blast_radius.render import _n, _pairs, _state  # noqa: E402
from agent_blast_radius.scan import scan  # noqa: E402

INK, MUTED, FAINT = "#1c1b26", "#807c96", "#b9b6c9"
VIOLET, LILAC, PAPER, WASH = "#705cd6", "#d0cdf8", "#ffffff", "#f8f8fa"
RED, AMBER, GREEN = "#d6336c", "#f08c00", "#2b8a3e"
FONT = "Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"

CSS = """
.up{animation:up .7s cubic-bezier(.2,.7,.2,1) both}
.pop{animation:pop .55s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box;transform-origin:center}
.fade{animation:fade .8s ease-out both}
.draw{stroke-dasharray:%(dash)d %(dash)d;stroke-dashoffset:0;animation:draw 1.1s cubic-bezier(.4,0,.2,1) both}
.odo{animation:odo 1.3s steps(%(steps)d,end) both}
.glow{animation:glow 2.8s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.star{animation:star 5s ease-in-out infinite both}
.halo{animation:halo 3.2s ease-out infinite;transform-box:fill-box;transform-origin:center}
@keyframes up{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.94)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes draw{from{stroke-dashoffset:%(dash)d}to{stroke-dashoffset:0}}
@keyframes odo{from{transform:translateY(%(odo)dpx)}to{transform:none}}
@keyframes glow{0%%{opacity:0;transform:scale(1)}35%%{opacity:.5}100%%{opacity:0;transform:scale(1.03,1.3)}}
@keyframes star{0%%,100%%{opacity:.15}50%%{opacity:.9}}
@keyframes halo{0%%{opacity:.7;transform:scale(.6)}100%%{opacity:0;transform:scale(2.2)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.flow{display:none}}
"""


def at(t: float) -> str:
    return f'style="animation-delay:{t:.2f}s"'


def build(result, title_note: str) -> str:
    pairs = _pairs(result)
    agents = result.agents
    vias: list[tuple[str, str]] = []
    for a in agents:
        for (ag, via, _cap) in pairs:
            if ag == a and (ag, via) not in vias:
                vias.append((ag, via))
    vias.sort(key=lambda t: (agents.index(t[0]), t[1] != "builtin", t[1]))
    caps = [c for c in CAPABILITIES if any(k[2] == c for k in pairs)]
    cap_state = {c: _state([e for e in result.edges if e.capability == c]) for c in caps}

    # Same layout as render.svg, so the picture matches the tool's output.
    W, top, row = 1300, 150, 34
    n = max(len(vias), len(caps), len(agents) * 2, 6)
    highs = [f for f in result.findings if f.severity == "high"][:3]
    H = top + n * row + 80 + (34 + 26 * len(highs) if highs else 0)
    x_agent, x_via, x_cap = 40, 430, 880
    wa, wv, wc = 220, 230, 290

    def ys(count):
        step = n * row / max(count, 1)
        return [top + step * (i + 0.5) for i in range(count)]

    ya = dict(zip(agents, ys(len(agents))))
    yv = dict(zip(vias, ys(len(vias))))
    yc = dict(zip(caps, ys(len(caps))))
    s = result.summary()
    e = html.escape
    score = s["score"]
    score_col = RED if score >= 50 else AMBER if score >= 25 else GREEN

    # Timeline (seconds).
    T_AGENT, T_LINK1, T_VIA, T_LINK2, T_CAP, T_RISK = 0.5, 0.9, 1.2, 1.9, 2.4, 3.6
    T_FLOW = 4.0

    # Lines draw by sliding a dash as long as the longest link (works without pathLength).
    def blen(x1, y1, x2, y2):
        mx, pts = (x1 + x2) / 2, []
        for k in range(41):
            t = k / 40
            u = 1 - t
            pts.append((u**3 * x1 + 3 * u * u * t * mx + 3 * u * t * t * mx + t**3 * x2,
                        u**3 * y1 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y2))
        return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))

    lens = [blen(x_agent + wa, ya[ag], x_via, yv[(ag, via)]) for (ag, via) in vias]
    lens += [blen(x_via + wv, yv[(ag, via)], x_cap, yc[cap]) for (ag, via, cap) in pairs]
    DASH = math.ceil(max(lens)) + 4

    steps = 8
    odo_vals = [round(score * i / steps) for i in range(steps + 1)]
    odo_gap = 52
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}" role="img" '
         f'aria-label="{e(title_note)}">',
         f"<title>{e(title_note)}</title>",
         "<style>" + CSS % {"steps": steps, "odo": steps * odo_gap, "dash": DASH} + "</style>",
         "<defs>",
         f'<radialGradient id="wash" cx="88%" cy="6%" r="70%"><stop offset="0" stop-color="{LILAC}" stop-opacity=".55"/>'
         f'<stop offset=".45" stop-color="{LILAC}" stop-opacity=".12"/><stop offset="1" stop-color="{LILAC}" stop-opacity="0"/></radialGradient>',
         f'<radialGradient id="wash2" cx="6%" cy="100%" r="55%"><stop offset="0" stop-color="#c9d6fb" stop-opacity=".45"/>'
         f'<stop offset="1" stop-color="#c9d6fb" stop-opacity="0"/></radialGradient>',
         f'<clipPath id="odo"><rect x="{W-250}" y="14" width="170" height="58"/></clipPath>',
         "</defs>",
         f'<rect width="{W}" height="{H}" rx="20" fill="{PAPER}"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="{WASH}" opacity=".6"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="url(#wash)"/>',
         f'<rect width="{W}" height="{H}" rx="20" fill="url(#wash2)"/>',
         f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="19.5" fill="none" stroke="#e7e4f2"/>']

    # Stardust, like the SILEX site. Seeded, so the file only changes when the data does.
    rng = random.Random(f"{score}-{len(result.edges)}")
    stars = []
    graph_bottom = top + n * row
    zones = [  # open margins only, so no dust sits on a label
        (700, W - 30, 130, 146),                       # between the header and the graph
        (1000, 1085, 22, 118),                         # between the subtitle and the score
        (1090 if highs else 560, W - 30, graph_bottom + 16, H - 50),  # below the graph
    ]
    for i in range(70):
        x0, x1, y0, y1 = zones[0 if i % 5 < 2 else 1 if i % 5 == 2 else 2]
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        r = rng.choice([0.8, 1.0, 1.2, 1.6, 2.0])
        col = rng.choice([VIOLET, VIOLET, "#8ea7f2", LILAC])
        stars.append(f'<circle class="star" cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{col}" '
                     f'style="animation-delay:{rng.uniform(0, 5):.2f}s;animation-duration:{rng.uniform(3.5, 7):.1f}s"/>')
    o.append('<g opacity=".7">' + "".join(stars) + "</g>")

    # Header
    o.append(f'<g class="up" {at(0)}><text x="40" y="58" font-size="30" font-weight="700" fill="{INK}" letter-spacing="-.4">'
             f"What your AI agents can reach</text></g>")
    o.append(f'<g class="up" {at(0.15)}><text x="40" y="96" font-size="19" fill="{INK}"><tspan font-weight="700" fill="{RED}">'
             f'{s["capabilities_without_approval"]}</tspan> of {len(CAPABILITIES)} kinds of access without asking you · '
             f'{s["capabilities_reached"]} reachable · {_n(s["agents"], "agent")} · {_n(s["mcp_servers"], "MCP server")}</text></g>')
    o.append(f'<g class="up" {at(0.3)}><text x="40" y="124" font-size="13" fill="{MUTED}">'
             f"Every line traces to a config file and key. Generated locally by agent-blast-radius.</text></g>")
    # Score: an odometer that counts up to the real score, then rests on it.
    col = "".join(f'<text x="{W-88}" y="{60 - (steps - i) * odo_gap}" font-size="44" font-weight="800" fill="{score_col}" '
                  f'text-anchor="end" letter-spacing="-1">{v}</text>' for i, v in enumerate(odo_vals))
    o.append(f'<g clip-path="url(#odo)"><g class="odo" {at(0.2)}>{col}</g></g>')
    o.append(f'<g class="fade" {at(0.2)}><text x="{W-40}" y="60" font-size="20" fill="{MUTED}" text-anchor="end">/100</text>'
             f'<text x="{W-40}" y="86" font-size="13" fill="{MUTED}" text-anchor="end">blast radius score · {grade(score)}</text></g>')

    # Agent -> server links
    flows = []
    for i, (ag, via) in enumerate(vias):
        x1, y1, x2, y2 = x_agent + wa, ya[ag], x_via, yv[(ag, via)]
        mx = (x1 + x2) / 2
        pid = f"v{i}"
        o.append(f'<path id="{pid}" class="draw" d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}" fill="none" '
                 f'stroke="{FAINT}" stroke-width="1.5" {at(T_LINK1 + 0.04 * i)}/>')
        # a violet spark travels out of the agent along each link it holds
        hot = any(not ed.gated for (a2, v2, _c), es in pairs.items() if (a2, v2) == (ag, via) for ed in es)
        if hot:
            flows.append(f'<circle r="2.2" fill="{VIOLET}" opacity="0"><set attributeName="opacity" to=".85" begin="{T_FLOW + 0.21 * i:.2f}s"/><animateMotion dur="2.4s" begin="{T_FLOW + 0.21 * i:.2f}s" '
                         f'repeatCount="indefinite" keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines=".4 0 .2 1">'
                         f'<mpath xlink:href="#{pid}"/></animateMotion></circle>')

    # Server -> kind-of-access links, drawn row by row of the access they reach
    cap_arrive = {c: T_LINK2 + 0.09 * i for i, c in enumerate(caps)}
    for j, ((ag, via, cap), es) in enumerate(pairs.items()):
        st = _state(es)
        x1, y1, x2, y2 = x_via + wv, yv[(ag, via)], x_cap, yc[cap]
        mx = (x1 + x2) / 2
        d = f"M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}"
        t = cap_arrive[cap] + 0.02 * (j % 5)
        pid = f"c{j}"
        if st == "asks":
            o.append(f'<path id="{pid}" class="fade" d="{d}" fill="none" stroke="{FAINT}" stroke-width="1.5" '
                     f'stroke-dasharray="5 4" {at(t + 0.3)}/>')
            continue
        colr, w, op = (RED, 2.2, 0.72) if st == "open" else (AMBER, 2, 0.8)
        o.append(f'<path id="{pid}" class="draw" d="{d}" fill="none" stroke="{colr}" stroke-width="{w}" '
                 f'stroke-opacity="{op}" {at(t)}/>')
        dur = 2.2 + (j % 4) * 0.35 if st == "open" else 3.6
        begin = f"{T_FLOW + 0.5 + 0.17 * j:.2f}s"
        flows.append(f'<circle r="{2.8 if st == "open" else 2.4}" fill="{colr}" opacity="0"><set attributeName="opacity" to="1" begin="{begin}"/>'
                     f'<animateMotion dur="{dur:.2f}s" begin="{begin}" repeatCount="indefinite" keyPoints="0;1" keyTimes="0;1" '
                     f'calcMode="spline" keySplines=".45 0 .25 1"><mpath xlink:href="#{pid}"/></animateMotion></circle>')

    # Agents: dark pills with the SILEX ring-and-dot node where their links leave
    for i, a in enumerate(agents):
        y = ya[a]
        t = T_AGENT + 0.12 * i
        o.append(f'<g class="pop" {at(t)}><rect x="{x_agent}" y="{y-19}" width="{wa}" height="38" rx="19" fill="{INK}"/>'
                 f'<text x="{x_agent + wa/2 - 6}" y="{y+6}" font-size="16" font-weight="600" fill="#fff" text-anchor="middle">{e(a)}</text>'
                 f'<circle cx="{x_agent + wa - 20}" cy="{y}" r="6.5" fill="none" stroke="{LILAC}" stroke-width="1.4"/>'
                 f'<circle cx="{x_agent + wa - 20}" cy="{y}" r="2.6" fill="{LILAC}"/></g>')
        o.append(f'<circle class="halo" cx="{x_agent + wa - 20}" cy="{y}" r="6.5" fill="none" stroke="{VIOLET}" stroke-width="1.2" opacity="0" '
                 f'style="animation-delay:{T_FLOW + 0.8 * i:.2f}s"/>')

    # Servers and built-in tools
    for i, (ag, via) in enumerate(vias):
        y = yv[(ag, via)]
        label = "built-in tools" if via == "builtin" else via
        side = (f'<text x="{x_via+wv-12}" y="{y+5}" font-size="11" fill="{MUTED}" text-anchor="end">{e(ag)}</text>'
                if len(agents) > 1 else "")
        o.append(f'<g class="up" {at(T_VIA + 0.05 * i)}><rect x="{x_via}" y="{y-14}" width="{wv}" height="28" rx="8" fill="#f6f5fb" '
                 f'stroke="#e4e1f0"/><circle cx="{x_via+13}" cy="{y}" r="2.6" fill="{VIOLET}" opacity=".7"/>'
                 f'<text x="{x_via+24}" y="{y+5}" font-size="14" fill="{INK}">{e(label[:24])}</text>{side}</g>')

    # Kinds of access: they light up as their lines arrive; the ones used without asking keep pulsing
    for cap in caps:
        y = yc[cap]
        st = cap_state[cap]
        t = cap_arrive[cap] + 0.75
        if st == "open":
            fill, stroke, sw, fw, tag, tag_col = "#fff1f5", RED, 1.6, 600, "no approval", RED
        elif st == "limited":
            fill, stroke, sw, fw, tag, tag_col = "#fff8e6", AMBER, 1.3, 600, "limited", "#e67700"
        else:
            fill, stroke, sw, fw, tag, tag_col = "#f8f8fa", "#dcd9e6", 1, 400, "asks first", MUTED
        if st == "open":
            o.append(f'<rect class="glow" x="{x_cap}" y="{y-15}" width="{wc}" height="30" rx="8" fill="none" stroke="{RED}" '
                     f'stroke-width="1.5" opacity="0" style="animation-delay:{T_FLOW + 0.23 * caps.index(cap):.2f}s"/>')
        o.append(f'<g class="pop" {at(t)}><rect x="{x_cap}" y="{y-15}" width="{wc}" height="30" rx="8" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}"/><text x="{x_cap+12}" y="{y+5}" font-size="14" font-weight="{fw}" '
                 f'fill="{INK}">{e(CAPABILITIES[cap])}</text></g>')
        o.append(f'<g class="fade" {at(t + 0.15)}><text x="{x_cap+wc+12}" y="{y+5}" font-size="12" font-weight="{600 if st != "asks" else 400}" '
                 f'fill="{tag_col}">{tag}</text></g>')

    o.append('<g class="flow">' + "".join(flows) + "</g>")

    if highs:
        y0 = top + n * row + 40
        o.append(f'<g class="up" {at(T_RISK)}><text x="40" y="{y0}" font-size="15" font-weight="700" fill="{RED}">Top risks</text></g>')
        for i, f in enumerate(highs):
            ev = e(str(f.evidence[0]) if f.evidence else "")
            o.append(f'<g class="up" {at(T_RISK + 0.12 * (i + 1))}><text x="40" y="{y0 + 26 * (i + 1)}" font-size="14" fill="{INK}">'
                     f'<tspan font-weight="600">{e(f.agent)}</tspan> · {e(f.title)} <tspan fill="{MUTED}" font-size="12">'
                     f"{e(f.id)} · {ev}</tspan></text></g>")

    ly = H - 30
    o.append(f'<g class="fade" {at(T_RISK + 0.2)}>'
             f'<line x1="40" x2="70" y1="{ly}" y2="{ly}" stroke="{RED}" stroke-width="2.2"/><circle cx="55" cy="{ly}" r="2.8" fill="{RED}"/>'
             f'<text x="78" y="{ly+5}" font-size="12" fill="{MUTED}">used without asking</text>'
             f'<line x1="220" x2="250" y1="{ly}" y2="{ly}" stroke="{FAINT}" stroke-width="1.5" stroke-dasharray="5 4"/>'
             f'<text x="258" y="{ly+5}" font-size="12" fill="{MUTED}">asks you first</text>'
             f'<line x1="380" x2="410" y1="{ly}" y2="{ly}" stroke="{AMBER}" stroke-width="2"/>'
             f'<text x="418" y="{ly+5}" font-size="12" fill="{MUTED}">pre-approved, limited scope</text>'
             f'<text x="{W-40}" y="{ly+5}" font-size="12" fill="{MUTED}" text-anchor="end">github.com/opensilex-ai/agent-blast-radius</text></g>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def main() -> None:
    out = ROOT / "docs" / "art"
    demo = ROOT / "src" / "agent_blast_radius" / "demo"
    jobs = [
        ("blast-radius-demo.svg", demo / "home", demo / "home" / "work" / "acme-api",
         "agent-blast-radius graph of the demo setup: three agents, their MCP servers and built-in tools, "
         "and the kinds of access they reach"),
        ("example-yolo.svg", ROOT / "examples" / "yolo", ROOT / "examples" / "yolo",
         "agent-blast-radius graph of examples/yolo"),
        ("example-claude-code-hardened.svg", ROOT / "examples" / "claude-code-hardened",
         ROOT / "examples" / "claude-code-hardened", "agent-blast-radius graph of examples/claude-code-hardened"),
    ]
    for name, home, project, note in jobs:
        result = scan(home, project)
        (out / name).write_text(build(result, note), encoding="utf-8")
        print(f"wrote docs/art/{name} (score {result.score()})")


if __name__ == "__main__":
    main()
