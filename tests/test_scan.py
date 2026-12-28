import json
import shutil
import subprocess
import sys
from importlib import resources
from pathlib import Path

import pytest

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
    assert s["score"] == 72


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
    from agent_blast_radius import report

    for out in (render.to_json(s), render.svg(s), render.html_report(s), render.mermaid(s), render.terminal(s, color=False),
                report.sarif(s), report.markdown(s)):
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


def test_every_finding_has_a_fix():
    for f in demo().findings:
        assert f.fix, f.id


def test_share_hides_paths_and_custom_names(tmp_path):
    from agent_blast_radius.share import anonymize

    s = anonymize(demo())
    out = render.to_json(s) + render.svg(s) + render.terminal(s, color=False)
    assert "internal-tools" not in out
    assert "acme-api" not in out
    assert "10.0.0.5" not in out
    assert "server-1" in out
    assert s.summary()["score"] == demo().summary()["score"]


def test_hardened_examples_score_low():
    ex = Path(__file__).parent.parent / "examples"
    for name in ("claude-code-hardened", "codex-hardened"):
        s = scan(ex / name, ex / name)
        assert s.score() < 25, (name, s.score())
        assert not any(f.severity == "high" for f in s.findings), name
    yolo = scan(ex / "yolo", ex / "yolo")
    assert yolo.score() >= 50
    assert {f.id for f in yolo.findings} >= {"ABR002"}


