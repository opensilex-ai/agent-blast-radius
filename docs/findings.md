# Findings

Every finding lists the config entries behind it (`file :: key`) and the smallest change that removes it. IDs are stable: you can filter on them in CI.

## ABR001

*In Claude Code's auto mode, where a classifier model checks each action instead of asking you, this finding is medium: the classifier is meant to stop data from leaving, but it is a judgement, not a rule.*

**Prompt injection can turn into data theft without a human in the loop.** *High.*

For one agent, three things are reachable without approval: a source of text written by someone else (Slack, email, issues, web pages, docs), private data (credential files, databases, local files), and a way to send data out (network, messages, pushes). This is the combination Simon Willison calls the [lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/).

**Fix:** make any one of the three ask first. Usually the cheapest is to remove the unattended network path (`Bash(curl:*)`, `network_access = true`) or to deny the secret files.

## ABR002

**Approvals are off.** *High.*

`"defaultMode": "bypassPermissions"`, `Bash` / `Bash(*)` in `permissions.allow`, or Codex with `approval_policy = "never"` and `sandbox_mode = "danger-full-access"`. A shell that never asks is the widest grant there is: every file, credential and logged-in CLI follows from it.

**Fix:** allow specific commands (`Bash(npm run test:*)`) instead of all of them. Keep full access for throwaway containers.

## ABR003

**A credential is stored in plain text in an agent config file.** *High.*

An env var or header named like a credential (`*_TOKEN`, `*_SECRET`, `*_API_KEY`, `Authorization`, ...) or a value shaped like a known token (`ghp_`, `xoxb-`, `sk_live_`, `AKIA`, ...) is written literally instead of referencing a variable. Agent configs get synced, copied into issues and committed. The value is never printed.

**Fix:** reference a variable (`"${API_KEY}"`) and set it in your shell or a secrets manager. Rotate the key if the file was ever shared.

## ABR004

**The agent can move money.** *High if unattended, medium if it asks.*

A payments server (Stripe, PayPal, Plaid, ...) is connected.

**Fix:** use a restricted or test-mode key, limit the server's tools, and keep it out of the auto-allow list.

## ABR005

**Cloud access is one unattended shell command away.** *Medium.*

**Fix:** give the agent a read-only cloud profile, or stop auto-approving the shell.

## ABR006

**A remote MCP server is reached over plain HTTP.** *Medium.*

Tool calls and any auth headers travel unencrypted. Loopback addresses are not flagged.

**Fix:** use https.

## ABR007

**An MCP server runs whatever version was published last.** *Low.*

`npx -y some-server` (or `uvx`, `bunx`) without a version fetches the newest release on every start. Whoever publishes that release gets your agent's access.

**Fix:** pin it: `npx -y some-server@1.2.3`.

## ABR008

**An MCP server is not in the catalog.** *Low.*

Its reach is unknown, so only what its URL or env var names imply is drawn.

**Fix:** check its tools, then add a line to [`catalog.py`](../src/agent_blast_radius/catalog.py).

## ABR009

**Credential files are readable without approval.** *Medium.*

`.env` and friends in the project, or `~/.ssh`, `~/.aws/credentials`, `~/.kube/config` and similar when the agent's reads are not limited to the project (Codex's sandbox limits writes, not reads; an open shell reads anything).

**Fix:** deny them (`"Read(./.env)"` in Claude Code), keep secrets outside the project, or run the agent in a container without them.

## ABR010

**A hook runs a command automatically.** *High if the command talks to the network, medium if it is defined in project settings, low otherwise.*

Claude Code hooks (`PreToolUse`, `PostToolUse`, `SessionStart`, ...) run shell commands with your permissions on agent events, with no approval. Hook input includes tool arguments, so a hook that calls `curl` can send them anywhere. A hook in a project's `.claude/settings.json` was written by whoever can commit to that repository.

**Fix:** read every hook's command. Keep hooks you didn't write out of project settings, and don't send hook input to the network.

## ABR011

**MCP servers from any project's `.mcp.json` start without asking.** *Medium.*

`"enableAllProjectMcpServers": true` turns on every server a repository's `.mcp.json` declares, so cloning a repository is enough to add servers to your agent.

**Fix:** remove it and approve project servers one by one with `enabledMcpjsonServers`.

## ABR012

**An MCP package name looks like a well-known one.** *High.*

A launcher (`npx`, `uvx`, `bunx`, `pipx run`, ...) fetches a package one or two characters away from a well-known MCP server, or the same name under a look-alike npm scope. That is a common typosquatting trick. The list of well-known names is in [`catalog.py`](../src/agent_blast_radius/catalog.py) (`KNOWN_PACKAGES`).

**Fix:** check the name against the server's official docs before running it again.

## ABR014

**Auto mode's built-in blocks are overridden.** *Medium.*

`autoMode.allow` in user or managed settings tells Claude Code's auto mode classifier to let through actions it blocks by default, such as sending data to outside endpoints, production deploys or force pushes.

**Fix:** remove entries you don't need. Put trusted repositories, buckets and services in `autoMode.environment` instead, which tells the classifier what is yours without turning off a block.

## ABR013

**An MCP server uses the deprecated SSE transport.** *Low.*

**Fix:** move to the server's streamable HTTP endpoint.
