// The Silex neon frog. Four finished SVGs per theme, one per state:
//   safe  nothing found            scan  checking the configs
//   warn  medium or low risk       high  high risk
// Risk rises in the body like a water level; the mouth turns into a scan light now and then.
(function (root) {
  const BASE = root.ABR_ASSET_BASE ?? "../assets/";
  const LABEL = { safe: "All clear", scan: "Scanning", warn: "Needs a look", high: "High risk" };

  // which artwork for a scan result (and whether a scan is running)
  function artState(result, scanning) {
    if (scanning || !result) return "scan";
    const s = result.summary.score;
    if (s >= 50) return "high";
    if (s >= 25 || result.findings.some((f) => f.severity === "high")) return "warn";
    return "safe";
  }

  function frog(state, theme = "dark") {
    return `<div class="frog frog-${state}" role="img" aria-label="${LABEL[state] || ""}">
      <img src="${BASE}mascot/frog-${theme === "light" ? "light" : "dark"}-${state}.svg" alt="" draggable="false">
    </div>`;
  }
  root.ABR_MASCOT = { frog, artState, LABEL };
})(window);
