// agent-blast-radius desktop: the SILEX Fluid Morph frog sits on your desktop, re-scans when an
// agent config changes, and fills up (safe -> warn -> high) when something needs you.
const { app, BrowserWindow, Tray, Menu, Notification, ipcMain, shell, clipboard, dialog, nativeImage, nativeTheme, screen, systemPreferences } = require("electron");
const fs = require("fs");
const path = require("path");

const scanner = require("./lib/scanner");
const { candidates, resolveReported, defaultHome, allowOpen } = require("./lib/paths");
const { watch } = require("./lib/watcher");
const { guardWindow } = require("./lib/nav");
const { claudeNewUrl } = require("./lib/ask");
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
const L = t();
const ASSETS = path.join(__dirname, "assets", "mascot");
const POPUP_W = 380;
const PET_W = 220;
const PET_H = 230;
const SNOOZE_MS = 60 * 60 * 1000;

let tray = null;
let popup = null;
let pet = null;
let watcher = null;
let target = null; // { project, home }
let stateFile = null;
let state = { status: "scanning", result: null, change: null, scannedAt: null, error: null, focus: null };
let lastNotified = "";
let snoozedUntil = 0;
let drag = null;

// ---------- persistence: last result per project, pet position ----------
function loadStore() {
  try {
    return { project: null, results: {}, pet: null, ...JSON.parse(fs.readFileSync(stateFile, "utf8")) };
  } catch {
    return { project: null, results: {}, pet: null };
  }
}
function saveStore(patch) {
  const store = { ...loadStore(), ...patch };
  fs.mkdirSync(path.dirname(stateFile), { recursive: true });
  fs.writeFileSync(stateFile, JSON.stringify(store), "utf8");
  return store;
}
const snoozed = () => Date.now() < snoozedUntil;

