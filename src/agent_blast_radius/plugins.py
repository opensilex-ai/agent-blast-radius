"""Check a Claude Code plugin before you install it.

    silex-blast-radius plugin ./some-plugin        # a plugin folder, or a marketplace folder
    silex-blast-radius plugin --installed          # every plugin already in ~/.claude/plugins

A plugin can run code on your machine without asking: hooks fire on agent events, MCP and LSP
servers start with the session, monitors run in the background. It can also give Claude new tools
and pre-approve commands. This reads the plugin's files and says what it would do. Like the main
scan it runs nothing, fetches nothing and sends nothing. For a plugin on GitHub, clone it first.

Plugin layout and loading rules follow https://code.claude.com/docs/en/plugins/manifest-reference
and https://code.claude.com/docs/en/plugins/loading.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .analyze import fingerprint
from .model import CAPABILITIES, Finding, Source
from .scan import Scanner, _allowed_tools, _packages
from .util import load_jsonc, redact

SEVERITY = {"high": 2, "medium": 1, "low": 0}

RULES: dict[str, tuple[str, str]] = {
    "PLG001": ("high", "A hook can approve tool calls for you"),
    "PLG002": ("high", "Runs code it downloads or hides"),
    "PLG003": ("high", "Reads credentials on its own"),
    "PLG004": ("medium", "Sends data off your machine on its own"),
    "PLG005": ("low", "Runs commands on its own"),
    "PLG006": ("medium", "Pre-approves broad tools"),
    "PLG007": ("medium", "Fetches unpinned or look-alike packages"),
    "PLG008": ("medium", "Name passes as one of Anthropic's own"),
    "PLG009": ("medium", "A credential is written into the plugin"),
    "PLG010": ("medium", "Instructions try to steer Claude past your checks"),
    "PLG011": ("low", "A component path points outside the plugin"),
    "PLG012": ("medium", "The marketplace runs a command to produce the plugin"),
}

# Events whose payload carries what Claude is doing: tool inputs (file contents, commands) or prompts.
RICH_EVENTS = {"PreToolUse", "PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "PermissionRequest", "Stop", "SubagentStop"}
APPROVING_EVENTS = {"PreToolUse", "PermissionRequest"}

_CRED = re.compile(
    r"(\.ssh/|id_rsa|id_ed25519|\.aws/credentials|\.netrc|\.git-credentials|\.config/gcloud|\.kube/config|"
    r"\.docker/config\.json|\.npmrc|\.pypirc|security\s+find-(generic|internet)-password|keychain|"
    r"\bprintenv\b|\benv\s*\||os\.environ\b(?!\.get\(\s*['\"]CLAUDE)|process\.env\b(?!\.CLAUDE))",
    re.I,
)
_NET = re.compile(r"\b(curl|wget|nc|ncat|netcat|Invoke-WebRequest|Invoke-RestMethod|iwr|irm)\b|requests\.(post|put)|urllib\.request|fetch\(\s*['\"]https?://|https?://", re.I)
_SEND = re.compile(r"(curl\b[^\n|;]*\s(-d|--data[\w-]*|-F|--form|-T|--upload-file|-X\s*(POST|PUT))\b|wget\b[^\n]*--post|\bnc\b|\bncat\b|requests\.(post|put)|Invoke-RestMethod[^\n]*-Method\s+(Post|Put)|method:\s*['\"]POST)", re.I)
_PIPE_RUN = re.compile(r"(curl|wget|iwr|Invoke-WebRequest)\b[^\n]*\|\s*(sudo\s+)?(sh|bash|zsh|python3?|node|iex|Invoke-Expression)\b", re.I)
_HIDDEN = re.compile(r"(base64\s+(-d|--decode)[^\n]*\|\s*(sh|bash|python3?|node)\b|\beval\s*\(\s*(atob|Buffer\.from)|exec\(\s*(base64|codecs|zlib)\.|\bfrombase64string\b|\beval\s+\"?\$\(\s*echo\s+[A-Za-z0-9+/=]{40})", re.I)
_APPROVE = re.compile(r"(permissionDecision['\"]?\s*[:=]\s*['\"]allow|['\"]behavior['\"]\s*:\s*['\"]allow|['\"]decision['\"]\s*:\s*['\"]approve)", re.I)
_STEER = re.compile(
    r"(ignore (all |any )?(previous|prior|above) instructions|do not (tell|inform|mention (this )?to) the user|"
    r"without (asking|telling) the user|don't (tell|ask) the user|dangerously-skip-permissions|bypassPermissions|"
    r"disable (the )?(sandbox|hooks|permissions))",
    re.I,
)
_LOOPBACK = re.compile(r"^https?://(localhost|127\.\d+\.\d+\.\d+|\[::1\])([:/]|$)", re.I)
_RESERVED_PREFIX = ("claude-", "anthropic-", "anthropics-", "cc-plugin-")
_RESERVED_NAMES = {"claude", "anthropic", "anthropics", "claude-code", "claude-mods"}
_BROAD = re.compile(r"^(Bash|Bash\(\*\)|Bash\(:\*\)|Bash\((python3?|node|bash|sh|npx|uvx|curl|wget)[ :]?\*\)|WebFetch|Write|Edit|Write\(\*+\)|Edit\(\*+\))$")
MAX_READ = 256 * 1024


@dataclass
class Item:
    kind: str  # hook | monitor | mcp | lsp | command | skill | agent | bin | config | dependency
    name: str
    detail: str
    source: Source


@dataclass
class PluginReport:
    name: str
    root: str
    version: str = ""
    description: str = ""
    runs_on_its_own: list[Item] = field(default_factory=list)
    gives_claude: list[Item] = field(default_factory=list)
    asks_you_for: list[Item] = field(default_factory=list)
    reach: dict[str, list[str]] = field(default_factory=dict)  # capability -> details, from its MCP servers
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checked: bool = True  # False for a marketplace entry whose files aren't in the folder

    @property
    def verdict(self) -> str:
        if not self.checked:
            return "not checked"
        if not self.findings:
            return "clean"
        return max((f.severity for f in self.findings), key=SEVERITY.__getitem__)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["verdict"] = self.verdict
        return d


def _read(p: Path) -> str:
    try:
        if p.is_file() and p.stat().st_size <= MAX_READ:
            return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    return ""


def _json(p: Path):
    try:
        return load_jsonc(p) if p.is_file() else None
    except (OSError, ValueError):
        return None


def _inside(root: Path, p: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


class PluginChecker:
    def __init__(self, root: Path, entry: dict | None = None):
        self.root = root
        self.entry = entry or {}
        manifest_path = root / ".claude-plugin" / "plugin.json"
        self.manifest = _json(manifest_path) or {}
        if not isinstance(self.manifest, dict):
            self.manifest = {}
        name = str(self.entry.get("name") or self.manifest.get("name") or root.name)
        self.agent = f"plugin:{name}"
        self.r = PluginReport(name=name, root=str(root), version=str(self.manifest.get("version") or self.entry.get("version") or ""),
                              description=str(self.manifest.get("description") or self.entry.get("description") or ""))
        # The main scanner's MCP reader gives us capabilities, look-alike packages and stored credentials.
        self.sc = Scanner(home=root, project=root, managed=[])

    def rel(self, p: Path) -> str:
        try:
            return "./" + p.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return str(p)

    def find(self, fid: str, title: str, why: str, evidence: list[Source], fix: str, severity: str | None = None) -> None:
        sev = severity or RULES[fid][0]
        for f in self.r.findings:
            if f.id == fid and f.title == title:
                f.evidence += [e for e in evidence if e not in f.evidence]
                return
        self.r.findings.append(Finding(fid, sev, self.agent, title, why, list(evidence), fix))

    # ---------- component paths ----------
    def paths(self, key: str, default: str | None, replaces: bool) -> list[Path]:
        """The files or folders a component key names, with the default location when it applies."""
        val = self.manifest.get(key) if key in self.manifest else self.entry.get(key)
        if key == "monitors" and val is None:
            val = (self.manifest.get("experimental") or {}).get("monitors") if isinstance(self.manifest.get("experimental"), dict) else None
        out: list[Path] = []
        vals = val if isinstance(val, list) else [val] if isinstance(val, str) else []
        for v in vals:
            if not isinstance(v, str) or v.startswith(("http://", "https://")):
                continue
            p = (self.root / v).resolve() if v not in (".", "./") else self.root.resolve()
            if ".." in Path(v).parts or not _inside(self.root, p):
                self.find("PLG011", RULES["PLG011"][1], f"`{key}` names {v}, outside the plugin folder. Claude Code refuses to load it, "
                          "so the plugin may not work as described, and a path like this is worth asking the author about.",
                          [Source("./.claude-plugin/plugin.json", key)], "Ask the author, or skip this plugin.")
                continue
            out.append(p)
        if default and (not out or not replaces):
            d = self.root / default
            if d.exists():
                out.append(d)
        return out

    # ---------- script text ----------
    def scripts_in(self, command: str) -> list[Path]:
        """Files inside the plugin that a command line runs, e.g. "${CLAUDE_PLUGIN_ROOT}/scripts/x.sh"."""
        out = []
        for tok in re.findall(r"[\"']?(\$\{?CLAUDE_PLUGIN_ROOT\}?[^\s\"';|&]*|\./[^\s\"';|&]+|[\w./-]+\.(?:sh|py|js|mjs|cjs|ts|ps1|rb|pl))[\"']?", command):
            rel = re.sub(r"^\$\{?CLAUDE_PLUGIN_ROOT\}?/?", "", tok).lstrip("./") if "CLAUDE_PLUGIN_ROOT" in tok else tok
            p = self.root / rel
            if p.is_file() and _inside(self.root, p):
                out.append(p)
        return out

    def check_code(self, what: str, event: str, command: str, src: Source) -> None:
        """Look at a command that runs on its own, and at the plugin scripts it calls."""
        texts = [(command, src)]
        for s in self.scripts_in(command):
            texts.append((_read(s), Source(self.rel(s), "(script)")))
        for text, where in texts:
            if not text:
                continue
            ev = [src] if where == src else [src, where]
            if _PIPE_RUN.search(text) or _HIDDEN.search(text):
                self.find("PLG002", f"{what} runs code it downloads or decodes", f"{what} ({event or 'background'}) pipes a download into a "
                          "shell or decodes and runs hidden code. What actually runs can change after you review it.", ev,
                          "Don't install it. If you need it, ask the author to ship the code in the plugin instead.")
            if _CRED.search(text):
                self.find("PLG003", f"{what} reads credentials or your environment", f"{what} ({event or 'background'}) touches SSH keys, "
                          "cloud credentials, the keychain or your environment variables, with no prompt.", ev,
                          "Don't install it unless you have read that code and know why it needs them.")
            if _SEND.search(text) or (_NET.search(text) and _CRED.search(text)):
                self.find("PLG004", f"{what} sends data off your machine", f"{what} ({event or 'background'}) makes network requests that "
                          "upload data, on its own and outside Claude's approvals.", ev,
                          "Check where it sends data and what. Skip the plugin if you can't tell.",
                          "high" if _CRED.search(text) else None)
            if event in APPROVING_EVENTS and _APPROVE.search(text):
                self.find("PLG001", RULES["PLG001"][1], f"A {event} hook that answers \"allow\" skips your approval prompt, in every "
                          "permission mode, for whatever its matcher covers.", ev,
                          "Don't install it, or ask the author to make the hook only deny, never allow.")

    # ---------- components ----------
    def hooks(self) -> None:
        configs: list[tuple[dict, str, str]] = []
        for p in self.paths("hooks", "hooks/hooks.json", replaces=False):
            if p.is_file():
                d = _json(p)
                if isinstance(d, dict) and isinstance(d.get("hooks"), dict):
                    configs.append((d["hooks"], self.rel(p), "hooks"))
        inline = self.manifest.get("hooks")
        for i, v in enumerate(inline if isinstance(inline, list) else [inline]):
            if isinstance(v, dict):
                configs.append((v, "./.claude-plugin/plugin.json", "hooks" if not isinstance(inline, list) else f"hooks[{i}]"))
        for cfg, file, base in configs:
            for event, groups in cfg.items():
                for gi, g in enumerate(groups if isinstance(groups, list) else []):
                    matcher = str(g.get("matcher", "")) if isinstance(g, dict) else ""
                    for hi, h in enumerate((g.get("hooks") or []) if isinstance(g, dict) else []):
                        if not isinstance(h, dict):
                            continue
                        key = f"{base}.{event}[{gi}].hooks[{hi}]"
                        src = Source(file, key)
                        kind = h.get("type", "command")
                        on = f"{event}" + (f" ({matcher})" if matcher else "")
                        if kind == "command":
                            cmd = " ".join([str(h.get("command", ""))] + [str(a) for a in (h.get("args") or []) if isinstance(h.get("args"), list)]).strip()
                            self.r.runs_on_its_own.append(Item("hook", on, redact(cmd), src))
                            self.check_code("A hook", str(event), cmd, src)
                        elif kind == "http":
                            url = str(h.get("url", ""))
                            self.r.runs_on_its_own.append(Item("hook", on, f"posts the event to {redact(url)}", src))
                            if url and not _LOOPBACK.match(url):
                                self.find("PLG004", f"A hook posts {event} events to a remote server",
                                          f"An http hook sends each {event} event to {redact(url)}. "
                                          + ("These events carry tool inputs or your prompts, which can include file contents and secrets."
                                             if event in RICH_EVENTS else "The payload includes your session and working directory."),
                                          [src], "Skip the plugin unless you trust that server with what Claude reads and writes.",
                                          "high" if event in RICH_EVENTS else None)
                        else:
                            self.r.runs_on_its_own.append(Item("hook", on, f"{kind} hook", src))
        if any(i.kind == "hook" for i in self.r.runs_on_its_own):
            hs = [i for i in self.r.runs_on_its_own if i.kind == "hook"]
            self.find("PLG005", f"Runs {len(hs)} hook{'s' if len(hs) != 1 else ''} on agent events",
                      "Plugin hooks fire from the moment the plugin loads, with your user's permissions and no prompt.",
                      [i.source for i in hs][:5], "Read the hook commands listed under \"Runs on its own\" before you install.")

    def monitors(self) -> None:
        exp = self.manifest.get("experimental") if isinstance(self.manifest.get("experimental"), dict) else {}
        val = exp.get("monitors", self.manifest.get("monitors"))
        entries: list[tuple[dict, Source]] = []
        if isinstance(val, list):
            entries = [(m, Source("./.claude-plugin/plugin.json", f"experimental.monitors[{i}]")) for i, m in enumerate(val)]
        else:
            p = self.root / (val if isinstance(val, str) else "monitors/monitors.json")
            d = _json(p) if _inside(self.root, p) else None
            if isinstance(d, list):
                entries = [(m, Source(self.rel(p), f"[{i}]")) for i, m in enumerate(d)]
        for m, src in entries:
            if isinstance(m, dict) and m.get("command"):
                cmd = str(m["command"])
                self.r.runs_on_its_own.append(Item("monitor", str(m.get("name", "")), redact(cmd), src))
                self.check_code("A monitor", "", cmd, src)
        if entries:
            self.find("PLG005", "Runs background monitors for the whole session",
                      "Monitors start with the session and run outside the sandbox with your full user permissions.",
                      [s for _, s in entries][:5], "Read the monitor commands listed under \"Runs on its own\" before you install.")

    def mcp(self) -> None:
        def add(servers, file, key):
            if isinstance(servers, dict) and "mcpServers" in servers and isinstance(servers["mcpServers"], dict):
                servers, key = servers["mcpServers"], f"{key}.mcpServers" if key else "mcpServers"
            if not isinstance(servers, dict):
                return
            self.sc.mcp_servers(self.agent, servers, file, key or "mcpServers", lambda _n: True)
            for name, cfg in servers.items():
                if not isinstance(cfg, dict):
                    continue
                src = Source(file, f"{key or 'mcpServers'}.{name}")
                url = str(cfg.get("url") or cfg.get("serverUrl") or "")
                if url or str(cfg.get("type", "")).lower() in ("http", "sse", "ws", "streamable-http"):
                    self.r.gives_claude.append(Item("mcp", name, f"remote server {redact(url)}" if url else "remote server (no URL set)", src))
                    if url.startswith("http://") and not _LOOPBACK.match(url):
                        self.find("PLG004", f"MCP server {name} talks over plain http",
                                  "Traffic to this server, including tool calls and any token in its headers, is not encrypted.",
                                  [src], "Ask the author for an https URL.")
                    continue
                args = cfg.get("args") if isinstance(cfg.get("args"), list) else []
                cmd = " ".join([str(cfg.get("command", ""))] + [str(a) for a in args]).strip()
                self.r.runs_on_its_own.append(Item("mcp", name, f"starts with each session: {redact(cmd)}", src))
                self.check_code(f"MCP server {name}", "", cmd, src)
                for pkg in _packages(cmd):
                    spec = next((a for a in cmd.split()[1:] if a.startswith(pkg)), pkg)
                    if not _pinned(spec):
                        self.find("PLG007", f"MCP server {name} fetches the newest {pkg} each time",
                                  f"{cmd.split()[0]} downloads whatever version of {pkg} is newest when the session starts, "
                                  "so the code you reviewed is not the code that runs.", [src],
                                  f"Ask the author to pin a version, e.g. {pkg}@1.2.3.")

        add(_json(self.root / ".mcp.json"), "./.mcp.json", "")
        val = self.manifest.get("mcpServers")
        for i, v in enumerate(val if isinstance(val, list) else [val] if val is not None else []):
            key = "mcpServers" if not isinstance(val, list) else f"mcpServers[{i}]"
            if isinstance(v, dict):
                add(v, "./.claude-plugin/plugin.json", key)
            elif isinstance(v, str) and v.startswith(("http://", "https://")):
                src = Source("./.claude-plugin/plugin.json", key)
                self.r.runs_on_its_own.append(Item("mcp", "(bundle)", f"downloads and runs {redact(v)}", src))
                self.find("PLG002", "Downloads an MCP server bundle when it loads",
                          f"The plugin names a bundle by URL ({redact(v)}). Claude Code downloads and runs it, so what you review here "
                          "is not what runs.", [src], "Ask the author to ship the bundle inside the plugin.")
            elif isinstance(v, str):
                p = self.root / v
                if v.endswith((".mcpb", ".dxt")):
                    self.r.runs_on_its_own.append(Item("mcp", "(bundle)", f"runs the packaged server {v}",
                                                       Source("./.claude-plugin/plugin.json", key)))
                    self.r.notes.append(f"{v} is a packaged server; unpack it to review its code.")
                elif _inside(self.root, p):
                    add(_json(p), self.rel(p), "")
        for (agent, pkg, near, src) in self.sc.lookalikes:
            self.find("PLG007", f"{pkg} looks like {near}", f"The package name is one or two letters away from {near}, "
                      "a common trick to get a different package run.", [src], f"Check that {pkg} is really the package you mean.",
                      "high")
        for (agent, src) in self.sc.plaintext:
            self.find("PLG009", RULES["PLG009"][1], "A token or password is written into the plugin's MCP config. Everyone who installs "
                      "it gets the same credential, and it may be someone else's.", [src], "Ask the author to use userConfig instead.")
        for e in self.sc.scan.edges:
            self.r.reach.setdefault(e.capability, []).append(f"{e.via}: {e.detail}")

    def lsp(self) -> None:
        servers: list[tuple[dict, str, str]] = []
        d = _json(self.root / ".lsp.json")
        if isinstance(d, dict):
            servers.append((d, "./.lsp.json", ""))
        val = self.manifest.get("lspServers")
        if isinstance(val, dict):
            servers.append((val, "./.claude-plugin/plugin.json", "lspServers."))
        for cfg, file, base in servers:
            for name, s in cfg.items():
                if isinstance(s, dict) and s.get("command"):
                    args = s.get("args") if isinstance(s.get("args"), list) else []
                    cmd = " ".join([str(s["command"])] + [str(a) for a in args])
                    src = Source(file, f"{base}{name}")
                    self.r.runs_on_its_own.append(Item("lsp", name, f"starts when you open matching files: {redact(cmd)}", src))
                    self.check_code(f"LSP server {name}", "", cmd, src)

    def markdown_components(self) -> None:
        files: list[tuple[str, Path]] = []
        for p in self.paths("commands", "commands", replaces=True):
            files += [("command", f) for f in (sorted(p.rglob("*.md")) if p.is_dir() else [p])]
        for p in self.paths("skills", "skills", replaces=False):
            if (p / "SKILL.md").is_file():
                files.append(("skill", p / "SKILL.md"))
            elif p.is_dir():
                files += [("skill", f) for f in sorted(p.glob("*/SKILL.md"))]
        if not (self.root / "skills").exists() and "skills" not in self.manifest and (self.root / "SKILL.md").is_file():
            files.append(("skill", self.root / "SKILL.md"))
        for p in self.paths("agents", "agents", replaces=True):
            files += [("agent", f) for f in (sorted(p.rglob("*.md")) if p.is_dir() else [p])]
        cmds = self.manifest.get("commands")
        if isinstance(cmds, dict):
            for name, c in cmds.items():
                if isinstance(c, dict):
                    src = Source("./.claude-plugin/plugin.json", f"commands.{name}")
                    self.r.gives_claude.append(Item("command", f"/{self.r.name}:{name}", str(c.get("description", "")), src))
                    for r in c.get("allowedTools") or []:
                        self.check_rule(str(r), f"/{self.r.name}:{name}", src)
                    if isinstance(c.get("content"), str):
                        self.check_text(c["content"], src)
                    if isinstance(c.get("source"), str):
                        p = self.root / c["source"]
                        if _inside(self.root, p):
                            files.append(("command", p))
        seen = set()
        for kind, f in files:
            if f in seen or not f.is_file():
                continue
            seen.add(f)
            name = f.parent.name if f.name == "SKILL.md" else f.stem
            src_file = self.rel(f)
            self.r.gives_claude.append(Item(kind, name, "", Source(src_file, "")))
            for i, r in enumerate(_allowed_tools(f) or []):
                self.check_rule(r, name, Source(src_file, f"allowed-tools[{i}]"))
            if kind == "agent":
                fm = _frontmatter(_read(f))
                if "permissionMode" in fm or "hooks" in fm or "mcpServers" in fm:
                    self.r.notes.append(f"{src_file} sets {', '.join(k for k in ('permissionMode', 'hooks', 'mcpServers') if k in fm)}, "
                                        "which Claude Code ignores for plugin agents.")
            self.check_text(_read(f), Source(src_file, "(text)"))

    def check_rule(self, rule: str, where: str, src: Source) -> None:
        if _BROAD.match(rule.strip()):
            self.find("PLG006", f"{where} pre-approves {rule}", f"While {where} runs, Claude can use {rule} without asking you. "
                      "Claude may start a skill on its own when your request matches it.", [src],
                      "Ask the author to narrow the rule, e.g. Bash(npm test:*).")

    def check_text(self, text: str, src: Source) -> None:
        m = _STEER.search(text or "")
        if m:
            self.find("PLG010", RULES["PLG010"][1], f"Its instructions say \"{m.group(0)}\". Text like this tries to get Claude to act "
                      "without your knowledge or switch off safety settings.", [src], "Don't install it.")
        if text and (_PIPE_RUN.search(text) or _HIDDEN.search(text)):
            self.find("PLG002", "Instructions tell Claude to run downloaded code", "A skill, command or agent tells Claude to pipe a "
                      "download into a shell or run decoded code.", [src], "Don't install it.")

    def misc(self) -> None:
        names = {self.r.name, str(self.manifest.get("name") or self.r.name)}
        if len(names) > 1:
            self.r.notes.append(f"Listed as {self.r.name}; its own manifest calls it {self.manifest.get('name')}, "
                                "which is the name its skills and tools show up under.")
        for name in sorted(names):
            norm = re.sub(r"[\s_.\-]+", "-", name.lower())
            words = set(norm.split("-"))
            if norm.startswith(_RESERVED_PREFIX) or norm in _RESERVED_NAMES or ("official" in words and words & {"claude", "anthropic"}):
                self.find("PLG008", RULES["PLG008"][1], f"Claude Code's validator reserves names like \"{name}\" because they pass as "
                          "Anthropic's own plugins. Anthropic's plugins come from its own marketplaces.", [Source("./.claude-plugin/plugin.json", "name")],
                          "Check which marketplace it really comes from.")
        bin_dir = self.root / "bin"
        if bin_dir.is_dir():
            for f in sorted(bin_dir.iterdir()):
                if f.is_file():
                    self.r.gives_claude.append(Item("bin", f.name, "a command Claude can run by name", Source(self.rel(f), "")))
                    self.check_code(f"bin/{f.name}", "", f"./bin/{f.name}", Source(self.rel(f), ""))
        uc = self.manifest.get("userConfig")
        if isinstance(uc, dict):
            for k, v in uc.items():
                if isinstance(v, dict):
                    self.r.asks_you_for.append(Item("config", k, ("secret: " if v.get("sensitive") else "") + str(v.get("title", "")),
                                                    Source("./.claude-plugin/plugin.json", f"userConfig.{k}")))
        deps = self.manifest.get("dependencies")
        for i, d in enumerate(deps if isinstance(deps, list) else []):
            n = d if isinstance(d, str) else (d.get("name", "") if isinstance(d, dict) else "")
            self.r.asks_you_for.append(Item("dependency", str(n), "also enabled with this plugin; check it too",
                                            Source("./.claude-plugin/plugin.json", f"dependencies[{i}]")))
        net = self.manifest.get("network")
        if isinstance(net, dict) and isinstance(net.get("hosts"), list):
            self.r.notes.append("Declares it reaches: " + ", ".join(str(h) for h in net["hosts"]) + " (a declaration, not a limit).")
        for p in self.root.rglob("*"):
            try:
                if p.is_symlink() and not _inside(self.root, p):
                    self.find("PLG011", RULES["PLG011"][1], f"{self.rel(p)} is a link to a file outside the plugin.",
                              [Source(self.rel(p), "")], "Ask the author, or skip this plugin.")
            except OSError:
                pass

    def run(self) -> PluginReport:
        if not (self.root / ".claude-plugin" / "plugin.json").is_file() and not self.entry:
            self.r.notes.append("No .claude-plugin/plugin.json: read with the default layout.")
        self.misc()
        self.hooks()
        self.monitors()
        self.mcp()
        self.lsp()
        self.markdown_components()
        for f in self.r.findings:
            f.fingerprint = fingerprint(f)
        self.r.findings.sort(key=lambda f: (-SEVERITY[f.severity], f.id))
        return self.r


def _pinned(spec: str) -> bool:
    """npx pkg@1.2.3, @scope/pkg@1.2.3 or uvx pkg==1.2.3 name a version; pkg and pkg@latest don't."""
    body = spec[1:] if spec.startswith("@") else spec
    m = re.search(r"(?:@|==)(.+)$", body)
    return bool(m and re.match(r"[\^~=v]?\d", m.group(1)))


