---
name: agent-blast-radius
description: Show what this agent and the user's other AI agents can reach on this machine (shell, files, credentials, MCP servers, payments) and which of it needs no approval. Use when the user asks what you can access, whether their agent setup is safe, or before adding an MCP server.
---

Run:

```bash
uvx --from git+https://github.com/opensilex-ai/agent-blast-radius agent-blast-radius --format json --no-files
```

If `uvx` is missing, use `pipx run --spec git+https://github.com/opensilex-ai/agent-blast-radius agent-blast-radius --format json --no-files`.

Then tell the user, in plain words:

1. How many kinds of access are reachable and how many need no approval (`summary`).
2. Each `high` finding: what could happen, and the config file and key that causes it (`evidence`).
3. The smallest config change that removes each high finding. Suggest it; do not edit their config unless they ask.

The scan reads local config files only. It does not open credential files. If a token appears inside a permission rule in the output, do not repeat it; tell the user to rotate it. Do not try to read them yourself.
If they want the picture, run the first command without the options and point them to `blast-radius.svg`.
