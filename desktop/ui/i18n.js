// Strings shared by the main process (notifications, tray, menus), the pet and the popup.
// Finding titles are keyed by finding id; the "why" and "fix" text comes from the CLI as is.
(function (root) {
  const STR = {
    en: {
      grade: { low: "low", moderate: "moderate", high: "high", critical: "critical" },
      sev: { high: "high", medium: "medium", low: "low" },
      titles: {
        ABR001: "Outside text, private data and a way out, none of it asks you",
        ABR002: "Approvals are off",
        ABR003: "A credential is written in plain text",
        ABR004: "A payments tool is connected",
        ABR005: "Cloud access is one unattended command away",
        ABR006: "A remote MCP server uses plain HTTP",
        ABR007: "An MCP server is not pinned to a version",
        ABR008: "Unknown MCP server, reach unknown",
        ABR009: "Credential files are readable without asking",
      },
      sep: ", ",
      scoreLine: "Blast radius",
      outOf: "/100",
      sinceLast: (d) => (d > 0 ? `${d} higher than last scan` : d < 0 ? `${-d} lower than last scan` : "same as last scan"),
      firstScan: "first scan",
      reach: (s) => `${s.agents} agent${s.agents === 1 ? "" : "s"}, ${s.capabilities_without_approval} of 12 kinds of access without asking`,
      scannedAgo: (m) => (m < 1 ? "scanned just now" : m < 60 ? `scanned ${m} min ago` : `scanned ${Math.floor(m / 60)} h ago`),
      scanning: "Scanning…",
      changes: "What changed",
      noChanges: "No new problems since the last scan.",
      added: "New",
      resolved: "Fixed",
      open: (n) => `${n} to fix`,
      allClear: "Nothing to fix.",
      evidence: "Comes from",
      fix: "Fix",
      why: "Why",
      ask: "Ask about this",
      openFile: "Open config",
      fullReport: "Full report",
      rescan: "Scan again",
      local: "Local scan, nothing sent",
      askTitle: "Hand this finding to Claude",
      askBody: "This is everything that would leave your machine: this one finding, no credential values, no other config. Copying keeps it on the clipboard until you paste it or copy something else.",
      askCopy: "Copy only",
      askSend: "Copy and open Claude",
      askCancel: "Cancel",
      askCopied: "Copied. Paste it into Claude Code or any chat. It stays on the clipboard until you paste or copy something else.",
      askOpened: "Copied. Claude is open — paste the prompt. It stays on the clipboard until you paste or copy something else.",
      askPrompt: (f) =>
        `agent-blast-radius flagged this in my AI coding agent's config. Explain the risk and tell me exactly what to change.\n\n` +
        `Finding: ${f.id} (${f.severity}) ${f.title}\nAgent: ${f.agent}\nWhy: ${f.why}\n` +
        `Comes from:\n${f.evidence.map((e) => `- ${e.file} :: ${e.key}`).join("\n")}\n` +
        (f.fix ? `Suggested fix: ${f.fix}\n` : ""),
      notifyTitle: (prev, s, grade) => (prev == null ? `Blast radius ${s} (${grade})` : `Blast radius ${prev} → ${s} (${grade})`),
      notifyFirst: (n) => `${n} high-risk findings. Click to see the fixes.`,
      notifyBody: (title, agent, file) => `${agent}: ${title}. From ${file}. Click to see the fix.`,
      notifyScoreOnly: "Your agents can do more than before. Click to see what changed.",
      trayTip: (s, grade) => `agent-blast-radius: ${s}/100 (${grade})`,
      attention: "I need your attention",
      petTip: (s, grade) => `Blast radius ${s}/100 (${grade}). Click for details.`,
      petCalm: "All quiet. Click for details.",
      menu: {
        open: "Open panel",
        ask: "Ask Claude about the top finding",
        snooze: "Snooze alerts for 1 hour",
        unsnooze: "Resume alerts",
        hidePet: "Hide the frog",
        showPet: "Show the frog",
        report: "Full report",
        rescan: "Scan now",
        project: (p) => `Project: ${p}`,
        chooseProject: "Choose project folder…",
        demo: "Demo",
        demoBypass: "Let Claude Code skip all approvals",
        demoCodex: "Add a full-access Codex config",
        demoReset: "Restore the safe config",
        quit: "Quit",
      },
      errorScan: "The scan did not run",
      errorHint: "Install Python 3.11+, or set ABR_CLI to the agent-blast-radius command.",
    },
  };
  function t() {
    return STR.en; // English only for now
  }
  function grade(score) {
    return score >= 75 ? "critical" : score >= 50 ? "high" : score >= 25 ? "moderate" : "low";
  }
  const api = { STR, t, grade };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ABR_I18N = api;
})(typeof window !== "undefined" ? window : globalThis);
