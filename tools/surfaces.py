"""Generate tileable surface pictures (asphalt, paving, grass, floor tiles and so on) from nothing but arithmetic.

No third-party art is used: every picture is made by this script, so there is nothing to credit or license.

Each surface gets three pictures in surfaces/:
  <id>_color.webp   a DETAIL picture: mostly light, with the surface's pattern in it. It is meant to be MULTIPLIED
                    with a base colour the game already has (for example its own grey for a road, green for a lawn),
                    so the game keeps its colours and gains the surface's texture. sRGB.
  <id>_normal.webp  bumps, in the usual OpenGL convention for ordinary pictures (load it the default way, flipped).
  <id>_rough.webp   roughness, grey: dark = shiny, light = matte.
and an entry in surfaces/surfaces.json: how many metres one repeat covers, and the average brightness of the
detail picture (divide the base colour by it to keep the surface as bright as before).

Usage: python3 tools/surfaces.py        (run from the top of the repository; needs numpy, scipy, Pillow)
"""
import os, json
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

N = 1024
OUT = "surfaces"
os.makedirs(OUT, exist_ok=True)
yy, xx = np.mgrid[0:N, 0:N]


def white(seed):
    return np.random.default_rng(seed).random((N, N)).astype(np.float32)


def norm(a):
    a = a - a.min()
    return a / max(a.max(), 1e-9)


def vnoise(freq, seed):
    """Smooth noise that repeats exactly at the picture's edges."""
    r = np.random.default_rng(seed).random((freq, freq)).astype(np.float32)
    return ndi.zoom(r, N / freq, order=3, mode="grid-wrap", grid_mode=True)[:N, :N]   # grid_mode keeps the repeat exact


def fbm(base, octaves, seed, gain=0.5):
    out, amp, tot = 0, 1.0, 0.0
    for o in range(octaves):
        f = min(N // 2, base * 2 ** o)
        out = out + amp * vnoise(f, seed + 17 * o); tot += amp; amp *= gain
    return norm(out / tot)


def blur(a, sy, sx):
    return ndi.gaussian_filter(a, (sy, sx), mode="wrap")


def diag_blur(a, k, sign):
    return sum(np.roll(a, (i, sign * i), (0, 1)) for i in range(-k, k + 1)) / (2 * k + 1)


def normal_map(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)          # picture rows run downwards, so +row is -v
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 0.5 + 0.5)


def to_img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def grid(cell_w, cell_h, stagger=0):
    """Cells of cell_w x cell_h pixels; every other row shifted by stagger. Returns cell row, column, distance to the cell edge."""
    row = yy // cell_h
    xs = (xx + (row % 2) * stagger) % N
    col = xs // cell_w
    lx, ly = xs % cell_w, yy % cell_h
    edge = np.minimum(np.minimum(lx, cell_w - 1 - lx), np.minimum(ly, cell_h - 1 - ly)).astype(np.float32)
    return row, col, edge


def per_cell(row, col, seed, lo, hi):
    t = np.random.default_rng(seed).random((int(row.max()) + 1, int(col.max()) + 1)).astype(np.float32)
    return lo + (hi - lo) * t[row, col]


def grey(l, warm=None):
    """Grey detail, optionally with a slight warm/cool drift (warm in -1..1)."""
    c = np.stack([l, l, l], -1)
    if warm is not None:
        c[..., 0] *= 1 + 0.03 * warm; c[..., 2] *= 1 - 0.03 * warm
    return c


SURFACES = []


def emit(sid, tile_m, color, height, rough, strength, use, rough_size=512, q=82):
    to_img(color).save(f"{OUT}/{sid}_color.webp", "WEBP", quality=q, method=6)
    to_img(normal_map(height.astype(np.float32), strength)).save(f"{OUT}/{sid}_normal.webp", "WEBP", quality=88, method=6)
    r = to_img(np.broadcast_to(np.asarray(rough, np.float32), (N, N)))
    r.resize((rough_size, rough_size), Image.LANCZOS).convert("RGB").save(f"{OUT}/{sid}_rough.webp", "WEBP", quality=80, method=6)
    mean = [round(float(v), 3) for v in lin(np.clip(color, 0, 1)).reshape(-1, 3).mean(0)]
    SURFACES.append({"id": sid, "tile_m": tile_m, "use": use, "mean_linear": mean,
                     "color": f"{OUT}/{sid}_color.webp", "normal": f"{OUT}/{sid}_normal.webp", "rough": f"{OUT}/{sid}_rough.webp"})


