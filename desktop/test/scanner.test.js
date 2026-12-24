const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { parseAbrCli, resolveCli } = require("../lib/scanner");

test("parseAbrCli keeps a path with spaces when the whole string is an existing file", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "abr cli "));
  const file = path.join(dir, "agent blast radius");
  fs.writeFileSync(file, "#!/bin/sh\n");
  assert.deepEqual(parseAbrCli(file), { cmd: file, args: [] });
  assert.deepEqual(parseAbrCli(`  ${file}  `), { cmd: file, args: [] });
});

test("parseAbrCli accepts a JSON array and quoted tokens", () => {
  assert.deepEqual(parseAbrCli('["/opt/My Apps/abr", "--home", "/tmp/h"]'), {
    cmd: "/opt/My Apps/abr",
    args: ["--home", "/tmp/h"],
  });
  assert.deepEqual(parseAbrCli('"/opt/My Apps/abr" --home /tmp/h'), {
    cmd: "/opt/My Apps/abr",
    args: ["--home", "/tmp/h"],
  });
  assert.deepEqual(parseAbrCli("uvx agent-blast-radius"), { cmd: "uvx", args: ["agent-blast-radius"] });
});

test("resolveCli uses ABR_CLI when set, including a path with spaces", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "abr cli "));
  const file = path.join(dir, "agent blast radius");
  fs.writeFileSync(file, "#!/bin/sh\n");
  const prev = process.env.ABR_CLI;
  process.env.ABR_CLI = file;
  try {
    const cli = resolveCli();
    assert.equal(cli.cmd, file);
    assert.deepEqual(cli.args, []);
  } finally {
    if (prev === undefined) delete process.env.ABR_CLI;
    else process.env.ABR_CLI = prev;
  }
});
