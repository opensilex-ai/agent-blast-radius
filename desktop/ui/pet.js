// The desktop pet. Drag it anywhere; click it for the panel; right-click for the menu.
// Talks to the main process only through window.abr (preload.js), like the popup.
(function () {
  const { t, grade } = window.ABR_I18N;
  const { frog, artState } = window.ABR_MASCOT;
  const says = window.ABR_BUBBLE.createBubble();
  const L = t();
  const pet = document.getElementById("pet");
  const hop = document.getElementById("hop");
  const holder = document.getElementById("frog");
  const bubble = document.getElementById("bubble");
  const SCAN_MIN = 3200; // show the morph for a moment even when a scan is quick
  let S = null;
  let shown = null; // state on screen
  let scanSince = 0;
  let scanTimer = null;
  let bubbleTimer = null;

  function render() {
    const scanning = S?.status === "scanning";
    if (scanning && !scanSince) scanSince = Date.now();
    let st = artState(S?.result, scanning || (scanSince && Date.now() - scanSince < SCAN_MIN));
    if (!scanning && scanSince) {
      const left = SCAN_MIN - (Date.now() - scanSince);
      if (left > 0) { clearTimeout(scanTimer); scanTimer = setTimeout(render, left); }
      else scanSince = 0;
    }
    if (st !== shown) {
      holder.innerHTML = frog(st);
      shown = st;
    }
    document.body.className = `st-${st}${S?.theme === "dark" ? " dark" : ""}`;
    pet.classList.toggle("scanning", st === "scan");
    const worried = st === "warn" || st === "high";
    pet.classList.toggle("attention", worried && !S?.snoozed);
    const r = S?.result;
    pet.title = !r ? L.scanning : st === "safe" ? L.petCalm : L.petTip(r.summary.score, L.grade[grade(r.summary.score)]);
    apply(says.state(st, Boolean(S?.snoozed)));
  }

  function apply(what) {
    bubble.classList.toggle("quiet", what === "scanning");
    if (what === "scanning") showBubble(L.scanning, 0);
    else if (what === "attention") showBubble(L.attention);
    else if (what === "attention-short") showBubble(L.attention, 4000);
    else if (what === "hide") hideBubble();
  }

  function showBubble(text, ms = 12000) {
    bubble.textContent = text;
    bubble.hidden = false;
    clearTimeout(bubbleTimer);
    if (ms) bubbleTimer = setTimeout(hideBubble, ms);
  }
  function hideBubble() {
    bubble.hidden = true;
    clearTimeout(bubbleTimer);
  }

  // ---- idle life: a wiggle now and then
  (function wiggleLoop() {
    if (!pet.classList.contains("attention") && !pet.classList.contains("dragging") && !pet.classList.contains("scanning")) {
      hop.classList.add("wiggle");
      setTimeout(() => hop.classList.remove("wiggle"), 950);
    }
    setTimeout(wiggleLoop, 7000 + Math.random() * 7000);
  })();

  // ---- drag to move, click to open, right-click for the menu
  let down = null;
  pet.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    down = { x: e.screenX, y: e.screenY, moved: false };
    pet.setPointerCapture(e.pointerId);
    window.abr.petDragStart(e.screenX, e.screenY);
  });
  pet.addEventListener("pointermove", (e) => {
    if (!down) return;
    if (!down.moved && Math.hypot(e.screenX - down.x, e.screenY - down.y) > 4) {
      down.moved = true;
      pet.classList.add("dragging");
    }
    if (down.moved) window.abr.petDrag(e.screenX, e.screenY);
  });
  pet.addEventListener("pointerup", () => {
    if (!down) return;
    const wasDrag = down.moved;
    down = null;
    pet.classList.remove("dragging");
    window.abr.petDragEnd();
    if (!wasDrag) {
      hideBubble();
      window.abr.petClick();
    }
  });
  pet.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    window.abr.petMenu();
  });
  pet.addEventListener("pointerenter", () => apply(says.hover(Boolean(S?.snoozed), bubble.hidden)));

  window.abr.onState((s) => { S = s; render(); });
  // the main process sends this when a scan finds something; the frog says it once it is back
  window.abr.onBubble?.(() => apply(says.attention(Boolean(S?.snoozed))));
  window.abr.getState().then((s) => { S = s; render(); });
})();