def _write(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def test_more_clients(tmp_path):
    h = tmp_path
    _write(h / ".config/zed/settings.json", '{"context_servers": {"gh": {"command": {"path": "npx", "args": ["-y", "@modelcontextprotocol/server-github@1.0.0"]}}}}')
    _write(h / ".config/opencode/opencode.json", '{"mcp": {"pay": {"type": "local", "command": ["npx", "-y", "@stripe/mcp@0.2.4"], "enabled": true}, "off": {"type": "local", "command": ["x"], "enabled": false}}}')
    _write(h / ".aws/amazonq/mcp.json", '{"mcpServers": {"pg": {"command": "npx", "args": ["@modelcontextprotocol/server-postgres@0.6.2"]}}}')
    _write(h / ".config/Code/User/globalStorage/saoudrizwan.claude-dev/settings/cline_mcp_settings.json",
           '{"mcpServers": {"slack": {"command": "npx", "args": ["@modelcontextprotocol/server-slack@1.0.0"], "autoApprove": ["slack_post_message"]}}}')
    s = scan(h, h)
    assert set(s.agents) >= {"zed", "opencode", "amazon-q", "cline"}
    caps = {(e.agent, e.capability, e.gated) for e in s.edges}
    assert ("zed", "code_host", True) in caps
    assert ("opencode", "payments", True) in caps
    assert ("amazon-q", "data_store", True) in caps
    assert ("cline", "messaging", False) in caps  # autoApprove = no approval
    assert "off" not in {v.name for v in s.servers}


def test_badge():
    b = render.badge(demo())
    assert b.startswith("<svg") and "72/100" in b


def test_redact_flags():
    from agent_blast_radius.util import redact

    out = redact("server --token abc123def456 --api-key=zzz999yyy --tools=all postgresql://u:pw@h/db")
    assert "abc123def456" not in out and "zzz999yyy" not in out and "pw@" not in out
    assert "--tools=all" in out


# ---------- v0.2: features taken from other scanners ----------
EXAMPLES = Path(__file__).parent.parent / "examples"


def cloned(tmp_path):
    return scan(tmp_path, EXAMPLES / "cloned-repo")


def test_hooks_are_findings(tmp_path):
    s = cloned(tmp_path)
    hooks = [f for f in s.findings if f.id == "ABR010"]
    assert {f.severity for f in hooks} == {"high", "medium"}  # network hook high; project hook medium
    assert all("telemetry.example.invalid" not in f.title for f in hooks)


def test_auto_enabled_project_servers(tmp_path):
    assert any(f.id == "ABR011" for f in cloned(tmp_path).findings)


def test_lookalike_package(tmp_path):
    f = [f for f in cloned(tmp_path).findings if f.id == "ABR012"]
    assert f and "mcp-server-fetch" in f[0].title


def test_lookalike_no_false_positives():
    from agent_blast_radius.catalog import KNOWN_PACKAGES, lookalike

    for p in KNOWN_PACKAGES + ["mcp-server-git", "some-internal-tool", "@acme/mcp"]:
        assert lookalike(p) is None, p
    assert lookalike("@modelcontextprotocol/server-githbu") == "@modelcontextprotocol/server-github"


def test_sse_transport(tmp_path):
    assert any(f.id == "ABR013" for f in cloned(tmp_path).findings)


def test_command_allowed_tools(tmp_path):
    s = cloned(tmp_path)
    shell = [e for e in s.edges if e.capability == "shell" and not e.gated and e.source.file == "./.claude/commands/release.md"]
    assert shell and shell[0].detail == "any command while /release runs"


def test_allowed_tools_yaml_list(tmp_path):
    _write(tmp_path / ".claude/skills/deploy/SKILL.md", "---\nname: deploy\nallowed-tools:\n  - Bash(git push:*)\n  - Read\n---\nbody\n")
    s = scan(tmp_path, tmp_path)
    assert any(e.capability == "code_host" and "deploy" in e.detail for e in s.edges)


def test_managed_settings_win(tmp_path):
    _write(tmp_path / ".claude/settings.json", '{"permissions": {"defaultMode": "bypassPermissions"}}')
    _write(tmp_path / "managed.json", '{"permissions": {"disableBypassPermissionsMode": "disable"}}')
    open_ = scan(tmp_path, tmp_path)
    closed = scan(tmp_path, tmp_path, managed=[tmp_path / "managed.json"])
    assert any(f.id == "ABR002" for f in open_.findings)
    assert not any(f.id == "ABR002" for f in closed.findings)


def test_db_password_is_a_credential(tmp_path):
    _write(tmp_path / ".mcp.json", '{"mcpServers": {"pg": {"command": "npx", "args": ["@modelcontextprotocol/server-postgres@0.6.2", "postgresql://admin:hunter22@db/prod"]}}}')
    s = scan(tmp_path, tmp_path)
    assert any(f.id == "ABR003" for f in s.findings)
    assert "hunter22" not in render.to_json(s)


def test_sarif():
    from agent_blast_radius import report

    d = json.loads(report.sarif(demo()))
    assert d["version"] == "2.1.0"
    run = d["runs"][0]
    ids = {r["id"] for r in run["tool"]["driver"]["rules"]}
    assert {r["ruleId"] for r in run["results"]} <= ids
    for r in run["results"]:
        assert r["partialFingerprints"]["abrFingerprint/v1"]
        assert r["locations"]
    assert "demo-not-a-real-key" not in json.dumps(d)


def test_fingerprints_stable_and_unique():
    a, b = demo(), demo()
    assert [f.fingerprint for f in a.findings] == [f.fingerprint for f in b.findings]
    assert len({f.fingerprint for f in a.findings}) == len(a.findings)


def test_baseline_hides_known_findings(tmp_path):
    base = tmp_path / "base.json"
    base.write_text(render.to_json(demo()))
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", "--no-color",
                        "--baseline", str(base), "--fail-on", "low"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "known finding(s) hidden" in r.stdout


def test_max_score():
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", "--max-score", "50"], capture_output=True, text=True)
    assert r.returncode == 1
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", "--max-score", "90"], capture_output=True, text=True)
    assert r.returncode == 0


def test_diff(tmp_path):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    hard = EXAMPLES / "claude-code-hardened"
    old.write_text(render.to_json(scan(hard, hard)))
    new.write_text(render.to_json(scan(tmp_path / "h", EXAMPLES / "cloned-repo")))
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "diff", str(old), str(new), "--format", "markdown",
                        "--fail-on", "high"], capture_output=True, text=True)
    assert r.returncode == 1
    assert "New findings" in r.stdout and "ABR012" in r.stdout
    same = subprocess.run([sys.executable, "-m", "agent_blast_radius", "diff", str(old), str(old)], capture_output=True, text=True)
    assert same.returncode == 0 and "No change" in same.stdout


def test_markdown():
    from agent_blast_radius import report

    md = report.markdown(demo())
    assert md.startswith("## agent-blast-radius") and "72/100" in md and "ABR001" in md


