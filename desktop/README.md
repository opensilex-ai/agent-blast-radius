# agent-blast-radius desktop (prototype)

A frog in your menu bar (macOS) or system tray (Windows, Linux) that watches your AI agents' config files, re-scans locally when one changes, and only speaks up when something matters.

| Calm | Something changed | Ask about a finding | Fixed |
|---|---|---|---|
| <img src="screenshots/1-calm-en.png" width="220"> | <img src="screenshots/2-alarmed-en.png" width="220"> | <img src="screenshots/3-ask-en.png" width="220"> | <img src="screenshots/4-fixed-en.png" width="220"> |

## Try it

From a clone of this repo, with Node 20+ and Python 3.11+:

```bash
cd desktop
npm install
npm run demo     # a throwaway project; use the tray menu > Demo to make it dangerous
npm start        # your machine: ~ plus the project folder you pick in the tray menu
```

`npm run demo` starts from `examples/claude-code-hardened` (16/100). Pick **Demo > Let Claude Code skip all approvals** in the tray menu: within a few seconds the score jumps, the frog looks alarmed, and a notification says which agent and which config. Click it to open the popup on that finding.

`npm run preview` builds `preview/` (the same popup, fed with real CLI output, inside a fake desktop) for viewing in a browser without Electron.

## How it works

- **The CLI does the scanning.** The app runs `agent-blast-radius --format json` and reads its output. The Python core is unchanged and still has no dependencies. Set `ABR_CLI` (for example `uvx agent-blast-radius`) to use an installed CLI instead of this repo's `src/`.
- **Watching.** Every 2 seconds it checks the modification time of the files the CLI reads (`lib/paths.js` mirrors `scan.py`), including files that don't exist yet, such as a new `.mcp.json`. Any change triggers a re-scan.
- **When it notifies.** A new high finding, or a score rise of 10 or more. Improvements update the frog and the popup quietly. The first run ever notifies once if there are high findings. Rules and tests are in `lib/diff.js` and `test/`.
- **The frog.** Calm is the artwork as drawn. With a high finding or a score of 25+ it frowns and sweats; at 50+ it looks alarmed and the popup turns red.
- **Full report** writes the CLI's HTML report to the app's data folder and opens it.
- **Ask about this** shows exactly what would be sent (one finding, never a credential value). "Copy only" keeps everything local. "Copy and open Claude" copies it and opens claude.ai with it as the first message (it stays on the clipboard in case the page does not pick it up). Nothing else ever leaves the machine.

## Not done yet

- In-app chat: "Ask about this" hands off to Claude in the browser, or to whatever you paste it into.
- One project at a time (plus your home directory).
- No packaging, auto-start at login or code signing.
- The "why" and "fix" text comes from the CLI in English; titles are translated in `ui/i18n.js`.
- The macOS menu bar icon is in color, not a template image.

`npm run screenshots` regenerates `screenshots/` by walking the demo (needs a display; on Linux use `xvfb-run`). `assets/` is generated from the original frog artwork by `scripts/make_assets.py`.
