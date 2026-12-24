<div align="center">

<picture>
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/art/mascot/silex-dark-still.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/art/mascot/silex-light-still.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/mascot/silex-dark.webp">
  <img src="docs/art/mascot/silex-light.webp" width="200" height="200" alt="The Silex mascot: a soft cloud rounds into a ball, becomes a green-bellied frog and drifts back into a cloud">
</picture>

# agent-blast-radius

**Know what your AI agents can do without asking.**

A local permission scanner for Claude Code, Codex, Cursor and 9 more AI agents.

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-license-dark.svg"><img src="docs/art/badge-license.svg" height="26" alt="License: Apache-2.0"></picture></a>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-dependencies-dark.svg"><img src="docs/art/badge-dependencies.svg" height="26" alt="0 dependencies"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-network-dark.svg"><img src="docs/art/badge-network.svg" height="26" alt="0 network calls"></picture>

</div>

```bash
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius
```

<div align="center">

No API key. No account. Your configs stay on your machine.

The example setup scores **72 / 100, high**: 9 of 12 kinds of access need no approval.

</div>

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/demo-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/demo-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/demo-dark.svg">
  <img src="docs/art/demo.svg" width="880" alt="agent-blast-radius runs in a terminal: the score, the access each agent has, and every risk with its fix. Then the text packs together, puffs into a small cloud and becomes a frog on the desktop. A red status dot with an exclamation mark appears on it. A click on the frog opens a panel: blast radius 72 out of 100, high, and what to fix">
</picture>
</p>

<p align="center"><sub>The frog and its panel are a design preview. The <a href="#desktop-companion-prototype">desktop prototype</a> does the same job today with an earlier look.</sub></p>

