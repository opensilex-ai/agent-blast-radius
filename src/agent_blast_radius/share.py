"""--share: make output safe to post.

Keeps the shape (score, kinds of access, approval, findings, which config file) and drops everything a
person typed. It works by keeping what is known to be safe, not by searching for what is not: text
this module does not recognise is replaced, so a new kind of detail is hidden until it is added here.
"""

from __future__ import annotations

import copy
import re

from .analyze import fingerprint
from .catalog import CATALOG, KNOWN_PACKAGES
from .model import CAPABILITIES, Edge, Finding, Scan, Source
from .report import RULES
from .scan import HOME_SECRETS, SECRET_FILES

NOTES = {note for _id, _pats, _caps, note in CATALOG}
CONFIG_FILES = [
    ".claude.json", ".claude/settings.json", ".claude/settings.local.json", ".mcp.json", ".codex/config.toml", ".cursor/mcp.json",
    ".codeium/windsurf/mcp_config.json", "claude_desktop_config.json", ".gemini/settings.json", ".vscode/mcp.json", "mcp.json",
    "cline_mcp_settings.json", "mcp_settings.json", ".roo/mcp.json", ".aws/amazonq/mcp.json", ".amazonq/mcp.json",
    ".config/zed/settings.json", ".zed/settings.json", ".config/opencode/opencode.json", "opencode.json", *SECRET_FILES,
]
TOOLS = {"Bash", "Read", "Edit", "Write", "MultiEdit", "NotebookEdit", "WebFetch", "WebSearch", "Glob", "Grep"}
# Command words that say what a rule allows and nothing about who wrote it.
WORDS = {
    "git": "add commit push pull fetch status diff log checkout switch branch merge rebase stash show tag",
    "gh": "pr issue repo api run release view list create comment", "npm": "run test install ci start build lint", "pnpm": "run test install build lint",
    "yarn": "run test install build lint", "bun": "run test install build", "npx": "", "uv": "run sync pip", "uvx": "", "pip": "install", "python": "",
    "python3": "", "pytest": "", "node": "", "make": "test build lint", "cargo": "test build run check clippy", "go": "test build run vet",
    "docker": "ps logs build run compose", "kubectl": "get describe logs apply delete", "terraform": "plan apply init", "aws": "", "gcloud": "", "az": "",
    "curl": "", "wget": "", "ssh": "", "scp": "", "nc": "", "ls": "", "cat": "", "rg": "", "grep": "", "find": "", "sed": "", "jq": "", "echo": "", "rm": "", "mkdir": "",
}
PLAIN = {  # details that scan.py writes with nothing from the config in them
    "read: working directory", "write: working directory", "write: working directory (mode acceptEdits)", "write: working directory (mode bypassPermissions)",
    "any command", "any command (approvals off)", "asks before each command", "anything the user can write (via shell)", "anything the user can write",
    "curl/wget via shell", "WebFetch any URL (approvals off)", "WebFetch asks per domain", "any credential your user account can read (via shell)",
    "any cloud CLI you are logged in to (via shell)", "git/gh with your credentials (via shell)", "entire disk (the sandbox restricts writes, not reads)",
    "any command, no sandbox", "commands inside the sandbox", "write: workspace", "read-only sandbox", "outbound network from shell", "read: workspace",
    "terminal (auto-run setting not stored in a file; assumed off)",
    *(f"{n} in {where}" for n in SECRET_FILES for where in ("working directory", "workspace")),
    *(f"~/{n} (readable {how})" for n in HOME_SECRETS for how in ("via shell", "in sandbox")),
}


