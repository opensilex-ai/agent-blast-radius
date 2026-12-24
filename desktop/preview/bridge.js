// Stand-in for preload.js in the browser preview: the parent page plays the main process.
window.ABR_ASSET_BASE = "";
(function () {
  const role = /pet\.html/.test(location.pathname) ? "pet" : "popup";
  let current = null;
  const subs = [], bubbles = [];
  const post = (type, extra) => parent.postMessage({ from: role, type, ...extra }, "*");
  addEventListener("message", (e) => {
    if (e.source !== parent) return;
    if (e.data?.type === "state") { current = e.data.state; subs.forEach((fn) => fn(current)); }
    if (e.data?.type === "bubble") bubbles.forEach((fn) => fn(e.data.text));
  });
  const copy = async (text) => { try { await navigator.clipboard.writeText(text); } catch {} };
  window.abr = {
    getState: () => new Promise((res) => { const tick = () => (current ? res(current) : setTimeout(tick, 30)); tick(); }),
    onState: (fn) => subs.push(fn),
    onBubble: (fn) => bubbles.push(fn),
    rescan: () => post("rescan"),
    openReport: () => post("report"),
    openFile: (file) => post("file", { file }),
    setHeight: (h) => post("height", { h }),
    askCopy: copy,
    askOpen: async (text) => { await copy(text); post("ask-open"); },
    petDragStart: (x, y) => post("drag-start", { x, y }),
    petDrag: (x, y) => post("drag", { x, y }),
    petDragEnd: () => post("drag-end"),
    petClick: () => post("click"),
    petMenu: () => post("menu"),
  };
  // The parent may still be loading its own scripts when this frame is ready, so keep
  // saying so until the first state arrives.
  (function hello() { if (!current) { post("ready"); setTimeout(hello, 250); } })();
})();
