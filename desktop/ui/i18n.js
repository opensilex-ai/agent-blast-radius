// Strings shared by the main process (notifications, tray) and the popup.
// Finding titles are keyed by finding id; the "why" and "fix" text comes from the CLI as is.
(function (root) {
  const STR = {
    zh: {
      grade: { low: "低", moderate: "中等", high: "较高", critical: "很高" },
      sev: { high: "高", medium: "中", low: "低" },
      titles: {
        ABR001: "外部输入、私密数据、往外发，一路无人批准",
        ABR002: "审批被关掉了",
        ABR003: "配置里明文写着密钥",
        ABR004: "接了能动钱的工具",
        ABR005: "一条无人批准的命令就能碰到云账号",
        ABR006: "远程 MCP 服务用的是明文 HTTP",
        ABR007: "MCP 服务没有锁版本",
        ABR008: "不认识的 MCP 服务，权限未知",
        ABR009: "密钥文件不用批准就能读",
      },
      sep: "，",
      scoreLine: "风险分",
      outOf: "/100",
      sinceLast: (d) => (d > 0 ? `比上次高 ${d}` : d < 0 ? `比上次低 ${-d}` : "和上次一样"),
      firstScan: "第一次扫描",
      reach: (s) => `${s.agents} 个 agent，12 类权限里 ${s.capabilities_without_approval} 类不用批准`,
      scannedAgo: (m) => (m < 1 ? "刚刚扫描" : m < 60 ? `${m} 分钟前扫描` : `${Math.floor(m / 60)} 小时前扫描`),
      scanning: "正在扫描…",
      changes: "这次变化",
      noChanges: "和上次相比没有新问题。",
      added: "新增",
      resolved: "已解决",
      open: (n) => `还要处理 ${n} 项`,
      allClear: "没有要处理的问题。",
      evidence: "出自",
      fix: "怎么修",
      why: "为什么",
      ask: "问一问",
      openFile: "打开配置",
      fullReport: "完整报告",
      rescan: "重新扫描",
      local: "本地扫描，不联网",
      askTitle: "把这一条交给 Claude",
      askBody: "下面就是会发出去的全部内容。只有这一条结论，没有密钥的值，也没有其他配置。",
      askCopy: "只复制",
      askSend: "复制并打开 Claude",
      askCancel: "算了",
      askCopied: "已复制，粘到 Claude Code 或任何聊天里都行。",
      askOpened: "已复制，并在浏览器里打开了 Claude。",
      askPrompt: (f, project) =>
        `我的 AI 编程助手配置被 agent-blast-radius 标出了一个问题，请用中文解释它的风险，并告诉我具体怎么改配置。\n\n` +
        `问题：${f.id}（${f.severity}）${f.title}\n` +
        `Agent：${f.agent}\n` +
        `原因：${f.why}\n` +
        `出自：\n${f.evidence.map((e) => `- ${e.file} :: ${e.key}`).join("\n")}\n` +
        (f.fix ? `工具建议的修法：${f.fix}\n` : ""),
      notifyTitle: (prev, s, grade) => (prev == null ? `风险分 ${s}（${grade}）` : `风险分 ${prev} → ${s}（${grade}）`),
      notifyFirst: (n) => `有 ${n} 个高风险问题，点开看修法。`,
      notifyBody: (title, agent, file) => `${agent}：${title}。出自 ${file}，点开看修法。`,
      notifyScoreOnly: "能做的事多了，点开看是哪里变了。",
      trayTip: (s, grade) => `agent-blast-radius：${s}/100（${grade}）`,
      menu: {
        open: "打开面板",
        report: "完整报告",
        rescan: "立即重新扫描",
        project: (p) => `项目：${p}`,
        chooseProject: "换一个项目文件夹…",
        demo: "演示",
        demoBypass: "让 Claude Code 跳过所有审批",
        demoCodex: "加一个全权限的 Codex 配置",
        demoReset: "还原成安全配置",
        quit: "退出",
      },
      errorScan: "扫描没成功",
      errorHint: "确认装了 Python 3.11 以上，或者设置 ABR_CLI 指向 agent-blast-radius。",
    },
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
      askBody: "This is everything that leaves your machine: this one finding, no credential values, no other config.",
      askCopy: "Copy only",
      askSend: "Copy and open Claude",
      askCancel: "Cancel",
      askCopied: "Copied. Paste it into Claude Code or any chat.",
      askOpened: "Copied, and Claude is open in your browser.",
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
      menu: {
        open: "Open panel",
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
  function t(lang) {
    return STR[lang] || STR.en;
  }
  function grade(score) {
    return score >= 75 ? "critical" : score >= 50 ? "high" : score >= 25 ? "moderate" : "low";
  }
  const api = { STR, t, grade };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ABR_I18N = api;
})(typeof window !== "undefined" ? window : globalThis);
