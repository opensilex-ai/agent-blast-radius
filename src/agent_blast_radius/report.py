"""SARIF 2.1.0 (GitHub code scanning), Markdown (PR comments) and diffs between two scans."""

from __future__ import annotations

import json

from . import __version__
from .model import CAPABILITIES, Scan, grade

REPO = "https://github.com/opensilex-ai/agent-blast-radius"
RULES = {
    "ABR001": ("LethalTrifecta", "Untrusted input, private data and a way out are all reachable without approval", "high"),
    "ABR002": ("ApprovalsOff", "The agent can run any shell command without asking", "high"),
    "ABR003": ("PlaintextCredential", "Credential stored in plain text in an agent config file", "high"),
    "ABR004": ("MoneyMovement", "A payments tool is connected", "high"),
    "ABR005": ("UnattendedCloud", "Cloud access is reachable from an unattended shell", "medium"),
    "ABR006": ("PlainHttpMcp", "A remote MCP server is reached over plain HTTP", "medium"),
    "ABR007": ("UnpinnedMcpPackage", "An MCP server runs whatever version was published last", "low"),
    "ABR008": ("UnknownMcpServer", "An MCP server is not in the catalog", "low"),
    "ABR009": ("ReadableCredentials", "Credential files are readable without approval", "medium"),
    "ABR010": ("HookRunsCommand", "A hook runs a command automatically on agent events", "medium"),
    "ABR011": ("AutoEnabledProjectMcp", "MCP servers from any project's .mcp.json start without asking", "medium"),
    "ABR012": ("LookalikePackage", "An MCP package name looks like a well-known one", "high"),
    "ABR013": ("DeprecatedSse", "An MCP server uses the deprecated SSE transport", "low"),
    "ABR014": ("AutoModeLoosened", "Auto mode's built-in blocks are overridden by autoMode.allow", "medium"),
}
LEVEL = {"high": "error", "medium": "warning", "low": "note"}
SEC_SEVERITY = {"high": "8.0", "medium": "5.0", "low": "2.0"}


def sarif(scan: Scan) -> str:
    rules = [{
        "id": rid,
        "name": name,
        "shortDescription": {"text": text},
        "fullDescription": {"text": text},
        "helpUri": f"{REPO}/blob/main/docs/findings.md#{rid.lower()}",
        "defaultConfiguration": {"level": LEVEL[sev]},
        "properties": {"tags": ["security", "ai-agents"], "security-severity": SEC_SEVERITY[sev]},
    } for rid, (name, text, sev) in RULES.items()]
    results = []
    for f in scan.findings:
        locs = []
        for ev in f.evidence:
            if ev.file.startswith("./"):
                locs.append({
                    "physicalLocation": {"artifactLocation": {"uri": ev.file[2:], "uriBaseId": "%SRCROOT%"}},
                    "logicalLocations": [{"fullyQualifiedName": ev.key}],
                })
        if not locs:
            # GitHub code scanning needs a file in the repository. When the evidence lives outside it
            # (~/.claude.json, a documented default), point at the first project config the scan read.
            logical = [{"fullyQualifiedName": f"{ev.file} :: {ev.key}"} for ev in f.evidence]
            anchor = next((p[2:] for p in scan.files_read if p.startswith("./")), None)
            loc = {"logicalLocations": logical}
            if anchor:
                loc["physicalLocation"] = {"artifactLocation": {"uri": anchor, "uriBaseId": "%SRCROOT%"}}
            locs = [loc]
        r = {
            "ruleId": f.id,
            "level": LEVEL[f.severity],
            "message": {"text": f"[{f.agent}] {f.title}. {f.why}" + (f" Fix: {f.fix}" if f.fix else "")},
            "locations": locs,
            "partialFingerprints": {"abrFingerprint/v1": f.fingerprint},
            "properties": {"agent": f.agent, "severity": f.severity, "evidence": [str(e) for e in f.evidence]},
        }
        if f.suppressed:
            r["suppressions"] = [{"kind": "external", "justification": "in baseline"}]
        results.append(r)
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "agent-blast-radius", "version": __version__, "informationUri": REPO, "rules": rules}},
            "results": results,
            "properties": {"score": scan.score(), "summary": scan.summary()},
        }],
    }
    return json.dumps(doc, indent=2)


