// agent-blast-radius desktop: a frog in the menu bar / system tray that re-scans when an
// agent config changes and only speaks up when something matters.
const { app, BrowserWindow, Tray, Menu, Notification, ipcMain, shell, clipboard, dialog, nativeImage, screen } = require("electron");
const fs = require("fs");
const path = require("path");

const scanner = require("./lib/scanner");
const { candidates, resolveReported, defaultHome } = require("./lib/paths");
const { watch } = require("./lib/watcher");
const diff = require("./lib/diff");
const demo = require("./lib/demo");
const { t, grade } = require("./ui/i18n");

const argv = process.argv.slice(1);
const flag = (name) => argv.includes(name);
const opt = (name) => {
  const i = argv.indexOf(name);
  return i !== -1 ? argv[i + 1] : undefined;
};

const DEMO = flag("--demo");
const LANG = opt("--lang") || (() => (app.getLocale?.() || "en").toLowerCase().startsWith("zh") ? "zh" : "en");
const ASSETS = path.join(__dirname, "assets");
const POPUP_W = 380;

let tray = null;
let popup = null;
let watcher = null;
let lang = "en";
let target = null; // { project, home }
let stateFile = null;
let state = { status: "scanning", result: null, change: null, scannedAt: null, error: null, focus: null };
let lastNotified = "";

// ---------- persistence: the last result per project, so a restart is not a "first scan" ----------
function loadStore() {
  try {
    return JSON.parse(fs.readFileSync(stateFile, "utf8"));
  } catch {
    return { project: null, results: {} };
  }
}
function saveStore(store) {
  fs.mkdirSync(path.dirname(stateFile), { recursive: true });
  fs.writeFileSync(stateFile, JSON.stringify(store), "utf8");
}

// ---------- scanning ----------
async function rescan({ reason = "change" } = {}) {
  state = { ...state, status: "scanning" };
  push();
  try {
    const result = await scanner.scanJson(target);
    const store = loadStore();
    const key = target.project;
    const prev = store.results[key] || null;
    const change = diff.compare(prev, result);
    // A manual rescan with no file change keeps showing the last real change.
    const keepOld = reason === "manual" && !change.first && !change.added.length && !change.resolved.length && state.change;
    state = { status: "ok", result, change: keepOld ? state.change : change, scannedAt: Date.now(), error: null, focus: null };
    store.results[key] = result;
    store.project = target.project;
    saveStore(store);
    updateTray();
    const why = diff.shouldNotify(change, result);
    if (why) notify(why, change, result);
  } catch (err) {
    state = { ...state, status: "error", error: String(err.message || err).slice(0, 400) };
    updateTray();
  }
  push();
}

function watchedPaths() {
  const list = candidates(target.home, target.project);
  for (const f of state.result?.files_read || []) {
    const p = resolveReported(f, target.home, target.project);
    if (p) list.push(p);
  }
  return list;
}

function startWatching() {
  watcher?.stop();
  watcher = watch(watchedPaths, () => rescan({ reason: "change" }));
}

// ---------- tray ----------
function trayImage(mood) {
  const file = process.platform === "darwin" ? `tray-${mood}Template.png` : `tray-${mood}.png`;
  const p = path.join(ASSETS, fs.existsSync(path.join(ASSETS, file)) ? file : `tray-${mood}.png`);
  return nativeImage.createFromPath(p);
}

function updateTray() {
  if (!tray) return;
  const L = t(lang);
  const r = state.result;
  const mood = r ? diff.mood(r) : "calm";
  tray.setImage(trayImage(mood));
  if (process.platform === "darwin") tray.setTitle(r ? ` ${r.summary.score}` : "");
  tray.setToolTip(r ? L.trayTip(r.summary.score, L.grade[grade(r.summary.score)]) : "agent-blast-radius");
  tray.setContextMenu(buildMenu());
}