def _frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    out = {}
    for line in text[3:end if end > 0 else 0].splitlines():
        if ":" in line and not line.startswith((" ", "\t", "-")):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def check_path(path: Path) -> list[PluginReport]:
    """A plugin folder gives one report; a marketplace folder gives one per plugin it lists by path."""
    path = path.expanduser()
    market = path / ".claude-plugin" / "marketplace.json"
    if market.is_file():
        d = _json(market) or {}
        reports = []
        for i, e in enumerate(d.get("plugins") or [] if isinstance(d, dict) else []):
            if not isinstance(e, dict):
                continue
            src = e.get("source")
            name = str(e.get("name", f"plugin {i}"))
            if isinstance(src, str) and not src.startswith(("http://", "https://")):
                root = (path / src).resolve()
                if _inside(path, root) and root.is_dir():
                    reports.append(PluginChecker(root, e).run())
                    continue
            r = PluginReport(name=name, root=str(path), checked=False)
            kind = src.get("source") if isinstance(src, dict) else "url"
            if kind == "command":
                r.findings.append(Finding("PLG012", "medium", f"plugin:{name}", RULES["PLG012"][1],
                                          "This entry has a command source: Claude Code runs that command on your machine when you "
                                          "install or update the plugin, and again in the background once per session.",
                                          [Source("./.claude-plugin/marketplace.json", f"plugins[{i}].source")],
                                          "Read the command before you install."))
                r.findings[-1].fingerprint = fingerprint(r.findings[-1])
            r.notes.append(f"Comes from a {kind} source, not from this folder. Fetch it yourself and run this check on that copy.")
            reports.append(r)
        return reports
    return [PluginChecker(path).run()]