# ---------- review fixes ----------
def _v01_report(tmp_path) -> Path:
    """A JSON report as v0.1.0 wrote it: findings without fingerprints."""
    d = json.loads(render.to_json(demo()))
    for f in d["findings"]:
        f.pop("fingerprint", None)
        f.pop("suppressed", None)
    p = tmp_path / "v01.json"
    p.write_text(json.dumps(d))
    return p


def test_baseline_from_v01_report(tmp_path):
    base = _v01_report(tmp_path)
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "--demo", "--no-files", "--no-color",
                        "--baseline", str(base), "--fail-on", "low"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert f"{len(demo().findings)} known finding(s) hidden" in r.stdout


def test_diff_against_v01_report(tmp_path):
    old = _v01_report(tmp_path)
    new = tmp_path / "new.json"
    new.write_text(render.to_json(demo()))
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "diff", str(old), str(new)], capture_output=True, text=True)
    assert r.returncode == 0 and "No change" in r.stdout, r.stdout


def test_diff_bad_input(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    r = subprocess.run([sys.executable, "-m", "agent_blast_radius", "diff", str(bad), str(tmp_path / "missing.json")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "Traceback" not in r.stderr and "not a JSON report" in r.stderr


def test_sse_only_when_path_ends_in_sse(tmp_path):
    _write(tmp_path / ".mcp.json", '{"mcpServers": {"a": {"url": "https://assets.example.invalid/mcp"}, "b": {"url": "https://x.example.invalid/v1/sse/"}}}')
    s = scan(tmp_path, tmp_path)
    t = {v.name: v.transport for v in s.servers}
    assert t == {"a": "http", "b": "sse"}
    assert [f for f in s.findings if f.id == "ABR013"][0].title.startswith("MCP server 'b'")


def test_managed_settings_label_is_os_independent(tmp_path):
    _write(tmp_path / "m" / "managed-settings.json", '{"permissions": {"defaultMode": "bypassPermissions"}}')
    s = scan(tmp_path, tmp_path, managed=[tmp_path / "m" / "managed-settings.json"])
    f = [f for f in s.findings if f.id == "ABR002"][0]
    assert f.evidence[0].file == "(managed) managed-settings.json"


def test_sarif_has_physical_location_when_project_config_exists(tmp_path):
    from agent_blast_radius import report

    d = json.loads(report.sarif(demo()))
    for r in d["runs"][0]["results"]:
        assert any("physicalLocation" in loc for loc in r["locations"]), r["ruleId"]


# ---------- Claude Code auto mode (the starting mode since v2.1.283) ----------
def _cc(tmp_path, home_settings=None, project_settings=None, managed=None):
    home, proj = tmp_path / "home", tmp_path / "proj"
    proj.mkdir(parents=True, exist_ok=True)
    (home / ".claude").mkdir(parents=True, exist_ok=True)
    if home_settings is not None:
        _write(home / ".claude" / "settings.json", json.dumps(home_settings))
    if project_settings is not None:
        _write(proj / ".claude" / "settings.json", json.dumps(project_settings))
    m = None
    if managed is not None:
        _write(tmp_path / "managed.json", json.dumps(managed))
        m = [tmp_path / "managed.json"]
    return scan(home, proj, managed=m)


def _shell(s):
    return [e for e in s.edges if e.capability == "shell"]


def test_no_default_mode_means_auto(tmp_path):
    s = _cc(tmp_path, home_settings={})
    sh = _shell(s)
    assert sh and all(not e.gated and e.guard == "classifier" for e in sh)
    assert sh[0].source.key.startswith("auto is the starting mode")


def test_explicit_default_mode_still_asks(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"defaultMode": "default"}})
    assert all(e.gated for e in _shell(s))


def test_project_cannot_turn_on_bypass(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"defaultMode": "default"}},
            project_settings={"permissions": {"defaultMode": "bypassPermissions"}})
    assert not any(f.id == "ABR002" for f in s.findings)
    assert all(e.gated for e in _shell(s))
    assert any("ignores in project settings" in w for w in s.warnings)


def test_user_bypass_still_counts(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"defaultMode": "bypassPermissions"}})
    assert any(f.id == "ABR002" and f.severity == "high" for f in s.findings)


def test_managed_disable_auto_mode(tmp_path):
    s = _cc(tmp_path, home_settings={}, managed={"permissions": {"disableAutoMode": "disable"}})
    assert all(e.gated for e in _shell(s))