function buildMenu() {
  const L = t(lang);
  const r = state.result;
  const items = [
    { label: r ? L.trayTip(r.summary.score, L.grade[grade(r.summary.score)]) : L.scanning, enabled: false },
    { type: "separator" },
    { label: L.menu.open, click: () => showPopup() },
    { label: L.menu.report, click: openReport },
    { label: L.menu.rescan, click: () => rescan({ reason: "manual" }) },
    { type: "separator" },
    { label: L.menu.project(path.basename(target.project) || target.project), enabled: false },
  ];
  if (!DEMO) items.push({ label: L.menu.chooseProject, click: chooseProject });
  if (DEMO) {
    items.push({
      label: L.menu.demo,
      submenu: [
        { label: L.menu.demoBypass, click: () => demo.bypass(target.project) },
        { label: L.menu.demoCodex, click: () => demo.codex(target.project) },
        { label: L.menu.demoReset, click: () => demo.reset(target.project) },
      ],
    });
  }
  items.push({ type: "separator" }, { label: L.menu.quit, role: "quit" });
  return Menu.buildFromTemplate(items);
}

async function chooseProject() {
  const res = await dialog.showOpenDialog({ properties: ["openDirectory"], defaultPath: target.project });
  if (res.canceled || !res.filePaths[0]) return;
  target = { ...target, project: res.filePaths[0] };
  const store = loadStore();
  store.project = target.project;
  saveStore(store);
  state = { ...state, change: null };
  await rescan({ reason: "project" });
  startWatching();
}

// ---------- notifications ----------
function notify(why, change, result) {
  const L = t(lang);
  const s = result.summary.score;
  const g = L.grade[grade(s)];
  const title = L.notifyTitle(change.first ? null : change.prevScore, s, g);
  let body;
  if (why.kind === "first") body = L.notifyFirst(why.highCount);
  else if (why.lead) body = L.notifyBody(L.titles[why.lead.id] || why.lead.title, why.lead.agent, why.lead.evidence?.[0]?.file || "");
  else body = L.notifyScoreOnly;
  const key = `${title}|${body}`;
  if (key === lastNotified) return; // same news twice in a row stays quiet
  lastNotified = key;
  if (!Notification.isSupported()) return;
  const n = new Notification({ title, body, icon: path.join(ASSETS, "frog-256.png"), silent: false });
  n.on("click", () => showPopup(why.lead ? diff.findingKey(why.lead) : null));
  n.show();
}