# --- asphalt: fine stones in dark binder ---------------------------------------------------------------------
grain = norm(blur(white(1), 0.7, 0.7))
stones = norm(blur((white(2) > 0.975).astype(np.float32), 0.9, 0.9))
pits = norm(blur((white(3) > 0.992).astype(np.float32), 1.1, 1.1))
tone = fbm(4, 4, 4)
l = 0.80 + 0.10 * (tone - 0.5) + 0.16 * (grain - 0.5) + 0.22 * stones - 0.25 * pits
emit("asphalt", [4, 4], grey(np.clip(l, 0.35, 1), fbm(6, 3, 5) * 2 - 1), 0.6 * grain + stones - pits,
     0.93 - 0.18 * stones, 5.0, "roads, car park")

# --- paving: small concrete pavers, every other row shifted ---------------------------------------------------
row, col, edge = grid(128, 64, 64)
tint = per_cell(row, col, 6, 0.80, 1.0)
warm = per_cell(row, col, 7, -1.0, 1.0)
bevel = np.clip(edge / 5.0, 0, 1)
joint = (edge < 1.6).astype(np.float32)
speck = norm(blur(white(8), 0.8, 0.8))
l = tint * (0.93 + 0.14 * (speck - 0.5)) * (0.75 + 0.25 * bevel)
l = l * (1 - joint) + 0.42 * joint
emit("paving", [1.6, 1.6], grey(l, warm), bevel + 0.08 * speck, 0.82 + 0.13 * joint, 6.0, "plaza paths, pavements")

# --- concrete: cast, slightly blotchy, a few pores ------------------------------------------------------------
blot = fbm(3, 5, 9)
pores = norm(blur((white(10) > 0.9975).astype(np.float32), 1.0, 1.0))
streak = norm(blur(white(11), 1.0, 28.0))
fine = norm(blur(white(12), 0.6, 0.6))
l = 0.90 + 0.09 * (blot - 0.5) + 0.04 * (streak - 0.5) + 0.04 * (fine - 0.5) - 0.28 * pores
emit("concrete", [3, 3], grey(l, fbm(4, 3, 13) * 2 - 1), 0.25 * fine - pores, 0.80 + 0.12 * pores - 0.06 * (blot - 0.5), 3.0,
     "kerbs, steps, plain outdoor walls, factory floors")

# --- grass: criss-crossing blades, lighter and darker patches -------------------------------------------------
w = white(14)
blades = norm(np.maximum.reduce([norm(blur(w, 3.5, 0.5)), norm(blur(np.roll(w, 300, 0), 0.5, 3.5)),
                                 norm(diag_blur(np.roll(w, 500, 1), 3, 1)), norm(diag_blur(np.roll(w, 700, 0), 3, -1))]))
patch = fbm(5, 4, 15)
l = (0.55 + 0.45 * blades) * (0.86 + 0.14 * patch)
dry = np.clip((fbm(7, 3, 16) - 0.55) * 2.2, 0, 1)[..., None]          # a few drier, yellower patches
c = np.stack([l, l, l], -1) * ((1 - dry) * np.array([0.90, 1.0, 0.86]) + dry * np.array([1.0, 0.97, 0.72]))
emit("grass", [3, 3], c, blades, 0.92, 4.0, "lawns")

# --- plaster: painted wall with a faint orange-peel -----------------------------------------------------------
peel = fbm(96, 2, 17)
l = 0.965 + 0.035 * (peel - 0.5) + 0.02 * (fbm(3, 3, 18) - 0.5)
emit("plaster", [3, 3], grey(l), peel, 0.86, 1.2, "indoor walls, ceilings")

# --- tile: large polished floor tiles with thin joints --------------------------------------------------------
row, col, edge = grid(256, 256)
joint = (edge < 1.6).astype(np.float32)
tint = per_cell(row, col, 19, 0.93, 1.0)
warp = fbm(3, 4, 20)
vein = np.abs(np.sin((xx / N * 5 + yy / N * 2 + 1.6 * warp) * np.pi * 2)) ** 14
l = tint * (0.975 - 0.04 * vein + 0.03 * (fbm(24, 3, 21) - 0.5))
l = l * (1 - joint) + 0.55 * joint
emit("tile", [2.4, 2.4], grey(l, per_cell(row, col, 22, -0.6, 0.6)), np.clip(edge / 2.5, 0, 1), 0.24 + 0.66 * joint + 0.05 * vein, 2.5,
     "lobby and hallway floors")

