<div align="center">

<img src="docs/art/banner.webp" width="100%" alt="Open SI by SILEX: four soft, jelly-like characters, a drop, a cloud, a green-bellied frog and a star, along a rainbow ribbon in a blue sky at sunrise">

# agent-blast-radius

**Know what your AI agents can do without asking.**

A local permission scanner for Claude Code, Codex, Cursor and 9 more AI agents.

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-license-dark.svg"><img src="docs/art/badge-license.svg" height="26" alt="License: Apache-2.0"></picture></a>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-dependencies-dark.svg"><img src="docs/art/badge-dependencies.svg" height="26" alt="0 dependencies"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/art/badge-network-dark.svg"><img src="docs/art/badge-network.svg" height="26" alt="0 network calls"></picture>

</div>

```bash
uvx silex-blast-radius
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
  <img src="docs/art/demo.svg" width="880" alt="agent-blast-radius runs in a terminal: the score, the access each agent has, and every risk with its fix. Then the text turns into coloured bars that gather and become a small frog. A circle is drawn round it and it sits in the corner of a desktop. A red status dot with an exclamation mark appears on it. A click on the frog opens a panel: blast radius 72 out of 100, high, and what to fix">
</picture>
</p>

<p align="center"><sub>The frog and its panel are the <a href="#desktop-companion-prototype">desktop prototype</a>, drawn for this demo.</sub></p>

The command needs [uv](https://docs.astral.sh/uv/) and installs `silex-blast-radius` from PyPI. It prints the score and writes `blast-radius.svg` and `blast-radius.html` to the current folder. Add `--demo` to see the example setup first.

> Install and run `silex-blast-radius`. The package named `agent-blast-radius` on PyPI is a different project.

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

Here is the whole example setup, from each agent to its tools to what those can reach:

<p align="center">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/art/reach-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/art/reach-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/art/reach-dark.svg">
  <img src="docs/art/reach.svg" width="880" alt="A map of the example setup. Claude Code, Codex and Cursor on the left, their built-in tools and 9 MCP servers in the middle, 11 of 12 kinds of access on the right. Eight never ask: write files, read files, credentials, code hosts, messages, docs, payments and network. Shell sometimes asks. Databases and browser ask first. Score 72 out of 100, high, with 4 high-risk findings">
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

## Check a plugin before you install it

Claude Code plugins can run hooks, MCP servers and background monitors on your machine without asking. Point the check at a plugin folder before you install it:

```bash
git clone --depth 1 https://github.com/someone/their-plugin /tmp/their-plugin
uvx silex-blast-radius plugin /tmp/their-plugin
```

It lists what the plugin runs on its own and what it gives Claude, and flags hooks that approve tool calls for you, code it downloads, credentials it reads, data it sends out, broad pre-approved tools and unpinned packages. `--installed` checks every plugin you already have, including ones synced from claude.ai. Rules and options: [docs/plugins.md](docs/plugins.md).

## Share your score

What's your agent blast radius? Scan, apply the fixes, scan again, and post both numbers.

```bash
uvx silex-blast-radius --share --badge
```

`--badge` writes `blast-radius-badge.svg` for your README or profile: ![agent blast radius 72/100](docs/badge-demo.svg)

The badge holds the score and nothing else. `--share` makes the picture and the report safe to post too: it keeps the score, the kinds of access and which config files they come from, and hides what you typed, such as paths, hosts, server and package names, environment variable names and the arguments of approval rules. Look it over before you post it.

The score compares how much access is open between setups. It is not the chance of being attacked.

If it found something on your machine, a star helps other people find it.

## Desktop companion (prototype)

The frog in the demo is a desktop app that runs the same scan for you. It sits on your desktop, scans again when an agent's config changes, and warns you when the risk is high. Click it for the score and what to fix.

The demo is a drawing. The app's own screenshots are in [its README](desktop/README.md).

There's no download yet. `npm run dist` in `desktop/` builds a one-click installer that brings its own Python (see [Build an installer](desktop/README.md#build-an-installer)). Or run it from a clone, with Node 20+ and Python 3.11+:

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

**Claude Code's auto mode.** Since Claude Code v2.1.283, sessions start in auto mode unless a settings file says otherwise. In auto mode, edits, shell commands, pushes to the current repository, web requests and MCP calls run without asking, and a classifier model checks each one instead. agent-blast-radius shows those grants as *limited*, not as asking first, follows the rules Claude Code uses (project settings can't turn on `auto` or `bypassPermissions`; broad rules like `Bash(*)` are dropped while auto mode is on), and reads `ask` rules, `dontAsk`, plan mode and sandbox auto-allow. The scanner doesn't check which Claude Code version is installed: with no `defaultMode`, a version older than v2.1.283 is also reported as auto mode, although it starts there only on Pro, Max, Ultra and Team plans and in Manual mode otherwise. If yours starts in Manual mode, set `"defaultMode": "default"` in `~/.claude/settings.json` so the report matches (it also stays in Manual mode after you update). See [`examples/claude-code-auto`](examples/claude-code-auto) and [SPEC.md](SPEC.md#claude-code-permission-modes).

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
      - uses: opensilex-ai/agent-blast-radius@v0.2.0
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
  rev: v0.2.0
  hooks:
    - id: agent-blast-radius
```

Both snippets pin the `v0.2.0` release.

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
| [ABR014](docs/findings.md#abr014) | medium | `autoMode.allow` overrides Claude Code auto mode's built-in blocks |

Each finding comes with the smallest config change that removes it. See [docs/findings.md](docs/findings.md).

## How the score works

Each of 12 kinds of access has a weight (shell and payments highest, reading project files lowest). Unattended access counts in full; pre-approved access with a narrow scope, or access that something still checks (Claude Code's auto mode classifier, a sandbox), counts half; access that asks first counts a fifth. The sum is scaled to 0–100. In the pictures, coral never asks, amber is pre-approved for a narrow scope only, and mint asks first. The weights are in [`model.py`](src/agent_blast_radius/model.py) and the reasoning is in [SPEC.md](SPEC.md).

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
