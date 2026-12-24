<div align="center">

# agent-blast-radius

**What can your AI agents reach, and what can they do without asking you?**

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-license-dark.svg"><img src="docs/art/badge-license.svg" height="26" alt="License: Apache-2.0"></picture></a>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-python-dark.svg"><img src="docs/art/badge-python.svg" height="26" alt="Python 3.11+"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-dependencies-dark.svg"><img src="docs/art/badge-dependencies.svg" height="26" alt="0 dependencies"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-network-dark.svg"><img src="docs/art/badge-network.svg" height="26" alt="0 network calls"></picture>

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/demo-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/demo-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/demo-dark.svg">
  <img src="docs/art/demo.svg" width="880" alt="agent-blast-radius runs in a terminal: the score, the access each agent has, and every risk with its fix. Then the text packs together and becomes a small frog on the desktop, which turns red. A click on the frog opens a panel: blast radius 72 out of 100, high, and what to fix">
</picture>
</p>

</div>

```bash
uvx agent-blast-radius
```

One command. Runs locally. No API key, no account, nothing sent anywhere.

agent-blast-radius reads the config files of **Claude Code, Codex, Cursor, Gemini CLI, Claude Desktop, Windsurf, VS Code, Cline, Roo Code, Zed, opencode and Amazon Q**, then draws every tool, MCP server and auto-approval your agents hold, gives your setup a **blast radius score**, and tells you the one-line config change that shrinks it.

**Every line in the graph traces to the config file and key that grants it.** On the demo that is 33 of 33 grants, and CI fails if one is missing its source.

## Why

Every MCP server you add and every "always allow" you click widens what your agent can do on its own. Nobody keeps the list. Then a GitHub issue, a Slack message or a web page tells the agent to read `.env` and `curl` it somewhere, and the only question that matters is whether anything in that chain asks you first.

agent-blast-radius answers that from files you already have, in about a second.

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/story-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/story-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/story-dark.svg">
  <img src="docs/art/story.svg" width="880" alt="The demo setup in five steps: 3 agents and 9 MCP servers, 11 of 12 kinds of access in reach, 9 of them without asking, one Slack message that can leak .env, and a blast radius score of 72 out of 100">
</picture>
</p>

## Try it

```bash
uvx agent-blast-radius --demo     # the example setup in the picture above
uvx agent-blast-radius            # your machine: ~ and the current project
pipx run agent-blast-radius       # if you use pipx instead of uv
```

<details>
<summary>What it prints</summary>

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

</details>

You get `blast-radius.svg` (the picture) and `blast-radius.html` (the picture, every finding with its fix, and every grant with its source).

## On your desktop

The frog in the picture is a desktop app that runs the scan for you. It sits on your desktop, scans again when an agent's config changes, and turns red when the risk is high. Click it for the score and what to fix. The scan runs locally.

It is a prototype with no installer yet, so run it from a clone, with Node 20+ and Python 3.11+:

```bash
cd desktop
npm install
npm run demo     # a throwaway project; right-click the frog > Demo to make it dangerous
npm start        # your machine
```

More in [desktop/README.md](desktop/README.md).

## Before and after

Two configs for the same kind of project. Both are in [`examples/`](examples/), and in a clone of this repo `uvx agent-blast-radius --home examples/yolo examples/yolo` reproduces the first one.

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/compare-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/compare-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/compare-dark.svg">
  <img src="docs/art/compare.svg" width="880" alt="Two blast radius wheels. Approvals off: 69 out of 100. Locked down: 16 out of 100">
</picture>
</p>

- **69/100, `examples/yolo`**: bypass mode and full-access Codex. The agent can run anything, read any credential and send it anywhere.
- **16/100, `examples/claude-code-hardened`**: commands are pre-approved one by one, `.env` is denied, `curl` is blocked.

Each slice is one kind of access, as wide as its weight in the score. A slice that reaches the rim needs no approval, one that stops partway is pre-approved for a narrow scope, and a short grey one asks first. The filled share of the wheel is the score.

## Share your score

```bash
uvx agent-blast-radius --share --badge
```

`--share` replaces project paths, home-directory paths and the names of custom MCP servers, so the picture is safe to post. `--badge` writes `blast-radius-badge.svg` for your README: ![agent blast radius 72/100](docs/badge-demo.svg)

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
      - uses: opensilex-ai/agent-blast-radius@v0
        with:
          fail-on: high
```

Or as a [pre-commit](https://pre-commit.com) hook:

```yaml
- repo: https://github.com/opensilex-ai/agent-blast-radius
  rev: v0.1.0
  hooks:
    - id: agent-blast-radius
```

## Ask your agent

Copy [`skills/agent-blast-radius/SKILL.md`](skills/agent-blast-radius/SKILL.md) into `~/.claude/skills/agent-blast-radius/`, then ask Claude Code: *"What can you reach on this machine?"*

## Supported agents

| Agent | Files read |
|---|---|
| Claude Code | `~/.claude.json`, `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, `.mcp.json` |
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
agent-blast-radius [PROJECT] [--home DIR] [--demo] [--share] [--badge]
                   [--format text|json|svg|html|mermaid|badge] [--out DIR] [--no-files]
                   [--fail-on low|medium|high]
```

`--format json` follows [`schema/blast-radius.schema.json`](schema/blast-radius.schema.json). `--format mermaid` pastes straight into a GitHub comment.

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

[![CI](https://github.com/opensilex-ai/agent-blast-radius/actions/workflows/ci.yml/badge.svg)](https://github.com/opensilex-ai/agent-blast-radius/actions/workflows/ci.yml)

The most useful PR is one line in [`catalog.py`](src/agent_blast_radius/catalog.py) for an MCP server you use. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [good first issues](../../issues?q=is%3Aopen+label%3A%22good+first+issue%22).

If it found something on your machine, a star helps other people find it.

## License

Apache-2.0. Built by [Silex AI](https://github.com/opensilex-ai).