// ---------- popup ----------
function createPopup() {
  popup = new BrowserWindow({
    width: POPUP_W,
    height: 600,
    show: false,
    frame: false,
    resizable: false,
    movable: false,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    backgroundColor: "#f7fbf4",
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  popup.loadFile(path.join(__dirname, "ui", "popup.html"), { query: { lang } });
  popup.on("blur", () => {
    if (!popup.webContents.isDevToolsOpened() && !process.env.ABR_KEEP_OPEN) popup.hide();
  });
}

function placePopup() {
  const [w, h] = popup.getSize();
  const tb = tray?.getBounds() || { x: 0, y: 0, width: 0, height: 0 };
  const display = screen.getDisplayNearestPoint(tb.width ? { x: tb.x, y: tb.y } : screen.getCursorScreenPoint());
  const wa = display.workArea;
  let x, y;
  if (tb.width) {
    x = Math.round(tb.x + tb.width / 2 - w / 2);
    y = tb.y < wa.y + wa.height / 2 ? Math.round(tb.y + tb.height + 6) : Math.round(tb.y - h - 6);
  } else {
    x = wa.x + wa.width - w - 12; // Linux trays often report no bounds: top-right corner
    y = wa.y + 12;
  }
  x = Math.max(wa.x + 8, Math.min(x, wa.x + wa.width - w - 8));
  y = Math.max(wa.y + 8, Math.min(y, wa.y + wa.height - h - 8));
  popup.setPosition(x, y, false);
}

function showPopup(focus = null) {
  if (!popup) createPopup();
  state = { ...state, focus };
  push();
  placePopup();
  popup.show();
  popup.focus();
}

function togglePopup() {
  if (popup?.isVisible()) popup.hide();
  else showPopup();
}

function push() {
  popup?.webContents.send("state", publicState());
}

function publicState() {
  return { ...state, lang, project: target.project, demo: DEMO };
}

async function openReport() {
  try {
    const file = await scanner.writeHtmlReport(target, path.join(app.getPath("userData"), "report"));
    await shell.openPath(file);
  } catch (err) {
    dialog.showErrorBox(t(lang).errorScan, String(err.message || err));
  }
}

// ---------- IPC from the popup ----------
ipcMain.handle("state:get", () => publicState());
ipcMain.handle("scan:now", () => rescan({ reason: "manual" }));
ipcMain.handle("report:open", () => openReport());
ipcMain.handle("popup:height", (_e, h) => {
  if (!popup) return;
  const max = screen.getPrimaryDisplay().workArea.height - 40;
  popup.setResizable(true); // some window managers ignore setSize on fixed-size windows
  popup.setSize(POPUP_W, Math.min(Math.max(240, Math.round(h)), max));
  popup.setResizable(false);
  placePopup();
});
ipcMain.handle("file:open", (_e, reported) => {
  const p = resolveReported(reported, target.home, target.project);
  if (p && fs.existsSync(p)) shell.showItemInFolder(p);
});
// "Ask about this": nothing leaves the machine unless the user picks "copy and open Claude".
ipcMain.handle("ask:copy", (_e, text) => {
  clipboard.writeText(String(text));
});
ipcMain.handle("ask:open", (_e, text) => {
  clipboard.writeText(String(text));
  shell.openExternal("https://claude.ai/new?q=" + encodeURIComponent(String(text)));
});

// ---------- start ----------
app.whenReady().then(async () => {
  lang = typeof LANG === "function" ? LANG() : LANG;
  stateFile = path.join(app.getPath("userData"), DEMO ? "state-demo.json" : "state.json");
  if (process.platform === "darwin") app.dock?.hide();

  if (DEMO) {
    const dir = demo.setup();
    target = { project: dir, home: dir };
    try { fs.rmSync(stateFile, { force: true }); } catch {}
  } else {
    const store = loadStore();
    const home = opt("--home") || defaultHome();
    target = { project: path.resolve(opt("--project") || store.project || home), home };
  }

  tray = new Tray(trayImage("calm"));
  tray.on("click", togglePopup);
  tray.on("right-click", () => tray.popUpContextMenu());
  updateTray();
  createPopup();
  await rescan({ reason: "start" });
  startWatching();
  if (DEMO && opt("--shots")) shots(path.resolve(opt("--shots"))).catch((e) => { console.error(e); app.exit(1); });
});

// ---------- docs screenshots: walks the demo and saves the popup at each step ----------
async function shots(dir) {
  fs.mkdirSync(dir, { recursive: true });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const nextScan = async () => {
    const before = state.scannedAt;
    for (let i = 0; i < 40 && state.scannedAt === before; i++) await sleep(250);
    await sleep(300);
  };
  const snap = async (name) => {
    await sleep(900);
    const img = await popup.webContents.capturePage();
    fs.writeFileSync(path.join(dir, `${name}-${lang}.png`), img.toPNG());
  };
  process.env.ABR_KEEP_OPEN = "1";
  showPopup();
  await snap("1-calm");
  demo.bypass(target.project);
  await nextScan();
  const lead = state.change?.added?.[0];
  showPopup(lead ? diff.findingKey(lead) : null);
  await snap("2-alarmed");
  await popup.webContents.executeJavaScript(`document.querySelector('.item.open [data-act="ask"]').click()`);
  await snap("3-ask");
  await popup.webContents.executeJavaScript(`document.querySelector('[data-act="ask-cancel"].btn').click()`);
  demo.reset(target.project);
  await nextScan();
  showPopup();
  await snap("4-fixed");
  app.exit(0);
}

app.on("window-all-closed", (e) => e.preventDefault()); // keep running in the tray
