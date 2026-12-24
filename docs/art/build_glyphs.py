"""Extract the letter shapes the README pictures use into glyphs.json.

You only need this to change a typeface or add a character. Drawing the pictures
(readme_art.py) reads glyphs.json and needs nothing installed.

    pip install fonttools brotli uharfbuzz
    python docs/art/build_glyphs.py INTER_DIR JETBRAINS_MONO_DIR

INTER_DIR holds Inter's static .otf files, JETBRAINS_MONO_DIR the fontsource
"latin" .woff2 files. Both families are under the SIL Open Font License, see
FONT-LICENSES.txt.

Why shapes and not a font name: a README picture can't load a font, so named
fonts fall back to whatever each reader has and the layout shifts. Shapes look
the same on every phone and desktop.
"""

import io
import json
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

inter, mono = Path(sys.argv[1]), Path(sys.argv[2])
FACES = {
    "r": inter / "Inter-Regular.otf",
    "m": inter / "Inter-Medium.otf",
    "s": inter / "Inter-SemiBold.otf",
    "h": inter / "Inter-Bold.otf",
    "d": inter / "InterDisplay-SemiBold.otf",
    "c": mono / "jetbrains-mono-latin-400-normal.woff2",
    "b": mono / "jetbrains-mono-latin-600-normal.woff2",
}
ASCII = "".join(map(chr, range(32, 127))) + "·"

out = {}
for key, path in FACES.items():
    font = TTFont(path)
    font.flavor = None
    buf = io.BytesIO()
    font.save(buf)
    hbfont = hb.Font(hb.Face(buf.getvalue()))
    scale = 1000 / font["head"].unitsPerEm
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    is_mono = key in "cb"

    def advances(text):
        b = hb.Buffer()
        b.add_str(text)
        b.guess_segment_properties()
        hb.shape(hbfont, b, {"liga": False, "calt": False, "kern": not is_mono})
        return [p.x_advance * scale for p in b.glyph_positions]

    face = {"adv": {}, "path": {}, "kern": {}}
    for ch in ASCII:
        pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
        glyphs[cmap[ord(ch)]].draw(TransformPen(pen, (scale, 0, 0, -scale, 0, 0)))
        face["adv"][ch] = round(advances(ch)[0])
        if pen.getCommands():
            face["path"][ch] = pen.getCommands()
    if not is_mono:
        for a in ASCII:
            for b_ in ASCII:
                k = round(advances(a + b_)[0] - advances(a)[0])
                if abs(k) >= 4:
                    face["kern"][a + b_] = k
    out[key] = face

Path(__file__).with_name("glyphs.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
