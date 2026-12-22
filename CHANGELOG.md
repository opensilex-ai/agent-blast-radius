# Changelog

## 0.1.0

First release.

- Reads Claude Code, Codex, Cursor, Gemini CLI, Claude Desktop, Windsurf, VS Code, Cline, Roo Code, Zed, opencode and Amazon Q configs.
- Maps every grant to one of 12 kinds of access, marks it unattended, limited or asks-first, and cites the file and key behind it.
- Blast radius score (0–100), nine findings (ABR001–ABR009), each with a fix.
- Output: terminal, SVG, self-contained HTML, JSON (schema `abr/v0.1`), Mermaid, README badge.
- `--share` to hide paths and custom server names, `--fail-on` for CI, a GitHub Action and a pre-commit hook.
- Catalog of 46 common MCP servers.
