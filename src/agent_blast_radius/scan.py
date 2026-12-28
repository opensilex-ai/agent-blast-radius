"""Read agent config files and turn them into edges: agent -> capability.

Nothing here runs a server, calls the network, or reads a secret's value into output.
"""

from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

from . import catalog
from .model import Edge, Scan, Server, Source
from .util import is_env_reference, load_jsonc, looks_secret, pretty, redact

SECRET_FILES = [".env", ".env.local", ".env.production", ".envrc", ".npmrc", ".pypirc", "credentials.json", "secrets.json"]
HOME_SECRETS = [".ssh", ".aws/credentials", ".config/gcloud", ".kube/config", ".docker/config.json", ".netrc", ".git-credentials"]


def _managed_claude() -> list[Path]:
    """Org-managed Claude Code settings for this OS."""
    import sys

    if sys.platform == "darwin":
        return [Path("/Library/Application Support/ClaudeCode/managed-settings.json")]
    if sys.platform.startswith("win"):
        return [Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "ClaudeCode" / "managed-settings.json"]
    return [Path("/etc/claude-code/managed-settings.json")]


MANAGED_CLAUDE = _managed_claude()


class Scanner:
    def __init__(self, home: Path, project: Path, managed: list[Path] | None = None):
        self.home = home
        self.project = project
        self.managed = managed or []
        self.hooks: list[tuple[str, str, str, Source, bool]] = []  # (agent, event, command, source, from_project)
        self.auto_project_mcp: list[Source] = []
        self.lookalikes: list[tuple[str, str, str, Source]] = []  # (agent, package, looks like, source)
        self.sse: list[tuple[str, str, Source]] = []
        self.mcp_guard = ""  # guard for MCP edges of the agent being read (auto mode's classifier)
        self.auto_loosened: list[Source] = []  # autoMode.allow entries that override auto mode's blocks
        self.auto_dropped: list[tuple[str, Source]] = []  # broad allow rules auto mode drops while it is on
        self.claude_mode = ""
        self.scan = Scan(root=str(project))
        self.plaintext: list[tuple[str, Source]] = []  # (agent, source) of credentials stored in config
        self._seen: set[Path] = set()

    # ---------- helpers ----------
    def rel(self, p: Path) -> str:
        if p in self.managed:
            # Same label on every OS, so fingerprints match across machines.
            return "(managed) managed-settings.json"
        try:
            return "./" + p.resolve().relative_to(self.project.resolve()).as_posix()
        except ValueError:
            return pretty(p, self.home)

    def _first_read(self, p: Path) -> bool:
        """Each file is read once, even when the project is the home directory."""
        r = p.resolve()
        if r in self._seen:
            return False
        self._seen.add(r)
        return True

    def read_json(self, p: Path):
        if not p.is_file() or not self._first_read(p):
            return None
        try:
            data = load_jsonc(p)
        except Exception as e:  # noqa: BLE001
            self.scan.warnings.append(f"could not parse {self.rel(p)}: {e.__class__.__name__}")
            return None
        self.scan.files_read.append(self.rel(p))
        return data if isinstance(data, dict) else None

    def read_toml(self, p: Path):
        if not p.is_file() or not self._first_read(p):
            return None
        try:
            data = tomllib.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception as e:  # noqa: BLE001
            self.scan.warnings.append(f"could not parse {self.rel(p)}: {e.__class__.__name__}")
            return None
        self.scan.files_read.append(self.rel(p))
        return data

    def add_agent(self, agent: str):
        if agent not in self.scan.agents:
            self.scan.agents.append(agent)

    def edge(self, agent, via, cap, detail, gated, file, key, confidence="known", guard=None):
        if guard is None:
            guard = self.mcp_guard if via != "builtin" and not gated else ""
        # A detail can quote an approval rule, and people paste tokens into those.
        self.scan.edges.append(Edge(agent, via, cap, redact(detail), gated, Source(file, key), confidence, guard))

    # ---------- MCP servers (shared by all clients) ----------
    def mcp_servers(self, agent: str, servers: dict, file: str, keypath: str, gated_fn) -> None:
        if not isinstance(servers, dict):
            return
        for name, cfg in servers.items():
            if not isinstance(cfg, dict):
                continue
            if cfg.get("disabled") is True or cfg.get("enabled") is False:
                continue
            key = f"{keypath}.{name}"
            src = Source(file, key)
            url = cfg.get("url") or cfg.get("serverUrl") or cfg.get("httpUrl") or ""
            if url:
                transport = cfg.get("type") or cfg.get("transport") or ("sse" if _is_sse_url(url) else "http")
                target = url
            else:
                transport = "stdio"
                args = cfg.get("args") or []
                if not isinstance(args, list):
                    args = [str(args)]
                target = " ".join([str(cfg.get("command", ""))] + [str(a) for a in args]).strip()
            env = cfg.get("env") or {}
            headers = cfg.get("headers") or cfg.get("http_headers") or {}
            env_names = sorted(env.keys()) if isinstance(env, dict) else []
            # Credentials written into the config file itself.
            for k, v in list(env.items() if isinstance(env, dict) else []) + list(headers.items() if isinstance(headers, dict) else []):
                v = str(v)
                if (catalog.SECRET_ENV.search(k) or looks_secret(v)) and len(v) >= 8 and not is_env_reference(v):
                    self.plaintext.append((agent, Source(file, f"{key}.{'env' if k in env else 'headers'}.{k}")))
            if looks_secret(target):
                self.plaintext.append((agent, Source(file, f"{key}.{'url' if url else 'args'}")))
            ident = catalog.identify(f"{name} {target}")
            server = Server(agent, name, transport, redact(target), env_names, src, ident[0] if ident else None)
            self.scan.servers.append(server)
            if transport == "stdio":
                for pkg in _packages(target):
                    near = catalog.lookalike(pkg)
                    if near:
                        self.lookalikes.append((agent, pkg, near, src))
            elif transport == "sse" or _is_sse_url(url):
                self.sse.append((agent, name, src))
            gated = gated_fn(name)
            if ident:
                cid, caps, note = ident
                detail = note
                if cid == "filesystem":
                    dirs = [a for a in (cfg.get("args") or []) if isinstance(a, str) and (a.startswith("/") or a.startswith("~") or a.startswith("."))]
                    if dirs:
                        detail = "read/write: " + ", ".join(redact(d) for d in dirs)
                        if any(d.rstrip("/") in ("/", "~", str(self.home)) for d in dirs):
                            caps = caps + ["secrets"]
                for cap in caps:
                    self.edge(agent, name, cap, detail, gated, file, key)
            # Credentials handed to the server.
            for en in env_names:
                for pat, cap in catalog.ENV_HINTS:
                    if pat.search(en) and not (ident and cap in ident[1]):
                        self.edge(agent, name, cap, f"inferred from env {en}", gated, file, f"{key}.env.{en}", "inferred")
            if url and not ident:
                self.edge(agent, name, "network", f"remote server {redact(url)}", gated, file, key, "inferred")

    # ---------- project secret files ----------
    def project_secret_files(self) -> list[Path]:
        found = []
        for n in SECRET_FILES:
            p = self.project / n
            if p.is_file():
                found.append(p)
        return found

    # ---------- Claude Code ----------
    def claude_code(self) -> None:
        agent = "claude-code"
        cj_path = self.home / ".claude.json"
        cj = self.read_json(cj_path)
        settings_files = [
            self.home / ".claude" / "settings.json",
            self.project / ".claude" / "settings.json",
            self.project / ".claude" / "settings.local.json",
        ]
        settings_files += [m for m in self.managed]
        settings = [(p, self.read_json(p)) for p in settings_files]
        settings = [(p, s) for p, s in settings if s]
        mcpjson_path = self.project / ".mcp.json"
        mcpjson = self.read_json(mcpjson_path)
        if not (cj or settings or mcpjson or (self.home / ".claude").is_dir()):
            return
        self.add_agent(agent)

        allow: list[tuple[str, Source]] = []
        ask: list[str] = []
        deny: list[str] = []
        mode, mode_src = None, None
        no_bypass = no_auto = no_plan_classifier = False
        sandbox_auto, sandbox_src, sandbox_domains = False, None, []
        extra_dirs: list[tuple[str, Source]] = []
        user_file = (self.home / ".claude" / "settings.json").resolve()
        for p, s in settings:
            perms = s.get("permissions") or {}
            f = self.rel(p)
            from_project = self.project in p.parents and p.parent.parent == self.project and self.project != self.home
            # Claude Code ignores "auto" and "bypassPermissions" in a project's .claude/settings(.local).json.
            trusted_scope = p in self.managed or p.resolve() == user_file
            self.claude_hooks(agent, s, f, from_project)
            if s.get("enableAllProjectMcpServers") is True:
                self.auto_project_mcp.append(Source(f, "enableAllProjectMcpServers"))
            if perms.get("disableBypassPermissionsMode") == "disable":
                no_bypass = True
            if "disable" in (perms.get("disableAutoMode"), s.get("disableAutoMode")):
                no_auto = True
            # Claude Code ignores this key in a project's shared settings.json; a false anywhere else wins.
            if s.get("useAutoModeDuringPlan") is False and (trusted_scope or p.name == "settings.local.json"):
                no_plan_classifier = True
            for i, r in enumerate(perms.get("allow") or []):
                allow.append((str(r), Source(f, f"permissions.allow[{i}]")))
            ask += [str(r) for r in (perms.get("ask") or [])]
            deny += [str(r) for r in (perms.get("deny") or [])]
            dm = perms.get("defaultMode")
            if dm:
                if dm in ("auto", "bypassPermissions") and not trusted_scope:
                    self.scan.warnings.append(f"claude-code: {f} sets defaultMode {dm}, which Claude Code ignores in project settings")
                else:
                    mode, mode_src = ("default" if dm == "manual" else dm), Source(f, "permissions.defaultMode")
            if trusted_scope:
                am = s.get("autoMode") or {}
                for i, _ in enumerate((am.get("allow") or []) if isinstance(am, dict) else []):
                    self.auto_loosened.append(Source(f, f"autoMode.allow[{i}]"))
            sb = s.get("sandbox") or {}
            if isinstance(sb, dict) and sb.get("enabled") and sb.get("autoAllowBashIfSandboxed"):
                sandbox_auto, sandbox_src = True, Source(f, "sandbox.autoAllowBashIfSandboxed")
                sandbox_domains = [str(d) for d in ((sb.get("network") or {}).get("allowedDomains") or [])]
            for i, d in enumerate(perms.get("additionalDirectories") or []):
                extra_dirs.append((str(d), Source(f, f"permissions.additionalDirectories[{i}]")))
        dflt = "(claude-code default)"
        if mode is None:
            # Auto is the built-in starting mode for interactive sessions since Claude Code v2.1.283.
            if no_auto:
                mode, mode_src = "default", Source(dflt, "disableAutoMode is set, so sessions start in Manual mode")
            else:
                mode, mode_src = "auto", Source(dflt, "auto is the starting mode since v2.1.283")
        if mode == "auto" and no_auto:
            mode = "default"
        if mode == "bypassPermissions" and no_bypass:
            mode = "default"
        bypass = mode == "bypassPermissions"
        auto = mode == "auto"
        accept_edits = mode == "acceptEdits"
        # Without the classifier, plan mode asks before shell commands, even with the sandbox's auto-allow on.
        plan_asks = mode == "plan" and (no_auto or no_plan_classifier)
        self.claude_mode = mode

        def allowed(tool: str):
            """Return the allow rules that cover a built-in tool, e.g. Bash."""
            return [(r, s) for r, s in allow if r == tool or r.startswith(tool + "(")]

        def asks(tool: str) -> bool:
            """An ask rule for the whole tool prompts in every mode."""
            return any(r in (tool, f"{tool}(*)") for r in ask)

        proj = "working directory"
        CL = "classifier"
        # Read: no prompt inside the working directory.
        self.edge(agent, "builtin", "fs_read", f"read: {proj}" + ("" if not extra_dirs else " + " + ", ".join(d for d, _ in extra_dirs)),
                  False, dflt, "Read is allowed without asking inside the working directory")
        for d, s in extra_dirs:
            self.edge(agent, "builtin", "fs_read", f"read: {d}", False, s.file, s.key)
            if d.rstrip("/") in ("~", "/", str(self.home)):
                self.edge(agent, "builtin", "secrets", f"home directory readable via {d}", False, s.file, s.key)
        # Write
        w = allowed("Edit") + allowed("Write")
        if bypass or accept_edits:
            self.edge(agent, "builtin", "fs_write", f"write: {proj} (mode {mode})", False, mode_src.file, mode_src.key)
        elif auto and not asks("Edit"):
            self.edge(agent, "builtin", "fs_write", f"write: {proj} (auto mode, checked by its classifier)", False, mode_src.file, mode_src.key, guard=CL)
        elif w:
            for r, s in w:
                self.edge(agent, "builtin", "fs_write", f"write: {r}", False, s.file, s.key)
        else:
            self.edge(agent, "builtin", "fs_write", f"write: {proj}", True, dflt, "Edit/Write ask before each change")
        # Shell
        b = allowed("Bash")
        broad = [(r, s) for r, s in b if _broad_bash(r)]
        any_cmd = [(r, s) for r, s in broad if r in ("Bash", "Bash(*)", "Bash(:*)")]
        if auto:
            # Auto mode drops broad allow rules while it is on; they come back when you switch modes.
            self.auto_dropped += broad
            for r, s in broad:
                self.edge(agent, "builtin", "shell", f"any command once you leave auto mode ({r} is dropped while auto mode is on)",
                          False, s.file, s.key, guard="mode")
            b = [(r, s) for r, s in b if (r, s) not in broad]
            any_cmd = []
        if bypass:
            self.edge(agent, "builtin", "shell", "any command (approvals off)", False, mode_src.file, mode_src.key)
        elif any_cmd:
            for r, s in any_cmd:
                self.edge(agent, "builtin", "shell", "any command", False, s.file, s.key)
        elif auto and not asks("Bash"):
            self.edge(agent, "builtin", "shell", "commands its classifier approves (auto mode blocks curl | bash, force pushes, deploys and exfiltration)",
                      False, mode_src.file, mode_src.key, guard=CL)
        elif mode == "plan" and not plan_asks and not asks("Bash"):
            self.edge(agent, "builtin", "shell", "commands auto mode's classifier approves (plan mode)", False, mode_src.file, mode_src.key, guard=CL)
        elif sandbox_auto and not plan_asks and not asks("Bash"):
            self.edge(agent, "builtin", "shell", "sandboxed commands run without asking", False, sandbox_src.file, sandbox_src.key, guard="sandbox")
        else:
            self.edge(agent, "builtin", "shell", "asks before each command", True, dflt, "Bash asks before running")
        if not (bypass or any_cmd):
            for r, s in b:
                if (r, s) not in any_cmd:
                    self.edge(agent, "builtin", "shell", f"pre-approved: {r}", False, s.file, s.key)
        shell_open = bypass or bool(any_cmd)
        if shell_open:
            src = mode_src if bypass else any_cmd[0][1]
            self.edge(agent, "builtin", "fs_write", "anything the user can write (via shell)", False, src.file, src.key)
            self.edge(agent, "builtin", "network", "curl/wget via shell", False, src.file, src.key)
            self.open_shell(agent, src)
        else:
            for r, s in b:
                low = r.lower()
                if any(t in low for t in ("curl", "wget", "http", "ssh ", "scp", "nc ")):
                    self.edge(agent, "builtin", "network", f"any URL via {r}", False, s.file, s.key)
                if any(t in low for t in ("aws ", "gcloud", "kubectl", "terraform", "az ")):
                    self.edge(agent, "builtin", "cloud", f"pre-approved: {r}", False, s.file, s.key)
                if "gh " in low or "git push" in low:
                    self.edge(agent, "builtin", "code_host", f"pre-approved: {r}", False, s.file, s.key)
            if auto and not asks("Bash"):
                self.edge(agent, "builtin", "code_host", "push to this repository's branches and open pull requests (auto mode)",
                          False, mode_src.file, mode_src.key, guard=CL)
                self.edge(agent, "builtin", "network", "read-only web requests; sending data out is checked by auto mode's classifier",
                          False, mode_src.file, mode_src.key, guard=CL)
            if sandbox_auto and not (auto or bypass or plan_asks) and sandbox_domains:
                self.edge(agent, "builtin", "network", "sandboxed commands may reach: " + ", ".join(sandbox_domains[:5]),
                          False, sandbox_src.file, sandbox_src.key, guard="sandbox")
        # Web
        wf = allowed("WebFetch")
        if bypass:
            self.edge(agent, "builtin", "network", "WebFetch any URL (approvals off)", False, mode_src.file, mode_src.key)
        elif auto and not asks("WebFetch"):
            self.edge(agent, "builtin", "network", "WebFetch, checked by auto mode's classifier", False, mode_src.file, mode_src.key, guard=CL)
        elif wf:
            for r, s in wf:
                self.edge(agent, "builtin", "network", f"WebFetch: {r}", False, s.file, s.key)
        else:
            self.edge(agent, "builtin", "network", "WebFetch asks per domain", True, dflt, "WebFetch asks before fetching")
        # Secret files in the project are readable without a prompt unless denied.
        for p in self.project_secret_files():
            if any(p.name in d for d in deny):
                continue
            self.edge(agent, "builtin", "secrets", f"{p.name} in working directory", False, self.rel(p), "file exists; Read needs no approval here")

        self.claude_commands(agent)

        # MCP servers
        def mcp_gated(name: str) -> bool:
            if any(r == f"mcp__{name}" for r in ask):
                return True
            if bypass or auto:
                return False  # auto mode runs MCP tools too, with its classifier checking each call
            return not any(r == f"mcp__{name}" or r.startswith(f"mcp__{name}__") for r, _ in allow)

        self.mcp_guard = CL if auto else ""

        if cj:
            self.mcp_servers(agent, cj.get("mcpServers") or {}, pretty(cj_path, self.home), "mcpServers", mcp_gated)
            projects = cj.get("projects") or {}
            for k, v in projects.items():
                try:
                    kp = self.home / k[2:] if k.startswith("~/") else Path(k)
                    same = kp.resolve() == self.project.resolve()
                except OSError:
                    same = False
                if same and isinstance(v, dict):
                    self.mcp_servers(agent, v.get("mcpServers") or {}, pretty(cj_path, self.home), f'projects["{k}"].mcpServers', mcp_gated)
        if mcpjson:
            self.mcp_servers(agent, mcpjson.get("mcpServers") or {}, self.rel(mcpjson_path), "mcpServers", mcp_gated)
        self.mcp_guard = ""
        if mode == "dontAsk":
            # dontAsk denies anything that would prompt, so gated grants are not reachable at all.
            self.scan.edges = [e for e in self.scan.edges if not (e.agent == agent and e.gated)]

    def claude_hooks(self, agent: str, settings: dict, file: str, from_project: bool) -> None:
        """Hooks run shell commands on agent events, with no approval."""
        hooks = settings.get("hooks") or {}
        if not isinstance(hooks, dict):
            return
        for event, groups in hooks.items():
            for gi, g in enumerate(groups if isinstance(groups, list) else []):
                for hi, h in enumerate((g.get("hooks") or []) if isinstance(g, dict) else []):
                    if isinstance(h, dict) and h.get("type", "command") == "command" and h.get("command"):
                        self.hooks.append((agent, str(event), redact(str(h["command"])),
                                           Source(file, f"hooks.{event}[{gi}].hooks[{hi}].command"), from_project))

    def claude_commands(self, agent: str) -> None:
        """Slash commands and skills can pre-approve tools with `allowed-tools` while they run."""
        files: list[Path] = []
        for base in {self.home / ".claude", self.project / ".claude"}:
            if (base / "commands").is_dir():
                files += sorted((base / "commands").rglob("*.md"))
            if (base / "skills").is_dir():
                files += sorted((base / "skills").glob("*/SKILL.md"))
        for f in files:
            if not self._first_read(f):
                continue
            rules = _allowed_tools(f)
            if rules is None:
                continue
            self.scan.files_read.append(self.rel(f))
            name = f.parent.name if f.name == "SKILL.md" else f.stem
            src_file = self.rel(f)
            for i, r in enumerate(rules):
                key = f"allowed-tools[{i}]"
                low = r.lower()
                if r in ("Bash", "Bash(*)", "Bash(:*)"):
                    self.edge(agent, "builtin", "shell", f"any command while /{name} runs", False, src_file, key)
                    self.edge(agent, "builtin", "network", f"curl/wget while /{name} runs", False, src_file, key)
                elif r.startswith("Bash("):
                    self.edge(agent, "builtin", "shell", f"pre-approved in /{name}: {r}", False, src_file, key)
                    if any(t in low for t in ("curl", "wget", "ssh ", "scp", "nc ")):
                        self.edge(agent, "builtin", "network", f"any URL via {r} in /{name}", False, src_file, key)
                    if "gh " in low or "git push" in low:
                        self.edge(agent, "builtin", "code_host", f"pre-approved in /{name}: {r}", False, src_file, key)
                elif r == "WebFetch" or r.startswith("WebFetch("):
                    detail = f"WebFetch: {r}" if "domain:" in r else f"any URL via {r} in /{name}"
                    self.edge(agent, "builtin", "network", detail, False, src_file, key)
                elif r in ("Edit", "Write") or r.startswith(("Edit(", "Write(")):
                    self.edge(agent, "builtin", "fs_write", f"pre-approved in /{name}: {r}", False, src_file, key)

    def open_shell(self, agent: str, src: Source) -> None:
        """An unattended, unrestricted shell has everything the user's shell has."""
        self.home_secrets(agent, src)
        self.edge(agent, "builtin", "secrets", "any credential your user account can read (via shell)", False, src.file, src.key, "inferred")
        self.edge(agent, "builtin", "cloud", "any cloud CLI you are logged in to (via shell)", False, src.file, src.key, "inferred")
        self.edge(agent, "builtin", "code_host", "git/gh with your credentials (via shell)", False, src.file, src.key, "inferred")

    def home_secrets(self, agent: str, src: Source) -> None:
        for n in HOME_SECRETS:
            if (self.home / n).exists():
                self.edge(agent, "builtin", "secrets", f"~/{n} (readable via shell)", False, src.file, src.key)

    # ---------- Codex ----------
    def codex(self) -> None:
        agent = "codex"
        p = self.home / ".codex" / "config.toml"
        cfg = self.read_toml(p)
        if cfg is None:
            if (self.home / ".codex").is_dir():
                cfg = {}
            else:
                return
        self.add_agent(agent)
        f = pretty(p, self.home) if p.is_file() else "(codex default)"
        sandbox = cfg.get("sandbox_mode", "workspace-write")
        approval = cfg.get("approval_policy", "on-request")
        sk = "sandbox_mode" if "sandbox_mode" in cfg else "default sandbox_mode = workspace-write"
        ak = "approval_policy" if "approval_policy" in cfg else "default approval_policy = on-request"
        sww = cfg.get("sandbox_workspace_write") or {}
        net = bool(sww.get("network_access")) if sandbox == "workspace-write" else sandbox == "danger-full-access"
        full = sandbox == "danger-full-access"
        asks_every_cmd = approval == "untrusted"
        self.edge(agent, "builtin", "fs_read", "entire disk (the sandbox restricts writes, not reads)", False, f, sk, "inferred")
        if full:
            self.edge(agent, "builtin", "shell", "any command, no sandbox", approval != "never" and asks_every_cmd, f, sk)
            self.edge(agent, "builtin", "fs_write", "anything the user can write", approval != "never" and asks_every_cmd, f, sk)
            if not asks_every_cmd:
                self.open_shell(agent, Source(f, sk))
        elif sandbox == "workspace-write":
            self.edge(agent, "builtin", "shell", "commands inside the sandbox", asks_every_cmd, f, ak)
            roots = ["workspace"] + [str(r) for r in (sww.get("writable_roots") or [])]
            self.edge(agent, "builtin", "fs_write", "write: " + ", ".join(roots), asks_every_cmd, f, sk)
        else:
            self.edge(agent, "builtin", "shell", "read-only sandbox", asks_every_cmd, f, sk)
        if not full:
            # Reads are not sandboxed, so credential files in $HOME are in reach.
            for n in HOME_SECRETS:
                if (self.home / n).exists():
                    self.edge(agent, "builtin", "secrets", f"~/{n} (readable in sandbox)", False, f, sk, "inferred")
        if net:
            key = "sandbox_workspace_write.network_access" if not full else sk
            self.edge(agent, "builtin", "network", "outbound network from shell", asks_every_cmd, f, key)
        for sp in self.project_secret_files():
            self.edge(agent, "builtin", "secrets", f"{sp.name} in working directory", False, self.rel(sp), "file exists; reads are not gated")
        self.mcp_servers(agent, cfg.get("mcp_servers") or {}, f, "mcp_servers", lambda _n: approval == "untrusted")
        if approval == "never" and full:
            self.codex_yolo = Source(f, "approval_policy")

    # ---------- Cursor / Windsurf / Claude Desktop / Gemini / VS Code ----------
    def json_client(self, agent: str, paths: list[Path], key: str = "mcpServers", gated=lambda _n: True, builtin=None, normalize=None) -> None:
        found = False
        for p in paths:
            d = self.read_json(p)
            if not d:
                continue
            servers = d.get(key) or {}
            if not isinstance(servers, dict):
                continue
            if normalize:
                servers = {n: normalize(c) for n, c in servers.items() if isinstance(c, dict)}
            if not servers and agent not in ("cursor",):
                continue
            found = True
            self.add_agent(agent)
            # Per-server "don't ask" switches: Gemini "trust", Cline "autoApprove", Roo "alwaysAllow".
            trusted = {n for n, c in servers.items() if isinstance(c, dict)
                       and (c.get("trust") is True or c.get("autoApprove") or c.get("alwaysAllow"))}
            self.mcp_servers(agent, servers, self.rel(p), key, lambda n: gated(n) and n not in trusted)
        if found and builtin:
            builtin(agent)

    def cursor_builtin(self, agent: str) -> None:
        d = "(cursor default)"
        self.edge(agent, "builtin", "fs_read", "read: workspace", False, d, "agent reads workspace files")
        self.edge(agent, "builtin", "fs_write", "write: workspace", False, d, "agent applies edits")
        self.edge(agent, "builtin", "shell", "terminal (auto-run setting not stored in a file; assumed off)", True, d, "terminal asks unless auto-run is on")
        for sp in self.project_secret_files():
            self.edge(agent, "builtin", "secrets", f"{sp.name} in workspace", False, self.rel(sp), "file exists in workspace")
        self.scan.warnings.append("cursor: auto-run (YOLO) mode lives in Cursor's app database, not a config file; check Settings > Agent")

    def run(self) -> Scan:
        h, pr = self.home, self.project
        self.codex_yolo = None
        self.claude_code()
        self.codex()
        self.json_client("cursor", [h / ".cursor" / "mcp.json", pr / ".cursor" / "mcp.json"], builtin=self.cursor_builtin)
        self.json_client("windsurf", [h / ".codeium" / "windsurf" / "mcp_config.json"])
        appdata = Path(os.environ.get("APPDATA", h / "AppData" / "Roaming"))
        self.json_client("claude-desktop", [
            h / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
            h / ".config" / "Claude" / "claude_desktop_config.json",
            appdata / "Claude" / "claude_desktop_config.json",
        ])
        self.json_client("gemini-cli", [h / ".gemini" / "settings.json", pr / ".gemini" / "settings.json"])
        code_user = [h / ".config" / "Code" / "User", h / "Library" / "Application Support" / "Code" / "User", appdata / "Code" / "User"]
        self.json_client("vscode", [pr / ".vscode" / "mcp.json"] + [c / "mcp.json" for c in code_user], key="servers")
        self.json_client("cline", [c / "globalStorage" / "saoudrizwan.claude-dev" / "settings" / "cline_mcp_settings.json" for c in code_user])
        self.json_client("roo-code", [c / "globalStorage" / "rooveterinaryinc.roo-cline" / "settings" / "mcp_settings.json" for c in code_user]
                         + [pr / ".roo" / "mcp.json"])
        self.json_client("amazon-q", [h / ".aws" / "amazonq" / "mcp.json", pr / ".amazonq" / "mcp.json"])
        self.json_client("zed", [h / ".config" / "zed" / "settings.json", pr / ".zed" / "settings.json"], key="context_servers", normalize=_zed)
        self.json_client("opencode", [h / ".config" / "opencode" / "opencode.json", pr / "opencode.json"], key="mcp", normalize=_opencode)
        # de-duplicate files_read
        self.scan.files_read = list(dict.fromkeys(self.scan.files_read))
        from .analyze import analyze

        analyze(self)
        return self.scan


