"""Make the frog sizes the app loads from the approved SILEX Fluid Morph files.

    python3 scripts/mascot_assets.py

Reads assets/mascot/source/ (originals, unchanged) and writes into assets/mascot/:
  frog-{safe,warn,high}.png      384 px, for the desktop pet and the panel
  tray-{safe,warn,high}-16.png   menu bar / tray icon, with @2x (32 px)
  tray-scan-{0..5}-16.png        a gentle size pulse of the safe icon, shown while scanning
  notify-{safe,warn,high}.png    128 px, for system notifications
Needs Pillow; the app itself needs nothing.
"""
import math
from pathlib import Path

from PIL import Image

DIR = Path(__file__).resolve().parent.parent / "assets" / "mascot"
SRC = DIR / "source"


def pulse(img, scale):
    w, h = img.size
    s = img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(s, ((w - s.width) // 2, (h - s.height) // 2))
    return out


def main():
    for st in ("safe", "warn", "high"):
        Image.open(SRC / f"frog-{st}.png").convert("RGBA").resize((384, 384), Image.LANCZOS).save(DIR / f"frog-{st}.png", optimize=True)
        Image.open(SRC / f"tray-{st}-16.png").save(DIR / f"tray-{st}-16.png")
        Image.open(SRC / f"tray-{st}-32.png").save(DIR / f"tray-{st}-16@2x.png")
        Image.open(SRC / f"tray-{st}-128.png").save(DIR / f"notify-{st}.png")
    # scanning: the safe icon breathing between 86% and 100%
    small = Image.open(SRC / "tray-safe-16.png").convert("RGBA")
    big = Image.open(SRC / "tray-safe-64.png").convert("RGBA")
    for i in range(6):
        sc = 0.93 + 0.07 * math.cos(i / 6 * 2 * math.pi)
        pulse(big, sc).resize((16, 16), Image.LANCZOS).save(DIR / f"tray-scan-{i}-16.png")
        pulse(big, sc).resize((32, 32), Image.LANCZOS).save(DIR / f"tray-scan-{i}-16@2x.png")
    print("wrote", sorted(p.name for p in DIR.iterdir() if p.is_file()))


if __name__ == "__main__":
    main()
