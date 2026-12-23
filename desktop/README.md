# agent-blast-radius desktop (prototype)

A cartoon frog that sits on your desktop and watches your AI agents' config files. It re-scans locally when one changes. When all is well it bobs and blinks; when something needs you, it puts on its Santa hat and says "I need your attention". The hat stays on until the problem is fixed.

| All quiet | Needs attention |
|---|---|
| <img src="screenshots/pet-calm.png" width="180"> | <img src="screenshots/pet-attention.png" width="180"> |

Click the frog for the panel:

| Calm | Something changed | Ask about a finding | Fixed |
|---|---|---|---|
| <img src="screenshots/1-calm.png" width="220"> | <img src="screenshots/2-alarmed.png" width="220"> | <img src="screenshots/3-ask.png" width="220"> | <img src="screenshots/4-fixed.png" width="220"> |

## Try it

From a clone of this repo, with Node 20+ and Python 3.11+:

```bash
cd desktop
npm install
npm run demo     # a throwaway project; right-click the frog > Demo to make it dangerous
npm start        # your machine: ~ plus the project folder you pick in the frog's menu
```

`npm run demo` starts from `examples/claude-code-hardened` (16/100). Right-click the frog and pick **Demo > Let Claude Code skip all approvals**: within a few seconds the score jumps, the frog puts on its hat and says "I need your attention", and a notification says which agent and which config. Click the frog or the notification to open the panel on that finding.

`npm run preview` builds `preview/`: the same frog and panel pages, fed with real CLI output, on a fake desktop in the browser, with no Electron needed.

## How it works

- **The CLI does the scanning.** The app runs `agent-blast-radius --format json` and reads its output. The Python core is unchanged and still has no dependencies. Set `ABR_CLI` (for example `uvx agent-blast-radius`) to use an installed CLI instead of this repo's `src/`.
- **Watching.** Every 2 seconds it checks the modification time of the files the CLI reads (`lib/paths.js` mirrors `scan.py`), including files that don't exist yet, such as a new `.mcp.json`. Any change triggers a re-scan.
- **When it notifies.** A new high finding, or a score rise of 10 or more. Improvements update the frog and the popup quietly. The first run ever notifies once if there are high findings. Rules and tests are in `lib/diff.js` and `test/`.
- **The frog.** A transparent, always-on-top window you can drag anywhere; it remembers where you left it. It bobs, blinks and wiggles now and then. With a high finding or a score of 25+ it puts on its Santa hat, frowns and sweats; at 50+ it looks alarmed and hops, and the panel turns red. Click it for the panel; right-click for the full report, Ask Claude, snooze alerts for an hour, hide the frog, or quit. The tray icon stays as a fallback when the frog is hidden.
- **The art.** `scripts/remove_hat.py` takes the hat off the original artwork and redraws the head under it; the hat becomes its own layer (`assets/hat-*.png`) that lines up with the frog.
- **Full report** writes the CLI's HTML report to the app's data folder and opens it.
- **Ask about this** shows exactly what would be sent (one finding, never a credential value). "Copy only" keeps everything local. "Copy and open Claude" copies it and opens claude.ai with it as the first message (it stays on the clipboard in case the page does not pick it up). Nothing else ever leaves the machine.

## Not done yet

- In-app chat: "Ask about this" hands off to Claude in the browser, or to whatever you paste it into.
- One project at a time (plus your home directory).
- No packaging, auto-start at login or code signing.
- The macOS menu bar icon is in color, not a template image.
- Clicks on the transparent corners of the frog's window still land on the frog, not on what is behind it.

`npm run screenshots` regenerates `screenshots/` by walking the demo (needs a display; on Linux use `xvfb-run`). `assets/` is generated from the original frog artwork by `scripts/remove_hat.py` and `scripts/make_assets.py`.
