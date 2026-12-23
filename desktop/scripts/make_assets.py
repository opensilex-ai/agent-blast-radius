"""Build the app's frog images from the source artwork (run once; outputs are committed).

    python3 scripts/remove_hat.py Frog_HD.png /tmp/nohat.png      # also writes /tmp/nohat_mask.png
    python3 scripts/make_assets.py Frog_HD.png /tmp/nohat.png

Writes the frog without its Santa hat (frog-*.png), the hat as its own layer that lines up
with it (hat-*.png), the frog with the hat (frog-hat-*.png, for notifications) and the tray
icons. Needs Pillow and numpy; the app itself needs neither.
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets"
CROP = (224, 230, 1824, 1830)  # square around the frog in the 2048px source
MOOD_DOT = {"calm": None, "uneasy": (224, 164, 58), "alarmed": (196, 70, 96)}


def cut_out(im, shadow=True):
    n = 1024
    small = np.asarray(im.resize((n, n), Image.LANCZOS)).astype(int)
    r, g, b = small[..., 0], small[..., 1], small[..., 2]
    mx, mn = small.max(-1), small.min(-1)
    # background and halo: light, almost grey; the frog's outline and hat stop the fill
    bg = (b - g <= 2) & (g - r <= 20) & (mx - mn <= 22) & (mx >= 180)
    out = np.zeros((n, n), bool)
    q = deque()
    for i in range(n):
        for y, x in ((0, i), (n - 1, i), (i, 0), (i, n - 1)):
            if bg[y, x] and not out[y, x]:
                out[y, x] = True
                q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < n and 0 <= nx < n and bg[ny, nx] and not out[ny, nx]:
                out[ny, nx] = True
                q.append((ny, nx))
    inside = np.asarray(Image.fromarray((~out * 255).astype("uint8")).resize(im.size, Image.BILINEAR)).astype(float) / 255
    a = np.asarray(im).astype(float)
    c2a = (255 - a).max(-1) / 255 * (0.9 if shadow else 0)  # outside: color-to-alpha keeps the shadow
    alpha = np.maximum(inside, c2a)
    with np.errstate(divide="ignore", invalid="ignore"):
        rgb = np.where(alpha[..., None] > 0, (a - 255 * (1 - alpha[..., None])) / alpha[..., None], 0)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype("uint8"), "RGBA")


def tray_icon(frog_body, size, mood):
    # tray icons drop the soft shadow: it turns into a smudge at 22px
    icon = frog_body.resize((size, size), Image.LANCZOS)
    dot = MOOD_DOT[mood]
    if dot:
        d = ImageDraw.Draw(icon)
        r = round(size * 0.2)
        cx, cy = size - r - 1, size - r - 1
        d.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), fill=(255, 255, 255, 255))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=dot + (255,))
    return icon


def main(src, nohat_src):
    OUT.mkdir(exist_ok=True)
    orig = Image.open(src).convert("RGB")
    nohat = Image.open(nohat_src).convert("RGB")
    mask = Image.open(nohat_src.replace(".png", "_mask.png")).convert("L").filter(ImageFilter.GaussianBlur(1.5))
    frog = cut_out(nohat, shadow=False).crop(CROP)        # no baked-in shadow: the pet draws its own
    with_hat = cut_out(orig, shadow=False).crop(CROP)
    hat = with_hat.copy()
    ha = np.asarray(hat).copy()
    ha[..., 3] = (ha[..., 3].astype(float) * np.asarray(mask.crop(CROP)) / 255).astype("uint8")
    hat = Image.fromarray(ha, "RGBA")
    for s in (512, 256):
        frog.resize((s, s), Image.LANCZOS).save(OUT / f"frog-{s}.png", optimize=True)
        hat.resize((s, s), Image.LANCZOS).save(OUT / f"hat-{s}.png", optimize=True)
        with_hat.resize((s, s), Image.LANCZOS).save(OUT / f"frog-hat-{s}.png", optimize=True)
    for mood in MOOD_DOT:
        body = (frog if mood == "calm" else with_hat).crop((40, 0, 1560, 1520))
        tray_icon(body, 22, mood).save(OUT / f"tray-{mood}.png")
        tray_icon(body, 44, mood).save(OUT / f"tray-{mood}@2x.png")
    print("wrote", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
