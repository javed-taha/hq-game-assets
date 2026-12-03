"""Build winter trees for a prairie city: bare elm, poplar and birch, and snow-laden spruce.

Nothing is downloaded. Every tree is grown by this script from a few numbers per species, and the pictures for
twigs, needles and snow are drawn by this script. Bark uses the photographed bark surfaces in surfaces/.

Writes into trees/:
  <id>/<id>_lod0.glb, _lod1.glb, _lod2.glb    near, middle and far versions (wrap each with tools/pack_png.py afterwards)
  twigs_color.webp            bare twigs growing upward from the bottom centre, with transparency
  spruce_fan_color.webp       one spruce branch seen from above, base at the bottom centre, with transparency
  spruce_side_color.webp      what hangs below a spruce branch seen from the side, branch along the top edge
  spruce_snow_color.webp      the snow lying on that spruce branch, with transparency
  <spruce>_far_snow_color.webp, <spruce>_far_color.webp   a whole spruce seen from the side, with and without snow, for the far version
  trees.json                  sizes, parts, materials, triangle counts

Every model: y is up, metres, the origin is where the trunk meets the ground.
Parts (nodes) in every file:  trunk  (material "bark"),  cards  (material "twigs", or "needles" and "needles_side" for spruce),
                              snow   (material "snow" or "needles_snow"): hide this part to get the tree without snow.
The models carry no pictures. The game gives each material its pictures, as listed in trees.json.

Usage: python3 tools/trees.py        (run from the top of the repository; needs numpy and Pillow)
"""
import os, json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = "trees"
os.makedirs(OUT, exist_ok=True)
UP = np.array([0.0, 1.0, 0.0])
unit = lambda v: v / (np.linalg.norm(v) + 1e-12)


