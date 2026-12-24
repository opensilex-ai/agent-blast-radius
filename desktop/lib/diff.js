// Compare two scans and decide whether the change is worth a notification.
// Pure functions: no Electron, no I/O, so they are easy to test.
const SEV_ORDER = { high: 3, medium: 2, low: 1 };
const SCORE_JUMP = 10; // a rise this big notifies even without a new high finding
const PRIORITY = ["ABR001", "ABR002", "ABR003", "ABR004"]; // which new finding leads the notification

function findingKey(f) {
  return [f.id, f.agent, ...(f.evidence || []).map((e) => `${e.file}::${e.key}`)].join("|");
}

function sortFindings(list) {
  return [...list].sort(
    (a, b) =>
      (SEV_ORDER[b.severity] || 0) - (SEV_ORDER[a.severity] || 0) ||
      rank(a.id) - rank(b.id) ||
      a.agent.localeCompare(b.agent)
  );
}
function rank(id) {
  const i = PRIORITY.indexOf(id);
  return i === -1 ? PRIORITY.length + Number(id.replace(/\D/g, "")) : i;
}

// prev: previous CLI result (or null on the first scan ever); next: new CLI result.
function compare(prev, next) {
  const nextKeys = new Map(next.findings.map((f) => [findingKey(f), f]));
  if (!prev) {
    return { first: true, added: [], resolved: [], scoreDelta: null, prevScore: null };
  }
  const prevKeys = new Map(prev.findings.map((f) => [findingKey(f), f]));
  const added = sortFindings([...nextKeys].filter(([k]) => !prevKeys.has(k)).map(([, f]) => f));
  const resolved = sortFindings([...prevKeys].filter(([k]) => !nextKeys.has(k)).map(([, f]) => f));
  return {
    first: false,
    added,
    resolved,
    prevScore: prev.summary.score,
    scoreDelta: next.summary.score - prev.summary.score,
  };
}

// Returns null when nothing needs the user's attention, otherwise what the notification is about.
function shouldNotify(change, next) {
  const highs = next.findings.filter((f) => f.severity === "high");
  if (change.first) {
    return highs.length ? { kind: "first", lead: sortFindings(highs)[0], highCount: highs.length } : null;
  }
  const newHigh = change.added.filter((f) => f.severity === "high");
  if (newHigh.length) return { kind: "finding", lead: newHigh[0] };
  if (change.scoreDelta >= SCORE_JUMP) return { kind: "score", lead: change.added[0] || null };
  return null;
}

// calm | uneasy | alarmed: drives the frog's face and the tray icon.
function mood(result) {
  const s = result.summary.score;
  const hasHigh = result.findings.some((f) => f.severity === "high");
  if (s >= 50) return "alarmed";
  if (s >= 25 || hasHigh) return "uneasy";
  return "calm";
}

module.exports = { findingKey, sortFindings, compare, shouldNotify, mood, SCORE_JUMP };
