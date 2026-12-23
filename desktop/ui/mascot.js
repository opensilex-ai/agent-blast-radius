// The frog: the original artwork, with a face drawn on top for each mood.
// calm is the artwork exactly as drawn; uneasy and alarmed add brows, a mouth and sweat.
(function (root) {
  const FROG_SRC = root.ABR_FROG_SRC || "../assets/frog-512.png";
  // coordinates are in a 1600x1600 box laid over the 512px image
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
  function frog(mood, label) {
    return `<div class="frog frog-${mood}" role="img" aria-label="${label || ""}">
      <img src="${FROG_SRC}" alt="" draggable="false">
      <svg viewBox="0 0 1600 1600" aria-hidden="true">${FACES[mood] || ""}</svg>
    </div>`;
  }
  root.ABR_MASCOT = { frog };
})(window);
