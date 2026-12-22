# Examples

Each folder is a fake home directory and project. Scan one with:

```bash
agent-blast-radius --home examples/<name> examples/<name>
```

| Folder | Score | What it shows |
|---|---|---|
| `yolo` | 69 | Claude Code in bypass mode, Codex with full access, Slack and fetch servers |
| `claude-code-hardened` | 16 | Commands pre-approved one by one, `.env` denied, `curl` blocked, GitHub token by reference |
| `codex-hardened` | 15 | Workspace-write sandbox, network off, asks before leaving the sandbox |

Copy the hardened settings as a starting point. They are examples, not a policy: adjust the allowed commands to your project.
