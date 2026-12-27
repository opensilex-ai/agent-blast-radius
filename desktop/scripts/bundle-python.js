#!/usr/bin/env node
// Gets everything the installed app needs to scan on its own, before electron-builder runs:
//
//   build/payload/src/agent_blast_radius   the scanner's Python sources (the same files PyPI ships)
//   build/payload/examples/...             the two examples the frog's Demo menu copies
//   build/python/<os>-<arch>/              a standalone CPython for that platform
//
// electron-builder.yml copies them into the app's resources folder as src/, examples/ and python/.
// lib/scanner.js and lib/demo.js find them there with the same relative paths they use in a clone.
//
// The Python comes from python-build-standalone through `uv python install`, which checks each
// download against the checksums built into uv. Needs uv on PATH (https://docs.astral.sh/uv/).
//
//   node scripts/bundle-python.js                 # this machine's platform and architecture
//   node scripts/bundle-python.js --arch x64      # e.g. an Intel Mac build on an Apple silicon Mac
//   node scripts/bundle-python.js --payload-only  # only src/ and examples/
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const PYTHON_VERSION = "3.13";
const DESKTOP = path.resolve(__dirname, "..");
const REPO = path.resolve(DESKTOP, "..");
const BUILD = path.join(DESKTOP, "build");
const DEMO_EXAMPLES = ["claude-code-hardened", "yolo"];

// electron-builder's ${os} and ${arch} macros, from Node's names.
const BUILDER_OS = { darwin: "mac", win32: "win", linux: "linux" };
const UV_OS = { darwin: "macos", win32: "windows", linux: "linux" };
const UV_ARCH = { x64: "x86_64", arm64: "aarch64" };

// The `uv python install` request for one platform, e.g. cpython-3.13-macos-aarch64-none.
function uvRequest(platform, arch, version = PYTHON_VERSION) {
  const os = UV_OS[platform];
  const cpu = UV_ARCH[arch];
  if (!os || !cpu) throw new Error(`no bundled Python for ${platform}-${arch}`);
  const libc = platform === "linux" ? "gnu" : "none";
  return `cpython-${version}-${os}-${cpu}-${libc}`;
}

function targetDir(platform, arch) {
  return path.join(BUILD, "python", `${BUILDER_OS[platform]}-${arch}`);
}

// Where the interpreter sits inside a standalone install.
function interpreter(dir, platform) {
  return platform === "win32" ? path.join(dir, "python.exe") : path.join(dir, "bin", "python3");
}

function copyTree(src, dst, skip = () => false) {
  fs.mkdirSync(dst, { recursive: true });
  for (const e of fs.readdirSync(src, { withFileTypes: true })) {
    if (skip(e.name)) continue;
    const s = path.join(src, e.name);
    const d = path.join(dst, e.name);
    if (e.isDirectory()) copyTree(s, d, skip);
    else if (e.isSymbolicLink()) fs.symlinkSync(fs.readlinkSync(s), d);
    else fs.copyFileSync(s, d);
  }
}

function payload() {
  const out = path.join(BUILD, "payload");
  fs.rmSync(out, { recursive: true, force: true });
  const noCache = (n) => n === "__pycache__" || n.endsWith(".pyc");
  copyTree(path.join(REPO, "src", "agent_blast_radius"), path.join(out, "src", "agent_blast_radius"), noCache);
  for (const ex of DEMO_EXAMPLES) copyTree(path.join(REPO, "examples", ex), path.join(out, "examples", ex));
  return out;
}

// Parts of the standard library the scanner never imports. Dropping them saves about 40 MB.
const UNUSED_STDLIB = ["test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data"];

function prune(dir, platform) {
  const lib = platform === "win32"
    ? path.join(dir, "Lib")
    : fs.readdirSync(path.join(dir, "lib")).filter((n) => /^python3\.\d+$/.test(n)).map((n) => path.join(dir, "lib", n))[0];
  if (lib) for (const n of UNUSED_STDLIB) fs.rmSync(path.join(lib, n), { recursive: true, force: true });
  for (const n of ["include", "share"]) fs.rmSync(path.join(dir, n), { recursive: true, force: true });
}

function pickInstall(names) {
  return names.filter((n) => new RegExp(`^cpython-${PYTHON_VERSION.replace(".", "\\.")}\\.\\d+`).test(n));
}

function python(platform, arch) {
  const request = uvRequest(platform, arch);
  const cache = path.join(BUILD, "uv-python");
  fs.rmSync(cache, { recursive: true, force: true });
  execFileSync("uv", ["python", "install", "--install-dir", cache, "--no-bin", request], { stdio: "inherit" });
  // uv also adds a cpython-3.13-<platform> link to the patch release; take the real directory.
  const installed = pickInstall(fs.readdirSync(cache));
  if (installed.length !== 1) throw new Error(`expected one Python in ${cache}, found ${installed.join(", ") || "none"}`);
  const dst = targetDir(platform, arch);
  fs.rmSync(dst, { recursive: true, force: true });
  fs.mkdirSync(path.dirname(dst), { recursive: true });
  copyTree(path.join(cache, installed[0]), dst);
  fs.rmSync(cache, { recursive: true, force: true });
  prune(dst, platform);
  const py = interpreter(dst, platform);
  if (!fs.existsSync(py)) throw new Error(`no interpreter at ${py}`);
  return dst;
}

function main(argv) {
  const arch = argv.includes("--arch") ? argv[argv.indexOf("--arch") + 1] : process.arch;
  const out = payload();
  console.log(`scanner sources and demo examples: ${path.relative(DESKTOP, out)}`);
  if (argv.includes("--payload-only")) return;
  const dir = python(process.platform, arch);
  console.log(`Python ${PYTHON_VERSION} for ${process.platform}-${arch}: ${path.relative(DESKTOP, dir)}`);
}

if (require.main === module) main(process.argv.slice(2));

module.exports = { pickInstall, uvRequest, targetDir, interpreter, payload, BUILDER_OS, DEMO_EXAMPLES, PYTHON_VERSION };
