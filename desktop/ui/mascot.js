// The SILEX Fluid Morph frog. It never changes colour; risk is only the status dot at its
// lower right (none, amber, coral with "!"). While scanning it plays the morph loop.
//   safe  nothing found            scan  checking the configs
//   warn  medium or low risk       high  high risk
(function (root) {
  const BASE = root.ABR_ASSET_BASE ?? "../assets/";
  const LABEL = { safe: "All clear", scan: "Scanning", warn: "Needs a look", high: "High risk" };
  const reduced = () => root.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

  // which artwork for a scan result (and whether a scan is running)
  function artState(result, scanning) {
    if (scanning || !result) return "scan";
    const s = result.summary.score;
    if (s >= 50) return "high";
    if (s >= 25 || result.findings.some((f) => f.severity === "high")) return "warn";
    return "safe";
  }

  function frog(state) {
    // with reduced motion the morph loop gives way to the still frog
    const src = state === "scan" ? (reduced() ? "frog-safe.png" : "morph.webp") : `frog-${state}.png`;
    return `<div class="frog frog-${state}" role="img" aria-label="${LABEL[state] || ""}">
      <img src="${BASE}mascot/${src}" alt="" draggable="false">
    </div>`;
  }
  root.ABR_MASCOT = { frog, artState, LABEL };
})(window);
