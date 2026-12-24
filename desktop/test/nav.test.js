const test = require("node:test");
const assert = require("node:assert");
const path = require("path");
const { pathToFileURL } = require("url");
const { decideNavigation, isAllowedLocal, isSafeExternal } = require("../lib/nav");

const pet = path.resolve("/app/ui/pet.html");
const popup = path.resolve("/app/ui/popup.html");

test("local pet and popup pages are allowed; other files are not", () => {
  assert.equal(isAllowedLocal(pathToFileURL(pet).href, [pet]), true);
  assert.equal(isAllowedLocal(pathToFileURL(popup).href, [pet]), false);
  assert.equal(isAllowedLocal("file:///etc/passwd", [pet]), false);
});

test("only https: URLs count as safe external links", () => {
  assert.equal(isSafeExternal("https://claude.ai/new"), true);
  assert.equal(isSafeExternal("http://claude.ai/new"), false);
  assert.equal(isSafeExternal("javascript:alert(1)"), false);
  assert.equal(isSafeExternal("file:///tmp/x"), false);
});

test("unexpected navigations are denied; https is handed to the OS browser", () => {
  assert.deepEqual(decideNavigation(pathToFileURL(pet).href, [pet]), { allow: true, openExternal: false });
  assert.deepEqual(decideNavigation("https://example.com/x", [pet]), { allow: false, openExternal: true });
  assert.deepEqual(decideNavigation("http://example.com/x", [pet]), { allow: false, openExternal: false });
  assert.deepEqual(decideNavigation(pathToFileURL("/tmp/other.html").href, [pet]), { allow: false, openExternal: false });
});
