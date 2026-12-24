<div align="center">

# agent-blast-radius

**What can your AI agents reach, and what can they do without asking you?**

[![CI](https://github.com/opensilex-ai/agent-blast-radius/actions/workflows/ci.yml/badge.svg)](https://github.com/opensilex-ai/agent-blast-radius/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)
![Runs locally](https://img.shields.io/badge/network-none-brightgreen.svg)

```bash
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius
```

One command. Runs locally. No API key, no account, nothing sent anywhere.

<sub>Runs straight from this repo. There is no PyPI release yet, so keep the <code>--from</code> part. The <code>agent-blast-radius</code> package on PyPI is an unrelated project.</sub>

<img src="docs/blast-radius.png" alt="agent-blast-radius graph: three agents, their MCP servers and built-in tools, and the twelve kinds of access they reach" width="900">

</div>

agent-blast-radius reads the config files of **Claude Code, Codex, Cursor, Gemini CLI, Claude Desktop, Windsurf, VS Code, Cline, Roo Code, Zed, opencode and Amazon Q**, then draws every tool, MCP server and auto-approval your agents hold, gives your setup a **blast radius score**, and tells you the one-line config change that shrinks it.

**Every line in the graph traces to the config file and key that grants it.** On the demo that is 33 of 33 grants, and CI fails if one is missing its source.

## Why

Every MCP server you add and every "always allow" you click widens what your agent can do on its own. Nobody keeps the list. Then a GitHub issue, a Slack message or a web page tells the agent to read `.env` and `curl` it somewhere, and the only question that matters is whether anything in that chain asks you first.

agent-blast-radius answers that from files you already have, in about a second.

## Try it

```bash
# the example setup in the picture above
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius --demo

# your machine: ~ and the current project
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius

# if you use pipx instead of uv
pipx run --spec git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius
```

```
Blast radius score: 72/100 (high)
11 of 12 kinds of access reachable, 9 without asking you.  (3 agents, 9 MCP servers, 33 grants)

claude-code
  limited      Run shell commands                built-in · pre-approved: Bash(npm run test:*) (+2 more)
  no approval  Credentials in reach              built-in · .env in working directory
  no approval  Send messages (chat, email)       slack · read and post in Slack
  no approval  Money movement                    stripe · Stripe API: charges, refunds, payouts
  no approval  Make arbitrary network requests   built-in · any URL via Bash(curl:*) (+1 more)
  ...

Findings
  HIGH   ABR001 [claude-code] Prompt injection can turn into data theft without a human in the loop
         ↳ ~/.claude.json :: mcpServers.slack
         ↳ ./.env :: file exists; Read needs no approval here
         ↳ ./.claude/settings.local.json :: permissions.allow[0]
         fix: Break one leg: remove the network grant (e.g. Bash(curl:*)) from permissions.allow, ...
  HIGH   ABR003 [claude-code] Credential stored in plain text in an agent config file
         ↳ ~/.claude.json :: projects["~/work/acme-api"].mcpServers.stripe.env.STRIPE_SECRET_KEY
  ...
Wrote ./blast-radius.svg and ./blast-radius.html
```

You get `blast-radius.svg` (the picture) and `blast-radius.html` (the picture, every finding with its fix, and every grant with its source).

## Before and after

Two configs for the same kind of project. Both are in [`examples/`](examples/), and in a clone of this repo `uvx --from . silex-blast-radius --home examples/yolo examples/yolo` reproduces the left one.

| `examples/yolo`: bypass mode + full-access Codex | `examples/claude-code-hardened` |
|---|---|
| <img src="docs/example-yolo.png" width="440"> | <img src="docs/example-claude-code-hardened.png" width="440"> |
| **69/100**: the agent can run anything, read any credential and send it anywhere | **16/100**: commands are pre-approved one by one, `.env` is denied, `curl` is blocked |

## Share your score

```bash
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius --share --badge
```

`--share` keeps the score, the kinds of access and which config files they come from. It hides what you typed: paths, hosts, server and package names, environment variable names and the arguments of approval rules. Look it over before you post it. `--badge` writes `blast-radius-badge.svg` for your README: ![agent blast radius 72/100](docs/badge-demo.svg)

## Findings

| ID | | What it means |
|---|---|---|
| [ABR001](docs/findings.md#abr001) | high | Untrusted input, private data and a way out, all reachable without approval (the "lethal trifecta") |
| [ABR002](docs/findings.md#abr002) | high | Approvals are off: `bypassPermissions`, `Bash(*)`, or Codex `never` + `danger-full-access` |
| [ABR003](docs/findings.md#abr003) | high | A credential is written in plain text in an agent config (the value is never shown) |
| [ABR004](docs/findings.md#abr004) | high | A payments tool is connected |
| [ABR005](docs/findings.md#abr005) | medium | Cloud access is one unattended shell command away |
| [ABR006](docs/findings.md#abr006) | medium | A remote MCP server is reached over plain HTTP |
| [ABR007](docs/findings.md#abr007) | low | An MCP server runs whatever version was published last (`npx -y pkg`, unpinned) |
| [ABR008](docs/findings.md#abr008) | low | An MCP server is not in the catalog, so its reach is unknown |
| [ABR009](docs/findings.md#abr009) | medium | Credential files (`.env`, `~/.ssh`, `~/.aws/credentials`, ...) are readable without approval |
| [ABR010](docs/findings.md#abr010) | high/medium | A Claude Code hook runs a command automatically (high if it talks to the network) |
| [ABR011](docs/findings.md#abr011) | medium | `enableAllProjectMcpServers`: any cloned repo's `.mcp.json` servers start without asking |
| [ABR012](docs/findings.md#abr012) | high | An MCP package name looks like a well-known one (`mcp-server-fecth`) |
| [ABR013](docs/findings.md#abr013) | low | An MCP server uses the deprecated SSE transport |

Each finding comes with the smallest config change that removes it. See [docs/findings.md](docs/findings.md).

## Put it in CI

Stop a pull request that commits a payments server to `.mcp.json` or `"defaultMode": "bypassPermissions"` to `.claude/settings.json`:

```yaml
# .github/workflows/agent-blast-radius.yml
on: pull_request
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: opensilex-ai/agent-blast-radius@e0116358f1b0b0641a2755d9e1bc143602ccce94  # no release tag yet
        with:
          fail-on: high        # or max-score: 40
          sarif: true          # findings in the Security tab (needs security-events: write)
```

The job summary shows the score, every grant and every finding. The action's `score` output is there if you want to post it.

Already have findings you accept? Save a report once and only new ones will fail:

```bash
silex-blast-radius --json .agent-blast-radius.json --no-files   # commit this file
silex-blast-radius --baseline .agent-blast-radius.json --fail-on high
```

And to see what a change does to reach, compare two reports:

```bash
silex-blast-radius diff before.json after.json --format markdown
# Blast radius score: 16 → 27 (+11)
# New grants (5): claude-code · Run shell commands via built-in (no approval): any command while /release runs ...
# New findings (9): HIGH ABR010 [claude-code] A PostToolUse hook runs a command automatically and talks to the network ...
```

Or as a [pre-commit](https://pre-commit.com) hook:

```yaml
- repo: https://github.com/opensilex-ai/agent-blast-radius
  rev: e0116358f1b0b0641a2755d9e1bc143602ccce94  # no release tag yet
  hooks:
    - id: agent-blast-radius
```

## Ask your agent

Copy [`skills/agent-blast-radius/SKILL.md`](skills/agent-blast-radius/SKILL.md) into `~/.claude/skills/agent-blast-radius/`, then ask Claude Code: *"What can you reach on this machine?"*

## Supported agents

| Agent | Files read |
|---|---|
| Claude Code | `~/.claude.json`, `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, `.mcp.json`, org-managed settings, hooks, `allowed-tools` in slash commands and skills |
| Codex CLI | `~/.codex/config.toml` |
| Cursor | `~/.cursor/mcp.json`, `.cursor/mcp.json` |
| Gemini CLI | `~/.gemini/settings.json`, `.gemini/settings.json` |
| Claude Desktop | `claude_desktop_config.json` (macOS, Linux, Windows) |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| VS Code | `.vscode/mcp.json`, user `mcp.json` |
| Cline / Roo Code | the extensions' MCP settings in VS Code global storage, `.roo/mcp.json` |
| Zed | `~/.config/zed/settings.json` (`context_servers`) |
| opencode | `~/.config/opencode/opencode.json`, `opencode.json` |
| Amazon Q Developer CLI | `~/.aws/amazonq/mcp.json`, `.amazonq/mcp.json` |

Missing yours? [Open an issue](../../issues/new?template=new-agent.yml) with the config file's path and format.

It also checks whether common credential files exist (`.env`, `~/.ssh`, `~/.aws/credentials`, `~/.kube/config` and a few more). It never opens them. Credential values inside agent configs are only checked for whether they look like a credential, and never written to any output.

## Options

```
silex-blast-radius [PROJECT] [--home DIR] [--demo] [--share] [--badge]
                   [--format text|json|svg|html|mermaid|badge|sarif|markdown] [--out DIR] [--no-files]
                   [--json FILE] [--sarif FILE] [--markdown FILE]
                   [--baseline FILE] [--fail-on low|medium|high] [--max-score N]
silex-blast-radius diff OLD.json NEW.json [--format text|markdown|json] [--fail-on low|medium|high]
```

`--format json` follows [`schema/blast-radius.schema.json`](schema/blast-radius.schema.json). `--format sarif` is SARIF 2.1.0 for GitHub code scanning. `--format markdown` and `--format mermaid` paste straight into a GitHub comment.

## How the score works

Each of 12 kinds of access has a weight (shell and payments highest, reading project files lowest). Unattended access counts in full, pre-approved access with a narrow scope counts half, and access that asks first counts a fifth. The sum is scaled to 0–100. The weights are in [`model.py`](src/agent_blast_radius/model.py) and the reasoning is in [SPEC.md](SPEC.md). It is a way to compare setups, not a measurement of risk.

## FAQ

**Does it send my config anywhere?** No. It makes no network calls and runs no subprocesses. Read [`scan.py`](src/agent_blast_radius/scan.py); it is short.

**How is this different from scanners that check MCP tool descriptions for poisoning?** Those look inside each server. This looks across the whole setup: built-in tools, MCP servers and the approval settings together, which is where "read `.env`, then `curl` it" comes from. Use both.

**It got my setup wrong.** Please [open an issue](../../issues/new?template=wrong-result.yml) with the `--share` output. The approval rules for each agent are in [SPEC.md](SPEC.md).

## Limits

- It reads configuration, not behaviour. It does not start MCP servers and does not know your tokens' scopes.
- It knows servers through a [catalog](src/agent_blast_radius/catalog.py) of 46 common ones. Unknown servers are reported, not guessed.
- Settings that live only in an app's database (Cursor's auto-run) are not visible to it.

## Contributing

The most useful PR is one line in [`catalog.py`](src/agent_blast_radius/catalog.py) for an MCP server you use. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [good first issues](../../issues?q=is%3Aopen+label%3A%22good+first+issue%22).

If it found something on your machine, a star helps other people find it.

## License

Apache-2.0. Built by [Silex AI](https://github.com/opensilex-ai), which builds tools that check what AI agents can do inside a company before they are rolled out. agent-blast-radius is the free, local check for one developer's machine.
