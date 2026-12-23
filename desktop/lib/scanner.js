// Runs the agent-blast-radius CLI and returns its JSON. The desktop app never scans by itself:
// the zero-dependency Python CLI stays the single source of truth.
const { execFile } = require("child_process");
const fs = require("fs");
const path = require("path");

const REPO_SRC = path.resolve(__dirname, "..", "..", "src");

// Which command runs the CLI, in order of preference:
//   1. ABR_CLI, e.g. "agent-blast-radius" or "uvx agent-blast-radius"
//   2. this repository's own src/ (when the app runs from a clone)
//   3. agent-blast-radius on PATH
function resolveCli() {
  if (process.env.ABR_CLI) {
    const [cmd, ...args] = process.env.ABR_CLI.split(" ").filter(Boolean);
    return { cmd, args, env: {} };
  }
  const python = process.env.ABR_PYTHON || (process.platform === "win32" ? "python" : "python3");
  if (fs.existsSync(path.join(REPO_SRC, "agent_blast_radius", "__main__.py"))) {
    return { cmd: python, args: ["-m", "agent_blast_radius"], env: { PYTHONPATH: REPO_SRC } };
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

module.exports = { scanJson, writeHtmlReport, resolveCli };
