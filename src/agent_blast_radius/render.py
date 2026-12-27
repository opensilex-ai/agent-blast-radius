"""Renderers: terminal text, SVG graph, HTML report, Mermaid, JSON."""

from __future__ import annotations

import html
import json

from .model import CAPABILITIES, Scan, _factor, grade

RED, AMBER, GREY, INK, PAPER, MUTED = "#d6336c", "#f59f00", "#adb5bd", "#212529", "#ffffff", "#868e96"
SEV = {"high": RED, "medium": AMBER, "low": MUTED}

# Graph colours. "light" is the README picture. "silex" and "silex-dark" use the SILEX pearl
# jelly look (the before/after picture in the README): one material per answer to "does it
# ask?", coral apricot for never asks, honey apricot for partly open, mint for asks first, each
# with a pearl sheen and a lilac (or light blue) corner, the answer written beside each kind of
# access; red only for high risk.
_HUE = dict(  # name: (fill, accent, ink)
    green=("#E7F5EE", "#75B79D", "#2C6952"), amber=("#FFF5DF", "#D5AE56", "#795C1B"), red=("#FCEBED", "#CD6B78", "#922E41"),
    violet=("#F2ECFC", "#A68BE3", "#624A9F"), slate=("#F0F2F7", "#9DA8BE", "#4B5670"),
)
# One pearl jelly label per answer, layered as in the README picture: a base running from a warm
# left to the main colour on the right, a small lilac glow in the top-left corner, a bright cream
# band slanting down just inside it, a white sheen along the top, and a soft glow low down.
# answer: (base stops left to right, corner, cream band, low glow and where it sits, text, border,
#          line in the graph, word on dark, the words). The labels keep their light pearl in dark
#          mode too, so their dark text reads the same; only the words beside them lift.
ANSWER = {
    "open": (("#FEE1C9", "#FDD3C2", "#FBC6BB", "#F8BAB1", "#F6BCB7"), "#EFD3FA", "#FFF8EF", ("#F3C6DA", "br"),
             "#782B05", "#F2B4A8", "#F59A86", "#FDB8A8", "Never asks"),
    "limited": (("#FEEDC2", "#FEE6B2", "#FEDDA6", "#FED39B", "#FDD3A8"), "#F2DCF6", "#FFFBE6", ("#FEDCCB", "br"),
                "#753A00", "#F1C88F", "#F5BE6E", "#FFD69A", "Partly open"),
    "asks": (("#D6F5E9", "#C6F0E0", "#B5EBD7", "#A6E4D3", "#B0E8D8"), "#E5E6FE", "#F3FDF6", ("#C3E5F0", "bottom"),
             "#054C32", "#A6DECB", "#86D3B5", "#9FE3C9", "Asks first"),
}


