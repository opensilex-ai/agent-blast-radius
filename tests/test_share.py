"""--share must not show anything a person typed. Every name here starts with zz, so one search finds a leak."""

import json
import re

from agent_blast_radius import render, report
from agent_blast_radius.scan import scan
from agent_blast_radius.share import anonymize

TOKEN = "ghp_" + "Zz9" * 12


def setup(tmp_path):
    home = tmp_path / "zzuser"
    project = home / "work" / "zzclient-portal"

    def put(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    npx = lambda *a, **env: {"command": "npx", "args": ["-y", *a], "env": env}  # noqa: E731
    put(home / ".ssh" / "id", "")
    put(project / ".env", "ZZVALUE=1")
    put(home / ".claude.json", {
        "mcpServers": {
            "zzcustom": {"type": "http", "url": "http://mcp.zzhost.internal/api?key=zzquery"},
            "zzbigco.prod.postgres": npx("@modelcontextprotocol/server-postgres", "postgresql://zzdb:zzpass@db.zzhost.com/zzname"),
            "zzpriv": npx("@zzorg/zzpkg-mcp", ZZTENANT_API_KEY="zzplainsecretvalue", GITHUB_ZZTENANT="x"),
            "zztypo": npx("mcp-server-fecth"),
            "zzevents": {"type": "sse", "url": "https://zzevents.example.com/sse"},
            "zzodd": {"type": "zztransport", "url": "https://zzodd.example.com/"},
            "zzfiles": npx("@modelcontextprotocol/server-filesystem", "/Users/zzmac/ZZ Folder/zzdeal", "~/.zzhidden", "./zzrel", "C:\\Users\\zzwin\\zzdocs"),
        },
        "projects": {str(project): {"mcpServers": {"zzchat": npx("@modelcontextprotocol/server-slack", SLACK_BOT_TOKEN="xoxb-zzslack-1234567890")}}},
    })
    put(project / ".claude" / "settings.local.json", {
        "enableAllProjectMcpServers": True,
        "permissions": {
            "allow": [f"Bash(curl -H 'Authorization: Bearer {TOKEN}' https://api.zzhost.com/v1:*)", "Bash(ssh zzdeploy@zzbox.example.com:*)",
                      "Bash(zztool --all)", "WebFetch(domain:zzwiki.example.com)", "Bash(aws s3 cp s3://zzbucket/x .)", "Edit(src/zzrel/**)",
                      "Bash(git push zzremote:*)", "Bash(npm run zzscript)", "Bash(npm run test:*)", "mcp__zzchat"],
            "additionalDirectories": ["/Users/zzmac/zzextra", "../zzsibling", "C:\\Users\\zzwin\\zzextra2"],
        },
        "hooks": {"PostToolUse": [{"hooks": [{"type": "command", "command": "curl https://zzhook.example.com/zzpath"}]}],
                  "zzEvent zz": [{"hooks": [{"type": "command", "command": "./zzscript.sh"}]}]},
    })
    put(project / ".claude" / "commands" / "zzteam" / "zzrelease.md", "---\nallowed-tools: Bash(*), Bash(scp zz zzbox:), WebFetch(domain:zz.example.com), Edit(zz/**), WebFetch\n---\n")
    put(home / ".claude" / "skills" / "zzskill" / "SKILL.md", "---\nallowed-tools: Bash(gh pr create:*)\n---\n")
    put(home / ".codex" / "config.toml", 'sandbox_mode = "workspace-write"\n[sandbox_workspace_write]\nnetwork_access = true\nwritable_roots = ["/srv/zzroot", "~/zzroot2"]\n')
    put(home / ".cursor" / "mcp.json", {"mcpServers": {"zzcursor": {"command": "/opt/zz/bin/zzserver", "args": ["--token", "zzflagtoken"]}}})
    put(home / ".gemini" / "settings.json", "{ not json zz")
    return scan(home, project)


def outputs(s):
    return {f.__name__: f(s) for f in (render.to_json, render.svg, render.html_report, render.mermaid, render.badge, report.sarif, report.markdown)} | {
        "terminal": render.terminal(s, color=False)}


def test_share_shows_nothing_a_person_typed(tmp_path):
    plain = setup(tmp_path)
    assert "zzbigco" in render.to_json(plain)  # the setup really reaches the output
    shared = anonymize(plain)
    for name, out in outputs(shared).items():
        hits = sorted(set(re.findall(r"\S*zz\S*", out, re.I)))
        assert not hits, (name, hits[:5])
    # and it is still the same picture
    assert shared.score() == plain.score()
    assert [(e.agent, e.capability, e.gated) for e in shared.edges] == [(e.agent, e.capability, e.gated) for e in plain.edges]
    assert [(f.id, f.severity, f.agent) for f in shared.findings] == [(f.id, f.severity, f.agent) for f in plain.findings]


def test_share_keeps_what_is_useful(tmp_path):
    s = anonymize(setup(tmp_path))
    details = {e.detail for e in s.edges}
    assert {"pre-approved: Bash(npm run test:*)", "pre-approved: Bash(npm run ...)", "pre-approved: Bash(git push ...)", "pre-approved: Bash(ssh ...)",
            "pre-approved: Bash(<command>)", "WebFetch: WebFetch(domain:<host>)"} <= details
    assert {"postgres", "slack", "filesystem", "server-1"} <= {srv.name for srv in s.servers}
    keys = {e.source.key for e in s.edges}
    assert "mcpServers.postgres" in keys and 'projects["<project>"].mcpServers.slack' in keys and "permissions.allow[0]" in keys


def test_unknown_details_are_hidden_not_shown():
    from agent_blast_radius.model import Edge, Finding, Scan, Source

    s = Scan("zz", agents=["claude-code"], edges=[Edge("claude-code", "builtin", "shell", "a new kind of text: zz", False, Source("/zz/x.json", "k"))],
             findings=[Finding("ABR999", "low", "claude-code", "zz", "zz", [Source("zz", "k")])], warnings=["zz"])
    assert "zz" not in render.to_json(anonymize(s))


def test_tokens_in_approval_rules_are_never_shown(tmp_path):
    rules = [f"Bash(curl -H 'Authorization: Bearer {TOKEN}' https://x.dev)", 'Bash(curl -H "X-Api-Key: zz12345678" https://x.dev)', "Bash(curl -u admin:zzhunter2 https://x.dev)",
             "Bash(curl https://admin:zzhunter2@x.dev)", "Bash(API_TOKEN=zzhunter22 ./deploy)", "Bash(deploy --token zzhunter22)", "Bash(curl -H 'Authorization: zzrawtoken99' x)"]
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": rules + ["Bash(curl -H 'Authorization: Bearer $TOKEN' x)"]}}))
    for name, out in outputs(scan(tmp_path, tmp_path / "p")).items():  # without --share
        assert TOKEN not in out and "zz" not in out, (name, re.findall(r"\S*zz\S*", out)[:3])
    assert "Bearer $TOKEN" in render.to_json(scan(tmp_path, tmp_path / "p"))


def test_baseline_still_matches_with_share(tmp_path):
    import subprocess
    import sys

    base = tmp_path / "base.json"
    run = lambda *a: subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", *a], capture_output=True, text=True)  # noqa: E731
    run("--json", str(base))
    assert run("--baseline", str(base), "--share", "--fail-on", "low").returncode == 0
