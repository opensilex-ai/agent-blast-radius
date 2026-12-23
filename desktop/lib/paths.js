// The config files the CLI reads (mirrors scan.py), so the app can notice a change
// without scanning on a timer. Files that don't exist yet are watched too: creating
// .mcp.json or .claude/settings.local.json is exactly the kind of change that matters.
const os = require("os");
const path = require("path");

const SECRET_FILES = [".env", ".env.local", ".env.production", ".envrc", ".npmrc", ".pypirc", "credentials.json", "secrets.json"];
const HOME_SECRETS = [".ssh", ".aws/credentials", ".config/gcloud", ".kube/config", ".docker/config.json", ".netrc", ".git-credentials"];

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

function defaultHome() {
  return os.homedir();
}

module.exports = { candidates, resolveReported, defaultHome };
