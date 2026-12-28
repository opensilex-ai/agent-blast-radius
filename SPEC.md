# agent-blast-radius spec (v0.1)

## Goal

Answer one question from local files, in one command: **what can my AI agents touch, and which of it can they use without asking me?** The output must be a picture worth sharing and a report where every claim points to the config line behind it.

## Non-goals for v0.1

- Starting MCP servers or calling their `tools/list`. (Planned as opt-in `--probe`.)
- Reading token scopes from GitHub, AWS, Slack and others.
- Runtime traces. This tool reads configuration, not behaviour.
- Fixing anything. It reports; it never edits a config.

## Constraints

- Python 3.11+, standard library only, runs via `uvx` or `pipx run`.
- No network access, no subprocesses, no telemetry.
- Credential values never appear in any output. URLs lose user info and query strings; token-shaped strings are replaced with `<redacted>`.

## Model

- **Agent**: a client with its own config (claude-code, codex, cursor, gemini-cli, claude-desktop, windsurf, vscode, cline, roo-code, zed, opencode, amazon-q).
- **Via**: how access is granted: `builtin` (the agent's own tools) or an MCP server name.
- **Capability**: one of 12 kinds of access: `shell`, `fs_write`, `fs_read`, `secrets`, `code_host`, `messaging`, `data_store`, `docs`, `cloud`, `payments`, `browser`, `network`.
- **Edge**: agent → via → capability, with a scope (`detail`), `gated` (does a human approve each use?), `source` (file + key path) and `confidence` (`known` from the catalog or a documented default, `inferred` from names).
- **Finding**: a rule over edges with an ID, severity and evidence (sources).

JSON output follows `schema/blast-radius.schema.json` (`"schema": "abr/v0.1"`).

## Gating rules

| Agent | Not gated (no approval) when |
|---|---|
| Claude Code built-ins | `Read` inside the working directory and `additionalDirectories`; `Edit/Write/Bash/WebFetch` matching `permissions.allow`; everything under `defaultMode: bypassPermissions`; edits under `acceptEdits`; in `auto` mode edits, shell, pushes to the current repo and web requests (all marked *limited*, guarded by the classifier); in `plan` mode shell commands the classifier approves (*limited*); with `sandbox.autoAllowBashIfSandboxed`, sandboxed shell (*limited*) |
| Claude Code MCP | `mcp__<server>` or `mcp__<server>__*` in `permissions.allow`, bypass mode, or auto mode (*limited*); an `ask` rule `mcp__<server>` keeps it gated |
| Codex | Reads: always. Shell and writes inside the sandbox: unless `approval_policy = "untrusted"`. Network: only if `sandbox_workspace_write.network_access = true` or `danger-full-access` |
| Cursor | Workspace reads and edits: always. Terminal: assumed gated (auto-run is not in a file) and flagged |
| Gemini CLI | MCP servers with `"trust": true` |
| Cline / Roo Code | servers with a non-empty `autoApprove` / `alwaysAllow` list |
| Claude Desktop, Windsurf, VS Code, Zed, opencode, Amazon Q | MCP tools are gated |

An open shell (bypass or `Bash`/`Bash(*)`) also implies unattended writes anywhere the user can write, network egress, and reach to credential files that exist under `~`.

### Claude Code permission modes

Checked against Claude Code's permission-mode docs (December 2026):

- The mode comes from `permissions.defaultMode`, highest scope wins (managed > local > project > user). With none set, the built-in starting mode is `auto` (since v2.1.283), or `default` when any settings file sets `disableAutoMode` (or `permissions.disableAutoMode`) to `"disable"`.
- `auto` and `bypassPermissions` set in a project's `.claude/settings.json` or `.claude/settings.local.json` don't take effect; the scanner ignores them and adds a warning. `disableBypassPermissionsMode: "disable"` turns bypass off.
- `auto`: every grant runs without asking, with a classifier model checking each action. Grants it covers are drawn as *limited* (score factor 0.5), not as *no approval*. ABR001 is medium instead of high when the only way out is guarded by the classifier.
- `auto` drops broad allow rules (`Bash`, `Bash(*)`, `Bash(python*)`, `Bash(timeout *)`, package-manager `run *`, ...) while it is on and restores them when you switch modes: drawn as *limited*, reported as ABR002 medium.
- `plan`: file edits wait for approval, but planning is not read-only for the shell. With auto mode available and `useAutoModeDuringPlan` on (the default), the classifier reviews shell commands instead of asking you, and an approved command can change files. Drawn as *limited*. When `disableAutoMode` is `"disable"`, or `useAutoModeDuringPlan` is `false` in user, local or managed settings (Claude Code ignores it in a project's `.claude/settings.json`), Claude Code asks before shell commands instead, even with the sandbox's auto-allow on: drawn as *asks first*.
- `ask` rules for a whole tool (`Bash`, `WebFetch`, `mcp__<server>`) keep it gated in every mode.
- `dontAsk` denies anything that would prompt, so gated grants are removed.
- `autoMode.allow` in user or managed settings overrides the classifier's built-in blocks (ABR014). Claude Code reads `autoMode` from user and managed settings only.
- The installed Claude Code version is not checked. With no `defaultMode`, a version older than v2.1.283 is also reported as `auto`, although it starts there only on Pro, Max, Ultra and Team plans (from v2.1.228, or v2.1.233 on native Windows) and in Manual mode otherwise.
- Not modelled: plan mode when auto mode is unavailable for a reason that isn't in a settings file, such as the model, plan mode in a terminal session with bypass permissions available (shell commands can run unchecked), `autoMode.environment`, `autoMode.classifyAllShell`, session flags such as `--permission-mode`.

## Three states

Each grant is drawn as one of:

- **no approval**: unattended and broad (an open shell, a server whose tools are auto-allowed, reads of the whole disk).
- **limited**: unattended but narrow: commands pre-approved one by one (`Bash(npm run test:*)`), `WebFetch` for one domain, Codex's sandboxed shell.
- **asks first**: a human approves each use.

## Score

`score = round(100 × Σ weight(c) × factor(c) / Σ weights)` over the 12 kinds of access, where `factor` is 1 for no approval, 0.5 for limited, 0.2 for asks first and 0 if unreachable, taking the worst grant for each kind across all agents. Weights: shell 16, payments 16, secrets 14, cloud 12, network 10, messaging 8, code hosting 8, data stores 8, file writes 6, browser 6, docs 4, file reads 2. Grades: ≥75 critical, ≥50 high, ≥25 moderate, else low. The score compares setups; it does not measure risk.

## Sharing

`--share` replaces absolute paths and paths under `~` (except dot-config files such as `~/.claude.json`) with `<path>`, the project key in `~/.claude.json` with `<project>`, and the names of MCP servers not in the catalog with `server-1`, `server-2`, .... Server targets become the catalog id. The score and counts do not change.

## Findings

| ID | Rule |
|---|---|
| ABR001 | For one agent, ungated edges cover untrusted input (`messaging`, `code_host` via MCP, `docs`, `browser`, `network`) and private data (`secrets`, `data_store`, `fs_read`, ...) and exfiltration (`network`, `messaging`, `browser`, `code_host`, open `shell`), using three different edges where possible |
| ABR002 | Approvals off: bypass mode, `Bash`/`Bash(*)` allowed, or Codex `never` + `danger-full-access` |
| ABR003 | Env var or header named like a credential, or a token-shaped value, stored literally (not `${VAR}`) in a config |
| ABR004 | Any `payments` edge; high if ungated |
| ABR005 | Ungated shell and any `cloud` edge for the same agent |
| ABR006 | Remote MCP over `http://` to a non-loopback host |
| ABR007 | `npx`/`uvx`/`bunx` server without a pinned version |
| ABR008 | MCP server not in the catalog |
| ABR009 | Ungated `secrets` edges (credential files that exist) |
| ABR010 | A Claude Code hook command; high if it contains a network command, medium if defined in project settings, low otherwise |
| ABR011 | `enableAllProjectMcpServers: true` in any Claude Code settings scope |
| ABR012 | A launcher (`npx`, `uvx`, `bunx`, `pnpx`, `pipx run`, `uv tool run`, `pnpm dlx`, ...) fetches a package within 1 (short names) or 2 edits of a name in `KNOWN_PACKAGES`, or the same package under a scope within 2 edits |
| ABR013 | MCP server with `type: sse` or a URL ending in `/sse` |

Each finding has a `fingerprint`: the first 16 hex characters of SHA-256 over the rule ID, the agent and the sorted evidence sources. It does not depend on wording or order, so `--baseline` and SARIF `partialFingerprints` stay stable across versions. Reports written by v0.1.0 have no `fingerprint` field; `--baseline` and `diff` compute it from the finding's rule, agent and evidence. Org-managed settings are cited as `(managed) managed-settings.json` on every OS, so fingerprints match across machines.

## Claude Code extras

- Settings precedence: user < project < local < org-managed (`/etc/claude-code/managed-settings.json`, `/Library/Application Support/ClaudeCode/managed-settings.json`, `C:/ProgramData/ClaudeCode/managed-settings.json`; read only when `--home` is not given). `permissions.disableBypassPermissionsMode: "disable"` in any scope turns bypass mode off.
- Slash commands (`.claude/commands/**/*.md`) and skills (`.claude/skills/*/SKILL.md`) in the home and project directories: `allowed-tools` in the front matter pre-approves tools while that command runs. These become unattended edges with the file and `allowed-tools[i]` as their source.

## CI

- `--fail-on SEV` and `--max-score N` set the exit code. `--baseline FILE` (a JSON report) hides findings whose fingerprint is in it; hidden findings don't count for `--fail-on`.
- `--json`, `--sarif`, `--markdown FILE` write extra reports in the same run.
- `agent-blast-radius diff OLD.json NEW.json [--format text|markdown|json] [--fail-on SEV]` lists grants and findings added and removed, and the score change.

## Acceptance (v0.1)

1. `silex-blast-radius --demo` prints the same summary on every machine: score 72, 3 agents, 9 MCP servers, 11 kinds of access reachable, 9 without approval, 33 grants.
2. Every edge has a non-empty source file and key; tests fail otherwise.
3. No credential value from the demo appears in any output format; tests check terminal, JSON, SVG, HTML, Mermaid and SARIF.
4. An empty home directory produces no agents, no edges and no findings, and does not crash.
5. One file per format: SVG (≤ 1300 px wide, readable as a screenshot), self-contained HTML, JSON, Mermaid, badge.
6. `--share` output contains nothing a person typed: no paths, hosts, server, package or environment variable names, and no rule arguments. Text the code does not recognise is replaced. Tests check every format.
7. The hardened examples score below 25 with no high findings; the `yolo` example scores 50 or more.

## What stays out of this repo

Cross-team calibration of risk, verification of whether a policy actually blocks a path, runtime evidence, and enterprise connectors are not part of this project.

## Next (v0.2 candidates)

- `--probe`: start stdio MCP servers in a sandbox and read `tools/list` to replace catalog guesses with real tool names.
- Org-managed Claude Code settings, Codex profiles, Continue (YAML).
- `diff` mode: what changed in reach since the last scan, for PR comments.
- More catalog entries, with tests.