The command needs [uv](https://docs.astral.sh/uv/) and runs straight from this repo. It prints the score and writes `blast-radius.svg` and `blast-radius.html` to the current folder. Add `--demo` to see the example setup first.

> There is no PyPI release yet. Keep the `--from` part. The package named `agent-blast-radius` on PyPI is a different project.

## What it finds

Every "always allow" you click and every MCP server you add widens what your agent can do on its own. Nobody keeps the list. This is one finding from the example setup, as the tool prints it:

```
HIGH   ABR001 [claude-code] Prompt injection can turn into data theft without a human in the loop
       ↳ ~/.claude.json :: mcpServers.slack
       ↳ ./.env :: file exists; Read needs no approval here
       ↳ ./.claude/settings.local.json :: permissions.allow[0]
       fix: Break one leg: remove the network grant (e.g. Bash(curl:*)) from
       permissions.allow, or stop auto-allowing the MCP server that reads outside
       text (mcp__<server>), or add the secret file to permissions.deny.
```

In plain words: a Slack message can tell the agent to read `.env` and `curl` it somewhere, and nothing in that chain asks you first. Each grant is harmless alone. Together they are a leak.

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/story-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/story-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/story-dark.svg">
  <img src="docs/art/story.svg" width="880" alt="The demo setup in five steps: 3 agents and 9 MCP servers, 11 of 12 kinds of access in reach, 9 of them without asking, one Slack message that can leak .env, and a blast radius score of 72 out of 100">
</picture>
</p>

**Every grant traces to the config file and key that causes it**, 33 of 33 in the example, and high-risk findings print the smallest config change that fixes them. [All 13 findings](#findings) are listed below.

## Before and after

One setup, scanned twice: 3 agents and 9 MCP servers, before and after applying the fixes the tool suggests. Nothing was uninstalled.

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/compare-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/compare-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/compare-dark.svg">
  <img src="docs/art/compare.svg" width="880" alt="The same setup before and after the fixes. Score 72 to 43 out of 100, high-risk findings 4 to 0. Payments, Network and Messages never asked and now ask first. Code hosts now ask too, except for git push. The other 8 kinds of access did not change, and 6 of 12 can still run without asking">
</picture>
</p>

**72 to 43, and from 4 high-risk findings to 0.** What changed:

- Claude Code asks before it uses the Slack, GitHub and Stripe servers, `curl` or a web fetch.
- Codex has no network access from its shell.
- The Stripe server only gets read tools, its key is a reference instead of plain text, and `.env` moved out of the project.
- MCP packages are pinned, and the internal server is reached over https.

It is not lower because Codex can still read files such as `~/.ssh`: its sandbox limits writes, not reads. The remaining findings say so.

Reproduce it. Both setups are in [`examples/acme-api`](examples/acme-api), and all keys in them are fake:

```bash
git clone https://github.com/opensilex-ai/agent-blast-radius
cd agent-blast-radius/examples/acme-api
uvx --from ../.. silex-blast-radius --no-files --home before before/work/acme-api
uvx --from ../.. silex-blast-radius --no-files --home after after/work/acme-api
diff -r before after
```

## Share your score

What's your agent blast radius? Scan, apply the fixes, scan again, and post both numbers.

```bash
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius --share --badge
```

`--badge` writes `blast-radius-badge.svg` for your README or profile: ![agent blast radius 72/100](docs/badge-demo.svg)

The badge holds the score and nothing else. `--share` makes the picture and the report safe to post too: it keeps the score, the kinds of access and which config files they come from, and hides what you typed, such as paths, hosts, server and package names, environment variable names and the arguments of approval rules. Look it over before you post it.

The score compares how much access is open between setups. It is not the chance of being attacked.

If it found something on your machine, a star helps other people find it.

## Desktop companion (prototype)

The frog in the demo is a desktop app that runs the same scan for you. It sits on your desktop, scans again when an agent's config changes, and warns you when the risk is high. Click it for the score and what to fix.

The demo shows the look we are moving to. The prototype still has a neon frog and a dark panel, as in [its screenshots](desktop/README.md).

It has no installer yet, so run it from a clone, with Node 20+ and Python 3.11+:

```bash
cd desktop
npm install
npm run demo     # a throwaway project; right-click the frog > Demo to make it dangerous
npm start        # your machine
```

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

It also checks whether common credential files exist (`.env`, `~/.ssh`, `~/.aws/credentials`, `~/.kube/config` and a few more). It never opens them. Values inside agent configs are only checked for whether they look like a credential, and never written to any output.

## GitHub Actions and CI

Stop a pull request that commits a payments server to `.mcp.json` or `"defaultMode": "bypassPermissions"` to `.claude/settings.json`:

```yaml
# .github/workflows/agent-blast-radius.yml
on: pull_request
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: opensilex-ai/agent-blast-radius@e0116358f1b0b0641a2755d9e1bc143602ccce94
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
  rev: e0116358f1b0b0641a2755d9e1bc143602ccce94
  hooks:
    - id: agent-blast-radius
```

Both snippets pin a commit because there is no tagged release yet.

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

## How the score works

Each of 12 kinds of access has a weight (shell and payments highest, reading project files lowest). Unattended access counts in full, pre-approved access with a narrow scope counts half, and access that asks first counts a fifth. The sum is scaled to 0–100. In the wheel, each slice is as wide as its weight, so the filled share of the wheel is the score. Height and colour show how freely an agent can use it: orange to the rim if it never asks, pale orange partway if only a narrow scope is pre-approved, short and green if it asks first. The weights are in [`model.py`](src/agent_blast_radius/model.py) and the reasoning is in [SPEC.md](SPEC.md).

## Options

```
silex-blast-radius [PROJECT] [--home DIR] [--demo] [--share] [--badge]
                   [--format text|json|svg|html|mermaid|badge|sarif|markdown] [--out DIR] [--no-files]
                   [--json FILE] [--sarif FILE] [--markdown FILE]
                   [--baseline FILE] [--fail-on low|medium|high] [--max-score N]
silex-blast-radius diff OLD.json NEW.json [--format text|markdown|json] [--fail-on low|medium|high]
```

It needs Python 3.11+ and has no dependencies. `--format json` follows [`schema/blast-radius.schema.json`](schema/blast-radius.schema.json). `--format sarif` is SARIF 2.1.0 for GitHub code scanning. `--format markdown` and `--format mermaid` paste straight into a GitHub comment.

You can also ask your agent: copy [`skills/agent-blast-radius/SKILL.md`](skills/agent-blast-radius/SKILL.md) into `~/.claude/skills/agent-blast-radius/`, then ask Claude Code *"What can you reach on this machine?"*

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

## License

Apache-2.0. Built by [Silex AI](https://github.com/opensilex-ai), which builds tools that check what AI agents can do inside a company before they are rolled out. agent-blast-radius is the free, local check for one developer's machine.
