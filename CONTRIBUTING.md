# Contributing

Thanks for helping. Three kinds of change are most useful, in this order.

## 1. Add an MCP server to the catalog

One line in [`src/agent_blast_radius/catalog.py`](src/agent_blast_radius/catalog.py):

```python
("linear", [r"linear"], ["docs"], "Linear issues"),
#  id       patterns     kinds of access   short note
```

- Patterns are matched against the server's name, command line or URL.
- Kinds of access are the 12 keys in [`model.py`](src/agent_blast_radius/model.py) (`CAPABILITIES`).
- Put a link to the server's docs in the PR description.
- Keep it to what the server can do with default settings.

## 2. Support another agent

Open an issue with the config file's location on each OS, a redacted example, and how that agent decides when to ask the user. Then add a reader in [`scan.py`](src/agent_blast_radius/scan.py) and a test in [`tests/`](tests/) that writes a small config into `tmp_path`.

## 3. Fix a wrong result

Run with `--share` and paste the output in an issue, together with what you expected and why (a link to the agent's docs is best).

## Ground rules

- Standard library only. No runtime dependencies.
- Never read a credential's value into any output. Tests check every output format.
- Every edge needs a source (`file`, `key`). Tests fail without one.
- `pytest -q` passes, and `agent-blast-radius --demo` still prints the numbers in the README.

## Dev setup

```bash
git clone https://github.com/opensilex-ai/agent-blast-radius
cd agent-blast-radius
uv venv && uv pip install -e . pytest
pytest -q
silex-blast-radius --demo
```
