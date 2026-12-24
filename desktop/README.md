# agent-blast-radius desktop (prototype)

The SILEX Fluid Morph frog sits on your desktop and watches your AI agents' config files. It re-scans locally when one changes. The frog keeps its green belly in every state; risk shows only as a small dot in its lower-right corner: none when all is well, amber for a warning, coral with a "!" for high risk. Then it hops and says "I need your attention" until the problem is fixed. While it scans it morphs from cloud to ball to frog.

| Safe | Scanning | High risk |
|---|---|---|
| <img src="screenshots/pet-safe.png" width="180"> | <img src="screenshots/pet-scan.webp" width="180"> | <img src="screenshots/pet-high.png" width="180"> |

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

`npm test` runs the desktop unit tests (`node --test`). `npm run demo` starts from `examples/claude-code-hardened` (16/100). Right-click the frog and pick **Demo > Let Claude Code skip all approvals**: within a few seconds the frog morphs while it scans, gets a coral dot, and says "I need your attention", and a notification says which agent and which config. Click the frog or the notification to open the panel on that finding.

`npm run preview` builds `preview/`: the same frog and panel pages, fed with real CLI output, on a fake desktop in the browser, with no Electron needed.

## How it works

- **The CLI does the scanning.** The app runs `agent-blast-radius --format json` and reads its output. The Python core is unchanged and still has no dependencies. Set `ABR_CLI` (for example `silex-blast-radius`) to use an installed CLI instead of this repo's `src/`.
- **Watching.** Every 2 seconds it checks the modification time of the files the CLI reads (`lib/paths.js` mirrors `scan.py`), including files that don't exist yet, such as a new `.mcp.json`. It also watches managed Claude Code settings (`managed-settings.json` under `/Library/Application Support/ClaudeCode`, `/etc/claude-code`, and `%PROGRAMDATA%\ClaudeCode`) and `.claude/commands/**/*.md` plus `.claude/skills/*/SKILL.md`, so those configs trigger a re-scan as soon as they appear. Missing or unreadable paths are skipped. Any change triggers a re-scan.
- **When it notifies.** A new high finding, or a score rise of 10 or more. Improvements update the frog and the popup quietly. The first run ever notifies once if there are high findings. Rules and tests are in `lib/diff.js` and `test/`.
- **The frog.** A transparent, always-on-top window you can drag anywhere; it remembers where you left it. It bobs and wiggles now and then. States: safe (score under 25, no high finding), scan (while scanning, plays the Fluid Morph loop for at least 3 seconds and says "Scanning…"), warn (a high finding or 25+), high (50+). "I need your attention" waits until the scan is over and shows only for warn or high, and not while alerts are snoozed. In warn and high it hops. Click it for the panel; right-click for the full report, Ask Claude, snooze alerts for an hour, hide the frog, or quit. The tray icon stays as a fallback when the frog is hidden.
- **The art.** `assets/mascot/source/` holds the approved SILEX Fluid Morph frogs and tray icons, unchanged; `assets/mascot/morph.webp` is the scan loop. `scripts/mascot_assets.py` sizes them for the app: the frogs, the tray icons (the dot alone at 16px, the same icon on light and dark menu bars), six frames of a gentle size pulse for the tray while scanning, and notification icons. Under reduced motion the frog and tray stay still.
- **The panel** uses the SILEX colour tokens: light and clean by default, dark when the OS is dark. Large areas use a tint of the state colour, small text uses the darker ink, and red is kept for high risk.
- **Full report** writes the CLI's HTML report to the app's data folder and opens it. The report uses the same SILEX colours and follows the OS light or dark setting. Like the README pictures, its graph uses the SILEX pearl jelly labels, with the answer written beside each kind of access: coral apricot for Never asks, honey apricot for Partly open, mint for Asks first, each with a lilac corner; the score bar runs from brand violet to blue, coral red only for high risk (the README graph from `--format svg` keeps its light style).
- **Ask about this** shows exactly what would be sent (one finding, never a credential value). "Copy only" keeps everything local. "Copy and open Claude" copies the prompt and opens a blank `https://claude.ai/new` chat — the finding, including file paths and config keys, is not put in the URL. Paste it yourself. The prompt stays on the clipboard until you paste it or copy something else. Nothing else ever leaves the machine.

## Not done yet

- In-app chat: "Ask about this" hands off to Claude in the browser, or to whatever you paste it into.
- One project at a time (plus your home directory).
- No packaging, auto-start at login or code signing.
- The macOS menu bar icon is in colour, not a template image.
- Clicks on the transparent corners of the frog's window still land on the frog, not on what is behind it.

`npm run screenshots` regenerates `screenshots/` by walking the demo (needs a display; on Linux use `xvfb-run`), and saves the frames for the scanning loop; `python3 scripts/scan_loop.py screenshots/pet-scan-frames screenshots/pet-scan.webp` turns them into `pet-scan.webp`. The sized frogs and icons in `assets/mascot/` are generated from `assets/mascot/source/` by `scripts/mascot_assets.py`.
