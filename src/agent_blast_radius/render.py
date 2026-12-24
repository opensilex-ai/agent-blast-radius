"""Renderers: terminal text, SVG graph, HTML report, Mermaid, JSON."""

from __future__ import annotations

import html
import json

from .model import CAPABILITIES, Scan, _factor, grade

RED, AMBER, GREY, INK, PAPER, MUTED = "#d6336c", "#f59f00", "#adb5bd", "#212529", "#ffffff", "#868e96"
SEV = {"high": RED, "medium": AMBER, "low": MUTED}

# Graph colours. "light" is the README picture; "dark" matches the Silex neon frog
# (dark pond, glowing tubes) and is what the HTML report uses.
THEMES = {
    "light": dict(paper=PAPER, ink=INK, muted=MUTED, red=RED, amber=AMBER, amber_text="#e67700", green="#2b8a3e", grey=GREY,
                  agent_fill=INK, agent_stroke=INK, agent_text="#fff", via_fill="#f1f3f5", via_stroke="#dee2e6",
                  open_fill="#fff0f3", limited_fill="#fff9db", asks_fill="#f8f9fa", asks_stroke="#ced4da", grid=None),
    "dark": dict(paper="#07110D", ink="#DDF3E8", muted="#7FA494", red="#FF4D5E", amber="#FFC53D", amber_text="#FFC53D", green="#46FFB0", grey="#3D5A4D",
                 agent_fill="#0B1914", agent_stroke="#46FFB0", agent_text="#E9FFF5", via_fill="#0F211A", via_stroke="#1A3529",
                 open_fill="#2A0E14", limited_fill="#2A2108", asks_fill="#0B1914", asks_stroke="#1A3529", grid="#46FFB0"),
}
SEV_DARK = {"high": "#FF4D5E", "medium": "#FFC53D", "low": "#7FA494"}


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
            pick = ungated or es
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
    score_col = RED if s["score"] >= 50 else AMBER if s["score"] >= 25 else P["green"]
    o += [f'<text x="40" y="58" font-size="30" font-weight="700" fill="{INK}">What your AI agents can reach</text>',
          (f'<text x="{W-88}" y="60" font-size="44" font-weight="800" fill="{score_col}" text-anchor="end" filter="url(#glow)" opacity="0.8">{s["score"]}</text>' if P["grid"] else ""),
          f'<text x="{W-88}" y="60" font-size="44" font-weight="800" fill="{score_col}" text-anchor="end">{s["score"]}</text>',
          f'<text x="{W-40}" y="60" font-size="20" fill="{MUTED}" text-anchor="end">/100</text>',
          f'<text x="{W-40}" y="86" font-size="13" fill="{MUTED}" text-anchor="end">blast radius score · {grade(s["score"])}</text>',
          f'<text x="40" y="96" font-size="19" fill="{INK}"><tspan font-weight="700" fill="{RED}">{s["capabilities_without_approval"]}</tspan> of {len(CAPABILITIES)} kinds of access without asking you · '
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
        style = (f'stroke="{RED}" stroke-width="2.2" stroke-opacity="0.75"' if st == "open"
                 else f'stroke="{AMBER}" stroke-width="2" stroke-opacity="0.8"' if st == "limited"
                 else f'stroke="{GREY}" stroke-width="1.5" stroke-dasharray="5 4"')
        o.append(f'<path d="M{x1},{y1} C{mx},{y1} {mx},{y2} {x2},{y2}" fill="none" {style}/>')
    # nodes
    for a in agents:
        y = ya[a]
        o.append(f'<rect x="{x_agent}" y="{y-18}" width="{wa}" height="36" rx="18" fill="{P["agent_fill"]}"' + (f' stroke="{P["agent_stroke"]}" stroke-width="1.6"' if P["grid"] else "") + '/>')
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
        fill = P["open_fill"] if ung else P["limited_fill"] if st == "limited" else P["asks_fill"]
        stroke = RED if ung else AMBER if st == "limited" else P["asks_stroke"]
        o.append(f'<rect x="{x_cap}" y="{y-15}" width="{wc}" height="30" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{1.6 if ung else 1}"/>')
        o.append(f'<text x="{x_cap+12}" y="{y+5}" font-size="14" font-weight="{600 if ung else 400}" fill="{INK}">{e(CAPABILITIES[cap])}</text>')
        o.append(f'<text x="{x_cap+wc+10}" y="{y+5}" font-size="12" fill="{RED if ung else P["amber_text"] if st == "limited" else MUTED}">{"no approval" if ung else "limited" if st == "limited" else "asks first"}</text>')
    if highs:
        y0 = top + n * row + 40
        o.append(f'<text x="40" y="{y0}" font-size="15" font-weight="700" fill="{RED}">Top risks</text>')
        for i, f in enumerate(highs):
            o.append(f'<text x="40" y="{y0 + 26 * (i + 1)}" font-size="14" fill="{INK}"><tspan font-weight="600">{e(f.agent)}</tspan> · {e(f.title)} <tspan fill="{MUTED}" font-size="12">{e(f.id)} · {e(str(f.evidence[0]) if f.evidence else "")}</tspan></text>')
    o.append(f'<line x1="40" x2="70" y1="{H-30}" y2="{H-30}" stroke="{RED}" stroke-width="2.2"/><text x="78" y="{H-25}" font-size="12" fill="{MUTED}">used without asking</text>')
    o.append(f'<line x1="220" x2="250" y1="{H-30}" y2="{H-30}" stroke="{GREY}" stroke-width="1.5" stroke-dasharray="5 4"/><text x="258" y="{H-25}" font-size="12" fill="{MUTED}">asks you first</text>')
    o.append(f'<line x1="380" x2="410" y1="{H-30}" y2="{H-30}" stroke="{AMBER}" stroke-width="2"/><text x="418" y="{H-25}" font-size="12" fill="{MUTED}">pre-approved, limited scope</text>')
    o.append(f'<text x="{W-40}" y="{H-25}" font-size="12" fill="{MUTED}" text-anchor="end">github.com/opensilex-ai/agent-blast-radius</text>')
    o.append("</svg>")
    return "\n".join(x for x in o if x)


# ---------------- HTML ----------------
def html_report(scan: Scan) -> str:
    """The full report, styled like the Silex neon frog: a dark pond, glowing state colours."""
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
        grants.append(f'<tr><td>{e(g.agent)}</td><td>{e(g.via)}</td><td>{e(g.capability)}</td><td>{e(g.detail)}</td>'
                      f'<td>{"<span class=m>asks first</span>" if g.gated else "<b class=open>no approval</b>"}</td>'
                      f'<td class="src">{e(str(g.source))}{" (inferred)" if g.confidence == "inferred" else ""}</td></tr>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>agent-blast-radius report</title>
<style>
:root{{color-scheme:dark;--bg:#07110D;--panel:#0B1914;--line:#1A3529;--ink:#DDF3E8;--muted:#7FA494;--code:#B9D9CA;--green:#46FFB0;--amber:#FFC53D;--red:#FF4D5E;--tube:var(--green);--glow:#2BFF9C}}
body.st-warn{{--tube:var(--amber);--glow:#FFB020}}body.st-high{{--tube:var(--red);--glow:#FF2A3D}}
*{{box-sizing:border-box}}
body{{margin:0;background:linear-gradient(rgba(70,255,176,.04) 1px,transparent 1px) 0 0/28px 28px,linear-gradient(90deg,rgba(70,255,176,.04) 1px,transparent 1px) 0 0/28px 28px,var(--bg);color:var(--ink);font:14px/1.55 ui-rounded,"SF Pro Rounded",ui-sans-serif,system-ui,sans-serif}}
main{{max-width:1240px;margin:0 auto;padding:28px 16px 48px}}
.tank{{margin:0 0 22px}}.tube{{position:relative;height:14px;border:1.5px solid var(--tube);border-radius:999px;overflow:hidden;box-shadow:0 0 10px color-mix(in srgb,var(--glow) 45%,transparent),inset 0 0 6px color-mix(in srgb,var(--glow) 25%,transparent)}}
.water{{position:absolute;inset:0 auto 0 0;background:color-mix(in srgb,var(--glow) 45%,transparent);border-right:1.5px solid #fff}}
.tick{{position:absolute;top:0;bottom:0;width:1px;background:color-mix(in srgb,var(--tube) 35%,transparent)}}
.marks{{display:grid;grid-template-columns:repeat(4,1fr);text-align:center;color:var(--muted);font-size:12px;margin-top:4px}}
.graph{{border:1px solid color-mix(in srgb,var(--tube) 35%,var(--line));border-radius:12px;overflow:auto;box-shadow:0 0 24px color-mix(in srgb,var(--glow) 12%,transparent)}}
.graph svg{{display:block;max-width:100%;height:auto}}
h2{{margin:34px 0 10px;font-size:18px}}
.wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--panel)}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}}
th{{color:var(--muted);font-weight:600;font-size:12.5px}}tr:last-child td{{border-bottom:0}}
.m{{color:var(--muted)}}.src{{font:12px ui-monospace,Menlo,monospace;color:var(--code)}}
.sev{{text-transform:none}}.sev-high .sev,.open{{color:var(--red)}}.sev-medium .sev{{color:var(--amber)}}.sev-low .sev{{color:var(--muted)}}
.sev-high td:first-child{{box-shadow:inset 3px 0 0 var(--red)}}.sev-medium td:first-child{{box-shadow:inset 3px 0 0 var(--amber)}}
.fix{{margin-top:6px;padding:6px 9px;border:1px solid rgba(70,255,176,.4);border-radius:8px;background:rgba(70,255,176,.06)}}.fix b{{color:var(--green);margin-right:4px}}
.foot{{margin-top:22px}}
</style></head><body class="st-{state}"><main>
<div class="tank" aria-label="Blast radius {sc} of 100"><div class="tube"><div class="water" style="width:{sc}%"></div><i class="tick" style="left:25%"></i><i class="tick" style="left:50%"></i><i class="tick" style="left:75%"></i></div>
<div class="marks"><span>low</span><span>moderate</span><span>high</span><span>critical</span></div></div>
<div class="graph">{svg(scan, theme="dark")}</div>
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