def _rule(rule: str) -> str:
    """An approval rule without its hosts, paths and arguments: Bash(ssh deploy@host:*) -> Bash(ssh ...)."""
    if rule in TOOLS:
        return rule
    m = re.fullmatch(r"(\w+)\((.*)\)", rule, re.S)
    if not m or m[1] not in TOOLS:
        return "<rule>"
    tool, inner = m[1], m[2]
    if tool == "WebFetch":
        return "WebFetch(domain:<host>)" if inner.startswith("domain:") else "WebFetch(<url>)"
    if tool != "Bash":
        return f"{tool}(<path>)"
    if inner in ("*", ":*"):
        return rule
    words = re.sub(r"(:\*|\s*\*)$", "", inner).split()
    if not words or words[0] not in WORDS:
        return "Bash(<command>)"
    keep = [words[0]]
    for w in words[1:]:
        if w not in WORDS[words[0]].split():
            break
        keep.append(w)
    return rule if keep == words else f"Bash({' '.join(keep)} ...)"


def _detail(e: Edge) -> str:
    d = e.detail
    if d in PLAIN or d in NOTES:
        return d
    if m := re.fullmatch(r"pre-approved: (.*)", d, re.S):
        return f"pre-approved: {_rule(m[1])}"
    if m := re.fullmatch(r"pre-approved in /(?:.*?): (\w+(?:\(.*\))?)", d, re.S):
        return f"pre-approved in /<name>: {_rule(m[1])}"
    if m := re.fullmatch(r"any URL via (\w+(?:\(.*\))?) in /.*", d, re.S):
        return f"any URL via {_rule(m[1])} in /<name>"
    if m := re.fullmatch(r"any URL via (.*)", d, re.S):
        return f"any URL via {_rule(m[1])}"
    if m := re.fullmatch(r"(any command|curl/wget) while /.* runs", d, re.S):
        return f"{m[1]} while /<name> runs"
    if m := re.fullmatch(r"WebFetch: (.*)", d, re.S):
        return f"WebFetch: {_rule(m[1])}"
    if m := re.fullmatch(r"write: ((?:Edit|Write)(?:\(.*\))?)", d, re.S):
        return f"write: {_rule(m[1])}"
    for start, text in (("read: working directory + ", "read: working directory and other folders"), ("read: ", "read: another folder"),
                        ("home directory readable via ", "home directory readable"), ("write: workspace, ", "write: workspace and other folders"),
                        ("read/write: ", "read/write: listed folders"), ("inferred from env ", "inferred from an env name"),
                        ("remote server ", "remote server")):
        if d.startswith(start):
            return text
    return CAPABILITIES[e.capability]


def _file(f: str) -> str:
    if f.startswith("("):
        return f
    home = "~/" if f.startswith("~/") else "./" if f.startswith("./") else ""
    rest = f[len(home):]
    if m := re.search(r"(?:^|/)\.claude/(commands/.*\.md|skills/[^/]*/SKILL\.md)$", rest):
        tail = ".claude/commands/<name>.md" if m[1].startswith("commands/") else ".claude/skills/<name>/SKILL.md"
        return (home if m.start() == 0 and home else "<path>/") + tail
    for tail in sorted(CONFIG_FILES, key=len, reverse=True):
        if rest == tail and home:
            return home + tail
        if rest.endswith("/" + tail):
            return "<path>/" + tail
    return "<path>"