def _pearl(x: float, y: float, w: float, h: float, st: str, uid: str, rx: float = 8) -> tuple[str, str]:
    """(defs, shapes) for one pearl jelly label; uid keeps its gradient ids apart from the others."""
    base, corner, cream, (low, where), _txt, border = ANSWER[st][:6]
    f = lambda v: f"{v:.1f}"
    cx, cy = x + min(w * .15, h * 2.2), y + h / 2  # the cream band crosses here, slanting like "/"
    stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, .3, .6, .85, 1), base))
    low_g = (f'<radialGradient id="pl{uid}" gradientUnits="userSpaceOnUse" cx="{f(x + w)}" cy="{f(y + h)}" r="{f(w * .18)}" '
             f'gradientTransform="translate({f(x + w)} {f(y + h)}) scale(1 {h * 1.1 / (w * .18):.3f}) translate({f(-x - w)} {f(-y - h)})">'
             f'<stop stop-color="{low}" stop-opacity=".85"/><stop offset="1" stop-color="{low}" stop-opacity="0"/></radialGradient>'
             if where == "br" else
             f'<linearGradient id="pl{uid}" gradientUnits="userSpaceOnUse" x1="{f(x + w * .3)}" y1="{f(y + h * .5)}" x2="{f(x + w * .3 - h * .25)}" y2="{f(y + h)}">'
             f'<stop stop-color="{low}" stop-opacity="0"/><stop offset="1" stop-color="{low}" stop-opacity=".75"/></linearGradient>')
    defs = (f'<linearGradient id="pb{uid}" gradientUnits="userSpaceOnUse" x1="{f(x)}" y1="{f(y + h)}" x2="{f(x + w)}" y2="{f(y)}">{stops}</linearGradient>'
            f'<radialGradient id="pc{uid}" gradientUnits="userSpaceOnUse" cx="{f(x)}" cy="{f(y)}" r="{f(w * .13)}" '
            f'gradientTransform="translate({f(x)} {f(y)}) scale(1 {h * .75 / (w * .13):.3f}) translate({f(-x)} {f(-y)})">'
            f'<stop stop-color="{corner}"/><stop offset=".45" stop-color="{corner}" stop-opacity=".7"/><stop offset="1" stop-color="{corner}" stop-opacity="0"/></radialGradient>'
            f'<linearGradient id="pk{uid}" gradientUnits="userSpaceOnUse" x1="{f(cx - h * .8)}" y1="{f(cy - h * .75)}" x2="{f(cx + h * 1.6)}" y2="{f(cy + h * 1.5)}">'
            f'<stop stop-color="{cream}" stop-opacity="0"/><stop offset=".3" stop-color="{cream}" stop-opacity=".92"/>'
            f'<stop offset=".48" stop-color="{cream}" stop-opacity=".55"/><stop offset=".8" stop-color="{cream}" stop-opacity="0"/></linearGradient>'
            f'<linearGradient id="ps{uid}" gradientUnits="userSpaceOnUse" x1="0" y1="{f(y)}" x2="0" y2="{f(y + h)}">'
            f'<stop stop-color="#FFFFFF" stop-opacity=".38"/><stop offset=".42" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>' + low_g)
    r = f'x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{rx}"'
    shapes = (f'<g><rect {r} fill="url(#pb{uid})"/><rect {r} fill="url(#pl{uid})"/><rect {r} fill="url(#pk{uid})"/>'
              f'<rect {r} fill="url(#pc{uid})"/><rect {r} fill="url(#ps{uid})"/>'
              f'<rect x="{f(x + .5)}" y="{f(y + .5)}" width="{f(w - 1)}" height="{f(h - 1)}" rx="{rx - .5}" fill="none" stroke="{border}" stroke-opacity=".55"/>'
              f'<path d="M {f(x + rx + 1)} {f(y + 1)} H {f(x + w - rx - 1)}" stroke="#FFFFFF" stroke-opacity=".8" stroke-width=".9" stroke-linecap="round"/></g>')
    return defs, shapes


def _gel_css(k: str) -> str:
    base, corner, cream, (low, where), ink, border = ANSWER[k][:6]
    lowc = (f"radial-gradient(ellipse 18% 110% at 100% 100%,{low}D9,transparent 100%)" if where == "br"
            else f"linear-gradient(170deg,transparent 50%,{low}BF)")
    return (f"background-image:radial-gradient(ellipse 13% 75% at 0% 0%,{corner},{corner}B3 45%,transparent 100%),"
            f"linear-gradient(180deg,rgb(255 255 255/.38),transparent 42%),"
            f"linear-gradient(125deg,transparent 2%,{cream}EB 16%,{cream}8C 26%,transparent 44%),{lowc},"
            f"linear-gradient(75deg,{base[0]} 0%,{base[1]} 30%,{base[2]} 60%,{base[3]} 85%,{base[4]} 100%);"
            f"color:{ink};border:1px solid {border}8C;box-shadow:inset 0 1px 0 rgb(255 255 255/.8)")


def _mix(a: str, b: str, t: float) -> str:
    """a blended toward b by t (0..1), as #RRGGBB."""
    x = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    y = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in zip(x, y))