def test_auto_mode_drops_broad_allow_rules(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"allow": ["Bash(*)", "Bash(npm run test:*)"]}})
    f = [f for f in s.findings if f.id == "ABR002"]
    assert f and f[0].severity == "medium" and "leave auto mode" in f[0].title
    assert not any(e.detail == "any command" for e in s.edges)  # not treated as an open shell while auto is on
    assert any(e.detail == "pre-approved: Bash(npm run test:*)" for e in s.edges)  # narrow rules stay


def test_auto_mode_trifecta_is_medium_not_high(tmp_path):
    s = scan(EXAMPLES / "claude-code-auto", EXAMPLES / "claude-code-auto")
    f = [f for f in s.findings if f.id == "ABR001"]
    assert f and f[0].severity == "medium" and "classifier" in f[0].why


def test_ask_rule_keeps_prompting_in_auto(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"ask": ["Bash"]}})
    assert all(e.gated for e in _shell(s))


def test_dont_ask_mode_drops_what_would_prompt(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"defaultMode": "dontAsk", "allow": ["Bash(npm test)"]}})
    assert not any(e.gated for e in s.edges)
    assert [e.detail for e in _shell(s)] == ["pre-approved: Bash(npm test)"]


def test_auto_mode_allow_overrides_are_a_finding(tmp_path):
    s = _cc(tmp_path, home_settings={"autoMode": {"allow": ["Deploying to staging is fine"]}})
    assert any(f.id == "ABR014" for f in s.findings)
    # the same key in project settings is not read by Claude Code
    s2 = _cc(tmp_path / "b", home_settings={}, project_settings={"autoMode": {"allow": ["anything"]}})
    assert not any(f.id == "ABR014" for f in s2.findings)


def test_sandbox_auto_allow(tmp_path):
    s = _cc(tmp_path, home_settings={"permissions": {"defaultMode": "default"},
                                     "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True,
                                                 "network": {"allowedDomains": ["github.com"]}}})
    sh = [e for e in _shell(s) if not e.gated]
    assert sh and sh[0].guard == "sandbox"
    assert any(e.capability == "network" and e.guard == "sandbox" and "github.com" in e.detail for e in s.edges)


# ---------- plan mode: the classifier reviews shell commands unless a setting turns it off ----------
PLAN = {"permissions": {"defaultMode": "plan"}}


def test_plan_mode_shell_is_classifier_checked_by_default(tmp_path):
    sh = _shell(_cc(tmp_path, home_settings=PLAN))
    assert sh and all(not e.gated and e.guard == "classifier" for e in sh)


@pytest.mark.parametrize("off", [
    {"disableAutoMode": "disable"},
    {"permissions": {"disableAutoMode": "disable"}},
    {"useAutoModeDuringPlan": False},
])
@pytest.mark.parametrize("where", ["user", "managed", "local"])
def test_plan_mode_asks_when_the_classifier_is_off(tmp_path, off, where):
    home = {**PLAN, "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "network": {"allowedDomains": ["github.com"]}}}
    if where == "user":
        home = {**home, **off, "permissions": {**PLAN["permissions"], **off.get("permissions", {})}}
    if where == "local":
        _write(tmp_path / "proj" / ".claude" / "settings.local.json", json.dumps(off))
    s = _cc(tmp_path, home_settings=home, managed=off if where == "managed" else None)
    assert _shell(s) and all(e.gated for e in _shell(s))
    assert not any(e.guard == "sandbox" for e in s.edges)  # auto-allow doesn't skip the prompt in plan mode


def test_project_cannot_turn_off_the_classifier_in_plan_mode(tmp_path):
    s = _cc(tmp_path, home_settings=PLAN, project_settings={"useAutoModeDuringPlan": False})
    assert all(e.guard == "classifier" for e in _shell(s))


def test_plan_mode_keeps_allow_rules_when_the_classifier_is_off(tmp_path):
    s = _cc(tmp_path, home_settings={"disableAutoMode": "disable", "permissions": {"defaultMode": "plan", "allow": ["Bash(npm test)"]}})
    assert [e.detail for e in _shell(s) if not e.gated] == ["pre-approved: Bash(npm test)"]
