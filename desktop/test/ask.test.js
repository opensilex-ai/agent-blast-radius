const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const { claudeNewUrl, CLAUDE_NEW } = require("../lib/ask");
const { t } = require("../ui/i18n");

test("Ask about this opens a blank Claude chat with no query string", () => {
  assert.equal(claudeNewUrl(), "https://claude.ai/new");
  assert.equal(CLAUDE_NEW.includes("?"), false);
  assert.equal(claudeNewUrl().includes("q="), false);
});

test("main process copies the prompt and never puts it in the Claude URL", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "main.js"), "utf8");
  assert.match(src, /claudeNewUrl\(\)/);
  assert.doesNotMatch(src, /claude\.ai\/new\?q=/);
  assert.doesNotMatch(src, /encodeURIComponent\(String\(text\)\)/);
});

test("UI copy tells the user to paste and that the prompt stays on the clipboard", () => {
  const L = t();
  assert.match(L.askOpened, /paste/i);
  assert.match(L.askOpened, /clipboard/i);
  assert.match(L.askCopied, /clipboard/i);
  assert.match(L.askBody, /clipboard/i);
});