def _silex(dark: bool) -> dict:
    bg = "#171C27" if dark else "#FFFFFF"
    red, amber, green = _HUE["red"], _HUE["amber"], _HUE["green"]
    return dict(paper=bg, ink="#E8ECF4" if dark else "#2B3245", muted="#AEB7CA" if dark else "#4B5670",
                red=red[1], red_text=red[1] if dark else red[2], amber=amber[1], amber_text=amber[1] if dark else amber[2],
                green=green[1] if dark else green[2], grey="#4B5670" if dark else "#C9CFDD",
                agent_fill="#2A3142" if dark else "#2B3245", agent_stroke=None, agent_text="#E8ECF4" if dark else "#FFFFFF",
                via_fill="#1C2230" if dark else "#F7F8FB", via_stroke="#2A3142" if dark else "#E4E8F0",
                open_fill=None, limited_fill=None, asks_fill=None, asks_stroke=None, grid=None, dark=dark,
                answer={k: (line, txt, dk if dark else txt, words) for k, (_b, _c, _k, _l, txt, _bd, line, dk, words) in ANSWER.items()})


THEMES = {
    "light": dict(paper=PAPER, ink=INK, muted=MUTED, red=RED, amber=AMBER, amber_text="#e67700", green="#2b8a3e", grey=GREY,
                  agent_fill=INK, agent_stroke=INK, agent_text="#fff", via_fill="#f1f3f5", via_stroke="#dee2e6",
                  open_fill="#fff0f3", limited_fill="#fff9db", asks_fill="#f8f9fa", asks_stroke="#ced4da", grid=None),
    "silex": _silex(False),
    "silex-dark": _silex(True),
}


def _n(k: int, word: str) -> str:
    return f"{k} {word}" if k == 1 else f"{k} {word}s"


def _state(es) -> str:
    """open (unattended, full), limited (unattended but narrow), asks (gated)."""
    f = max(_factor(e) for e in es)
    return "open" if f >= 1 else "limited" if f >= 0.5 else "asks"


def _pairs(scan: Scan):
    """(agent, via, capability) -> (any_ungated, edges)."""
    out: dict[tuple[str, str, str], list] = {}
    for e in scan.edges:
        out.setdefault((e.agent, e.via, e.capability), []).append(e)
    return out


# ---------------- terminal ----------------
def terminal(scan: Scan, color: bool = True) -> str:
    def c(code, s):
        return f"\033[{code}m{s}\033[0m" if color else s

    s = scan.summary()
    lines = []
    lines.append(c("1", "agent-blast-radius") + f"  ·  {len(scan.files_read)} config files read, nothing sent anywhere")
    lines.append("")
    if not scan.agents:
        lines.append("No agent configs found. Try --home or run inside a project.")
        return "\n".join(lines)
    sc = s["score"]
    lines.append(c("1;31" if sc >= 50 else "1;33" if sc >= 25 else "1;32", f"Blast radius score: {sc}/100 ({grade(sc)})"))
    lines.append(c("1", f"{s['capabilities_reached']} of {len(CAPABILITIES)} kinds of access reachable, "
                         f"{s['capabilities_without_approval']} without asking you.")
                 + f"  ({_n(s['agents'], 'agent')}, {_n(s['mcp_servers'], 'MCP server')}, {_n(s['edges'], 'grant')})")
    lines.append("")
    for agent in scan.agents:
        lines.append(c("1", agent))
        reach = scan.reach(agent)
        for cap in CAPABILITIES:
            es = reach.get(cap)
            if not es:
                continue
            ungated = [e for e in es if not e.gated]
            st = _state(es)
            tag = c("31", "no approval") if st == "open" else c("33", "limited    ") if st == "limited" else c("90", "asks first ")
            pick = sorted(ungated or es, key=_factor, reverse=True)
            vias = list(dict.fromkeys(("built-in" if e.via == "builtin" else e.via) for e in pick))
            detail = pick[0].detail if len(pick) == 1 else f"{pick[0].detail} (+{len(pick) - 1} more)"
            lines.append(f"  {tag}  {CAPABILITIES[cap]:<40} {c('90', ', '.join(vias) + ' · ' + detail)}")
        lines.append("")
    shown = [f for f in scan.findings if not f.suppressed]
    if shown:
        lines.append(c("1", "Findings"))
        col = {"high": "31", "medium": "33", "low": "90"}
        for f in shown:
            lines.append(f"  {c(col[f.severity], f.severity.upper()):<6} {f.id} [{f.agent}] {f.title}")
            for ev in f.evidence[:3]:
                lines.append(c("90", f"         ↳ {ev}"))
            if f.fix and f.severity == "high":
                lines.append(c("32", f"         fix: {f.fix}"))
        lines.append("")
    hidden = len(scan.findings) - len(shown)
    if hidden:
        lines.append(c("90", f"{hidden} known finding(s) hidden by --baseline."))
    for w in scan.warnings:
        lines.append(c("90", f"note: {w}"))
    return "\n".join(lines)


