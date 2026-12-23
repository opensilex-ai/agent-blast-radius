// The desktop pet. Drag it anywhere; click it for the panel; right-click for the menu.
// Talks to the main process only through window.abr (preload.js), like the popup.
(function () {
  const { t, grade } = window.ABR_I18N;
  const { frog, artState } = window.ABR_MASCOT;
  const L = t();
  const pet = document.getElementById("pet");
  const hop = document.getElementById("hop");
  const holder = document.getElementById("frog");
  const bubble = document.getElementById("bubble");
  const SCAN_MIN = 2400; // show the scan light for at least one full turn
  let S = null;
  let shown = null; // "state/theme" on screen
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
    const theme = S?.theme === "light" ? "light" : "dark";
    if (`${st}/${theme}` !== shown) {
      holder.innerHTML = frog(st, theme);
      shown = `${st}/${theme}`;
    }
    document.body.className = `st-${st}${theme === "light" ? " light" : ""}`;
    const worried = st === "warn" || st === "high";
    pet.classList.toggle("attention", worried && !S?.snoozed);
    const r = S?.result;
    pet.title = !r ? L.scanning : st === "safe" ? L.petCalm : L.petTip(r.summary.score, L.grade[grade(r.summary.score)]);
    if (st === "safe") hideBubble();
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

  // ---- idle life: a wiggle now and then (the art blinks its own scan light)
  (function wiggleLoop() {
    if (!pet.classList.contains("attention") && !pet.classList.contains("dragging")) {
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
  pet.addEventListener("pointerenter", () => {
    if (pet.classList.contains("attention") && bubble.hidden) showBubble(L.attention, 4000);
  });

  window.abr.onState((s) => { S = s; render(); });
  window.abr.onBubble?.((text) => showBubble(text || L.attention));
  window.abr.getState().then((s) => { S = s; render(); });
})();
