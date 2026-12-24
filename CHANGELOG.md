# Changelog

## 0.2.0

**Renamed on PyPI to `silex-blast-radius`.** The name `agent-blast-radius` on PyPI belongs to an unrelated project. Until the first release there, run it from GitHub: `uvx --from git+https://github.com/opensilex-ai/agent-blast-radius silex-blast-radius`; the `agent-blast-radius` and `abr` commands still work once installed.

Features picked from other agent and MCP scanners (see the PR for the comparison).

- SARIF 2.1.0 output (`--format sarif`, `--sarif FILE`) for GitHub code scanning, with stable fingerprints.
- Markdown output (`--format markdown`, `--markdown FILE`) for PR comments and job summaries.
- `--baseline FILE`: hide findings that were already there; only new ones fail the build.
- `agent-blast-radius diff OLD.json NEW.json`: grants and findings added or removed, and the score change.
- `--max-score N` gate.
- Claude Code: hooks (ABR010), `enableAllProjectMcpServers` (ABR011), `allowed-tools` in slash commands and skills, org-managed settings, `disableBypassPermissionsMode`.
- Look-alike MCP package names (ABR012) and the deprecated SSE transport (ABR013).
- More credential patterns: Anthropic, Google, GitLab, npm and Hugging Face tokens, and passwords in connection strings.
- GitHub Action: SARIF upload, baseline, max-score, Markdown job summary and a `score` output.
- `--share` hides hosts, package names, environment variable names, rule arguments and command names as well as paths and custom server names, and replaces any text it does not recognise.
- Tokens written inside approval rules are redacted in every output.
- `--baseline` and `diff` accept reports from 0.1.0 (no fingerprints); bad input exits 2 with a message.

## 0.1.0

First release.

- Reads Claude Code, Codex, Cursor, Gemini CLI, Claude Desktop, Windsurf, VS Code, Cline, Roo Code, Zed, opencode and Amazon Q configs.
- Maps every grant to one of 12 kinds of access, marks it unattended, limited or asks-first, and cites the file and key behind it.
- Blast radius score (0–100), nine findings (ABR001–ABR009), each with a fix.
- Output: terminal, SVG, self-contained HTML, JSON (schema `abr/v0.1`), Mermaid, README badge.
- `--share` to hide paths and custom server names, `--fail-on` for CI, a GitHub Action and a pre-commit hook.
- Catalog of 46 common MCP servers.
