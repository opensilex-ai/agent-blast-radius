// Runs the agent-blast-radius CLI and returns its JSON. The desktop app never scans by itself:
// the zero-dependency Python CLI stays the single source of truth.
const { execFile } = require("child_process");
const fs = require("fs");
const path = require("path");

const REPO_SRC = path.resolve(__dirname, "..", "..", "src");

// Split a command line on spaces, honouring single and double quotes.
function splitQuoted(s) {
  const out = [];
  let cur = "";
  let quote = null;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quote) {
      if (c === quote) quote = null;
      else cur += c;
    } else if (c === '"' || c === "'") {
      quote = c;
    } else if (/\s/.test(c)) {
      if (cur) {
        out.push(cur);
        cur = "";
      }
    } else {
      cur += c;
    }
  }
  if (cur) out.push(cur);
  return out;
}

// Parse ABR_CLI. Prefer a JSON array, then a single existing file path (so a path
// with spaces works without quoting), then shell-style quoted tokens.
function parseAbrCli(raw) {
  const s = String(raw || "").trim();
  if (!s) return null;
  if (s.startsWith("[")) {
    try {
      const arr = JSON.parse(s);
      if (Array.isArray(arr) && arr.length && arr.every((x) => typeof x === "string" && x)) {
        return { cmd: arr[0], args: arr.slice(1) };
      }
    } catch {
      // fall through
    }
  }
  try {
    if (fs.existsSync(s) && fs.statSync(s).isFile()) return { cmd: s, args: [] };
  } catch {
    // fall through
  }
  const parts = splitQuoted(s);
  if (!parts.length) return null;
  return { cmd: parts[0], args: parts.slice(1) };
}

// The Python that ships inside the installed app (see scripts/bundle-python.js).
function bundledPython(resourcesPath, platform = process.platform, exists = fs.existsSync) {
  if (!resourcesPath) return null;
  const p = platform === "win32"
    ? path.join(resourcesPath, "python", "python.exe")
    : path.join(resourcesPath, "python", "bin", "python3");
  return exists(p) ? p : null;
}

// Which command runs the CLI, in order of preference:
//   1. ABR_CLI, e.g. "silex-blast-radius" or "uvx --from <repo> silex-blast-radius"
//   2. the scanner's own sources next to the app: this repository's src/ when the app runs from
//      a clone, or resources/src in an installed app. An installed app runs them with the Python
//      it ships, so it needs nothing else on the machine.
//   3. agent-blast-radius on PATH
function resolveCli({
  env = process.env,
  platform = process.platform,
  resourcesPath = process.resourcesPath,
  exists = fs.existsSync,
  src = REPO_SRC,
} = {}) {
  if (env.ABR_CLI) {
    const parsed = parseAbrCli(env.ABR_CLI);
    if (parsed) return { ...parsed, env: {} };
  }
  if (exists(path.join(src, "agent_blast_radius", "__main__.py"))) {
    const bundled = env.ABR_PYTHON ? null : bundledPython(resourcesPath, platform, exists);
    if (bundled) {
      // -s: ignore the user's site-packages. No .pyc files: the app bundle may be read-only or signed.
      return {
        cmd: bundled,
        args: ["-s", "-m", "agent_blast_radius"],
        env: { PYTHONPATH: src, PYTHONDONTWRITEBYTECODE: "1", PYTHONHOME: "", PYTHONSAFEPATH: "1" },
      };
    }
    const python = env.ABR_PYTHON || (platform === "win32" ? "python" : "python3");
    return { cmd: python, args: ["-m", "agent_blast_radius"], env: { PYTHONPATH: src } };
  }
  return { cmd: "agent-blast-radius", args: [], env: {} };
}

function run(extra, { timeout = 30000 } = {}) {
  const cli = resolveCli();
  return new Promise((resolve, reject) => {
    execFile(
      cli.cmd,
      [...cli.args, ...extra],
      { env: { ...process.env, ...cli.env, NO_COLOR: "1" }, timeout, maxBuffer: 32 * 1024 * 1024, windowsHide: true },
      (err, stdout, stderr) => {
        // exit code 1 only means --fail-on tripped; we never pass it, but stay tolerant
        if (err && !(err.code === 1 && stdout)) {
          err.message = `${err.message}\n${stderr || ""}`.trim();
          return reject(err);
        }
        resolve(stdout);
      }
    );
  });
}

function target({ project, home }) {
  const args = [project];
  if (home) args.push("--home", home);
  return args;
}

async function scanJson(opts) {
  const out = await run([...target(opts), "--format", "json", "--no-files"]);
  return JSON.parse(out);
}

// Writes a fresh HTML report and returns its path.
async function writeHtmlReport(opts, dir) {
  const html = await run([...target(opts), "--format", "html", "--no-files"]);
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, "blast-radius.html");
  fs.writeFileSync(file, html, "utf8");
  return file;
}

module.exports = { scanJson, writeHtmlReport, resolveCli, parseAbrCli, bundledPython, REPO_SRC };
