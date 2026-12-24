// Popup: the score, what changed since the last scan, what to fix, and how.
// Talks to the main process only through window.abr (see preload.js); the preview page
// provides a fake window.abr, so this file runs unchanged in both places.
(function () {
  const { t, grade } = window.ABR_I18N;
  const { frog, artState } = window.ABR_MASCOT;
  const app = document.getElementById("app");
  const SEV = { high: 3, medium: 2, low: 1 };
  let S = null; // last state from the main process
  let open = new Set(); // expanded findings
  let ask = null; // finding shown in the ask sheet
  let toast = "";
  let frogEl = null;

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const key = (f) => [f.id, f.agent, ...(f.evidence || []).map((e) => `${e.file}::${e.key}`)].join("|");
  const titleOf = (L, f) => L.titles[f.id] || f.title;

  function render() {
    if (!S) return;
    const L = t(S.lang);
    const r = S.result;
    const st = S.status === "error" && !r ? "warn" : artState(r, false);
    document.body.className = `st-${st}${S.theme === "dark" ? " dark" : ""}`;
    const name = S.project ? S.project.split(/[\\/]/).filter(Boolean).pop() || S.project : "";

    let html = "";
    // pond
    if (r) {
      const s = r.summary.score;
      const g = L.grade[grade(s)];
      const d = S.change && !S.change.first ? S.change.scoreDelta : null;
      const deltaCls = d > 0 ? "up" : d < 0 ? "down" : "";
      html += `<header class="pond"><div class="frog-slot" data-k="${S.status === "scanning" ? "scan" : st}"></div>
        <div class="score">
          <div class="score-label">${esc(L.scoreLine)}</div>
          <div class="score-num"><b>${s}</b><span>${L.outOf}</span></div>
          <div><span class="score-grade">${esc(g)}</span>${L.sep}<span class="score-delta ${deltaCls}">${esc(d == null ? L.firstScan : L.sinceLast(d))}</span></div>
        </div>
        <div class="tank" aria-hidden="true"><div class="tube"><div class="water" style="width:${s}%"></div>${[25, 50, 75].map((x) => `<i class="tick" style="left:${x}%"></i>`).join("")}</div>
          <div class="marks"><span>${esc(L.grade.low)}</span><span>${esc(L.grade.moderate)}</span><span>${esc(L.grade.high)}</span><span>${esc(L.grade.critical)}</span></div></div>
        </header>`;
      html += `<div class="meta"><span class="project" title="${esc(S.project)}">${esc(name)}</span><span>${
        S.status === "scanning" ? esc(L.scanning) : esc(L.scannedAgo(Math.floor((Date.now() - (S.scannedAt || Date.now())) / 60000)))
      }</span></div>`;
      html += `<div class="meta" style="padding-top:2px"><span>${esc(L.reach(r.summary))}</span></div>`;
    } else {
      html += `<header class="pond"><div class="frog-slot" data-k="${S.status === "error" ? "warn" : "scan"}"></div><div class="score"><div class="score-label">${esc(L.scoreLine)}</div><div class="score-num"><b>–</b></div><div>${esc(S.status === "error" ? L.errorScan : L.scanning)}</div></div></header>`;
    }

    if (S.status === "error") {
      html += `<div class="error"><b>${esc(L.errorScan)}</b>${esc(L.errorHint)}<code>${esc(S.error)}</code></div>`;
    }

    if (r) {
      html += `<div class="scroll">`;
      const c = S.change;
      if (c && !c.first) {
        html += `<section><h2>${esc(L.changes)}</h2>`;
        if (!c.added.length && !c.resolved.length) html += `<p class="empty">${esc(L.noChanges)}</p>`;
        for (const f of c.added) html += `<div class="change"><span class="tag tag-added">${esc(L.added)}</span><span class="t">${esc(titleOf(L, f))}</span><span class="who">${esc(f.agent)}</span></div>`;
        for (const f of c.resolved) html += `<div class="change resolved"><span class="tag tag-resolved">${esc(L.resolved)}</span><span class="t">${esc(titleOf(L, f))}</span><span class="who">${esc(f.agent)}</span></div>`;
        html += `</section>`;
      }
      const findings = [...r.findings].sort((a, b) => SEV[b.severity] - SEV[a.severity]);
      const added = new Set((c && !c.first ? c.added : []).map(key));
      html += `<section><h2>${esc(findings.length ? L.open(findings.length) : L.allClear)}</h2>`;
      if (findings.length) {
        html += `<ul class="list">`;
        for (const f of findings) {
          const k = key(f);
          const cls = ["item", `sev-${f.severity}`, open.has(k) ? "open" : "", added.has(k) ? "new" : "", S.focus === k ? "focus" : ""].join(" ");
          const first = f.evidence?.[0];
          html += `<li class="${cls}" data-key="${esc(k)}">
            <button class="row" aria-expanded="${open.has(k)}">
              <span class="t">${esc(titleOf(L, f))}</span>
              <span class="sev">${esc(L.sev[f.severity])}</span>
              <span class="sub">${esc(f.agent)}${first ? `${L.sep}${esc(first.file)}` : ""}</span>
            </button>
            <div class="detail">
              <h3>${esc(L.why)}</h3><p>${esc(f.why)}</p>
              <h3>${esc(L.evidence)}</h3>
              <ul class="evidence">${(f.evidence || []).map((e) => `<li>${esc(e.file)} <span class="k">::</span> ${esc(e.key)}</li>`).join("")}</ul>
              ${f.fix ? `<div class="fixbox"><b>${esc(L.fix)}</b>${esc(f.fix)}</div>` : ""}
              <div class="actions">
                <button class="btn" data-act="ask">${esc(L.ask)}</button>
                ${first && /^[~.\/]/.test(first.file) ? `<button class="btn btn-quiet" data-act="file" data-file="${esc(first.file)}">${esc(L.openFile)}</button>` : ""}
              </div>
            </div></li>`;
        }
        html += `</ul>`;
      }
      html += `</section></div>`;
    }

    if (toast) html += `<div class="toast" role="status">${esc(toast)}</div>`;
    html += `<footer>
      <button class="btn btn-primary" data-act="report">${esc(L.fullReport)}</button>
      <button class="btn" data-act="rescan">${esc(L.rescan)}</button>
      <span class="local">${esc(L.local)}</span></footer>`;

    if (ask) {
      const text = L.askPrompt(ask, S.project);
      html += `<div class="sheet-back" data-act="ask-cancel"><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="ask-h">
        <h2 id="ask-h">${esc(L.askTitle)}</h2><p>${esc(L.askBody)}</p><pre>${esc(text)}</pre>
        <div class="actions">
          <button class="btn btn-quiet" data-act="ask-cancel">${esc(L.askCancel)}</button>
          <button class="btn" data-act="ask-copy">${esc(L.askCopy)}</button>
          <button class="btn btn-primary" data-act="ask-open">${esc(L.askSend)}</button>
        </div></div></div>`;
    }

    app.innerHTML = html;
    // keep the same frog element across renders so its animation doesn't restart
    const slot = app.querySelector(".frog-slot");
    if (slot) {
      if (frogEl?.dataset.k !== slot.dataset.k) {
        const tmp = document.createElement("div");
        tmp.innerHTML = frog(slot.dataset.k);
        frogEl = tmp.firstElementChild;
        frogEl.dataset.k = slot.dataset.k;
      }
      slot.replaceWith(frogEl);
    }
    // scroll to the finding a notification was about, but only if it is out of view
    const fo = app.querySelector(".item.focus"), sc = app.querySelector(".scroll");
    if (fo && sc && fo.offsetTop + 40 > sc.clientHeight) sc.scrollTop = fo.offsetTop - 48;
    requestAnimationFrame(() => window.abr.setHeight?.(document.body.scrollHeight));
  }

  function findByKey(k) {
    return S?.result?.findings.find((f) => key(f) === k);
  }

  app.addEventListener("click", async (e) => {
    const row = e.target.closest(".row");
    if (row) {
      const k = row.closest(".item").dataset.key;
      open.has(k) ? open.delete(k) : open.add(k);
      return render();
    }
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    if (btn.classList.contains("sheet-back") && e.target !== btn) return; // clicks inside the sheet
    const L = t(S.lang);
    switch (btn.dataset.act) {
      case "report": return window.abr.openReport();
      case "rescan": return window.abr.rescan();
      case "file": return window.abr.openFile(btn.dataset.file);
      case "ask": ask = findByKey(btn.closest(".item").dataset.key); toast = ""; return render();
      case "ask-cancel": ask = null; return render();
      case "ask-copy": await window.abr.askCopy(L.askPrompt(ask, S.project)); ask = null; toast = L.askCopied; return render();
      case "ask-open": await window.abr.askOpen(L.askPrompt(ask, S.project)); ask = null; toast = L.askOpened; return render();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && ask) { ask = null; render(); }
  });

  function apply(s) {
    // a notification click opens the finding it was about
    if (s.focus && s.focus !== S?.focus) open.add(s.focus);
    // fresh change: open the new high findings so the fix is one glance away
    if (s.change && s.scannedAt !== S?.scannedAt && !s.change.first) for (const f of s.change.added) if (f.severity === "high") open.add(key(f));
    if (s.scannedAt !== S?.scannedAt) toast = "";
    const askNow = s.askFocus && s.askFocus !== S?.askFocus;
    S = s;
    if (askNow) ask = findByKey(s.askFocus) || null; // "Ask Claude" from the frog's menu
    render();
  }

  window.abr.onState(apply);
  window.abr.getState().then(apply);
  setInterval(render, 60000); // keep "n minutes ago" honest
})();