# --- carpet: office carpet squares, pile direction alternating ------------------------------------------------
row, col, edge = grid(256, 256)
w = white(23)
pile_a, pile_b = norm(blur(w, 0.8, 1.6)), norm(blur(w, 1.6, 0.8))
alt = ((row + col) % 2).astype(np.float32)
pile = pile_a * alt + pile_b * (1 - alt)
seam = (edge < 1.0).astype(np.float32)
l = (0.80 + 0.20 * pile) * (0.985 + 0.015 * fbm(3, 3, 37)) - 0.04 * seam   # no light/dark alternation: from afar it read as a checkerboard
emit("carpet", [2, 2], grey(l), pile, 1.0, 3.0, "office and meeting room floors")

# --- wood: planks with grain along their length ---------------------------------------------------------------
PL = 128
prow = yy // PL
shift = np.random.default_rng(24).integers(0, N, N // PL)
g0 = norm(blur(white(25), 0.9, 45.0))
grain = np.zeros((N, N), np.float32)
for r in range(N // PL):
    grain[r * PL:(r + 1) * PL] = np.roll(g0, (int(shift[r]), int(shift[r]) * 3), (0, 1))[r * PL:(r + 1) * PL]
grain = norm(grain)
tint = (0.82 + 0.18 * np.random.default_rng(26).random(N // PL).astype(np.float32))[prow]
warm = (np.random.default_rng(27).random(N // PL).astype(np.float32) * 2 - 1)[prow]
ly = yy % PL
seam = ((ly < 1.5) | (ly > PL - 2.5)).astype(np.float32)
ends = (np.abs(((xx + shift[prow]) % N) - N // 2) < 1.5).astype(np.float32)   # one butt joint per plank
gap = np.clip(seam + ends, 0, 1)
l = tint * (0.90 + 0.22 * (grain - 0.5))
l = l * (1 - gap) + 0.40 * gap
emit("wood", [1.2, 1.2], grey(l, warm * 1.5), 0.3 * grain - gap, 0.50 + 0.22 * grain + 0.25 * gap, 3.0, "benches, desks, doors, shelves")

# --- metal: brushed, streaks along one direction --------------------------------------------------------------
streak = norm(blur(white(28), 0.6, 60.0))
l = 0.92 + 0.10 * (streak - 0.5)
emit("metal", [1, 1], grey(l), streak, 0.36 + 0.14 * (streak - 0.5), 1.2, "railings, lamp posts, machines, frames")

# --- panel: facade cladding panels with recessed joints -------------------------------------------------------
row, col, edge = grid(512, 256)
joint = (edge < 2.0).astype(np.float32)
tint = per_cell(row, col, 29, 0.94, 1.0)
weather = norm(blur(white(30), 40.0, 1.5))
l = tint * (0.985 - 0.035 * weather)
l = l * (1 - joint) + 0.55 * joint
emit("panel", [2.4, 2.4], grey(l), np.clip(edge / 4.0, 0, 1), 0.55 + 0.35 * joint, 4.0, "building fronts, factory walls")

# --- foliage: leaf clusters, for hedges, bushes and tree crowns -----------------------------------------------
leaf = norm(0.6 * fbm(20, 3, 31) + 0.4 * fbm(56, 2, 32))
leaf = np.clip((leaf - 0.25) * 1.6, 0, 1)
patch = fbm(4, 3, 33)[..., None]
l = 0.45 + 0.55 * leaf
c = np.stack([l, l, l], -1) * ((1 - patch) * np.array([0.82, 1.0, 0.80]) + patch * np.array([1.0, 1.0, 0.78]))
emit("foliage", [1.5, 1.5], c, leaf, 0.82, 7.0, "hedges, bushes, tree crowns")

# --- bark: ridges running up the trunk ------------------------------------------------------------------------
ridge = norm(blur(white(34), 34.0, 1.6))
crack = np.clip((0.42 - ridge) * 4, 0, 1)
l = 0.62 + 0.38 * ridge - 0.25 * crack + 0.06 * (norm(blur(white(35), 0.7, 0.7)) - 0.5)
emit("bark", [1, 1], grey(l, fbm(6, 2, 36) * 2 - 1), ridge - crack, 0.95, 7.0, "tree trunks")

json.dump({"note": ("Detail pictures made by tools/surfaces.py; no third-party art. Multiply <id>_color with the surface's own base colour "
                    "and divide that base colour by mean_linear to keep its brightness. tile_m is the size in metres of one repeat. "
                    "Normal pictures use the ordinary OpenGL convention; load all three the default way (flipped), unlike the character pictures."),
           "surfaces": SURFACES}, open(f"{OUT}/surfaces.json", "w"), indent=1)
print(len(SURFACES), "surfaces")
