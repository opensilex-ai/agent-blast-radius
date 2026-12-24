// What the frog's speech bubble says, decided apart from the DOM so it can be tested.
// While the morph plays the bubble says "Scanning…" and nothing else. "I need your attention"
// that arrives mid-scan waits, and shows once the frog is back, only if the result is a
// warning or high risk and alerts are not snoozed. Each method returns what to do with
// the bubble: "scanning", "attention", "attention-short" (hover), "hide", or null (leave it).
(function (root) {
  const worried = (st) => st === "warn" || st === "high";

  function createBubble() {
    let shown = null; // the frog state on screen: scan, safe, warn or high
    let pending = false; // an attention message arrived while the frog could not say it yet
    return {
      state(st, snoozed) {
        const prev = shown;
        shown = st;
        if (st === "scan") return prev === "scan" ? null : "scanning"; // also clears an old message
        const say = pending && worried(st) && !snoozed;
        pending = false;
        if (say) return "attention";
        if (prev === "scan" || st === "safe" || snoozed) return "hide";
        return null;
      },
      attention(snoozed) {
        if (shown === null || shown === "scan") { pending = true; return null; }
        return worried(shown) && !snoozed ? "attention" : null;
      },
      hover(snoozed, bubbleHidden) {
        if (!bubbleHidden) return null;
        if (shown === "scan") return "scanning";
        return worried(shown) && !snoozed ? "attention-short" : null;
      },
    };
  }

  root.ABR_BUBBLE = { createBubble };
  if (typeof module !== "undefined") module.exports = { createBubble };
})(typeof window !== "undefined" ? window : globalThis);
