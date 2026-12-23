// The frog, in layers over the original artwork:
//   body  - the artwork with the Santa hat taken off (how it looks when all is well)
//   hat   - the Santa hat, cut from the same artwork; it goes on when something needs attention
//   face  - brows, mouth and sweat for uneasy and alarmed
//   lids  - eyelids for blinking
(function (root) {
  const BASE = root.ABR_ASSET_BASE ?? "../assets/";
  // coordinates are in a 1600x1600 box laid over the 512px images
  const FACES = {
    calm: "",
    uneasy: `
      <path class="brow" d="M268 150 Q330 118 404 112"/>
      <path class="brow" d="M1160 128 Q1236 132 1296 166"/>
      <path class="mouth" d="M700 610 q40 -34 80 0 t80 0"/>
      <path class="sweat" d="M1442 210 q-30 52 -30 76 a30 30 0 0 0 60 0 q0 -24 -30 -76z"/>`,
    alarmed: `
      <path class="brow" d="M258 150 Q330 96 412 86"/>
      <path class="brow" d="M1146 104 Q1232 112 1300 164"/>
      <ellipse class="mouth-open" cx="782" cy="618" rx="60" ry="76"/>
      <path class="sweat" d="M1452 196 q-34 58 -34 86 a34 34 0 0 0 68 0 q0 -28 -34 -86z"/>
      <path class="sweat" d="M150 300 q-26 44 -26 64 a26 26 0 0 0 52 0 q0 -20 -26 -64z"/>`,
  };
  const LIDS = `
      <g class="lids">
        <ellipse class="lid lid-l" cx="344" cy="266" rx="84" ry="108"/>
        <ellipse class="lid lid-r" cx="1228" cy="282" rx="84" ry="108"/>
        <path class="lash" d="M268 272 Q344 300 420 272"/>
        <path class="lash" d="M1152 288 Q1228 316 1304 288"/>
      </g>`;
  // mood: calm | uneasy | alarmed. The hat shows whenever the frog is not calm.
  function frog(mood, label, { hat = mood !== "calm" } = {}) {
    return `<div class="frog frog-${mood}${hat ? " has-hat" : ""}" role="img" aria-label="${label || ""}">
      <img class="body" src="${BASE}frog-512.png" alt="" draggable="false">
      <img class="hat" src="${BASE}hat-512.png" alt="" draggable="false">
      <svg viewBox="0 0 1600 1600" aria-hidden="true">${LIDS}${FACES[mood] || ""}</svg>
    </div>`;
  }
  root.ABR_MASCOT = { frog };
})(window);
