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
            "findings": {s: sum(1 for f in self.findings if f.severity == s) for s in ("high", "medium", "low")},
        }