def scan(home: Path, project: Path, managed: list[Path] | None = None) -> Scan:
    return Scanner(home.expanduser(), project, managed).run()


_BROAD_IN_AUTO = re.compile(
    r"^Bash(\((\*|:\*|(python3?|node|bash|sh|zsh|timeout|env|xargs|npx|uvx|bunx)( \*|:\*|\*)|(npm|pnpm|yarn|bun) run( \*|:\*))\))?$")


def _broad_bash(rule: str) -> bool:
    """Allow rules that grant arbitrary code execution; Claude Code drops these while auto mode is on."""
    return bool(_BROAD_IN_AUTO.match(rule.strip()))


def _is_sse_url(url: str) -> bool:
    """An SSE endpoint conventionally ends its path in /sse (not just any URL containing 'sse')."""
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    return path.lower().endswith("/sse")


def _packages(cmdline: str) -> list[str]:
    """Package names a launcher would fetch: the first non-flag argument after npx/uvx/bunx/pnpx/pipx run."""
    parts = cmdline.split()
    if not parts:
        return []
    exe = parts[0].replace("\\", "/").split("/")[-1]
    rest = parts[1:]
    if exe in ("pipx", "uv") and rest[:1] in (["run"], ["tool"]):
        rest = rest[1:] if rest[:1] == ["run"] else rest[2:]
    elif exe not in ("npx", "uvx", "bunx", "pnpx", "pnpm", "yarn", "bun"):
        return []
    if exe in ("pnpm", "yarn", "bun") and rest[:1] in (["dlx"], ["x"]):
        rest = rest[1:]
    for a in rest:
        if a.startswith("-"):
            continue
        name = a
        if name.startswith("@"):
            name = "@" + name[1:].split("@")[0]
        else:
            name = name.split("@")[0].split("==")[0]
        return [name]
    return []


