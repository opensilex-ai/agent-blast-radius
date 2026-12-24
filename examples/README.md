# Examples

Each folder is a fake home directory and project, with fake keys. Scan one with:

```bash
agent-blast-radius --home examples/<name> examples/<name>
```

In `acme-api` the project sits inside the home directory, so point at it: `agent-blast-radius --home examples/acme-api/after examples/acme-api/after/work/acme-api`.

| Folder | Score | What it shows |
|---|---|---|
| `acme-api/before` | 72 | The `--demo` setup: 3 agents, 9 MCP servers, 4 high-risk findings |
| `acme-api/after` | 43 | The same setup with the fixes the tool suggests, 0 high-risk findings |
| `yolo` | 69 | Claude Code in bypass mode, Codex with full access, Slack and fetch servers |
| `claude-code-hardened` | 16 | Commands pre-approved one by one, `.env` denied, `curl` blocked, GitHub token by reference |
| `codex-hardened` | 15 | Workspace-write sandbox, network off, asks before leaving the sandbox |

Copy the hardened settings as a starting point. They are examples, not a policy: adjust the allowed commands to your project.
