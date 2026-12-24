"""Cut the Silex mascot's animation into the small pieces the README pictures use.

You only need this if the mascot changes. Drawing the pictures (readme_art.py) reads the
pieces and needs nothing installed.

    pip install pillow
    python docs/art/build_mascot.py

Reads mascot/silex-dark.webp, the original animation on a clear background, and writes

    mascot/morph.webp   cloud to frog, one strip of frames
    mascot/calm.webp    the frog as it is

Nothing is redrawn or recoloured. The frog looks the same at every risk level: readme_art.py adds
a small status dot at its lower right. mascot/tray.webp is the menu bar icon from the same mascot set, scaled down.
"""

from pathlib import Path

from PIL import Image

HERE = Path(__file__).with_name("mascot")
BOX = (64, 30, 448, 462)  # the body and its shadow in every frame
FRAMES = (25, 32, 38, 44, 55, 66, 72, 76, 80, 84, 88, 92, 97, 102, 108)
CELL = (240, 270)

src = Image.open(HERE / "silex-dark.webp")


def frame(i: int) -> Image.Image:
    src.seek(i)
    return src.convert("RGBA").crop(BOX)


strip = Image.new("RGBA", (CELL[0] * len(FRAMES), CELL[1]))
for k, i in enumerate(FRAMES):
    strip.paste(frame(i).resize(CELL, Image.LANCZOS), (k * CELL[0], 0))
strip.save(HERE / "morph.webp", quality=82, method=6)

still = frame(FRAMES[-1])
still.save(HERE / "calm.webp", quality=88, method=6)
