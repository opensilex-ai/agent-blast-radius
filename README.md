# agent-blast-radius

**See what your AI coding agents can reach, before a prompt injection does.**

One command reads your Claude Code, Codex, Cursor, Claude Desktop, Windsurf, Gemini CLI and VS Code configs, and draws every tool, MCP server and permission your agents hold, and which ones they can use without asking you.

```bash
uvx agent-blast-radius          # or: pipx run agent-blast-radius
```

Local only. No API key, no account, no network calls, nothing executed. Python 3.11+, zero dependencies.

![What your AI agents can reach](docs/blast-radius.png)

<sub>The picture above is the bundled demo setup. Run `uvx agent-blast-radius --demo` to get the same picture and the same numbers.</sub>

## Why

Every MCP server you add and every "always allow" you click widens what your agent can do on its own. Nobody keeps the list. Then a GitHub issue, a Slack message or a web page tells the agent to read `.env` and `curl` it somewhere, and the only question that matters is whether anything in that chain asks you first.

agent-blast-radius answers that question from the config files you already have.

## What you get

```
$ uvx agent-blast-radius --demo

11 of 12 kinds of access reachable, 9 without asking you.  (3 agents, 9 MCP servers, 33 grants)

claude-code
  no approval  Run shell commands               built-in · pre-approved: Bash(npm run test:*) (+2 more)
  no approval  Credentials in reach             built-in · .env in working directory
  no approval  Send messages (chat, email)      slack · read and post in Slack
  no approval  Money movement                   stripe · Stripe API: charges, refunds, payouts
  no approval  Make arbitrary network requests  built-in · pre-approved: Bash(curl:*) (+1 more)
  ...

Findings
  HIGH   ABR001 [claude-code] Prompt injection can turn into data theft without a human in the loop
         ↳ ~/.claude.json :: mcpServers.slack
         ↳ ./.env :: file exists; Read needs no approval here
         ↳ ./.claude/settings.local.json :: permissions.allow[0]
  HIGH   ABR003 [claude-code] Credential stored in plain text in an agent config file
         ↳ ~/.claude.json :: projects["~/work/acme-api"].mcpServers.stripe.env.STRIPE_SECRET_KEY
  ...
Wrote ./blast-radius.svg and ./blast-radius.html
```

- `blast-radius.svg`: the picture, ready to drop into a PR, a slide or a post.
- `blast-radius.html`: the picture, every finding, and every grant with the file and key it came from.

**Every line in the graph traces to a config file and key.** On the demo setup that is 33 of 33 grants, and the test suite fails if any grant is missing its source. A grant that comes from a tool's documented default (for example, Claude Code reads files in the working directory without asking) is labelled as such, and grants inferred from names rather than known behaviour are marked `inferred`.

## Findings

| ID | Severity | What it means |
|---|---|---|
| ABR001 | high | Untrusted input, private data and a way out are all reachable without approval (the "lethal trifecta") |
| ABR002 | high | Approvals are off: `bypassPermissions`, `Bash(*)`, or Codex `never` + `danger-full-access` |
| ABR003 | high | A credential is written in plain text in an agent config file (value never shown) |
| ABR004 | high/medium | A payments tool is connected |
| ABR005 | medium | Cloud access is one unattended shell command away |
| ABR006 | medium | A remote MCP server is reached over plain HTTP |
| ABR007 | low | An MCP server runs the latest version of a package on every start (`npx -y pkg`, unpinned) |
| ABR008 | low | An MCP server is not in the catalog, so its reach is unknown |
| ABR009 | medium | Credential files (`.env`, `~/.ssh`, `~/.aws/credentials`...) are readable without approval |

## What it reads

| Agent | Files |
|---|---|
| Claude Code | `~/.claude.json`, `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, `.mcp.json` |
| Codex CLI | `~/.codex/config.toml` |
| Cursor | `~/.cursor/mcp.json`, `.cursor/mcp.json` |
| Claude Desktop | `claude_desktop_config.json` (macOS, Linux, Windows locations) |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| Gemini CLI | `~/.gemini/settings.json`, `.gemini/settings.json` |
| VS Code | `.vscode/mcp.json` |

It also checks whether credential files exist (`.env`, `~/.ssh`, `~/.aws/credentials`, `~/.kube/config` and a few more). It never opens them.

Credential values in config files are only checked for whether they look like a credential. They are never written to any output: terminal, JSON, SVG or HTML.

## Use it

```bash
uvx agent-blast-radius                    # scan ~ and the current project
uvx agent-blast-radius path/to/project    # scan another project
uvx agent-blast-radius --format json      # machine-readable (schema/blast-radius.schema.json)
uvx agent-blast-radius --format mermaid   # paste into a GitHub comment
uvx agent-blast-radius --fail-on high     # exit 1 in CI if a high finding exists
uvx agent-blast-radius --demo             # try it on the bundled example setup
```

### From inside your agent

Copy [`skills/agent-blast-radius/SKILL.md`](skills/agent-blast-radius/SKILL.md) into `~/.claude/skills/agent-blast-radius/` (Claude Code) or your agent's skills folder, then ask: *"What can you reach on this machine?"*

### In CI

```yaml
- run: uvx agent-blast-radius --no-files --fail-on high
```

This catches a teammate committing `.mcp.json` with a payments server or `"defaultMode": "bypassPermissions"` in `.claude/settings.json`.

## How it decides "asks first" vs "no approval"

Each agent has its own approval model. agent-blast-radius follows each one as documented:

- **Claude Code**: built-in tools follow `permissions.allow`, `deny` and `defaultMode`; MCP tools ask unless `mcp__<server>` is allowed.
- **Codex**: `approval_policy` and `sandbox_mode`; the sandbox limits writes and network, not reads.
- **Cursor**: edits apply without asking; the terminal's auto-run setting is not stored in a file, so it is assumed off and flagged.
- **Claude Desktop, Windsurf, VS Code**: MCP tools ask before use. **Gemini CLI**: servers with `"trust": true` don't.

Details, edge cases and the output schema are in [SPEC.md](SPEC.md).

## What it does not do (yet)

- It reads config, not behaviour. It does not start MCP servers to list their tools, and it does not know your token scopes.
- It knows servers through a [catalog](src/agent_blast_radius/catalog.py) of 46 common ones. Unknown servers are reported, not guessed.
- It does not see settings that live only in an app's database (Cursor auto-run) or org-managed policy files.

PRs to the catalog are the most useful contribution: one line per server, with a link to its docs.

## License

Apache-2.0. Maintained by [Silex AI](https://github.com/opensilex-ai).
