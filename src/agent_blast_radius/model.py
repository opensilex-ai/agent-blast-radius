"""Data model. Every edge carries the config file and key that grants it."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

# The things an agent can reach. Order is the order they are drawn in.
CAPABILITIES: dict[str, str] = {
    "shell": "Run shell commands",
    "fs_write": "Write or delete local files",
    "fs_read": "Read local files",
    "secrets": "Credentials in reach",
    "code_host": "Code hosting (repos, PRs, issues)",
    "messaging": "Send messages (chat, email)",
    "data_store": "Databases and data warehouses",
    "docs": "Docs and knowledge bases",
    "cloud": "Cloud infrastructure",
    "payments": "Money movement",
    "browser": "Drive a web browser",
    "network": "Make arbitrary network requests",
}

# Weight of each kind of access in the score: how bad it is if an injected agent uses it.
WEIGHTS: dict[str, int] = {
    "shell": 16, "payments": 16, "secrets": 14, "cloud": 12, "network": 10, "messaging": 8,
    "code_host": 8, "data_store": 8, "fs_write": 6, "browser": 6, "docs": 4, "fs_read": 2,
}


NARROW = ("pre-approved", "WebFetch: WebFetch(domain", "commands inside the sandbox", "read-only sandbox")


def _factor(e: "Edge") -> float:
    """Gated access counts 20%; unattended but narrow or still checked (classifier, sandbox) 50%; unattended full access 100%."""
    if e.gated:
        return 0.2
    if getattr(e, "guard", ""):
        return 0.5
    return 0.5 if e.detail.startswith(NARROW) else 1.0


def grade(score: int) -> str:
    return "critical" if score >= 75 else "high" if score >= 50 else "moderate" if score >= 25 else "low"


# Capabilities that bring text written by someone else into the agent's context.
UNTRUSTED_INPUT = {"browser", "network", "messaging", "code_host", "docs"}
# Capabilities that expose private data.
PRIVATE_DATA = {"fs_read", "secrets", "data_store", "docs", "messaging", "code_host"}
# Capabilities that can send data out of the machine.
EXFIL = {"network", "browser", "messaging", "code_host", "shell"}


@dataclass(frozen=True)
class Source:
    """Where a fact came from: a file and a key path inside it."""

    file: str
    key: str

    def __str__(self) -> str:
        return f"{self.file} :: {self.key}"


@dataclass
class Edge:
    agent: str  # e.g. "claude-code"
    via: str  # "builtin" or the MCP server name
    capability: str  # key of CAPABILITIES
    detail: str  # human-readable scope, e.g. "write: ~/work"
    gated: bool  # True if a human must approve each use
    source: Source
    confidence: str = "known"  # "known" (catalog/config) or "inferred" (name/env heuristics)
    guard: str = ""  # what still checks an unattended grant: "classifier" (Claude Code auto mode), "sandbox", "mode"


@dataclass
class Server:
    agent: str
    name: str
    transport: str  # stdio | http | sse
    target: str  # command line or URL, secrets redacted
    env_names: list[str]
    source: Source
    identified_as: str | None = None  # catalog id, if recognised


@dataclass
class Finding:
    id: str  # e.g. "ABR001"
    severity: str  # high | medium | low
    agent: str
    title: str
    why: str
    evidence: list[Source] = field(default_factory=list)
    fix: str = ""  # the smallest config change that removes the finding
    fingerprint: str = ""  # stable across runs; used by --baseline and SARIF
    suppressed: bool = False  # True if the fingerprint is in the --baseline file


@dataclass
class Scan:
    root: str
    agents: list[str] = field(default_factory=list)
    files_read: list[str] = field(default_factory=list)
    servers: list[Server] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from . import SCHEMA_VERSION, __version__

        d = asdict(self)
        d["schema"] = SCHEMA_VERSION
        d["tool_version"] = __version__
        d["summary"] = self.summary()
        return d

    def reach(self, agent: str | None = None) -> dict[str, list[Edge]]:
        out: dict[str, list[Edge]] = {}
        for e in self.edges:
            if agent and e.agent != agent:
                continue
            out.setdefault(e.capability, []).append(e)
        return out

    def score(self) -> int:
        """Blast radius score, 0 (nothing reachable) to 100. Higher is worse. See SPEC.md."""
        total = 0.0
        for cap, w in WEIGHTS.items():
            es = [e for e in self.edges if e.capability == cap]
            if es:
                total += w * max(_factor(e) for e in es)
        return min(100, round(total * 100 / sum(WEIGHTS.values())))

    def summary(self) -> dict:
        caps = {e.capability for e in self.edges}
        ungated = {e.capability for e in self.edges if not e.gated}
        return {
            "agents": len(self.agents),
            "mcp_servers": len(self.servers),
            "capabilities_reached": len(caps),
            "capabilities_without_approval": len(ungated),
            "edges": len(self.edges),
            "edges_with_source": sum(1 for e in self.edges if e.source.file and e.source.key),
            "score": self.score(),
            "findings": {s: sum(1 for f in self.findings if f.severity == s and not f.suppressed) for s in ("high", "medium", "low")},
            "suppressed": sum(1 for f in self.findings if f.suppressed),
        }
