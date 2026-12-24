"""Turns the frames `npm run screenshots` saves while the frog scans into screenshots/pet-scan.webp,
a small looping picture: the Fluid Morph with the "Scanning…" bubble.

    python3 scripts/scan_loop.py screenshots/pet-scan-frames screenshots/pet-scan.webp
"""
import sys
from pathlib import Path

from PIL import Image

src, out = Path(sys.argv[1]), Path(sys.argv[2])
files = sorted(src.glob("*.png"))
times = [int(f.stem.split("-")[1]) for f in files]
frames = [Image.open(f).convert("RGBA") for f in files]
# keep every other frame (about 7 a second) to stay small; durations follow the real timing
keep = list(range(0, len(frames), 2))
durs = [(times[keep[i + 1]] if i + 1 < len(keep) else times[-1] + 66) - times[k] for i, k in enumerate(keep)]
frames[keep[0]].save(out, save_all=True, append_images=[frames[k] for k in keep[1:]], duration=durs, loop=0,
                     quality=80, method=6)
print(out, out.stat().st_size // 1024, "KB,", len(keep), "frames,", sum(durs), "ms")
