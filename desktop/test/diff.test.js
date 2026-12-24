const test = require("node:test");
const assert = require("node:assert");
const { compare, shouldNotify, mood, findingKey } = require("../lib/diff");

const f = (id, severity, agent = "claude-code", file = "./.claude/settings.json", key = "permissions.defaultMode") => ({
  id, severity, agent, title: id, why: "", fix: "", evidence: [{ file, key }],
});
const result = (score, findings) => ({ summary: { score }, findings });

test("first scan with high findings notifies once with a count", () => {
  const next = result(72, [f("ABR009", "medium"), f("ABR001", "high"), f("ABR002", "high")]);
  const change = compare(null, next);
  assert.equal(change.first, true);
  const n = shouldNotify(change, next);
  assert.equal(n.kind, "first");
  assert.equal(n.highCount, 2);
  assert.equal(n.lead.id, "ABR001");
});

test("first scan with nothing high stays quiet", () => {
  const next = result(16, [f("ABR007", "low")]);
  assert.equal(shouldNotify(compare(null, next), next), null);
});

test("a new high finding notifies and leads with the dangerous chain", () => {
  const prev = result(16, []);
  const next = result(69, [f("ABR002", "high"), f("ABR001", "high"), f("ABR009", "medium")]);
  const change = compare(prev, next);
  assert.equal(change.scoreDelta, 53);
  assert.deepEqual(change.added.map((x) => x.id), ["ABR001", "ABR002", "ABR009"]);
  assert.equal(shouldNotify(change, next).lead.id, "ABR001");
});

test("a big score jump notifies even without a new high finding", () => {
  const prev = result(20, []);
  const next = result(31, [f("ABR005", "medium")]);
  assert.equal(shouldNotify(compare(prev, next), next).kind, "score");
});

test("small changes and improvements stay quiet but are reported", () => {
  const prev = result(69, [f("ABR001", "high"), f("ABR007", "low")]);
  const next = result(40, [f("ABR007", "low"), f("ABR006", "medium", "cursor", "~/.cursor/mcp.json", "mcpServers.x")]);
  const change = compare(prev, next);
  assert.equal(shouldNotify(change, next), null);
  assert.deepEqual(change.resolved.map((x) => x.id), ["ABR001"]);
  assert.deepEqual(change.added.map((x) => x.id), ["ABR006"]);
});

test("the same finding from a different file counts as new", () => {
  assert.notEqual(findingKey(f("ABR003", "high", "codex", "a")), findingKey(f("ABR003", "high", "codex", "b")));
});

test("mood follows the score, and any high finding means at least uneasy", () => {
  assert.equal(mood(result(10, [])), "calm");
  assert.equal(mood(result(10, [f("ABR003", "high")])), "uneasy");
  assert.equal(mood(result(30, [])), "uneasy");
  assert.equal(mood(result(69, [])), "alarmed");
});
