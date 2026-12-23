"""Take the Santa hat off the frog artwork and redraw the head top it covered.

    python3 scripts/remove_hat.py Frog_HD.png out.png   # writes out.png and out_mask.png (where the hat was)

The new head outline is a curve whose ends match the slopes of the two eye bumps; the
body under it is a smooth fill from the surrounding colours, with the outline stroke
and the lighter rim band redrawn at the widths measured on the bumps.
"""
"""Remove the Santa hat from the frog artwork and redraw the head top it covered."""
import sys
from collections import deque
import numpy as np
from PIL import Image, ImageFilter

src, dst = sys.argv[1], sys.argv[2]
A = np.asarray(Image.open(src).convert("RGB")).astype(float)
X0, Y0, X1, Y1 = 660, 220, 1350, 790
box = A[Y0:Y1, X0:X1].copy()
h, w = box.shape[:2]
r, g, b = box[..., 0], box[..., 1], box[..., 2]
yy, xx = np.mgrid[0:h, 0:w]

# ---- hat: red cloth plus the lavender-white brim, cuff and pompom, as one connected blob
red = r > g + 25
pale = (b - g >= 3) & (np.minimum(np.minimum(r, g), b) >= 185) & (g - r < 8)
cand = red | pale
seen = np.zeros_like(cand)
sy, sx = 400 - Y0, 960 - X0
assert red[sy, sx]
q = deque([(sy, sx)]); seen[sy, sx] = True
while q:
    y, x = q.popleft()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and cand[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; q.append((ny, nx))
hm = np.asarray(Image.fromarray((seen * 255).astype("uint8")).filter(ImageFilter.MaxFilter(11))) > 0
region = hm.copy()
for dy in range(2, 80, 2):  # the brim and pompom cast a soft shadow below
    region[dy:] |= hm[:-dy]
region = np.asarray(Image.fromarray((region * 255).astype("uint8")).filter(ImageFilter.MaxFilter(5))) > 0

# ---- new head-top edge hidden under the hat: tangents match the two eye bumps
P0, P1, P2, P3 = map(np.array, [(798.0, 412.0), (893.0, 485.0), (1207.0, 506.0), (1298.0, 428.0)])
t = np.linspace(0, 1, 500)[:, None]
curve = (1 - t) ** 3 * P0 + 3 * (1 - t) ** 2 * t * P1 + 3 * (1 - t) * t ** 2 * P2 + t ** 3 * P3
ext_l = np.array([P0 + s * np.array([-1, -0.76]) / 1.257 for s in np.linspace(160, 1, 100)])
ext_r = np.array([P3 + s * np.array([1, -0.86]) / 1.319 for s in np.linspace(1, 160, 100)])
edge = np.vstack([ext_l, curve, ext_r]) - np.array([X0, Y0])
order = np.argsort(edge[:, 0])
below = yy - np.interp(xx, edge[order, 0], edge[order, 1])
sd = np.full((h, w), -999.0)
idx = np.nonzero(region)
pts = np.stack([idx[1], idx[0]], 1).astype(float)
d = np.empty(len(pts))
for i in range(0, len(pts), 8000):
    p = pts[i:i + 8000]
    d[i:i + 8000] = np.sqrt(((p[:, None, :] - edge[None]) ** 2).sum(-1)).min(1)
sd[idx] = np.where(below[idx] >= 0, d, -d)

# ---- what the known pixels are
mx, mn = box.max(-1), box.min(-1)
bgcol = (b - g <= 2) & (g - r <= 20) & (mx - mn <= 22) & (mx >= 180)
known = ~region
near_out = np.asarray(Image.fromarray((bgcol * 255).astype("uint8")).filter(ImageFilter.MaxFilter(125))) > 0
eye = np.asarray(Image.fromarray(((mn < 120) * 255).astype("uint8")).filter(ImageFilter.MaxFilter(41))) > 0
body_src = known & ~bgcol & ~near_out & ~eye
bg_src = known & bgcol

# smooth body colour: cubic polynomial fitted on body pixels around the hole
ring = np.asarray(Image.fromarray((region * 255).astype("uint8")).filter(ImageFilter.MaxFilter(161))) > 0
fit = body_src & ring
def feats(x, y):
    x = x / w; y = y / h
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3], -1)
F = feats(xx[fit].astype(float), yy[fit].astype(float))
coef, *_ = np.linalg.lstsq(F, box[fit], rcond=None)
poly = feats(xx.astype(float), yy.astype(float)) @ coef

def sor(unknown, src_mask, values, iters=1500, omega=1.9):
    """Harmonic fill of `values` inside `unknown`, from neighbours in src_mask (others: no flux)."""
    V = values.copy()
    V[unknown] = 0
    ok = (unknown | src_mask).astype(float)
    nb = [np.roll(ok, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))]
    cnt = np.maximum(sum(nb), 1)[..., None]
    parity = (yy + xx) % 2
    for _ in range(iters):
        for p in (0, 1):
            acc = sum(np.roll(V, s, a) * o[..., None] for (s, a), o in zip(((1, 0), (-1, 0), (1, 1), (-1, 1)), nb))
            m = unknown & (parity == p)
            V[m] = V[m] + omega * (acc[m] / cnt[m] - V[m])
    return V

body_unknown = region & (sd > -3)
bg_unknown = region & (sd < 3)
resid = box - poly
Rb = sor(body_unknown, body_src, np.where(body_src[..., None], resid, 0))
base = poly + Rb
Vg = np.full_like(box, 252.0)  # plain background; it becomes transparent in the cut-out

stroke = np.array([167.0, 213.0, 154.0])
rim = base + np.array([0.32, 0.32, 0.27]) * (255 - base)
col = base.copy()
k = np.clip(54.5 - sd, 0, 1)[..., None]; col = col * (1 - k) + rim * k
k = np.clip(9.5 - sd, 0, 1)[..., None]; col = col * (1 - k) + stroke * k
k = np.clip(sd + 0.5, 0, 1)[..., None]; col = Vg * (1 - k) + col * k
box[region] = col[region]
A[Y0:Y1, X0:X1] = box
out = Image.fromarray(np.clip(A, 0, 255).astype("uint8"))
out.save(dst)
out.crop((560, 200, 1460, 800)).save(dst.replace(".png", "_zone.png"))
M = np.zeros(A.shape[:2], "uint8"); M[Y0:Y1, X0:X1] = region * 255
Image.fromarray(M).save(dst.replace(".png", "_mask.png"))
print("ok")
