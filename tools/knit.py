"""Make the knitted-wool pictures used on toques and scarves: a colour picture (grey, to be multiplied by the garment colour)
and a normal picture, both tiling in both directions. One tile is one rib across (a raised band of two columns of V-shaped
stitches and a recessed band of purl bumps) and four rows of stitches up. Nothing is downloaded: every pixel is computed here.
Usage: python3 knit.py <out_dir>   -> knit_color.webp, knit_normal.webp (256 x 256)"""
import sys, numpy as np
from PIL import Image
N = 256; out = sys.argv[1]
y, x = np.mgrid[0:N, 0:N] / N                     # 0..1, tile coordinates; x across the rib, y up the hat
H = np.zeros((N, N))
ROWS = 4
def seg(px, py, ax, ay, bx, by, r):
    """height of a round yarn laid from a to b (tile wraps), radius r"""
    best = np.zeros_like(px)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            qx, qy = px - ox, py - oy
            dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
            t = np.clip(((qx - ax) * dx + (qy - ay) * dy) / L2, 0, 1)
            d = np.hypot(qx - (ax + t * dx), qy - (ay + t * dy))
            best = np.maximum(best, np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)))
    return best
# the raised rib: two columns of V stitches centred on x = 0.5 (the outward crest of the hat's ribs)
for col in (0.34, 0.66):
    for k in range(ROWS):
        y0 = (k + 0.95) / ROWS; y1 = (k + 0.05) / ROWS
        H = np.maximum(H, 1.00 * seg(x, y, col - 0.105, y0, col - 0.010, y1, 0.052))
        H = np.maximum(H, 1.00 * seg(x, y, col + 0.105, y0, col + 0.010, y1, 0.052))
# the recessed band: purl bumps (short level strokes), lower
for k in range(ROWS * 2):
    yy = (k + 0.5) / (ROWS * 2); off = 0.0 if k % 2 == 0 else 0.07
    H = np.maximum(H, 0.42 * seg(x, y, -0.085 + off, yy, 0.015 + off, yy, 0.045))
rib = 0.5 - 0.5 * np.cos(2 * np.pi * x)            # the rib's own swell: 0 in the valley, 1 on the crest
height = 0.55 * H + 0.45 * rib * (0.35 + 0.65 * H)
# wool fibre: fine noise that tiles (sum of a few random lattice waves)
rng = np.random.default_rng(7); fuzz = np.zeros((N, N))
for _ in range(60):
    fx, fy = rng.integers(8, 60), rng.integers(8, 60); ph = rng.uniform(0, 2 * np.pi)
    fuzz += np.cos(2 * np.pi * (fx * x * rng.choice([-1, 1]) + fy * y) + ph)
fuzz = fuzz / np.abs(fuzz).max()
shade = 0.76 + 0.24 * height ** 0.8                 # grooves darker, yarn crowns lighter
color = np.clip(shade * (1 + 0.05 * fuzz), 0, 1)
Image.fromarray((color * 255).astype(np.uint8), 'L').convert('RGB').save(f'{out}/knit_color.webp', quality=90, method=6)
h = height + 0.02 * fuzz
dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * N / 2; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * N / 2
S = 0.035; nx, ny, nz = -dx * S, dy * S, np.ones_like(h)   # picture row 0 is the top: +y of the normal points up the picture
l = np.sqrt(nx * nx + ny * ny + nz * nz)
nrm = np.stack([(nx / l * 0.5 + 0.5), (ny / l * 0.5 + 0.5), (nz / l * 0.5 + 0.5)], -1)
Image.fromarray((nrm * 255).astype(np.uint8), 'RGB').save(f'{out}/knit_normal.webp', quality=92, method=6)
big = Image.fromarray((np.tile(color, (3, 3)) * 255).astype(np.uint8), 'L'); big.save(f'{out}/knit_preview.png')
print('ok', color.min().round(2), color.max().round(2), color.mean().round(2))
