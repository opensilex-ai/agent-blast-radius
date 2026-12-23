// The desktop pet. Drag it anywhere; click it for the panel; right-click for the menu.
// Talks to the main process only through window.abr (preload.js), like the popup.
(function () {
  const { t, grade } = window.ABR_I18N;
  const { frog } = window.ABR_MASCOT;
  const L = t();
  const pet = document.getElementById("pet");
  const hop = document.getElementById("hop");
  const holder = document.getElementById("frog");
  const bubble = document.getElementById("bubble");
  let S = null;
  let mood = null;
  let bubbleTimer = null;

  const moodOf = (r) => {
    if (!r) return "calm";
    const s = r.summary.score;
    if (s >= 50) return "alarmed";
    if (s >= 25 || r.findings.some((f) => f.severity === "high")) return "uneasy";
    return "calm";
  };

  function render() {
    const m = moodOf(S?.result);
    if (m !== mood) {
      holder.innerHTML = frog(m, "");
      mood = m;
    }
    pet.classList.toggle("attention", m !== "calm" && !S?.snoozed);
    const r = S?.result;
    pet.title = r ? (m === "calm" ? L.petCalm : L.petTip(r.summary.score, L.grade[grade(r.summary.score)])) : L.scanning;
    if (m === "calm") hideBubble();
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

  // ---- idle life: blink every few seconds, wiggle now and then
  function blink() {
    const f = holder.querySelector(".frog");
    if (!f) return;
    f.classList.add("blink");
    setTimeout(() => f.classList.remove("blink"), 140);
  }
  (function blinkLoop() {
    blink();
    if (Math.random() < 0.25) setTimeout(blink, 260); // a double blink sometimes
    setTimeout(blinkLoop, 2600 + Math.random() * 3600);
  })();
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
    if (mood !== "calm" && bubble.hidden && !S?.snoozed) showBubble(L.attention, 4000);
  });

  window.abr.onState((s) => { S = s; render(); });
  window.abr.onBubble?.((text) => showBubble(text || L.attention));
  window.abr.getState().then((s) => { S = s; render(); });
})();