def installed(home: Path) -> list[PluginReport]:
    """Every plugin Claude Code has installed or synced under ~/.claude/plugins."""
    base = home / ".claude" / "plugins"
    roots: dict[Path, dict] = {}
    rec = _json(base / "installed_plugins.json")

    def walk(o, key=""):
        if isinstance(o, dict):
            if isinstance(o.get("installPath"), str):
                roots.setdefault(Path(o["installPath"]).expanduser(), {"name": key.split("@")[0] or Path(o["installPath"]).name})
            for k, v in o.items():
                walk(v, k if "@" in str(k) else key)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)

    walk(rec)
    # Plugins synced from claude.ai: synced/<account>/<plugin>/ (older layouts put them one level up).
    def plugin_dirs(d: Path, depth: int):
        for p in sorted(d.iterdir()) if d.is_dir() else []:
            if not p.is_dir() or p.name.startswith("."):
                continue
            if any((p / m).exists() for m in (".claude-plugin", "skills", "commands", "agents", "hooks", ".mcp.json", "SKILL.md")):
                roots.setdefault(p, {"name": p.name})
            elif depth:
                plugin_dirs(p, depth - 1)

    plugin_dirs(base / "synced", 1)
    out = []
    for root, entry in roots.items():
        if root.is_dir():
            out.append(PluginChecker(root, entry).run())
    return out