def anonymize(scan: Scan) -> Scan:
    s = copy.deepcopy(scan)
    # A server is called what the catalog calls it, or server-1, server-2, ...
    labels: dict[tuple[str, str | None], str] = {}
    used: dict[str, int] = {}
    keys: dict[tuple[str, str, str], tuple[str, str]] = {}  # (agent, file, config key) -> (label, safe key)
    via: dict[tuple[str, str], str] = {}
    for srv in s.servers:
        who = (srv.name, srv.identified_as)
        if who not in labels:
            base = srv.identified_as or "server"
            used[base] = used.get(base, 0) + 1
            labels[who] = f"server-{used[base]}" if not srv.identified_as else base if used[base] == 1 else f"{base}-{used[base]}"
        label = labels[who]
        via[srv.agent, srv.name] = label
        where = srv.source.key[: -len(srv.name) - 1]
        where = re.sub(r'^projects\[".*"\]', 'projects["<project>"]', where, flags=re.S)
        keys[srv.agent, srv.source.file, srv.source.key] = (label, f"{where}.{label}")

    def src(agent: str, x: Source) -> Source:
        key = x.key
        for (a, f, k), (_label, safe) in sorted(keys.items(), key=lambda kv: -len(kv[0][2])):
            if a == agent and f == x.file and (key == k or key.startswith(k + ".")):
                part = key[len(k) + 1:].split(".", 1)[0]
                key = safe + (f".{part}.<name>" if part in ("env", "headers") else f".{part}" if part in ("url", "args") else "")
                break
        else:
            if key.startswith("hooks.") and not re.fullmatch(r"hooks\.[A-Za-z]{1,30}\[\d+\]\.hooks\[\d+\]\.command", key):
                key = "hooks"
        return Source(_file(x.file), key)

    def text(f: Finding) -> tuple[str, str]:
        name = next((lab for (a, fl, k), (lab, _s) in keys.items() if f.evidence and (a, fl, k) == (f.agent, f.evidence[0].file, f.evidence[0].key)), "<name>")
        if f.id in ("ABR002", "ABR003", "ABR004", "ABR005", "ABR011"):  # nothing from the config in these
            return f.title, f.why
        if f.id == "ABR001":
            why = f.why
            for (agent, raw), label in sorted(via.items(), key=lambda kv: -len(kv[0][1])):
                if agent == f.agent:
                    why = why.replace(f"via {raw} (", f"via {label} (")
            return f.title, why
        if f.id == "ABR009":
            return f.title, "; ".join(sorted({_detail(e) for e in scan.edges if e.agent == f.agent and e.capability == "secrets" and not e.gated}))[:300]
        if f.id == "ABR006":
            return f"MCP server '{name}' is reached over plain HTTP", f.why
        if f.id == "ABR007":
            pkg = next((p for p in KNOWN_PACKAGES if f"'{p}'" in f.title), "")
            return f"MCP server '{name}' runs the latest " + (f"'{pkg}'" if pkg else "package") + " on every start", f.why
        if f.id == "ABR008":
            return f"MCP server '{name}' is not in the catalog", f.why
        if f.id == "ABR010":
            return re.sub(r"^A .* hook runs", "A hook runs", f.title, flags=re.S), "Hooks run with your permissions, with no approval."
        if f.id == "ABR012":
            near = next((p for p in KNOWN_PACKAGES if f.title.endswith(f"looks like '{p}'")), "")
            return "A package name looks like " + (f"'{near}'" if near else "a well-known one"), f.why
        if f.id == "ABR013":
            return f"MCP server '{name}' uses the deprecated SSE transport", f.why
        return RULES[f.id][1] if f.id in RULES else "Finding", ""

    for f in s.findings:
        f.title, f.why = text(f)
        f.evidence = [src(f.agent, x) for x in f.evidence]
        f.fingerprint = fingerprint(f)  # the old one could confirm a guessed name
    for e in s.edges:
        e.detail = _detail(e)
        e.source = src(e.agent, e.source)
        e.via = via.get((e.agent, e.via), "builtin" if e.via == "builtin" else "<name>")
    for srv in s.servers:
        srv.source = src(srv.agent, srv.source)
        srv.name = via[srv.agent, srv.name]
        srv.target = srv.identified_as or "<custom>"
        srv.env_names = ["<name>"] * len(srv.env_names)
        if srv.transport not in ("stdio", "http", "sse", "streamable-http"):
            srv.transport = "other"
    s.root = "<project>"
    s.files_read = list(dict.fromkeys(_file(x) for x in s.files_read))
    s.warnings = [w if w.startswith("cursor: ") else re.sub(r"^could not parse (.*): (\w+)$", lambda m: f"could not parse {_file(m[1])}: {m[2]}", w, flags=re.S)
                  if w.startswith("could not parse ") else "a note was hidden" for w in s.warnings]
    return s