# ------------------------------------------------------------------ pictures drawn by this script
def needles(d, rng, x0, y0, x1, y1, step, length, cols, both=True):
    """Short needle strokes along a twig from (x0, y0) to (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy)
    if L < 1: return
    ux, uy = dx / L, dy / L; n = max(1, int(L / step))
    for i in range(n + 1):
        t = i / n; px, py = x0 + dx * t, y0 + dy * t
        for side in ((1, -1) if both else (1,)):
            a = math.radians(rng.uniform(38, 72)) * side
            ca, sa = math.cos(a), math.sin(a)
            vx, vy = ux * ca - uy * sa, ux * sa + uy * ca
            ln = length * rng.uniform(0.7, 1.2)
            d.line([px, py, px + vx * ln, py + vy * ln], fill=cols[rng.integers(len(cols))], width=int(rng.integers(2, 4)))


def draw_spruce_fan(rng, W=1024, H=2048):
    im = Image.new("RGBA", (W, H), (30, 50, 38, 0)); d = ImageDraw.Draw(im)
    greens = [(26, 48, 36, 255), (32, 58, 42, 255), (38, 66, 50, 255), (30, 56, 48, 255), (44, 72, 54, 255), (24, 42, 34, 255)]
    brown = (58, 44, 34, 255); cx = W / 2
    axis = lambda t: (cx + 14 * math.sin(t * 3.0), H - 16 - t * (H - 60))
    segs = []
    for i in range(60):
        t0, t1 = i / 60, (i + 1) / 60
        segs.append((*axis(t0), *axis(t1)))
    k = 0; t = 0.05
    while t < 0.97:
        prof = (t ** 0.55 * (1 - t) ** 0.95) / 0.5                        # widest about a third of the way out, pointed at the tip
        Ls = (W * 0.47) * min(1.0, prof) * rng.uniform(0.85, 1.05)
        side = 1 if k % 2 == 0 else -1
        ang = math.radians(rng.uniform(48, 60))
        bx, by = axis(t); ex, ey = bx + side * math.sin(ang) * Ls, by - math.cos(ang) * Ls
        ex += rng.uniform(-8, 8); ey -= Ls * 0.10                          # tips sweep forward
        segs.append((bx, by, ex, ey))
        m = max(1, int(Ls / 70))                                           # twiglets on the side twig
        for j in range(1, m + 1):
            s = j / (m + 1); px, py = bx + (ex - bx) * s, by + (ey - by) * s
            for sd in (1, -1):
                a2 = math.atan2(ey - by, ex - bx) + sd * math.radians(rng.uniform(35, 55))
                l2 = Ls * 0.32 * (1 - s * 0.5) * rng.uniform(0.7, 1.1)
                segs.append((px, py, px + math.cos(a2) * l2, py + math.sin(a2) * l2))
        k += 1; t += rng.uniform(0.022, 0.034)
    for s in segs: needles(d, rng, *s, step=5, length=24, cols=greens)
    for s in segs: d.line(s, fill=brown, width=4)
    for s in segs: needles(d, rng, *s, step=9, length=17, cols=greens[2:])    # a lighter top layer
    return im.resize((W // 2, H // 2), Image.LANCZOS), segs


def draw_spruce_snow(rng, segs, W=1024, H=2048):
    """Snow lying on the fan: soft white along the twigs, thickest near the middle, needles left showing at the fringe."""
    a = Image.new("L", (W, H), 0); d = ImageDraw.Draw(a)
    for (x0, y0, x1, y1) in segs:
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 60: continue
        on_axis = abs(x0 - W / 2) < 30 and abs(x1 - W / 2) < 30
        n = int(L / (26 if on_axis else 44))
        for i in range(n):
            t = (i + rng.random()) / n * (0.95 if on_axis else 0.55)       # snow sits on the spine and the inner half of each side twig
            if not on_axis and rng.random() < 0.25: continue               # and leaves gaps
            px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            r = rng.uniform(15, 30) * (1.3 if on_axis else 1.0)
            d.ellipse([px - r, py - r * 0.8, px + r, py + r * 0.8], fill=255)
    a = a.filter(ImageFilter.GaussianBlur(8)).point(lambda v: 0 if v < 96 else min(255, int((v - 96) * 3.6)))
    shade = a.filter(ImageFilter.GaussianBlur(16))
    rgb = Image.merge("RGB", (shade.point(lambda v: 214 + v * 38 // 255), shade.point(lambda v: 224 + v * 30 // 255), shade.point(lambda v: 240 + v * 15 // 255)))
    im = rgb.convert("RGBA"); im.putalpha(a)
    return im.resize((W // 2, H // 2), Image.LANCZOS)


def draw_spruce_side(rng, W=2048, H=512):
    im = Image.new("RGBA", (W, H), (30, 50, 38, 0)); d = ImageDraw.Draw(im)
    greens = [(24, 44, 34, 255), (30, 54, 40, 255), (36, 62, 48, 255), (28, 52, 46, 255), (20, 38, 30, 255)]
    brown = (58, 44, 34, 255); segs = [(0, 26, W, 26)]
    x = 20
    while x < W - 20:
        t = x / W
        ln = (H - 70) * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 1.15)) ** 0.7) * rng.uniform(0.45, 1.0)
        ex = x + rng.uniform(10, 60); segs.append((x, 26, ex, 26 + ln))
        for j in range(int(ln / 60)):
            s = (j + 1) / (int(ln / 60) + 1); px, py = x + (ex - x) * s, 26 + ln * s
            sd = 1 if j % 2 else -1
            segs.append((px, py, px + sd * rng.uniform(25, 60), py + rng.uniform(30, 70)))
        x += rng.uniform(16, 34)
    for s in segs: needles(d, rng, *s, step=5, length=22, cols=greens)
    for s in segs[1:]: d.line(s, fill=brown, width=3)
    d.line(segs[0], fill=brown, width=7)
    return im.resize((W // 2, H // 2), Image.LANCZOS)


def draw_spruce_far(rng, P, W=768, H=1536):
    """A whole spruce seen from the side, for the far version: drooping tiers of needles with snow lying on them."""
    im = Image.new("RGBA", (W, H), (30, 50, 38, 0)); d = ImageDraw.Draw(im)
    greens = [(22, 42, 32, 255), (28, 52, 38, 255), (34, 60, 46, 255), (26, 48, 44, 255), (40, 68, 52, 255)]
    brown = (60, 46, 36, 255); cx = W / 2
    half_m = P["reach"] * 1.12; sx = (W / 2 - 8) / half_m; sy = (H - 16) / P["height"]       # pixels per metre, across and up
    ground = H - 8; Y = lambda m: ground - m * sy
    d.line([cx, ground, cx, Y(P["height"] - 0.4)], fill=brown, width=int(max(4, P["radius"] * 2 * sx)))
    snow = Image.new("L", (W, H), 0); sd = ImageDraw.Draw(snow)
    h = P["clear"]
    while h < P["height"] - 0.3:
        t = (h - P["clear"]) / (P["height"] - P["clear"]); L = P["reach"] * ((1 - t) ** 0.85) + 0.22
        for side in (1, -1):
            for depth in (1.0, 0.72, 0.45):                                # branches pointing more toward or away from the eye look shorter
                Lk = L * depth * rng.uniform(0.9, 1.08); y0 = Y(h + rng.uniform(-0.1, 0.1))
                pitch = math.tan(math.radians(18 * t - 14 * (1 - t))); droop = 0.30 * (1 - t) + 0.05
                pts = []
                for i in range(9):
                    s_ = i / 8; pts.append((cx + side * Lk * s_ * sx, y0 - Lk * (pitch * s_ - droop * 1.6 * s_ * s_ + droop * 0.75 * s_ ** 3) * sy))
                for i in range(8):
                    needles(d, rng, *pts[i], *pts[i + 1], step=4, length=20, cols=greens)
                    x0_, y0_ = pts[i]; hang = Lk * 0.30 * sy * math.sin(math.pi * (i + 0.5) / 8) ** 0.7 * rng.uniform(0.5, 1.0)
                    needles(d, rng, x0_, y0_, x0_ + side * 6, y0_ + hang, step=4, length=18, cols=greens)   # what hangs below
                    if depth > 0.5 and 0.15 < i / 8 < 0.9 and rng.random() < 0.45:
                        r = rng.uniform(7, 15); sd.ellipse([x0_ - r * 1.5, y0_ - r - 5, x0_ + r * 1.5, y0_ + r * 0.4 - 5], fill=255)
        h += P["whorl"] * (1 - 0.35 * t) * rng.uniform(0.9, 1.1)
    top = Y(P["height"]); needles(d, rng, cx, Y(P["height"] - 1.0), cx, top, step=4, length=16, cols=greens)
    snow = snow.filter(ImageFilter.GaussianBlur(4)).point(lambda v: 0 if v < 90 else min(255, int((v - 90) * 3.4)))
    white = Image.new("RGBA", (W, H), (236, 241, 250, 255)); white.putalpha(snow)
    plain = im.copy(); im.alpha_composite(white)
    return im.resize((W // 2, H // 2), Image.LANCZOS), plain.resize((W // 2, H // 2), Image.LANCZOS)


def draw_twigs(rng, W=1024, H=1024):
    im = Image.new("RGBA", (W, H), (62, 54, 48, 0)); d = ImageDraw.Draw(im)
    cols = [(52, 44, 38, 255), (66, 57, 50, 255), (44, 38, 34, 255), (78, 68, 60, 255)]
    def go(x, y, a, L, w, depth):
        n = 4; px, py = x, y
        for i in range(n):
            a += rng.uniform(-0.16, 0.16)
            qx, qy = px + math.sin(a) * L / n, py - math.cos(a) * L / n
            d.line([px, py, qx, qy], fill=cols[rng.integers(len(cols))], width=max(1, int(round(w))))
            if depth > 0 and i >= 1:
                for sd in (1, -1):
                    if rng.random() < 0.72:
                        go(qx, qy, a + sd * rng.uniform(0.35, 0.8), L * rng.uniform(0.5, 0.72), w * 0.62, depth - 1)
            px, py = qx, qy
        if depth == 0:
            d.ellipse([px - 2, py - 3, px + 2, py + 3], fill=cols[0])       # a bud
    for b in range(3):
        go(W / 2 + (b - 1) * 26, H - 6, (b - 1) * 0.26 + rng.uniform(-0.08, 0.08), H * rng.uniform(0.42, 0.52), 7, 4)
    return im.resize((W // 2, H // 2), Image.LANCZOS)


# ------------------------------------------------------------------ meshes
class Part:
    def __init__(self, name, material):
        self.name, self.material = name, material
        self.pos, self.nrm, self.uv, self.idx = [], [], [], []

    def quad(self, a, b, c, d, n, uva, uvb, uvc, uvd):
        i = len(self.pos); self.pos += [a, b, c, d]; self.nrm += [n, n, n, n]; self.uv += [uva, uvb, uvc, uvd]
        self.idx += [i, i + 1, i + 2, i + 1, i + 3, i + 2]

    def tris(self): return len(self.idx) // 3


def frame(t):
    a = np.cross(t, UP)
    if np.linalg.norm(a) < 1e-4: a = np.array([1.0, 0, 0])
    a = unit(a); b = unit(np.cross(t, a)); return a, b


def tube(part, pts, rad, sides, tile=1.0, v0=0.0):
    """A tapered tube along a path, with a seam so the bark picture wraps."""
    base = len(part.pos); n = len(pts); v = v0
    U = max(1, round(2 * math.pi * rad[0] / tile))
    for i in range(n):
        t = unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]); a, b = frame(t)
        if i: v += np.linalg.norm(pts[i] - pts[i - 1]) / tile
        for k in range(sides + 1):
            ang = 2 * math.pi * k / sides; rdir = a * math.cos(ang) + b * math.sin(ang)
            part.pos.append(pts[i] + rdir * rad[i]); part.nrm.append(rdir); part.uv.append((U * k / sides, v))
    for i in range(n - 1):
        for k in range(sides):
            p = base + i * (sides + 1) + k; q = p + sides + 1
            part.idx += [p, q, p + 1, p + 1, q, q + 1]


def snow_strip(part, pts, rad, lift=0.012):
    """Snow lying along the top of a limb: a low arch over the upper third, only where the limb leans enough to hold it."""
    for i in range(len(pts) - 1):
        t = unit(pts[i + 1] - pts[i])
        if abs(t[1]) > 0.80 or rad[i] < 0.018: continue
        side = unit(np.cross(t, UP)); top = unit(np.cross(side, t))
        prev = None
        for j, (p, r) in enumerate(((pts[i], rad[i]), (pts[i + 1], rad[i + 1]))):
            ring = []
            for ang in (-58, -20, 20, 58):
                rdir = top * math.cos(math.radians(ang)) + side * math.sin(math.radians(ang))
                h = lift + r * 0.55 * math.cos(math.radians(ang)) ** 2          # heaped in the middle
                ring.append((p + rdir * (r + h), unit(rdir + top)))
            if prev:
                for k in range(3):
                    part.quad(prev[k][0], prev[k + 1][0], ring[k][0], ring[k + 1][0], prev[k][1], (k / 3, 0), ((k + 1) / 3, 0), (k / 3, 1), ((k + 1) / 3, 1))
            prev = ring


def card(part, base, along, length, width, normal, soft_up=0.6, uv=(0, 1, 1, 0)):
    """One flat card. The picture's bottom edge is at the base and its top edge at the tip."""
    s = unit(np.cross(along, normal)); n = unit(normal * (1 - soft_up) + UP * soft_up)
    a, b = base - s * width / 2, base + s * width / 2; c, d = a + along * length, b + along * length
    u0, v0, u1, v1 = uv
    part.quad(a, b, c, d, n, (u0, v0), (u1, v0), (u0, v1), (u1, v1))


