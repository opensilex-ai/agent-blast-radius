// The config files the CLI reads (mirrors scan.py), so the app can notice a change
// without scanning on a timer. Files that don't exist yet are watched too: creating
// .mcp.json or .claude/settings.local.json is exactly the kind of change that matters.
const fs = require("fs");
const os = require("os");
const path = require("path");

const SECRET_FILES = [".env", ".env.local", ".env.production", ".envrc", ".npmrc", ".pypirc", "credentials.json", "secrets.json"];
const HOME_SECRETS = [".ssh", ".aws/credentials", ".config/gcloud", ".kube/config", ".docker/config.json", ".netrc", ".git-credentials"];

// Org-managed Claude Code settings (PR #7). Watch every OS location so a file that
// appears later still triggers a re-scan; missing or unreadable paths are fine.
function managedClaudeSettings() {
  const programData = process.env.PROGRAMDATA || "C:\\ProgramData";
  return [
    "/Library/Application Support/ClaudeCode/managed-settings.json",
    "/etc/claude-code/managed-settings.json",
    path.join(programData, "ClaudeCode", "managed-settings.json"),
  ];
}

function safeReaddir(dir) {
  try {
    return fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return [];
  }
}

// Slash-command markdown under .claude/commands, including nested folders.
function commandMarkdown(dir, out) {
  for (const ent of safeReaddir(dir)) {
    const p = path.join(dir, ent.name);
    try {
      if (ent.isDirectory()) commandMarkdown(p, out);
      else if (ent.isFile() && ent.name.endsWith(".md")) out.push(p);
    } catch {
      // unreadable entry: skip
    }
  }
}

// .claude/skills/<name>/SKILL.md
function skillMarkdown(dir, out) {
  for (const ent of safeReaddir(dir)) {
    if (!ent.isDirectory()) continue;
    const skill = path.join(dir, ent.name, "SKILL.md");
    try {
      if (fs.existsSync(skill)) out.push(skill);
    } catch {
      // unreadable: skip
    }
  }
}

// Directories plus any matching files that already exist, for home and project.
function claudeExtras(home, project) {
  const out = [];
  for (const base of [path.join(home, ".claude"), path.join(project, ".claude")]) {
    const commands = path.join(base, "commands");
    const skills = path.join(base, "skills");
    out.push(base, commands, skills);
    commandMarkdown(commands, out);
    skillMarkdown(skills, out);
  }
  return out;
}

function candidates(home, project) {
  const h = (...p) => path.join(home, ...p);
  const pr = (...p) => path.join(project, ...p);
  const appdata = process.env.APPDATA || h("AppData", "Roaming");
  const codeUser = [h(".config", "Code", "User"), h("Library", "Application Support", "Code", "User"), path.join(appdata, "Code", "User")];
  const list = [
    h(".claude.json"), h(".claude", "settings.json"), pr(".claude", "settings.json"), pr(".claude", "settings.local.json"), pr(".mcp.json"),
    h(".codex", "config.toml"),
    h(".cursor", "mcp.json"), pr(".cursor", "mcp.json"),
    h(".codeium", "windsurf", "mcp_config.json"),
    h("Library", "Application Support", "Claude", "claude_desktop_config.json"), h(".config", "Claude", "claude_desktop_config.json"),
    path.join(appdata, "Claude", "claude_desktop_config.json"),
    h(".gemini", "settings.json"), pr(".gemini", "settings.json"),
    pr(".vscode", "mcp.json"), ...codeUser.map((c) => path.join(c, "mcp.json")),
    ...codeUser.map((c) => path.join(c, "globalStorage", "saoudrizwan.claude-dev", "settings", "cline_mcp_settings.json")),
    ...codeUser.map((c) => path.join(c, "globalStorage", "rooveterinaryinc.roo-cline", "settings", "mcp_settings.json")),
    pr(".roo", "mcp.json"),
    h(".aws", "amazonq", "mcp.json"), pr(".amazonq", "mcp.json"),
    h(".config", "zed", "settings.json"), pr(".zed", "settings.json"),
    h(".config", "opencode", "opencode.json"), pr("opencode.json"),
    ...SECRET_FILES.map((f) => pr(f)),
    ...HOME_SECRETS.map((f) => h(f)),
    ...managedClaudeSettings(),
    ...claudeExtras(home, project),
  ];
  return [...new Set(list.map((p) => path.resolve(p)))];
}

// "~/x" and "./x" in CLI output back to real paths.
function resolveReported(file, home, project) {
  if (!file || file.startsWith("(")) return null; // "(claude-code default)" and the like
  if (file.startsWith("~/")) return path.join(home, file.slice(2));
  if (file.startsWith("./")) return path.join(project, file.slice(2));
  return path.isAbsolute(file) ? file : null;
}

function normalizePath(p) {
  return path.resolve(p);
}

// Paths the latest scan actually reported: files_read plus finding evidence.
function scanAllowlist(result, home, project) {
  const allowed = new Set();
  const add = (file) => {
    const p = resolveReported(file, home, project);
    if (p) allowed.add(normalizePath(p));
  };
  for (const f of result?.files_read || []) add(f);
  for (const finding of result?.findings || []) {
    for (const e of finding.evidence || []) add(e.file);
  }
  return allowed;
}

// file:open may only reveal a path the latest scan reported.
function allowOpen(reported, result, home, project) {
  const p = resolveReported(reported, home, project);
  if (!p) return null;
  const resolved = normalizePath(p);
  return scanAllowlist(result, home, project).has(resolved) ? resolved : null;
}

function defaultHome() {
  return os.homedir();
}

module.exports = {
  candidates,
  resolveReported,
  defaultHome,
  managedClaudeSettings,
  scanAllowlist,
  allowOpen,
};