# ---------------- SVG ----------------
def svg(scan: Scan, theme: str = "light") -> str:
    pairs = _pairs(scan)
    agents = scan.agents
    vias: list[tuple[str, str]] = []
    for a in agents:
        for (ag, via, _cap) in pairs:
            if ag == a and (ag, via) not in vias:
                vias.append((ag, via))
    vias.sort(key=lambda t: (agents.index(t[0]), t[1] != "builtin", t[1]))
    caps = [c for c in CAPABILITIES if any(k[2] == c for k in pairs)]
    cap_state = {c: _state([e for e in scan.edges if e.capability == c]) for c in caps}

    W, top, row = 1300, 150, 34
    n = max(len(vias), len(caps), len(agents) * 2, 6)
    highs = [f for f in scan.findings if f.severity == "high" and not f.suppressed][:3]
    H = top + n * row + 80 + (34 + 26 * len(highs) if highs else 0)
    x_agent, x_via, x_cap = 40, 430, 880
    wa, wv, wc = 220, 230, 290

    def ys(count):
        span = n * row
        step = span / max(count, 1)
        return [top + step * (i + 0.5) for i in range(count)]

    ya = dict(zip(agents, ys(len(agents))))
    yv = dict(zip(vias, ys(len(vias))))
    yc = dict(zip(caps, ys(len(caps))))
    s = scan.summary()
    e = html.escape
    P = THEMES[theme]
    RED, AMBER, GREY, INK, MUTED = P["red"], P["amber"], P["grey"], P["ink"], P["muted"]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="ui-sans-serif,system-ui,-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
         f'<rect width="{W}" height="{H}" fill="{P["paper"]}"/>']
    if P["grid"]:
        o.append(f'<defs><pattern id="g" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="{P["grid"]}" stroke-opacity="0.07"/></pattern>'
                 f'<filter id="glow" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="3"/></filter></defs>'
                 f'<rect width="{W}" height="{H}" fill="url(#g)"/>')
    ANS = P.get("answer")
    defs: dict[str, str] = {}
    RTXT = P.get("red_text", RED)
    score_col = RTXT if s["score"] >= 50 else P["amber_text"] if ANS and s["score"] >= 25 else AMBER if s["score"] >= 25 else P["green"]
    o += [f'<text x="40" y="58" font-size="30" font-weight="700" fill="{INK}">What your AI agents can reach</text>',
          (f'<text x="{W-88}" y="60" font-size="44" font-weight="800" fill="{score_col}" text-anchor="end" filter="url(#glow)" opacity="0.8">{s["score"]}</text>' if P["grid"] else ""),
          f'<text x="{W-88}" y="60" font-size="44" font-weight="800" fill="{score_col}" text-anchor="end">{s["score"]}</text>',
          f'<text x="{W-40}" y="60" font-size="20" fill="{MUTED}" text-anchor="end">/100</text>',
          f'<text x="{W-40}" y="86" font-size="13" fill="{MUTED}" text-anchor="end">blast radius score · {grade(s["score"])}</text>',
          f'<text x="40" y="96" font-size="19" fill="{INK}"><tspan font-weight="700" fill="{ANS and ANS["open"][2] or RED}">{s["capabilities_without_approval"]}</tspan> of {len(CAPABILITIES)} kinds of access {"never ask you" if ANS else "without asking you"} · '
          f'{s["capabilities_reached"]} reachable · {_n(s["agents"], "agent")} · {_n(s["mcp_servers"], "MCP server")}</text>',
          f'<text x="40" y="124" font-size="13" fill="{MUTED}">Every line traces to a config file and key. Generated locally by agent-blast-radius.</text>']
    # links
    for (ag, via) in vias:
        x1, y1, x2, y2 = x_agent + wa, ya[ag], x_via, yv[(ag, via)]
        mx = (x1 + x2) / 2
        o.append(f'<path d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}" fill="none" stroke="{GREY}" stroke-width="1.5"/>')
    for (ag, via, cap), es in pairs.items():
        st = _state(es)
        x1, y1, x2, y2 = x_via + wv, yv[(ag, via)], x_cap, yc[cap]
        mx = (x1 + x2) / 2
        if ANS:  # the line takes the colour of the answer at its end
            col = ANS[st][0]
            style = f'stroke="{col}" stroke-width="{2.4 if st == "open" else 1.8}"' + ('' if st != "asks" else ' stroke-dasharray="5 4"')
            o.append(f'<path d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}" fill="none" {style}/>')
            continue
        style = (f'stroke="{RED}" stroke-width="2.2" stroke-opacity="0.75"' if st == "open"
                 else f'stroke="{AMBER}" stroke-width="2" stroke-opacity="0.8"' if st == "limited"
                 else f'stroke="{GREY}" stroke-width="1.5" stroke-dasharray="5 4"')
        o.append(f'<path d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}" fill="none" {style}/>')
    # nodes
    for a in agents:
        y = ya[a]
        o.append(f'<rect x="{x_agent}" y="{y-18}" width="{wa}" height="36" rx="18" fill="{P["agent_fill"]}"' + (f' stroke="{P["agent_stroke"]}" stroke-width="1.6"' if P["grid"] and P["agent_stroke"] else "") + '/>')
        o.append(f'<text x="{x_agent+wa/2}" y="{y+6}" font-size="16" font-weight="600" fill="{P["agent_text"]}" text-anchor="middle">{e(a)}</text>')
    for (ag, via) in vias:
        y = yv[(ag, via)]
        label = "built-in tools" if via == "builtin" else via
        o.append(f'<rect x="{x_via}" y="{y-14}" width="{wv}" height="28" rx="6" fill="{P["via_fill"]}" stroke="{P["via_stroke"]}"/>')
        o.append(f'<text x="{x_via+12}" y="{y+5}" font-size="14" fill="{INK}">{e(label[:26])}</text>')
        if len(agents) > 1:
            o.append(f'<text x="{x_via+wv-10}" y="{y+5}" font-size="11" fill="{MUTED}" text-anchor="end">{e(ag)}</text>')
    for cap in caps:
        y = yc[cap]
        st = cap_state[cap]
        ung = st == "open"
        if ANS:  # a pearl jelly label in the material of its answer, the answer written beside it
            _line, txt, word_col, words = ANS[st]
            d = "d" if P["dark"] else ""  # the report holds a light and a dark copy; ids must differ, or the hidden copy's win
            pd, shape = _pearl(x_cap, y - 15, wc, 30, st, f"{caps.index(cap)}{d}")
            defs["p" + cap] = pd
            o.append(shape)
            o.append(f'<text x="{x_cap+12}" y="{y+5}" font-size="14" font-weight="600" fill="{txt}">{e(CAPABILITIES[cap])}</text>')
            o.append(f'<text x="{x_cap+wc+10}" y="{y+5}" font-size="13" font-weight="600" fill="{word_col}">{words}</text>')
            continue
        fill = P["open_fill"] if ung else P["limited_fill"] if st == "limited" else P["asks_fill"]
        stroke = RED if ung else AMBER if st == "limited" else P["asks_stroke"]
        o.append(f'<rect x="{x_cap}" y="{y-15}" width="{wc}" height="30" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{1.6 if ung else 1}"/>')
        o.append(f'<text x="{x_cap+12}" y="{y+5}" font-size="14" font-weight="{600 if ung else 400}" fill="{INK}">{e(CAPABILITIES[cap])}</text>')
        o.append(f'<text x="{x_cap+wc+10}" y="{y+5}" font-size="12" fill="{RED if ung else P["amber_text"] if st == "limited" else MUTED}">{"no approval" if ung else "limited" if st == "limited" else "asks first"}</text>')
    if highs:
        y0 = top + n * row + 40
        o.append(f'<text x="40" y="{y0}" font-size="15" font-weight="700" fill="{RTXT}">Top risks</text>')
        for i, f in enumerate(highs):
            o.append(f'<text x="40" y="{y0 + 26 * (i + 1)}" font-size="14" fill="{INK}"><tspan font-weight="600">{e(f.agent)}</tspan> · {e(f.title)} <tspan fill="{MUTED}" font-size="12">{e(f.id)} · {e(str(f.evidence[0]) if f.evidence else "")}</tspan></text>')
    if ANS:  # every state is written out beside its label, so no legend
        o.append(f'<text x="{W-40}" y="{H-25}" font-size="12" fill="{MUTED}" text-anchor="end">github.com/opensilex-ai/agent-blast-radius</text>')
        o.append("</svg>")
        if defs:
            o.insert(2, "<defs>" + "".join(defs.values()) + "</defs>")
        return "\n".join(x for x in o if x)
    o.append(f'<line x1="40" x2="70" y1="{H-30}" y2="{H-30}" stroke="{RED}" stroke-width="2.2"/><text x="78" y="{H-25}" font-size="12" fill="{MUTED}">used without asking</text>')
    o.append(f'<line x1="220" x2="250" y1="{H-30}" y2="{H-30}" stroke="{GREY}" stroke-width="1.5" stroke-dasharray="5 4"/><text x="258" y="{H-25}" font-size="12" fill="{MUTED}">asks you first</text>')
    o.append(f'<line x1="380" x2="410" y1="{H-30}" y2="{H-30}" stroke="{AMBER}" stroke-width="2"/><text x="418" y="{H-25}" font-size="12" fill="{MUTED}">pre-approved, limited scope</text>')
    o.append(f'<text x="{W-40}" y="{H-25}" font-size="12" fill="{MUTED}" text-anchor="end">github.com/opensilex-ai/agent-blast-radius</text>')
    o.append("</svg>")
    return "\n".join(x for x in o if x)


