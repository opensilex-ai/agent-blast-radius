// Window navigation policy for the pet and popup: stay on the intended local
// pages, deny popups, and send unexpected https: links to the system browser.
const path = require("path");
const { fileURLToPath } = require("url");

function localFilePath(url) {
  try {
    const u = new URL(url);
    if (u.protocol !== "file:") return null;
    return path.resolve(fileURLToPath(u));
  } catch {
    return null;
  }
}

function isAllowedLocal(url, allowedFiles) {
  const got = localFilePath(url);
  if (!got) return false;
  return allowedFiles.some((f) => path.resolve(f) === got);
}

function isSafeExternal(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:";
  } catch {
    return false;
  }
}

// Decide what to do with a navigation or window-open request.
// allow: keep it in this window. openExternal: hand the URL to the OS browser.
function decideNavigation(url, allowedFiles) {
  if (isAllowedLocal(url, allowedFiles)) return { allow: true, openExternal: false };
  if (isSafeExternal(url)) return { allow: false, openExternal: true };
  return { allow: false, openExternal: false };
}

function guardWindow(win, allowedFiles, openExternal) {
  win.webContents.setWindowOpenHandler(({ url }) => {
    const d = decideNavigation(url, allowedFiles);
    if (d.openExternal) openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    const d = decideNavigation(url, allowedFiles);
    if (d.allow) return;
    event.preventDefault();
    if (d.openExternal) openExternal(url);
  });
}

module.exports = { localFilePath, isAllowedLocal, isSafeExternal, decideNavigation, guardWindow };