// ---------- scanning ----------
async function rescan({ reason = "change" } = {}) {
  state = { ...state, status: "scanning" };
  updateTray();
  push();
  try {
    const result = await scanner.scanJson(target);
    const store = loadStore();
    const prev = store.results[target.project] || null;
    const change = diff.compare(prev, result);
    // a manual rescan with no file change keeps showing the last real change
    const keepOld = reason === "manual" && !change.first && !change.added.length && !change.resolved.length && state.change;
    state = { status: "ok", result, change: keepOld ? state.change : change, scannedAt: Date.now(), error: null, focus: null };
    saveStore({ project: target.project, results: { ...store.results, [target.project]: result } });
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

// the finding the frog is worried about most: what a click opens and "Ask Claude" sends
function topFinding() {
  const r = state.result;
  if (!r || !r.findings.length) return null;
  return diff.sortFindings(r.findings)[0];
}

// ---------- tray (kept as a fallback when the frog is hidden) ----------
const ART = { calm: "safe", uneasy: "warn", alarmed: "high" };
const theme = () => (nativeTheme.shouldUseDarkColors ? "dark" : "light");
function artState() {
  if (state.status === "scanning" || !state.result) return "scan";
  return ART[diff.mood(state.result)];
}
// The frog keeps its green belly in every state; only the dot in its lower-right corner
// changes (none / amber / coral "!"). The same icon reads on light and dark menu bars,
// and @2x is picked up by itself.
const SCAN_FRAMES = 6;
let pulse = null;
let pulseFrame = 0;
function reducedMotion() {
  try { return Boolean(systemPreferences.getAnimationSettings?.().prefersReducedMotion); } catch { return false; }
}
function trayImage(st) {
  if (st === "scan") return nativeImage.createFromPath(path.join(ASSETS, `tray-scan-${pulseFrame}-16.png`));
  return nativeImage.createFromPath(path.join(ASSETS, `tray-${st}-16.png`));
}
// while a scan runs the tray icon breathes gently; it stops as soon as the scan ends
function syncPulse(st) {
  if (st === "scan" && !pulse && !reducedMotion()) {
    pulse = setInterval(() => {
      pulseFrame = (pulseFrame + 1) % (SCAN_FRAMES * 2 - 2);
      const f = pulseFrame < SCAN_FRAMES ? pulseFrame : SCAN_FRAMES * 2 - 2 - pulseFrame;
      if (tray) tray.setImage(nativeImage.createFromPath(path.join(ASSETS, `tray-scan-${f}-16.png`)));
    }, 160);
  } else if (st !== "scan" && pulse) {
    clearInterval(pulse);
    pulse = null;
    pulseFrame = 0;
  }
}

function updateTray() {
  if (!tray) return;
  const r = state.result;
  const st = artState();
  syncPulse(st);
  tray.setImage(trayImage(st));
  if (process.platform === "darwin") tray.setTitle(r ? ` ${r.summary.score}` : "");
  tray.setToolTip(r ? L.trayTip(r.summary.score, L.grade[grade(r.summary.score)]) : "agent-blast-radius");
  tray.setContextMenu(buildMenu());
}

function buildMenu() {
  const r = state.result;
  const top = topFinding();
  const items = [
    { label: r ? L.trayTip(r.summary.score, L.grade[grade(r.summary.score)]) : L.scanning, enabled: false },
    { type: "separator" },
    { label: L.menu.open, click: () => showPopup(top ? diff.findingKey(top) : null) },
    { label: L.menu.report, click: openReport },
    { label: L.menu.ask, enabled: !!top, click: () => showPopup(top ? diff.findingKey(top) : null, { ask: true }) },
    { label: L.menu.rescan, click: () => rescan({ reason: "manual" }) },
    { type: "separator" },
    snoozed()
      ? { label: L.menu.unsnooze, click: () => { snoozedUntil = 0; push(); updateTray(); } }
      : { label: L.menu.snooze, click: () => { snoozedUntil = Date.now() + SNOOZE_MS; push(); updateTray(); } },
    pet?.isVisible()
      ? { label: L.menu.hidePet, click: () => { pet.hide(); saveStore({ petHidden: true }); updateTray(); } }
      : { label: L.menu.showPet, click: () => { showPet(); saveStore({ petHidden: false }); updateTray(); } },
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
  saveStore({ project: target.project });
  state = { ...state, change: null };
  await rescan({ reason: "project" });
  startWatching();
}

// ---------- notifications: a system notification plus the frog's speech bubble ----------
function notify(why, change, result) {
  if (snoozed()) return;
  const s = result.summary.score;
  const title = L.notifyTitle(change.first ? null : change.prevScore, s, L.grade[grade(s)]);
  let body;
  if (why.kind === "first") body = L.notifyFirst(why.highCount);
  else if (why.lead) body = L.notifyBody(L.titles[why.lead.id] || why.lead.title, why.lead.agent, why.lead.evidence?.[0]?.file || "");
  else body = L.notifyScoreOnly;
  const key = `${title}|${body}`;
  if (key === lastNotified) return; // the same news twice in a row stays quiet
  lastNotified = key;
  pet?.webContents.send("bubble", L.attention);
  if (!Notification.isSupported()) return;
  const n = new Notification({ title, body, icon: path.join(ASSETS, `notify-${artState() === "scan" ? "safe" : artState()}.png`) });
  n.on("click", () => showPopup(why.lead ? diff.findingKey(why.lead) : null));
  n.show();
}

// ---------- the pet ----------
function createPet() {
  const store = loadStore();
  const wa = screen.getPrimaryDisplay().workArea;
  const pos = store.pet && onScreen(store.pet) ? store.pet : { x: wa.x + wa.width - PET_W - 24, y: wa.y + wa.height - PET_H - 24 };
  pet = new BrowserWindow({
    x: pos.x,
    y: pos.y,
    width: PET_W,
    height: PET_H,
    show: false,
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    hasShadow: false,
    resizable: false,
    maximizable: false,
    minimizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  guardWindow(pet, [path.join(__dirname, "ui", "pet.html")], (url) => shell.openExternal(url));
  pet.setAlwaysOnTop(true, "floating");
  if (process.platform === "darwin") pet.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  pet.loadFile(path.join(__dirname, "ui", "pet.html"));
  pet.once("ready-to-show", () => {
    if (!store.petHidden && !flag("--no-pet")) pet.showInactive();
  });
}

function showPet() {
  if (!pet) createPet();
  pet.showInactive();
}

function onScreen({ x, y }) {
  return screen.getAllDisplays().some(({ workArea: a }) => x >= a.x - PET_W / 2 && x < a.x + a.width - PET_W / 2 && y >= a.y - 20 && y < a.y + a.height - PET_H / 2);
}

ipcMain.handle("pet:drag-start", (_e, x, y) => {
  const [wx, wy] = pet.getPosition();
  drag = { x, y, wx, wy };
});
ipcMain.handle("pet:drag", (_e, x, y) => {
  if (!drag) return;
  pet.setPosition(Math.round(drag.wx + x - drag.x), Math.round(drag.wy + y - drag.y), false);
});
ipcMain.handle("pet:drag-end", () => {
  if (!drag) return;
  drag = null;
  const [x, y] = pet.getPosition();
  saveStore({ pet: { x, y } });
});
ipcMain.handle("pet:click", () => {
  if (popup?.isVisible()) return popup.hide();
  const top = state.result && diff.mood(state.result) !== "calm" ? topFinding() : null;
  showPopup(top ? diff.findingKey(top) : null);
});
ipcMain.handle("pet:menu", () => buildMenu().popup({ window: pet }));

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
    backgroundColor: "#07110D",
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  guardWindow(popup, [path.join(__dirname, "ui", "popup.html")], (url) => shell.openExternal(url));
  popup.loadFile(path.join(__dirname, "ui", "popup.html"));
  popup.on("blur", () => {
    if (!popup.webContents.isDevToolsOpened() && !process.env.ABR_KEEP_OPEN) popup.hide();
  });
}

// next to the frog when it is out, otherwise under the tray icon
function placePopup() {
  const [w, h] = popup.getSize();
  let anchor = pet?.isVisible() ? pet.getBounds() : tray?.getBounds();
  if (!anchor || !anchor.width) anchor = null;
  const display = screen.getDisplayNearestPoint(anchor ? { x: anchor.x, y: anchor.y } : screen.getCursorScreenPoint());
  const wa = display.workArea;
  let x, y;
  if (anchor && pet?.isVisible()) {
    x = anchor.x - w - 4 >= wa.x ? anchor.x - w - 4 : anchor.x + anchor.width + 4;
    y = anchor.y + anchor.height - h;
  } else if (anchor) {
    x = Math.round(anchor.x + anchor.width / 2 - w / 2);
    y = anchor.y < wa.y + wa.height / 2 ? Math.round(anchor.y + anchor.height + 6) : Math.round(anchor.y - h - 6);
  } else {
    x = wa.x + wa.width - w - 12; // Linux trays often report no bounds: top-right corner
    y = wa.y + 12;
  }
  x = Math.max(wa.x + 8, Math.min(x, wa.x + wa.width - w - 8));
  y = Math.max(wa.y + 8, Math.min(y, wa.y + wa.height - h - 8));
  popup.setPosition(Math.round(x), Math.round(y), false);
}

function showPopup(focus = null, { ask = false } = {}) {
  if (!popup) createPopup();
  state = { ...state, focus, askFocus: ask ? focus : null };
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
  const s = publicState();
  popup?.webContents.send("state", s);
  pet?.webContents.send("state", s);
}

function publicState() {
  return { ...state, project: target.project, demo: DEMO, snoozed: snoozed(), theme: theme() };
}

async function openReport() {
  try {
    const file = await scanner.writeHtmlReport(target, path.join(app.getPath("userData"), "report"));
    await shell.openPath(file);
  } catch (err) {
    dialog.showErrorBox(L.errorScan, String(err.message || err));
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
  const p = allowOpen(reported, state.result, target.home, target.project);
  if (p && fs.existsSync(p)) shell.showItemInFolder(p);
});
// "Ask about this": nothing leaves the machine unless the user picks "Copy and open Claude".
// The prompt stays on the clipboard; Claude opens as a blank chat so paths never enter the URL.
ipcMain.handle("ask:copy", (_e, text) => {
  clipboard.writeText(String(text));
});
ipcMain.handle("ask:open", (_e, text) => {
  clipboard.writeText(String(text));
  shell.openExternal(claudeNewUrl());
});

// ---------- start ----------
app.whenReady().then(async () => {
  stateFile = path.join(app.getPath("userData"), DEMO ? "state-demo.json" : "state.json");
  if (process.platform === "darwin") app.dock?.hide();

  if (DEMO) {
    const dir = demo.setup();
    target = { project: dir, home: dir };
    try {
      const keep = loadStore().pet; // a fresh demo, but the frog stays where you put it
      fs.rmSync(stateFile, { force: true });
      if (keep) saveStore({ pet: keep });
    } catch {}
  } else {
    const store = loadStore();
    const home = opt("--home") || defaultHome();
    target = { project: path.resolve(opt("--project") || store.project || home), home };
  }

  nativeTheme.on("updated", () => { updateTray(); push(); });
  tray = new Tray(trayImage("scan"));
  tray.on("click", togglePopup);
  tray.on("right-click", () => tray.popUpContextMenu());
  updateTray();
  createPopup();
  createPet();
  await rescan({ reason: "start" });
  startWatching();
  if (DEMO && opt("--shots")) shots(path.resolve(opt("--shots"))).catch((e) => { console.error(e); app.exit(1); });
});

app.on("window-all-closed", (e) => e.preventDefault()); // keep running

// ---------- docs screenshots: walks the demo and saves the popup and the frog at each step ----------
async function shots(dir) {
  fs.mkdirSync(dir, { recursive: true });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const nextScan = async () => {
    const before = state.scannedAt;
    for (let i = 0; i < 40 && state.scannedAt === before; i++) await sleep(250);
    await sleep(300);
  };
  const snap = async (win, name) => {
    await sleep(900);
    const img = await win.webContents.capturePage();
    fs.writeFileSync(path.join(dir, `${name}.png`), img.toPNG());
  };
  process.env.ABR_KEEP_OPEN = "1";
  showPet();
  await sleep(2600); // past the scan light of the first scan
  await snap(pet, "pet-safe");
  showPopup();
  await snap(popup, "1-safe");
  popup.hide();
  // the scanning frog as a short loop: frames for scripts/scan_loop.py, which makes pet-scan.webp
  state = { ...state, status: "scanning" };
  push();
  await sleep(400);
  const frames = path.join(dir, "pet-scan-frames");
  fs.mkdirSync(frames, { recursive: true });
  for (let i = 0, t0 = Date.now(); Date.now() - t0 < 8200; i++) {
    const img = await pet.webContents.capturePage();
    fs.writeFileSync(path.join(frames, `${String(i).padStart(3, "0")}-${Date.now() - t0}.png`), img.toPNG());
    await sleep(60);
  }
  await snap(pet, "pet-scan");
  demo.bypass(target.project);
  await nextScan();
  await sleep(2600);
  await snap(pet, "pet-high");
  const lead = state.change?.added?.[0];
  showPopup(lead ? diff.findingKey(lead) : null);
  await snap(popup, "2-high");
  await popup.webContents.executeJavaScript(`document.querySelector('.item.open [data-act="ask"]').click()`);
  await snap(popup, "3-ask");
  await popup.webContents.executeJavaScript(`document.querySelector('[data-act="ask-cancel"].btn').click()`);
  popup.hide();
  demo.reset(target.project);
  await nextScan();
  showPopup();
  await snap(popup, "4-fixed");
  app.exit(0);
}