# ---------------- HTML ----------------
def html_report(scan: Scan) -> str:
    """The full report in SILEX colours: light and clean by default, dark when the system is dark."""
    e = html.escape
    sc = scan.score()
    state = "high" if sc >= 50 else "warn" if sc >= 25 or any(f.severity == "high" for f in scan.findings) else "safe"
    rows = []
    for f in scan.findings:
        ev = "<br>".join(e(str(x)) for x in f.evidence)
        rows.append(f'<tr class="sev-{f.severity}"><td><b class="sev">{f.severity}</b></td><td>{f.id}</td><td>{e(f.agent)}</td>'
                    f'<td><b>{e(f.title)}</b><br><span class="m">{e(f.why)}</span>'
                    + (f'<div class="fix"><b>Fix</b> {e(f.fix)}</div>' if f.fix else "") + f'</td><td class="src">{ev}</td></tr>')
    grants = []
    for g in scan.edges:
        grants.append(f'<tr><td>{e(g.agent)}</td><td>{e(g.via)}</td><td>{e(CAPABILITIES.get(g.capability, g.capability))}</td><td>{e(g.detail)}</td>'
                      + ('<td><span class="ans asks">Asks first</span></td>' if g.gated else '<td><span class="ans open">Never asks</span></td>')
                      + f'<td class="src">{e(str(g.source))}{" (inferred)" if g.confidence == "inferred" else ""}</td></tr>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark"><title>agent-blast-radius report</title>
<style>
:root{{color-scheme:light dark;--track:#E9E5F5;--bg:#F7F8FB;--panel:#FFFFFF;--line:#E4E8F0;--ink:#2B3245;--muted:#4B5670;--code:#3A4357;
--green-fill:#E7F5EE;--green:#75B79D;--green-ink:#2C6952;--amber-fill:#FFF5DF;--amber:#D5AE56;--amber-ink:#795C1B;--red-fill:#FCEBED;--red:#CD6B78;--red-ink:#922E41;--slate-fill:#F0F2F7;--slate:#9DA8BE}}
@media (prefers-color-scheme:dark){{:root{{--track:#2A3142;--bg:#12161F;--panel:#171C27;--line:#2A3142;--ink:#E8ECF4;--muted:#AEB7CA;--code:#C9D0DE;
--green-fill:#1A2B27;--green-ink:#9ED3BD;--amber-fill:#2E2A1E;--amber-ink:#E7C97F;--red-fill:#2F1E25;--red-ink:#F0A6B0;--slate-fill:#20263A}}}}
body{{--st-fill:var(--green-fill);--st:var(--green);--st-ink:var(--green-ink)}}body.st-warn{{--st-fill:var(--amber-fill);--st:var(--amber);--st-ink:var(--amber-ink)}}body.st-high{{--st-fill:var(--red-fill);--st:var(--red);--st-ink:var(--red-ink)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 ui-rounded,"SF Pro Rounded",ui-sans-serif,system-ui,sans-serif}}
main{{max-width:1240px;margin:0 auto;padding:28px 16px 48px}}
.head{{display:flex;align-items:center;gap:18px;padding:16px 20px;margin:0 0 18px;border-radius:14px;background:var(--st-fill)}}
.head .n{{font-size:44px;font-weight:700;line-height:1;color:var(--st-ink);font-variant-numeric:tabular-nums}}.head .n small{{font-size:16px;font-weight:400;color:var(--muted)}}
.head .g{{font-weight:700;color:var(--st-ink)}}.tank{{flex:1;max-width:520px;margin-left:auto}}
.tube{{position:relative;height:9px;border-radius:999px;background:var(--track);overflow:hidden}}
.water{{position:absolute;inset:0 auto 0 0;border-radius:999px;background:linear-gradient(90deg,#AB77FA,#82A8FB)}}body.st-high .water{{background:linear-gradient(90deg,#F47676,#F7AAB1)}}.tick{{position:absolute;top:0;bottom:0;width:2px;background:var(--st-fill)}}
.marks{{display:grid;grid-template-columns:repeat(4,1fr);text-align:center;color:var(--muted);font-size:12px;margin-top:4px}}
.graph{{border:1px solid var(--line);border-radius:12px;overflow:auto;background:var(--panel)}}
.graph svg{{display:block;max-width:100%;height:auto}}.graph .dk{{display:none}}
@media (prefers-color-scheme:dark){{.graph .lt{{display:none}}.graph .dk{{display:block}}}}
h2{{margin:34px 0 10px;font-size:18px}}
.wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--panel)}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}}
th{{color:var(--muted);font-weight:600;font-size:12.5px}}tr:last-child td{{border-bottom:0}}
.m{{color:var(--muted)}}.src{{font:12px ui-monospace,Menlo,monospace;color:var(--code)}}
.sev{{font-size:12px;padding:1px 8px;border-radius:999px;background:var(--slate-fill);color:var(--muted)}}
.sev-high .sev{{background:var(--red-fill);color:var(--red-ink)}}.sev-medium .sev{{background:var(--amber-fill);color:var(--amber-ink)}}
.sev-high td:first-child{{box-shadow:inset 3px 0 0 var(--red)}}.sev-medium td:first-child{{box-shadow:inset 3px 0 0 var(--amber)}}
.fix{{margin-top:6px;padding:6px 9px;border-radius:8px;background:var(--green-fill)}}.fix b{{color:var(--green-ink);margin-right:4px}}
.ans{{display:inline-block;padding:2px 10px;border-radius:8px;font-size:12.5px;font-weight:600;white-space:nowrap}}
.ans.open{{{_gel_css("open")}}}.ans.asks{{{_gel_css("asks")}}}
.foot{{margin-top:22px}}
</style></head><body class="st-{state}"><main>
<div class="head"><div class="n">{sc}<small> /100</small></div><div><div class="g">{grade(sc)}</div><div class="m">blast radius score</div></div>
<div class="tank" aria-label="Blast radius {sc} of 100"><div class="tube"><div class="water" style="width:{sc}%"></div><i class="tick" style="left:25%"></i><i class="tick" style="left:50%"></i><i class="tick" style="left:75%"></i></div>
<div class="marks"><span>low</span><span>moderate</span><span>high</span><span>critical</span></div></div></div>
<div class="graph"><div class="lt">{svg(scan, theme="silex")}</div><div class="dk">{svg(scan, theme="silex-dark")}</div></div>
<h2>Findings ({len(scan.findings)})</h2><div class="wrap"><table><tr><th>Severity</th><th>ID</th><th>Agent</th><th>Finding</th><th>Evidence</th></tr>{''.join(rows) or '<tr><td colspan=5 class=m>None</td></tr>'}</table></div>
<h2>Every grant, with its source ({len(scan.edges)})</h2><div class="wrap"><table><tr><th>Agent</th><th>Via</th><th>Access</th><th>Scope</th><th>Approval</th><th>Source</th></tr>{''.join(grants)}</table></div>
<p class="m foot">Files read: {e(', '.join(scan.files_read))}. Nothing was executed and nothing left this machine. Credential values are never read into this report.</p>
</main></body></html>"""


# ---------------- Mermaid ----------------
def mermaid(scan: Scan) -> str:
    def nid(*p):
        return "_".join("".join(ch if ch.isalnum() else "_" for ch in x) for x in p)

    out = ["flowchart LR"]
    for a in scan.agents:
        out.append(f'  {nid("a", a)}(["{a}"])')
    seen = set()
    for (ag, via, cap), es in _pairs(scan).items():
        v = nid("v", ag, via)
        if v not in seen:
            seen.add(v)
            out.append(f'  {v}["{"built-in tools" if via == "builtin" else via}"]')
            out.append(f"  {nid('a', ag)} --- {v}")
        cnode = nid("c", cap)
        if cnode not in seen:
            seen.add(cnode)
            out.append(f'  {cnode}["{CAPABILITIES[cap]}"]')
        arrow = "==>" if any(not x.gated for x in es) else "-.->"
        out.append(f"  {v} {arrow} {cnode}")
    out.append("  %% ==> no approval   -.-> asks first")
    return "\n".join(out)


def to_json(scan: Scan) -> str:
    return json.dumps(scan.to_dict(), indent=2)


def badge(scan: Scan) -> str:
    """Shields-style badge: 'agent blast radius | 79/100'."""
    sc = scan.score()
    col = "#e05d44" if sc >= 75 else "#fe7d37" if sc >= 50 else "#dfb317" if sc >= 25 else "#4c1"
    left, right = "agent blast radius", f"{sc}/100"
    lw, rw = 7 * len(left) + 10, 7 * len(right) + 12
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{lw+rw}" height="20" role="img" aria-label="{left}: {right}">'
            f'<rect width="{lw}" height="20" fill="#555"/><rect x="{lw}" width="{rw}" height="20" fill="{col}"/>'
            f'<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
            f'<text x="{lw/2}" y="14" text-anchor="middle">{left}</text><text x="{lw+rw/2}" y="14" text-anchor="middle">{right}</text></g></svg>')
