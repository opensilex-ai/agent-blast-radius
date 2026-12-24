const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { candidates, resolveReported, allowOpen, managedClaudeSettings } = require("../lib/paths");

function tmp() {
  return fs.mkdtempSync(path.join(os.tmpdir(), "abr-paths-"));
}

test("resolveReported maps ~/, ./, and absolute paths, and ignores defaults", () => {
  assert.equal(resolveReported("(claude-code default)", "/home/u", "/proj"), null);
  assert.equal(resolveReported("~/.claude.json", "/home/u", "/proj"), path.join("/home/u", ".claude.json"));
  assert.equal(resolveReported("./.mcp.json", "/home/u", "/proj"), path.join("/proj", ".mcp.json"));
  assert.equal(resolveReported("/etc/claude-code/managed-settings.json", "/home/u", "/proj"), "/etc/claude-code/managed-settings.json");
  assert.equal(resolveReported("relative.json", "/home/u", "/proj"), null);
});

test("file:open allowlist accepts only paths from the latest scan", () => {
  const home = "/home/u";
  const project = "/proj";
  const result = {
    files_read: ["./.claude/settings.json", "~/.claude.json"],
    findings: [{ evidence: [{ file: "./.mcp.json", key: "mcpServers.x" }] }],
  };
  assert.equal(allowOpen("./.claude/settings.json", result, home, project), path.resolve("/proj/.claude/settings.json"));
  assert.equal(allowOpen("~/.claude.json", result, home, project), path.resolve("/home/u/.claude.json"));
  assert.equal(allowOpen("./.mcp.json", result, home, project), path.resolve("/proj/.mcp.json"));
  assert.equal(allowOpen("/etc/passwd", result, home, project), null);
  assert.equal(allowOpen("./secrets.json", result, home, project), null);
  assert.equal(allowOpen("/proj/.claude/settings.json", result, home, project), path.resolve("/proj/.claude/settings.json"));
  assert.equal(allowOpen("./.claude/settings.json", null, home, project), null);
});

test("candidates include managed Claude settings and command/skill globs without crashing when absent", () => {
  const home = tmp();
  const project = tmp();
  const list = candidates(home, project);
  for (const p of managedClaudeSettings()) assert.ok(list.includes(path.resolve(p)), p);
  assert.ok(list.includes(path.resolve(home, ".claude", "commands")));
  assert.ok(list.includes(path.resolve(project, ".claude", "skills")));
});

test("candidates expand existing command markdown and SKILL.md files", () => {
  const home = tmp();
  const project = tmp();
  const cmd = path.join(project, ".claude", "commands", "nested");
  fs.mkdirSync(cmd, { recursive: true });
  fs.writeFileSync(path.join(cmd, "ship.md"), "# ship\n");
  const skillDir = path.join(home, ".claude", "skills", "review");
  fs.mkdirSync(skillDir, { recursive: true });
  fs.writeFileSync(path.join(skillDir, "SKILL.md"), "# review\n");
  const list = candidates(home, project);
  assert.ok(list.includes(path.resolve(cmd, "ship.md")));
  assert.ok(list.includes(path.resolve(skillDir, "SKILL.md")));
});
