// Demo mode: a throwaway project that starts from the hardened example, plus menu items that
// make it dangerous, so you can watch the frog react without touching your real configs.
const fs = require("fs");
const os = require("os");
const path = require("path");

const EXAMPLES = path.resolve(__dirname, "..", "..", "examples");

function copyTree(src, dst) {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {
    const s = path.join(src, e.name), d = path.join(dst, e.name);
    if (e.isDirectory()) copyTree(s, d);
    else fs.copyFileSync(s, d);
  }
}

function setup() {
  const dir = path.join(os.tmpdir(), "agent-blast-radius-demo");
  reset(dir);
  return dir;
}

function reset(dir) {
  fs.rmSync(path.join(dir, ".claude"), { recursive: true, force: true });
  fs.rmSync(path.join(dir, ".codex"), { recursive: true, force: true });
  fs.rmSync(path.join(dir, ".mcp.json"), { force: true });
  copyTree(path.join(EXAMPLES, "claude-code-hardened"), dir);
}

function bypass(dir) {
  fs.copyFileSync(path.join(EXAMPLES, "yolo", ".claude", "settings.json"), path.join(dir, ".claude", "settings.json"));
}

function codex(dir) {
  fs.mkdirSync(path.join(dir, ".codex"), { recursive: true });
  fs.copyFileSync(path.join(EXAMPLES, "yolo", ".codex", "config.toml"), path.join(dir, ".codex", "config.toml"));
}

module.exports = { setup, reset, bypass, codex, EXAMPLES };
