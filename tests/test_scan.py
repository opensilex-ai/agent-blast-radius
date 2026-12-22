import json
import shutil
import subprocess
import sys
from importlib import resources
from pathlib import Path

from agent_blast_radius import render
from agent_blast_radius.model import CAPABILITIES
from agent_blast_radius.scan import scan

DEMO = Path(str(resources.files("agent_blast_radius") / "demo"))


def demo():
    return scan(DEMO / "home", DEMO / "home" / "work" / "acme-api")


def test_demo_numbers_are_stable():
    s = demo().summary()
    assert s["agents"] == 3
    assert s["mcp_servers"] == 9
    assert s["capabilities_reached"] == 11
    assert s["capabilities_without_approval"] == 9


def test_every_edge_cites_its_source():
    s = demo()
    assert s.edges
    for e in s.edges:
        assert e.source.file and e.source.key, e
        assert e.capability in CAPABILITIES
    assert s.summary()["edges_with_source"] == len(s.edges)


def test_every_cited_file_was_read_or_is_a_documented_default():
    s = demo()
    for e in s.edges:
        f = e.source.file
        assert f.startswith("(") or f in s.files_read or f.startswith("./.env"), f


def test_no_secret_value_in_any_output():
    s = demo()
    for out in (render.to_json(s), render.svg(s), render.html_report(s), render.mermaid(s), render.terminal(s, color=False)):
        assert "demo-not-a-real-key" not in out


def test_expected_findings():
    ids = {(f.id, f.agent) for f in demo().findings}
    assert ("ABR001", "claude-code") in ids  # slack + .env + curl, all unattended
    assert ("ABR001", "codex") in ids  # network_access = true
    assert ("ABR003", "claude-code") in ids  # plaintext STRIPE_SECRET_KEY
    assert ("ABR004", "claude-code") in ids  # stripe
    assert ("ABR006", "cursor") in ids  # plain http
    assert ("ABR008", "cursor") in ids  # unknown server
    # pinned packages are not flagged
    assert not any(f.id == "ABR007" and "postgres" in f.title for f in demo().findings)


def test_empty_home(tmp_path):
    s = scan(tmp_path, tmp_path)
    assert s.agents == [] and s.edges == [] and s.findings == []


def test_bypass_permissions(tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    s = scan(tmp_path, tmp_path)
    assert any(f.id == "ABR002" for f in s.findings)
    assert all(not e.gated for e in s.edges)


def test_codex_full_access(tmp_path):
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex" / "config.toml").write_text('approval_policy = "never"\nsandbox_mode = "danger-full-access"\n')
    s = scan(tmp_path, tmp_path)
    assert any(f.id == "ABR002" and f.agent == "codex" for f in s.findings)


def test_jsonc_and_disabled_servers(tmp_path):
    (tmp_path / ".cursor").mkdir()
    (tmp_path / ".cursor" / "mcp.json").write_text('{ // c\n "mcpServers": { "a": {"command":"npx","args":["@stripe/mcp@1.0.0"]}, "b": {"command":"x","disabled": true}, }\n}')
    s = scan(tmp_path, tmp_path)
    assert [v.name for v in s.servers] == ["a"]
    assert any(e.capability == "payments" for e in s.edges)


def test_cli_demo_json():
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--format", "json"], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    assert d["schema"] == "abr/v0.1"
    assert d["summary"]["capabilities_without_approval"] == 9


def test_cli_fail_on(tmp_path):
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", "--fail-on", "high"], capture_output=True, text=True)
    assert r.returncode == 1
