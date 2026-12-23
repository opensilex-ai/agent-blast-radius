// "Ask about this" copies the prompt and opens a blank Claude chat. The finding
// (file paths and config keys) stays on the clipboard; it is never put in the URL.
const CLAUDE_NEW = "https://claude.ai/new";

function claudeNewUrl() {
  return CLAUDE_NEW;
}

module.exports = { CLAUDE_NEW, claudeNewUrl };