def _state(edges) -> str:
    from .render import _state as st

    return {"open": "**no approval**", "limited": "limited", "asks": "asks first"}[st(edges)]


def markdown(scan: Scan) -> str:
    s = scan.summary()
    out = ["## agent-blast-radius", "",
           f"**Blast radius score: {s['score']}/100 ({grade(s['score'])})** · "
           f"{s['capabilities_reached']} of {len(CAPABILITIES)} kinds of access reachable, "
           f"{s['capabilities_without_approval']} without approval · {s['agents']} agent(s), {s['mcp_servers']} MCP server(s)", ""]
    if scan.agents:
        out += ["| Agent | Access | Approval | Via |", "|---|---|---|---|"]
        for a in scan.agents:
            for cap, es in scan.reach(a).items():
                vias = ", ".join(dict.fromkeys("built-in" if e.via == "builtin" else e.via for e in es))
                out.append(f"| {a} | {CAPABILITIES[cap]} | {_state(es)} | {vias} |")
        out.append("")
    active = [f for f in scan.findings if not f.suppressed]
    if active:
        out += [f"### Findings ({len(active)})", "", "| | ID | Agent | Finding | Evidence |", "|---|---|---|---|---|"]
        icon = {"high": "🔴", "medium": "🟠", "low": "⚪"}
        for f in active:
            ev = "<br>".join(f"`{e}`" for e in f.evidence[:3])
            out.append(f"| {icon[f.severity]} | [{f.id}]({REPO}/blob/main/docs/findings.md#{f.id.lower()}) | {f.agent} | {f.title}. Fix: {f.fix} | {ev} |")
        out.append("")
    else:
        out += ["No findings.", ""]
    if s.get("suppressed"):
        out += [f"{s['suppressed']} known finding(s) hidden by the baseline.", ""]
    return "\n".join(out)


# ---------------- diff ----------------
def _grants(d: dict) -> dict[tuple, dict]:
    return {(e["agent"], e["via"], e["capability"], e["detail"], e["gated"]): e for e in d.get("edges", [])}


def diff(old: dict, new: dict) -> dict:
    og, ng = _grants(old), _grants(new)
    from .analyze import fingerprint_dict

    of = {fingerprint_dict(f): f for f in old.get("findings", [])}
    nf = {fingerprint_dict(f): f for f in new.get("findings", [])}
    return {
        "score": [old.get("summary", {}).get("score"), new.get("summary", {}).get("score")],
        "grants_added": [ng[k] for k in ng if k not in og],
        "grants_removed": [og[k] for k in og if k not in ng],
        "findings_new": [nf[k] for k in nf if k not in of],
        "findings_fixed": [of[k] for k in of if k not in nf],
    }


def diff_text(d: dict, md: bool = False) -> str:
    a, b = d["score"]
    delta = (b or 0) - (a or 0)
    head = f"Blast radius score: {a} → {b} ({'+' if delta > 0 else ''}{delta})"
    lines = [("## agent-blast-radius diff\n\n**" + head + "**") if md else head, ""]

    def g(e):
        state = "asks first" if e["gated"] else "no approval"
        return f"{e['agent']} · {CAPABILITIES.get(e['capability'], e['capability'])} via {'built-in' if e['via'] == 'builtin' else e['via']} ({state}): {e['detail']}"

    for title, items, fmt, mark in (
        ("New grants", d["grants_added"], g, "+"),
        ("Removed grants", d["grants_removed"], g, "-"),
        ("New findings", d["findings_new"], lambda f: f"{f['severity'].upper()} {f['id']} [{f['agent']}] {f['title']}", "+"),
        ("Fixed findings", d["findings_fixed"], lambda f: f"{f['id']} [{f['agent']}] {f['title']}", "-"),
    ):
        if not items:
            continue
        lines.append(f"### {title} ({len(items)})" if md else f"{title} ({len(items)})")
        lines += [f"- {fmt(x)}" if md else f"  {mark} {fmt(x)}" for x in items]
        lines.append("")
    if not any(d[k] for k in ("grants_added", "grants_removed", "findings_new", "findings_fixed")):
        lines.append("No change in reach.")
    return "\n".join(lines)
