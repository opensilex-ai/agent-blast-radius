#!/usr/bin/env node
// Checks an app that electron-builder packed (`npx electron-builder --dir`): the installed app must
// scan with what it ships, using the same lookup as the app (lib/scanner.js resolveCli), and with
// no Python or scanner from this machine.
//
//   node scripts/check-package.js            # finds the app under dist/
//   node scripts/check-package.js <resources folder>
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const { resolveCli } = require("../lib/scanner");

const DIST = path.resolve(__dirname, "..", "dist");

// resources/ of each packed app under dist/: <name>-unpacked/resources on Windows and Linux,
// mac*/<App>.app/Contents/Resources on macOS.
function findResources(dist = DIST) {
  const found = [];
  if (!fs.existsSync(dist)) return found;
  for (const d of fs.readdirSync(dist)) {
    const dir = path.join(dist, d);
    if (!fs.statSync(dir).isDirectory()) continue;
    if (fs.existsSync(path.join(dir, "resources", "app.asar"))) found.push(path.join(dir, "resources"));
    for (const a of fs.readdirSync(dir).filter((n) => n.endsWith(".app"))) {
      const r = path.join(dir, a, "Contents", "Resources");
      if (fs.existsSync(path.join(r, "app.asar"))) found.push(r);
    }
  }
  return found;
}

function check(resources) {
  // The same paths lib/scanner.js and lib/demo.js compute from inside app.asar/lib.
  const inAsar = path.join(resources, "app.asar", "lib");
  const src = path.resolve(inAsar, "..", "..", "src");
  const examples = path.resolve(inAsar, "..", "..", "examples");
  for (const ex of ["claude-code-hardened", "yolo"]) {
    if (!fs.existsSync(path.join(examples, ex))) throw new Error(`demo example missing: ${path.join(examples, ex)}`);
  }
  const cli = resolveCli({ env: {}, resourcesPath: resources, src });
  if (!cli.cmd.startsWith(resources)) throw new Error(`the app would not use its own Python: ${cli.cmd}`);
  const env = { ...cli.env, NO_COLOR: "1", PATH: "" };
  if (process.platform === "win32") env.SystemRoot = process.env.SystemRoot;
  const out = execFileSync(cli.cmd, [...cli.args, "--demo", "--format", "json", "--no-files"], {
    env,
    encoding: "utf8",
    maxBuffer: 32 * 1024 * 1024,
  });
  const report = JSON.parse(out);
  const score = report.summary && report.summary.score;
  if (score !== 72) throw new Error(`demo score ${score}, expected 72`);
  const pyc = [];
  (function walk(d) {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      if (e.isDirectory()) walk(path.join(d, e.name));
      else if (e.name.endsWith(".pyc")) pyc.push(e.name);
    }
  })(src);
  if (pyc.length) throw new Error(`scanning wrote .pyc files into the app: ${pyc.slice(0, 3).join(", ")}`);
  return { python: cli.cmd, score };
}

if (require.main === module) {
  const targets = process.argv[2] ? [path.resolve(process.argv[2])] : findResources();
  if (!targets.length) {
    console.error("no packed app under dist/; run `npx electron-builder --dir` first");
    process.exit(1);
  }
  for (const r of targets) {
    const { python, score } = check(r);
    console.log(`ok: ${r}\n    scans with ${python}, demo score ${score}`);
  }
}

module.exports = { findResources, check };