def rotate_from(d, ang, az):
    """A direction that leaves d at angle ang, at azimuth az around d."""
    a, b = frame(d); return unit(d * math.cos(ang) + (a * math.cos(az) + b * math.sin(az)) * math.sin(ang))


def grow(T, p, d, L, r, level, P, rng):
    nseg = P["segs"][level]; pts, rad = [p.copy()], [r]; cur, dd = p.copy(), d.copy()
    for i in range(nseg):
        dd = unit(dd + rng.normal(0, P["wobble"][level], 3) + UP * P["lift"][level])
        cur = cur + dd * (L / nseg); t = (i + 1) / nseg
        pts.append(cur.copy()); rad.append(r * (1 - t * (1 - P["taper"][level])))
    T["limbs"].append((pts, rad, level))
    if level == P["levels"]:
        T["tips"].append((pts[-1], unit(pts[-1] - pts[-2]), L))
        if nseg > 1: T["tips"].append((pts[nseg // 2], unit(pts[-1] - pts[0]), L * 0.8))
        return
    n = P["children"][level]
    for k in range(n):
        t = P["start"][level] + (1 - P["start"][level]) * (k + rng.random()) / n
        f = t * nseg; i = min(int(f), nseg - 1); w = f - i
        pos = pts[i] * (1 - w) + pts[i + 1] * w; rr = rad[i] * (1 - w) + rad[i + 1] * w
        pd = unit(pts[i + 1] - pts[i])
        cd = rotate_from(pd, math.radians(P["angle"][level] + rng.normal(0, P["angle_j"][level])), k * 2.39996 + rng.normal(0, 0.35))
        cl = L * P["ratio"][level] * (1 - P["shorten"][level] * t) * rng.uniform(0.82, 1.15)
        cr = min(rr * 0.85, max(0.008, rr * P["rratio"][level]))
        grow(T, pos, cd, cl, cr, level + 1, P, rng)
    if P.get("leader"):                                                    # the trunk itself ends in twigs
        T["tips"].append((pts[-1], unit(pts[-1] - pts[-2]), L * 0.12))


def build_broadleaf(P, seed, lod):
    rng = np.random.default_rng(seed)                                      # the same seed gives the same tree at every level of detail
    T = {"limbs": [], "tips": []}
    grow(T, np.zeros(3), unit(np.array([rng.normal(0, 0.02), 1, rng.normal(0, 0.02)])), P["trunk"], P["radius"], 0, P, rng)
    trunk, cards, snow = Part("trunk", "bark"), Part("cards", "twigs"), Part("snow", "snow")
    sides = {0: [10, 8, 6, 5, 4], 1: [7, 6, 4, 3, 3], 2: [5, 4, 3, 3, 3]}[lod]
    keep_level = {0: 9, 1: 9, 2: 2}[lod]
    for pts, rad, level in T["limbs"]:
        if level > keep_level: continue
        if lod == 2 and len(pts) > 3: pts, rad = pts[::2] + ([pts[-1]] if (len(pts) - 1) % 2 else []), rad[::2] + ([rad[-1]] if (len(rad) - 1) % 2 else [])
        pts2, rad2 = list(pts), list(rad)
        if level == 0:                                                     # a flare where the trunk meets the ground
            pts2 = [pts[0], pts[0] + (pts[1] - pts[0]) * 0.12] + pts2[1:]; rad2 = [rad[0] * 1.45, rad[0] * 1.08] + rad2[1:]
        tube(trunk, pts2, rad2, sides[min(level, 4)], tile=1.0)
        if lod < 2 and level >= 1: snow_strip(snow, pts, rad)
    crng = np.random.default_rng(seed + 7)
    every = {0: 1, 1: 2, 2: 4}[lod]; grow_by = {0: 1.0, 1: 1.35, 2: 1.9}[lod]
    for i, (pos, d, L) in enumerate(T["tips"]):
        if i % every: continue
        d = unit(d + UP * P["twig_lift"] + crng.normal(0, 0.15, 3))
        size = P["twig"] * crng.uniform(0.8, 1.25) * grow_by
        a, b = frame(d); az = crng.uniform(0, math.pi); n1 = a * math.cos(az) + b * math.sin(az)
        card(cards, pos - d * size * 0.08, d, size, size, n1, soft_up=0.35)
        if lod == 0: card(cards, pos - d * size * 0.08, d, size, size, unit(np.cross(d, n1)), soft_up=0.35)
    return [trunk, cards, snow], T


def build_spruce_far(P):
    far = Part("cards", "needles_far"); H = P["height"]; half = P["reach"] * 1.12
    for az in (0.4, 0.4 + math.pi / 2):
        s_ = np.array([math.cos(az), 0, math.sin(az)]); n = np.array([-math.sin(az), 0, math.cos(az)])
        a_, b_ = -s_ * half, s_ * half
        far.quad(a_, b_, a_ + UP * H, b_ + UP * H, unit(n * 0.5 + UP * 0.5), (0, 1), (1, 1), (0, 0), (1, 0))
    return [far]


def build_spruce(P, seed, lod):
    if lod == 2: return build_spruce_far(P)
    rng = np.random.default_rng(seed)
    H, R = P["height"], P["radius"]; h0 = P["clear"]
    trunk = Part("trunk", "bark"); fans = Part("cards", "needles"); side = Part("cards_side", "needles_side"); snow = Part("snow", "needles_snow")
    n = 12 if lod == 0 else 6 if lod == 1 else 3
    pts = [np.array([rng.normal(0, 0.01) * i, H * i / n, rng.normal(0, 0.01) * i]) for i in range(n + 1)]
    rad = [R * (1 - 0.97 * i / n) for i in range(n + 1)]
    pts = [pts[0], pts[0] + (pts[1] - pts[0]) * 0.1] + pts[1:]; rad = [R * 1.4, R * 1.05] + rad[1:]
    tube(trunk, pts, rad, {0: 10, 1: 6, 2: 4}[lod], tile=1.0)
    gap = P["whorl"] * {0: 1.0, 1: 1.5, 2: 2.6}[lod]; per = {0: P["per"], 1: max(4, P["per"] - 1), 2: 4}[lod]; wide = {0: 0.62, 1: 0.78, 2: 1.05}[lod]
    h = h0; w = 0
    while h < H - 0.25:
        t = (h - h0) / (H - h0)                                            # 0 at the lowest branches, 1 at the tip
        L = P["reach"] * ((1 - t) ** 0.85) * rng.uniform(0.9, 1.08) + 0.22
        pitch0 = math.radians(18 * t - 14 * (1 - t))                       # low branches leave pointing down, top ones up
        droop = 0.30 * (1 - t) + 0.05
        for k in range(per):
            az = (k + rng.uniform(-0.2, 0.2)) * 2 * math.pi / per + w * 0.9
            out = np.array([math.cos(az), 0, math.sin(az)]); sd = np.array([-math.sin(az), 0, math.cos(az)])
            Lk = L * rng.uniform(0.88, 1.1); base = np.array([0, h + rng.uniform(-0.08, 0.08), 0]) + out * R * (1 - t) * 0.6
            def P_at(s): return base + out * (Lk * s) + UP * (Lk * (math.tan(pitch0) * s - droop * 1.6 * s * s + droop * 0.75 * s ** 3))
            nseg = 3 if lod == 0 else 2 if lod == 1 else 1
            wk = Lk * wide
            for part, lift, pic in ((fans, 0.0, None), (snow, 0.03, None)):
                if part is snow and (lod == 2 or t > 0.93): continue
                for j in range(nseg):
                    s0, s1 = j / nseg, (j + 1) / nseg; p0, p1 = P_at(s0) + UP * lift, P_at(s1) + UP * lift
                    al = unit(p1 - p0); nn = unit(np.cross(sd, al)); nn = nn if nn[1] > 0 else -nn
                    nrm = unit(nn * 0.55 + UP * 0.25 + out * 0.35)
                    a, b, c, d = p0 - sd * wk / 2, p0 + sd * wk / 2, p1 - sd * wk / 2, p1 + sd * wk / 2
                    part.quad(a, b, c, d, nrm, (0, 1 - s0), (1, 1 - s0), (0, 1 - s1), (1, 1 - s1))
            if lod < 2 and t < 0.9:                                        # what hangs below the branch, seen from the side
                p0, p1 = P_at(0.08), P_at(0.98); drop = Lk * 0.34
                nrm = unit(sd * (1 if k % 2 else -1) * 0.5 + out * 0.5 + UP * 0.3)
                side.quad(p0, p1, p0 - UP * drop, p1 - UP * drop, nrm, (0, 0), (1, 0), (0, 1), (1, 1))
        if lod == 0 and 0.04 < t < 0.9:                                    # short inner fans between the whorls hide the trunk
            for k in range(per - 2):
                az = (k + 0.5 + rng.uniform(-0.25, 0.25)) * 2 * math.pi / (per - 2) + w * 0.9
                out = np.array([math.cos(az), 0, math.sin(az)]); sd = np.array([-math.sin(az), 0, math.cos(az)])
                Lk = L * rng.uniform(0.45, 0.62); b0 = np.array([0, h + gap * 0.5 + rng.uniform(-0.06, 0.06), 0])
                p0, p1 = b0, b0 + out * Lk + UP * (Lk * (math.tan(pitch0) - droop * 0.9))
                al = unit(p1 - p0); nn = unit(np.cross(sd, al)); nn = nn if nn[1] > 0 else -nn
                wk = Lk * 0.7
                fans.quad(p0 - sd * wk / 2, p0 + sd * wk / 2, p1 - sd * wk / 2, p1 + sd * wk / 2, unit(nn * 0.55 + UP * 0.25 + out * 0.35), (0, 1), (1, 1), (0, 0), (1, 0))
        h += gap * (1 - 0.35 * t) * rng.uniform(0.9, 1.1); w += 1
    top = np.array([0, H - 0.9, 0])                                        # the leader: two crossed cards so the tip is never bare
    for az in (0.3, 0.3 + math.pi / 2):
        nn = np.array([math.cos(az), 0, math.sin(az)])
        card(fans, top, UP, 1.0, 0.55, nn, soft_up=0.2)
    return [trunk, fans, side, snow]


# ------------------------------------------------------------------ files
def write_glb(path, name, parts, materials):
    parts = [p for p in parts if p.idx]
    binb = bytearray(); views, accs, meshes, nodes = [], [], [], []
    mats = sorted({p.material for p in parts})
    def view(data, target):
        while len(binb) % 4: binb.append(0)
        views.append({"buffer": 0, "byteOffset": len(binb), "byteLength": len(data), "target": target}); binb.extend(data); return len(views) - 1
    def acc(arr, typ, comp, target):
        a = {"bufferView": view(arr.tobytes(), target), "componentType": comp, "count": len(arr), "type": typ}
        if typ == "VEC3" and comp == 5126: a["min"] = [float(x) for x in arr.min(0)]; a["max"] = [float(x) for x in arr.max(0)]
        accs.append(a); return len(accs) - 1
    for p in parts:
        pos = np.asarray(p.pos, np.float32); nrm = np.asarray(p.nrm, np.float32); uv = np.asarray(p.uv, np.float32)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        idx = np.asarray(p.idx, np.uint32 if len(pos) > 65535 else np.uint16)
        prim = {"attributes": {"POSITION": acc(pos, "VEC3", 5126, 34962), "NORMAL": acc(nrm, "VEC3", 5126, 34962), "TEXCOORD_0": acc(uv, "VEC2", 5126, 34962)},
                "indices": acc(idx, "SCALAR", 5125 if idx.dtype == np.uint32 else 5123, 34963), "material": mats.index(p.material)}
        meshes.append({"name": p.name + "_mesh", "primitives": [prim]}); nodes.append({"name": p.name, "mesh": len(meshes) - 1})
    nodes.append({"name": name, "children": list(range(len(nodes)))})
    gl_mats = []
    for m in mats:
        g = {"name": m, "pbrMetallicRoughness": {"baseColorFactor": materials[m]["factor"], "metallicFactor": 0, "roughnessFactor": materials[m]["rough"]}}
        if materials[m].get("cut"): g["alphaMode"] = "MASK"; g["alphaCutoff"] = materials[m]["cut"]; g["doubleSided"] = True
        gl_mats.append(g)
    while len(binb) % 4: binb.append(0)
    doc = {"asset": {"version": "2.0", "generator": "hq-game-assets tools/trees.py"}, "scene": 0, "scenes": [{"nodes": [len(nodes) - 1]}], "nodes": nodes,
           "meshes": meshes, "materials": gl_mats, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(binb)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    while len(js) % 4: js += b" "
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binb)))
        f.write(struct.pack("<I4s", len(js), b"JSON")); f.write(js)
        f.write(struct.pack("<I4s", len(binb), b"BIN\0")); f.write(binb)
    return {p.name: p.tris() for p in parts}


def bounds(parts):
    pos = np.concatenate([np.asarray(p.pos) for p in parts if p.pos])
    return pos.min(0), pos.max(0)


BROAD = {
    # American elm: a clear trunk, then a few great limbs rising and arching out into a vase. The boulevard tree of Edmonton.
    "elm":    dict(trunk=4.2, radius=0.30, levels=3, segs=[4, 6, 5, 4], wobble=[0.03, 0.10, 0.14, 0.18], lift=[0.0, 0.10, 0.02, -0.10],
                   taper=[0.78, 0.45, 0.40, 0.35], children=[5, 5, 4, 0], start=[0.86, 0.30, 0.25, 0], angle=[30, 34, 42, 0], angle_j=[5, 8, 10, 0],
                   ratio=[1.55, 0.52, 0.55, 0], shorten=[0.0, 0.35, 0.3, 0], rratio=[0.60, 0.55, 0.50, 0], twig=2.3, twig_lift=-0.25, bark="bark_furrowed", bark_base="#5b5148"),
    # Balsam poplar / aspen: one straight trunk to the top, short rising branches, a narrow crown, pale smooth bark.
    "poplar": dict(trunk=13.5, radius=0.21, levels=2, segs=[10, 4, 3], wobble=[0.012, 0.10, 0.16], lift=[0.0, 0.16, 0.10],
                   taper=[0.12, 0.40, 0.35], children=[22, 3, 0], start=[0.30, 0.35, 0], angle=[52, 40, 0], angle_j=[8, 10, 0],
                   ratio=[0.24, 0.50, 0], shorten=[0.55, 0.3, 0], rratio=[0.34, 0.50, 0], twig=1.7, twig_lift=0.25, leader=True, bark="bark_smooth", bark_base="#b9b7a6"),
    # Paper birch: slender white trunk, fine branches whose ends hang.
    "birch":  dict(trunk=9.5, radius=0.13, levels=2, segs=[9, 5, 4], wobble=[0.03, 0.12, 0.16], lift=[0.0, 0.06, -0.16],
                   taper=[0.14, 0.40, 0.35], children=[16, 4, 0], start=[0.32, 0.30, 0], angle=[46, 44, 0], angle_j=[8, 12, 0],
                   ratio=[0.30, 0.55, 0], shorten=[0.45, 0.3, 0], rratio=[0.36, 0.50, 0], twig=1.8, twig_lift=-0.55, leader=True, bark="bark_smooth", bark_base="#dedbd0"),
}
SPRUCE = {
    "spruce_tall":  dict(height=13.0, radius=0.19, clear=1.0, reach=3.0, whorl=0.46, per=7),
    "spruce_young": dict(height=6.0,  radius=0.10, clear=0.35, reach=1.8, whorl=0.38, per=7),
}

if __name__ == "__main__":
    prng = np.random.default_rng(11)
    fan, segs = draw_spruce_fan(prng); fan.save(f"{OUT}/spruce_fan_color.webp", "WEBP", quality=88, method=6, exact=True)
    draw_spruce_snow(prng, segs).save(f"{OUT}/spruce_snow_color.webp", "WEBP", quality=88, method=6, exact=True)
    draw_spruce_side(prng).save(f"{OUT}/spruce_side_color.webp", "WEBP", quality=88, method=6, exact=True)
    draw_twigs(prng).save(f"{OUT}/twigs_color.webp", "WEBP", quality=88, method=6, exact=True)
    for tid, P in SPRUCE.items():
        with_snow, plain = draw_spruce_far(prng, P)
        with_snow.save(f"{OUT}/{tid}_far_snow_color.webp", "WEBP", quality=88, method=6, exact=True)
        plain.save(f"{OUT}/{tid}_far_color.webp", "WEBP", quality=88, method=6, exact=True)

    entries = []
    def add(tid, species, variant, lods, mats, extra):
        os.makedirs(f"{OUT}/{tid}", exist_ok=True); files = []
        for lod, parts in enumerate(lods):
            counts = write_glb(f"{OUT}/{tid}/{tid}_lod{lod}.glb", tid, parts, mats)
            files.append({"lod": lod, "glb_png": f"{OUT}/{tid}/{tid}_lod{lod}.glb.png", "triangles": sum(counts.values()), "triangles_by_part": counts})
        lo, hi = bounds(lods[0])
        entries.append({"id": tid, "species": species, "variant": variant, "height_m": round(float(hi[1]), 2),
                        "spread_m": round(float(max(hi[0] - lo[0], hi[2] - lo[2])), 2), "lods": files, **extra})
        print(tid, entries[-1]["height_m"], entries[-1]["spread_m"], [f["triangles"] for f in files])

    for sp, P in BROAD.items():
        for variant, seed in (("a", 3), ("b", 8)):
            lods = [build_broadleaf(P, seed + hash(sp) % 1 + {"elm": 100, "poplar": 200, "birch": 300}[sp], l)[0] for l in range(3)]
            mats = {"bark": {"factor": [1, 1, 1, 1], "rough": 0.95}, "twigs": {"factor": [1, 1, 1, 1], "rough": 0.9, "cut": 0.4}, "snow": {"factor": [0.93, 0.95, 0.98, 1], "rough": 0.85}}
            add(f"{sp}_{variant}", sp, variant, lods, mats, {
                "collider": {"shape": "cylinder", "radius_m": round(P["radius"] * 1.15, 3), "height_m": round(min(P["trunk"], 4.0), 2)},
                "materials": {"bark": {"surface": P["bark"], "base_srgb": P["bark_base"], "tile_m": 1.0},
                              "twigs": {"color": f"{OUT}/twigs_color.webp", "alpha_cutoff": 0.4, "double_sided": True, "tint_srgb": "#ffffff", "frost_tint_srgb": "#e6ebf0"},
                              "snow": {"surface": "snow", "base_srgb": "#eef2f7"}}})
    for tid, P in SPRUCE.items():
        for variant, seed in (("a", 21), ("b", 34)):
            lods = [build_spruce(P, seed, l) for l in range(3)]
            mats = {"bark": {"factor": [1, 1, 1, 1], "rough": 0.95}, "needles": {"factor": [1, 1, 1, 1], "rough": 0.8, "cut": 0.45},
                    "needles_side": {"factor": [1, 1, 1, 1], "rough": 0.8, "cut": 0.45}, "needles_snow": {"factor": [1, 1, 1, 1], "rough": 0.85, "cut": 0.5},
                    "needles_far": {"factor": [1, 1, 1, 1], "rough": 0.85, "cut": 0.4}}
            add(f"{tid}_{variant}", "spruce", variant, lods, mats, {
                "collider": {"shape": "cylinder", "radius_m": round(P["radius"] * 1.2, 3), "height_m": 3.0},
                "materials": {"bark": {"surface": "bark_pine", "base_srgb": "#4e4239", "tile_m": 1.0},
                              "needles": {"color": f"{OUT}/spruce_fan_color.webp", "alpha_cutoff": 0.45, "double_sided": True},
                              "needles_side": {"color": f"{OUT}/spruce_side_color.webp", "alpha_cutoff": 0.45, "double_sided": True},
                              "needles_snow": {"color": f"{OUT}/spruce_snow_color.webp", "alpha_cutoff": 0.5, "double_sided": True},
                              "needles_far": {"color": f"{OUT}/{tid}_far_snow_color.webp", "color_without_snow": f"{OUT}/{tid}_far_color.webp", "alpha_cutoff": 0.4, "double_sided": True,
                                              "note": "used only by lod2, which is two crossed cards showing the whole tree; it has no separate snow part, so swap the picture instead"}}})
    json.dump({"note": ("Winter trees grown by tools/trees.py. Every model: y up, metres, origin where the trunk meets the ground. Parts: trunk, cards "
                        "(and cards_side on spruce), snow. Hide the snow part for a tree without snow. The models hold no pictures: give each material the "
                        "pictures listed under materials. 'surface' names a surface in this branch's surfaces list (use it with base_srgb as the base colour). "
                        "Card materials are cut-outs: draw both sides, use the alpha cut-off given, and switch on alpha-to-coverage if the renderer has "
                        "multisampling, so thin twigs do not shimmer. Use lod0 within about 25 m, lod1 to about 70 m, lod2 beyond. Each tree is one model, "
                        "so many copies can be drawn as instances; turn and scale copies a little so no two look alike."),
               "trees": entries}, open(f"{OUT}/trees.json", "w"), indent=1)
