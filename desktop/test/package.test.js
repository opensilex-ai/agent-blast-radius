const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { resolveCli, bundledPython } = require("../lib/scanner");
const { pickInstall, uvRequest, targetDir, interpreter, payload, DEMO_EXAMPLES } = require("../scripts/bundle-python");
const { findResources, check } = require("../scripts/check-package");

const ROOT = path.resolve(__dirname, "..");

// A fake installed app: resources/{app.asar, src/agent_blast_radius, python/...}
function fakeResources(platform) {
  const res = fs.mkdtempSync(path.join(os.tmpdir(), "abr res "));
  fs.writeFileSync(path.join(res, "app.asar"), "");
  fs.mkdirSync(path.join(res, "src", "agent_blast_radius"), { recursive: true });
  fs.writeFileSync(path.join(res, "src", "agent_blast_radius", "__main__.py"), "");
  const py = interpreter(path.join(res, "python"), platform);
  fs.mkdirSync(path.dirname(py), { recursive: true });
  fs.writeFileSync(py, "");
  return { res, py, src: path.join(res, "src") };
}

test("an installed app scans with the Python it ships, not the machine's", () => {
  for (const platform of ["darwin", "linux", "win32"]) {
    const { res, py, src } = fakeResources(platform);
    const cli = resolveCli({ env: {}, platform, resourcesPath: res, src });
    assert.equal(cli.cmd, py);
    assert.deepEqual(cli.args, ["-s", "-m", "agent_blast_radius"]);
    assert.equal(cli.env.PYTHONPATH, src);
    assert.equal(cli.env.PYTHONDONTWRITEBYTECODE, "1");
  }
});

test("ABR_CLI and ABR_PYTHON still win over the bundled Python", () => {
  const { res, src } = fakeResources(process.platform);
  assert.equal(resolveCli({ env: { ABR_CLI: "silex-blast-radius" }, resourcesPath: res, src }).cmd, "silex-blast-radius");
  const cli = resolveCli({ env: { ABR_PYTHON: "/opt/py/bin/python3.12" }, resourcesPath: res, src });
  assert.equal(cli.cmd, "/opt/py/bin/python3.12");
  assert.deepEqual(cli.args, ["-m", "agent_blast_radius"]);
});

test("running from a clone keeps using the system Python and the repo's src/", () => {
  const src = path.resolve(ROOT, "..", "src");
  // Under Electron from a clone, resourcesPath is node_modules/electron/dist/resources: no python/ there.
  const cli = resolveCli({ env: {}, platform: "linux", resourcesPath: path.join(ROOT, "node_modules", "electron", "dist", "resources"), src });
  assert.equal(cli.cmd, "python3");
  assert.equal(cli.env.PYTHONPATH, src);
  assert.equal(bundledPython(undefined), null);
});

test("the paths the app computes inside app.asar land on the folders the installer ships", () => {
  const cfg = fs.readFileSync(path.join(ROOT, "electron-builder.yml"), "utf8");
  for (const [from, to] of [["build/payload/src", "src"], ["build/payload/examples", "examples"], ["build/python/${os}-${arch}", "python"]]) {
    assert.match(cfg, new RegExp(`from: ${from.replace(/[$.{}]/g, "\\$&")}\\s+to: ${to}\\b`));
  }
  // lib/scanner.js and lib/demo.js resolve ../../src and ../../examples from <resources>/app.asar/lib
  const res = path.join(os.tmpdir(), "Resources");
  assert.equal(path.resolve(res, "app.asar", "lib", "..", "..", "src"), path.join(res, "src"));
  assert.equal(path.resolve(res, "app.asar", "lib", "..", "..", "examples"), path.join(res, "examples"));
  assert.match(cfg, /oneClick: true/);
  assert.match(cfg, /perMachine: false/);
});

test("bundle-python asks uv for the right standalone build per platform", () => {
  assert.equal(uvRequest("darwin", "arm64"), "cpython-3.13-macos-aarch64-none");
  assert.equal(uvRequest("darwin", "x64"), "cpython-3.13-macos-x86_64-none");
  assert.equal(uvRequest("win32", "x64"), "cpython-3.13-windows-x86_64-none");
  assert.equal(uvRequest("linux", "x64"), "cpython-3.13-linux-x86_64-gnu");
  assert.throws(() => uvRequest("aix", "x64"));
  // uv installs cpython-3.13.18-... plus a cpython-3.13-... link to it
  assert.deepEqual(pickInstall(["cpython-3.13-linux-x86_64-gnu", "cpython-3.13.18-linux-x86_64-gnu", ".lock"]), ["cpython-3.13.18-linux-x86_64-gnu"]);
  assert.ok(targetDir("darwin", "arm64").endsWith(path.join("build", "python", "mac-arm64")));
  assert.ok(targetDir("win32", "x64").endsWith(path.join("build", "python", "win-x64")));
});

test("the payload has the scanner's sources and the demo examples, without .pyc files", () => {
  const out = payload();
  assert.ok(fs.existsSync(path.join(out, "src", "agent_blast_radius", "__main__.py")));
  assert.ok(fs.existsSync(path.join(out, "src", "agent_blast_radius", "demo")));
  for (const ex of DEMO_EXAMPLES) assert.ok(fs.existsSync(path.join(out, "examples", ex)));
  const demoJs = fs.readFileSync(path.join(ROOT, "lib", "demo.js"), "utf8");
  for (const ex of demoJs.matchAll(/EXAMPLES, "([^"]+)"/g)) assert.ok(DEMO_EXAMPLES.includes(ex[1]), `demo uses ${ex[1]}`);
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [e.name]));
  assert.deepEqual(walk(out).filter((n) => n.endsWith(".pyc")), []);
});

test("check-package finds packed apps on every platform's layout", () => {
  const dist = fs.mkdtempSync(path.join(os.tmpdir(), "abr dist "));
  for (const r of [path.join(dist, "linux-unpacked", "resources"), path.join(dist, "mac-arm64", "Silex Blast Radius.app", "Contents", "Resources")]) {
    fs.mkdirSync(r, { recursive: true });
    fs.writeFileSync(path.join(r, "app.asar"), "");
  }
  fs.writeFileSync(path.join(dist, "builder-debug.yml"), "");
  assert.equal(findResources(dist).length, 2);
});

test("check-package refuses an app that would fall back to the machine's Python", () => {
  const { res } = fakeResources(process.platform);
  fs.rmSync(path.join(res, "python"), { recursive: true });
  fs.mkdirSync(path.join(res, "examples", "claude-code-hardened"), { recursive: true });
  fs.mkdirSync(path.join(res, "examples", "yolo"), { recursive: true });
  assert.throws(() => check(res), /own Python/);
});
