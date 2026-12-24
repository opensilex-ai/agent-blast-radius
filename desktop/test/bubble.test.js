const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const { createBubble } = require("../ui/bubble");

test("while the frog morphs it says Scanning, never the attention message", () => {
  const b = createBubble();
  assert.equal(b.state("safe", false), "hide");
  assert.equal(b.state("scan", false), "scanning");
  assert.equal(b.attention(false), null); // the scan found something, but the morph is still playing
  assert.equal(b.state("scan", false), null); // more state pushes during the morph change nothing
  assert.equal(b.hover(false, true), "scanning");
  assert.equal(b.state("high", false), "attention"); // the frog is back: now it says it
});

test("an attention message from mid-scan is dropped when the result is safe or alerts are snoozed", () => {
  const safe = createBubble();
  safe.state("scan", false);
  safe.attention(false);
  assert.equal(safe.state("safe", false), "hide");
  const snoozed = createBubble();
  snoozed.state("scan", false);
  snoozed.attention(false);
  assert.equal(snoozed.state("warn", true), "hide");
  assert.equal(snoozed.hover(true, true), null);
});

test("a new scan clears a message left from before", () => {
  const b = createBubble();
  b.state("high", false);
  assert.equal(b.attention(false), "attention");
  assert.equal(b.state("scan", false), "scanning");
  assert.equal(b.state("high", false), "hide"); // nothing new arrived during this scan
  assert.equal(b.hover(false, true), "attention-short"); // hover still reminds while the dot is there
});

test("the pet page loads the bubble logic and uses it for every message", () => {
  const html = fs.readFileSync(path.join(__dirname, "..", "ui", "pet.html"), "utf8");
  assert.ok(html.indexOf("bubble.js") < html.indexOf("pet.js"));
  const js = fs.readFileSync(path.join(__dirname, "..", "ui", "pet.js"), "utf8");
  assert.ok(!/onBubble[^\n]*showBubble/.test(js), "the message from the main process is not shown directly");
  assert.ok(js.includes("says.attention("));
});
