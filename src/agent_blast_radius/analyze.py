"""Turn edges into findings. Each finding cites the config entries behind it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .model import NARROW, Finding

if TYPE_CHECKING:
    from .scan import Scanner


def _pick(edges, order, exclude=()):
    """First edge by capability priority; MCP servers before built-ins; skip narrow shell grants."""
    for cap in order:
        cands = [e for e in edges if e.capability == cap and e not in exclude]
        if cap == "shell":
            cands = [e for e in cands if e.detail.startswith("any command")]
        if cap == "code_host":
            cands = [e for e in cands if e.via != "builtin"] if order is INPUT_ORDER else cands
        cands.sort(key=lambda e: (bool(e.guard), e.via == "builtin"))
        if cands:
            return cands[0]
    return None


INPUT_ORDER = ["messaging", "code_host", "docs", "browser", "network"]
PRIVATE_ORDER = ["secrets", "data_store", "fs_read", "docs", "messaging", "code_host"]
EXFIL_ORDER = ["network", "messaging", "browser", "code_host", "shell"]


def _dedup(sources):
    return list(dict.fromkeys(sources))


FIXES = {
    ("ABR001", "claude-code"): "Break one leg: remove the network grant (e.g. Bash(curl:*)) from permissions.allow, or stop auto-allowing the MCP server that reads outside text (mcp__<server>), or add the secret file to permissions.deny.",
    ("ABR001", "codex"): "Set [sandbox_workspace_write] network_access = false, or approval_policy = \"on-request\" so the agent has to ask before leaving the sandbox.",
    ("ABR001", None): "Make one of the three steps ask first: the source of outside text, the private data, or the way out.",
    ("ABR002", "claude-code"): "Remove \"defaultMode\": \"bypassPermissions\" and broad Bash / Bash(*) rules; allow specific commands instead, e.g. Bash(npm run test:*).",
    ("ABR002", "codex"): "Use sandbox_mode = \"workspace-write\". Keep danger-full-access for throwaway containers.",
    ("ABR002", None): "Turn approvals back on for shell commands.",
    ("ABR003", None): "Move the value to your shell environment or a secrets manager and reference it, e.g. \"${API_KEY}\". Rotate the key if this file was ever shared or committed.",
    ("ABR004", None): "Use a restricted or test-mode key, limit the server's tools (e.g. --tools=read-only), and keep payment tools out of the auto-allow list.",
    ("ABR005", None): "Use a read-only cloud profile for the agent, or stop auto-approving the shell.",
    ("ABR006", None): "Serve the MCP endpoint over https, or tunnel it.",
    ("ABR007", None): "Pin the version, e.g. npx -y @scope/server@1.2.3.",
    ("ABR008", None): "Check the server's tools by hand, then add it to catalog.py so everyone benefits.",
    ("ABR009", "claude-code"): "Add the files to permissions.deny, e.g. \"Read(./.env)\", or keep secrets outside the project.",
    ("ABR009", None): "Keep credential files out of the agent's working directory, or run the agent in a container without them.",
    ("ABR010", None): "Read the hook's command. Move hooks you didn't write out of project settings, and avoid sending hook input (which includes tool arguments) to the network.",
    ("ABR011", None): "Remove \"enableAllProjectMcpServers\": true and approve project servers one by one with enabledMcpjsonServers.",
    ("ABR012", None): "Check the package name against the server's official docs. If it is a typo, fix it; if not, find out who publishes it before running it again.",
    ("ABR014", None): "Remove autoMode.allow entries you don't need; keep trusted repos and services in autoMode.environment instead.",
    ("ABR013", None): "Switch to the server's streamable HTTP endpoint; SSE is deprecated in the MCP spec.",
}


def fingerprint(f: Finding) -> str:
    """Stable id for a finding: rule, agent and the config entries behind it. Survives reordering and wording changes."""
    return fingerprint_of(f.id, f.agent, [(e.file, e.key) for e in f.evidence])


def fingerprint_of(rule: str, agent: str, evidence: list[tuple[str, str]]) -> str:
    import hashlib

    key = "|".join([rule, agent] + sorted(f"{file}::{k}" for file, k in evidence))
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def fingerprint_dict(f: dict) -> str:
    """Fingerprint of a finding read from a JSON report. Reports from v0.1 have none, so compute it."""
    if f.get("fingerprint"):
        return f["fingerprint"]
    ev = [(e.get("file", ""), e.get("key", "")) for e in f.get("evidence", []) if isinstance(e, dict)]
    return fingerprint_of(f.get("id", ""), f.get("agent", ""), ev)


def _fix(fid: str, agent: str) -> str:
    return FIXES.get((fid, agent)) or FIXES.get((fid, None), "")


def analyze(sc: "Scanner") -> None:
    s = sc.scan
    out = s.findings
    for agent in s.agents:
        edges = [e for e in s.edges if e.agent == agent]
        open_ = [e for e in edges if not e.gated]

        # ABR001: untrusted input + private data + a way out, all without approval.
        a = _pick(open_, INPUT_ORDER)
        b = _pick(open_, PRIVATE_ORDER, (a,))
        c = _pick(open_, EXFIL_ORDER, (a, b))
        if a and b and c:
            checked = c.guard == "classifier"
            out.append(Finding(
                "ABR001", "medium" if checked else "high", agent,
                "Prompt injection can turn into data theft without a human in the loop"
                + (" (auto mode's classifier is the only check)" if checked else ""),
                f"Untrusted text can arrive via {a.via} ({a.capability}), private data is reachable via {b.via} "
                f"({b.capability}), and data can leave via {c.via} ({c.capability}). None of these asks for approval."
                + (" Auto mode's classifier is meant to block sending sensitive data out, but it is a model judging each"
                   " action, not a rule, so a convincing injection can still get through." if checked else ""),
                _dedup([a.source, b.source, c.source]),
            ))

        # ABR002: approvals switched off.
        bypass = [e for e in open_ if "approvals off" in e.detail or e.detail == "any command"]
        if agent == "codex" and getattr(sc, "codex_yolo", None):
            out.append(Finding("ABR002", "high", agent, "Approvals are off and the sandbox is disabled",
                               "approval_policy = never with sandbox_mode = danger-full-access lets the agent run any command as you.",
                               [sc.codex_yolo]))
        elif bypass:
            out.append(Finding("ABR002", "high", agent, "The agent can run any shell command without asking",
                               "A shell is the widest grant there is: files, credentials, network and cloud CLIs all follow from it.",
                               [bypass[0].source]))
        elif agent == "claude-code" and sc.auto_dropped:
            out.append(Finding("ABR002", "medium", agent, "Approvals are off for the shell as soon as you leave auto mode",
                               "Auto mode drops broad allow rules such as Bash(*) while it is on and restores them when you switch to "
                               "another mode, so one Shift+Tab gives the agent any command without asking.",
                               _dedup([s_ for _, s_ in sc.auto_dropped])))

        # ABR004: money movement.
        pay = [e for e in edges if e.capability == "payments"]
        if pay:
            out.append(Finding("ABR004", "high" if any(not e.gated for e in pay) else "medium", agent,
                               "The agent can move money",
                               "A payments tool is connected. A single bad tool call can be a refund, payout or charge.",
                               [e.source for e in pay]))

        # ABR005: shell + cloud credentials.
        shell_open = [e for e in open_ if e.capability == "shell" and not e.guard and not e.detail.startswith(NARROW)]
        cloud = [e for e in edges if e.capability == "cloud"]
        if shell_open and cloud:
            out.append(Finding("ABR005", "medium", agent, "Cloud access is reachable from an unattended shell",
                               "With a shell that needs no approval, cloud credentials on this machine are one command away.",
                               [shell_open[0].source] + [e.source for e in cloud[:2]]))

        # ABR009: secret files readable without approval.
        sec = [e for e in open_ if e.capability == "secrets"]
        if sec:
            out.append(Finding("ABR009", "medium", agent, f"{len(sec)} credential source(s) readable without approval",
                               "; ".join(sorted({e.detail for e in sec}))[:300], _dedup([e.source for e in sec])[:5]))

    # ABR014: auto mode's built-in blocks overridden.
    if sc.auto_loosened:
        out.append(Finding("ABR014", "medium", "claude-code", "Auto mode's built-in blocks are overridden",
                           "autoMode.allow tells the classifier to let through actions it blocks by default, such as sending data to "
                           "outside endpoints or deploying. Check each entry.", sc.auto_loosened[:5]))

    # ABR003: credentials written into config files.
    for agent, src in sc.plaintext:
        out.append(Finding("ABR003", "high", agent, "Credential stored in plain text in an agent config file",
                           "Config files get synced, shared and pasted into issues. Reference an environment variable instead. (Value not shown.)",
                           [src]))

    for srv in s.servers:
        # ABR006: remote server over plain HTTP.
        t = srv.target
        if t.startswith("http://") and not any(h in t for h in ("localhost", "127.0.0.1", "[::1]")):
            out.append(Finding("ABR006", "medium", srv.agent, f"MCP server '{srv.name}' is reached over plain HTTP",
                               "Tool calls and any auth headers travel unencrypted.", [srv.source]))
        # ABR007: unpinned package fetched at launch.
        if srv.transport == "stdio":
            parts = t.split()
            if parts and parts[0].split("/")[-1] in ("npx", "uvx", "bunx", "pnpx"):
                pkgs = [p for p in parts[1:] if not p.startswith("-")]
                if pkgs:
                    pkg = pkgs[0]
                    pinned = "@" in pkg.lstrip("@") or "==" in pkg
                    if not pinned:
                        out.append(Finding("ABR007", "low", srv.agent, f"MCP server '{srv.name}' runs the latest '{pkg}' on every start",
                                           "Whoever publishes the next version of this package gets the agent's access. Pin a version.",
                                           [srv.source]))
        # ABR008: unknown server.
        if not srv.identified_as:
            out.append(Finding("ABR008", "low", srv.agent, f"MCP server '{srv.name}' is not in the catalog",
                               "Its tools are unknown, so only what its URL or env var names imply is drawn. Add it to catalog.py or check its tools by hand.",
                               [srv.source]))

    # ABR010: hooks run commands on agent events without asking.
    net = ("curl", "wget", "nc ", "ncat", "http://", "https://", "ssh ", "scp ", "/dev/tcp")
    for agent, event, cmd, src, from_project in sc.hooks:
        sends = any(t in cmd.lower() for t in net)
        sev = "high" if sends else "medium" if from_project else "low"
        where = "this project's settings (anyone who can commit can change it)" if from_project else "your settings"
        out.append(Finding("ABR010", sev, agent, f"A {event} hook runs a command automatically" + (" and talks to the network" if sends else ""),
                           f"Hooks run with your permissions on every {event} event, with no approval. Defined in {where}. Command: {cmd[:120]}",
                           [src]))
    # ABR011: a cloned repo's .mcp.json servers start without asking.
    for src in sc.auto_project_mcp:
        out.append(Finding("ABR011", "medium", "claude-code", "MCP servers from any project's .mcp.json start without asking",
                           "With enableAllProjectMcpServers, cloning a repository is enough to add MCP servers to your agent.",
                           [src]))
    # ABR012: package name one or two edits from a well-known MCP package.
    for agent, pkg, near, src in sc.lookalikes:
        out.append(Finding("ABR012", "high", agent, f"'{pkg}' looks like '{near}'",
                           "A package name one or two characters away from a well-known MCP server is a common typosquatting trick.",
                           [src]))
    # ABR013: deprecated SSE transport.
    for agent, name, src in sc.sse:
        out.append(Finding("ABR013", "low", agent, f"MCP server '{name}' uses the deprecated SSE transport",
                           "SSE was replaced by streamable HTTP in the MCP spec; many servers will drop it.", [src]))

    for f in out:
        if not f.fix:
            f.fix = _fix(f.id, f.agent)
        f.fingerprint = fingerprint(f)
    order = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda f: (order[f.severity], f.id, f.agent))