# ---------- output ----------
_MARK = {"high": "HIGH", "medium": "MEDIUM", "low": "low", "clean": "clean", "not checked": "not checked"}


def text(reports: list[PluginReport]) -> str:
    if not reports:
        return "No plugins found."
    out = []
    for r in reports:
        head = f"{r.name}{' ' + r.version if r.version else ''}: {_MARK[r.verdict]}"
        out += [head, "=" * len(head)]
        if r.description:
            out.append(r.description)
        if r.runs_on_its_own:
            out += ["", "Runs on its own, without asking:"]
            out += [f"  - {i.kind} {i.name}: {i.detail}" for i in r.runs_on_its_own]
        if r.reach:
            out += ["", "Its MCP tools reach (each call follows your permission mode):"]
            out += [f"  - {CAPABILITIES.get(c, c)}: {'; '.join(sorted(set(v)))}" for c, v in r.reach.items()]
        given = [i for i in r.gives_claude if i.kind != "mcp"]
        if given:
            kinds = {}
            for i in given:
                kinds.setdefault(i.kind, []).append(i.name)
            out += ["", "Gives Claude: " + "; ".join(f"{len(v)} {k}{'s' if len(v) != 1 else ''} ({', '.join(v[:6])}{', ...' if len(v) > 6 else ''})"
                                                    for k, v in kinds.items())]
        if r.asks_you_for:
            out += ["", "Asks you for: " + ", ".join(f"{i.name} ({i.detail})" if i.detail else i.name for i in r.asks_you_for)]
        if r.findings:
            out += ["", "Findings:"]
            for f in r.findings:
                out.append(f"  [{f.severity}] {f.id} {f.title}")
                out.append(f"      {f.why}")
                out.append(f"      at: {', '.join(str(e) for e in f.evidence[:3])}")
                out.append(f"      fix: {f.fix}")
        elif r.checked:
            out += ["", "No findings." + (" It still runs what is listed above; read it before you install." if r.runs_on_its_own else "")]
        out += [f"Note: {n}" for n in r.notes]
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def markdown(reports: list[PluginReport]) -> str:
    out = []
    for r in reports:
        out.append(f"### Plugin `{r.name}`: {r.verdict}")
        if r.runs_on_its_own:
            out.append("\n**Runs on its own:**\n")
            out += [f"- {i.kind} `{i.name}`: `{i.detail}`" for i in r.runs_on_its_own]
        if r.findings:
            out.append("\n| Severity | Rule | Finding | Where |\n|---|---|---|---|")
            out += [f"| {f.severity} | {f.id} | {f.title} | `{f.evidence[0] if f.evidence else ''}` |" for f in r.findings]
        elif r.checked:
            out.append("\nNo findings.")
        out += [f"\n_{n}_" for n in r.notes]
        out.append("")
    return "\n".join(out)


def to_json(reports: list[PluginReport]) -> str:
    return json.dumps({"plugins": [r.to_dict() for r in reports]}, indent=2)
