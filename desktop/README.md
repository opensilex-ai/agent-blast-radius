# agent-blast-radius desktop (prototype)

The Silex neon frog sits on your desktop and watches your AI agents' config files. It re-scans locally when one changes. Risk rises in its body like a water level: green and empty when all is well, amber and half full for a warning, red and nearly full for high risk. Then it hops and says "I need your attention" until the problem is fixed.

| Safe | Scanning | High risk |
|---|---|---|
| <img src="screenshots/pet-safe.png" width="180"> | <img src="screenshots/pet-scan.png" width="180"> | <img src="screenshots/pet-high.png" width="180"> |

Click the frog for the panel:

| Safe | Something changed | Ask about a finding | Fixed |
|---|---|---|---|
| <img src="screenshots/1-safe.png" width="220"> | <img src="screenshots/2-high.png" width="220"> | <img src="screenshots/3-ask.png" width="220"> | <img src="screenshots/4-fixed.png" width="220"> |

## Try it

From a clone of this repo, with Node 20+ and Python 3.11+:

```bash
cd desktop
npm install
npm run demo     # a throwaway project; right-click the frog > Demo to make it dangerous
npm start        # your machine: ~ plus the project folder you pick in the frog's menu
```

`npm test` runs the desktop unit tests (`node --test`). `npm run demo` starts from `examples/claude-code-hardened` (16/100). Right-click the frog and pick **Demo > Let Claude Code skip all approvals**: within a few seconds the frog sweeps its scan light, turns red and nearly full, and says "I need your attention", and a notification says which agent and which config. Click the frog or the notification to open the panel on that finding.

`npm run preview` builds `preview/`: the same frog and panel pages, fed with real CLI output, on a fake desktop in the browser, with no Electron needed.

## How it works

- **The CLI does the scanning.** The app runs `agent-blast-radius --format json` and reads its output. The Python core is unchanged and still has no dependencies. Set `ABR_CLI` (for example `uvx silex-blast-radius`) to use an installed CLI instead of this repo's `src/`.
- **Watching.** Every 2 seconds it checks the modification time of the files the CLI reads (`lib/paths.js` mirrors `scan.py`), including files that don't exist yet, such as a new `.mcp.json`. It also watches managed Claude Code settings (`managed-settings.json` under `/Library/Application Support/ClaudeCode`, `/etc/claude-code`, and `%PROGRAMDATA%\ClaudeCode`) and `.claude/commands/**/*.md` plus `.claude/skills/*/SKILL.md`, so those configs trigger a re-scan as soon as they appear. Missing or unreadable paths are skipped. Any change triggers a re-scan.
- **When it notifies.** A new high finding, or a score rise of 10 or more. Improvements update the frog and the popup quietly. The first run ever notifies once if there are high findings. Rules and tests are in `lib/diff.js` and `test/`.
- **The frog.** A transparent, always-on-top window you can drag anywhere; it remembers where you left it. It bobs and wiggles; the art itself turns its mouth into a scan light now and then. States: safe (score under 25, no high finding), scan (while scanning, at least one full sweep), warn (a high finding or 25+), high (50+). In warn and high it hops. Click it for the panel; right-click for the full report, Ask Claude, snooze alerts for an hour, hide the frog, or quit. The tray icon stays as a fallback when the frog is hidden.
- **The art.** `assets/mascot/source/` is the finished Silex neon frog, unchanged. `scripts/mascot_assets.py` adds a little life to it (eyes that wander and follow the scan light, an elastic stretch of the body now and then, all off under reduced motion), derives the light-theme frogs (neon colours flowing through the body, with a sheen sweeping across now and then, so it shows on white) and draws the tray icons (state shown by outline colour, fill height and eye shape, readable at 16px). The frog and tray icon follow the OS light or dark theme; the panel is always dark.
- **The panel** uses the frog's world: a dark pond, neon accents in the state colour, a faint grid, and the score as a water level in a glass tube.
- **Full report** writes the CLI's HTML report to the app's data folder and opens it. The report uses the same dark neon look (the README graph keeps its light style).
- **Ask about this** shows exactly what would be sent (one finding, never a credential value). "Copy only" keeps everything local. "Copy and open Claude" copies the prompt and opens a blank `https://claude.ai/new` chat — the finding, including file paths and config keys, is not put in the URL. Paste it yourself. The prompt stays on the clipboard until you paste it or copy something else. Nothing else ever leaves the machine.

## Not done yet

- In-app chat: "Ask about this" hands off to Claude in the browser, or to whatever you paste it into.
- One project at a time (plus your home directory).
- No packaging, auto-start at login or code signing.
- The macOS menu bar icon is in colour, not a template image.
- Clicks on the transparent corners of the frog's window still land on the frog, not on what is behind it.

`npm run screenshots` regenerates `screenshots/` by walking the demo (needs a display; on Linux use `xvfb-run`). `assets/mascot/` light frogs and tray icons are generated by `scripts/mascot_assets.py`.
