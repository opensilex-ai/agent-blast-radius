// Polls file metadata (not contents) every couple of seconds. Polling a few dozen stat()
// calls is cheap, works the same on every OS, and catches files that don't exist yet and
// editors that save by replacing the file, which fs.watch misses.
const fs = require("fs");

function signature(paths) {
  return paths
    .map((p) => {
      try {
        const s = fs.statSync(p);
        return `${p}:${s.mtimeMs}:${s.size}`;
      } catch {
        return `${p}:-`;
      }
    })
    .join("\n");
}

function watch(getPaths, onChange, { interval = 2000, settle = 800 } = {}) {
  let last = signature(getPaths());
  let pending = null;
  const timer = setInterval(() => {
    const now = signature(getPaths());
    if (now === last) return;
    last = now;
    clearTimeout(pending);
    pending = setTimeout(onChange, settle); // wait for editors to finish writing
  }, interval);
  return {
    stop() {
      clearInterval(timer);
      clearTimeout(pending);
    },
    reset() {
      last = signature(getPaths());
    },
  };
}

module.exports = { watch, signature };