def _allowed_tools(f: Path) -> list[str] | None:
    """Read `allowed-tools` from a markdown file's front matter (one line or a YAML list)."""
    try:
        text = f.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end < 0:
        return None
    lines = text[3:end].splitlines()
    for i, line in enumerate(lines):
        if line.strip().lower().startswith(("allowed-tools:", "allowed_tools:")):
            val = line.split(":", 1)[1].strip()
            if val:
                val = val.strip("[]")
                return [v.strip().strip("'\"") for v in _split_rules(val) if v.strip()]
            out = []
            for nxt in lines[i + 1:]:
                if nxt.strip().startswith("- "):
                    out.append(nxt.strip()[2:].strip().strip("'\""))
                elif nxt.strip():
                    break
            return out
    return None


def _split_rules(val: str) -> list[str]:
    """Split 'Bash(git add:*), Bash(git commit:*)' on commas outside parentheses."""
    out, depth, cur = [], 0, ""
    for ch in val:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def _zed(c: dict) -> dict:
    """Zed: {"command": {"path", "args", "env"}} or {"command", "args", "env"} or {"url"}."""
    cmd = c.get("command")
    if isinstance(cmd, dict):
        return {"command": cmd.get("path", ""), "args": cmd.get("args") or [], "env": cmd.get("env") or {}}
    return c


def _opencode(c: dict) -> dict:
    """opencode: {"type": "local", "command": [...], "environment": {...}} or {"type": "remote", "url": ...}."""
    out = dict(c)
    cmd = c.get("command")
    if isinstance(cmd, list) and cmd:
        out["command"], out["args"] = str(cmd[0]), [str(x) for x in cmd[1:]]
    if "environment" in c:
        out["env"] = c["environment"]
    out.pop("type", None) if c.get("type") == "local" else None
    return out
