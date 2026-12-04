"""A full-face race helmet for the motorcycle rider, made by script (Blender used as a Python library).

An original design in the style of current track helmets: a long teardrop shell, a pointed chin bar, a wide dark
visor, brow, chin and crown vents, a centre fin, a two-part rear spoiler with end plates, side fins and rear strakes.
No maker's shapes, names, logos or graphics are copied.

Usage (from the top of the repository):
    python tools/helmet.py look [views]   -> work/look/helmet_race_<view>.jpg
    python tools/helmet.py package        -> work/dist/helmet_race/ (two levels, facts.json)
Helmet space: x = the wearer's left, y = up, z = forward (the face), metres. The origin is the middle of the head,
between the ear openings."""
import sys, os, math, json
import numpy as np
from core import *
from finish import *
from mathutils import Vector, Matrix

MATS["visor"] = ((0.012, 0.016, 0.024), 0.06, 0.9, {"coat": 1.0})
R = math.radians
UPV = np.array([0.0, 1.0, 0.0])
Y0, YT = -0.125, 0.156
W = Curve([(-0.125, 0.094), (-0.09, 0.112), (-0.04, 0.126), (0.01, 0.130), (0.06, 0.127), (0.10, 0.113), (0.13, 0.085), (0.148, 0.048), (0.156, 0.0)])
ZF = Curve([(-0.125, 0.138), (-0.10, 0.160), (-0.065, 0.172), (-0.03, 0.168), (0.0, 0.158), (0.04, 0.150), (0.08, 0.136), (0.115, 0.108), (0.14, 0.066), (0.156, 0.0)])
ZB = Curve([(-0.125, 0.108), (-0.09, 0.140), (-0.04, 0.170), (0.01, 0.186), (0.05, 0.188), (0.09, 0.170), (0.125, 0.124), (0.146, 0.068), (0.156, 0.0)])
NE = Curve([(-0.125, 2.6), (-0.05, 2.45), (0.03, 2.25), (0.10, 2.1), (0.156, 2.0)])
U, UP, YP, GAP = R(97.5), R(105.0), 0.036, 0.007


def spow(v, e):
    return math.copysign(abs(v) ** e, v)


def S(u, y):
    """A point of the shell: u = angle round the head (0 = front, positive to the wearer's left), y = height."""
    y = min(max(y, Y0 - 0.02), YT)
    c, s = math.cos(u), math.sin(u); e = 2.0 / NE(y)
    x = W(y) * spow(s, e)
    z = (ZF(y) if c >= 0 else ZB(y)) * spow(c, e)
    a = abs(math.atan2(math.sin(u), math.cos(u)))
    if y < -0.02 and a < R(40):                                 # the chin bar comes to a point
        k = 1 - a / R(40); z += 0.009 * k * k * min(1.0, (-0.02 - y) / 0.05)
    if c < 0 and 0.0 < y < 0.12:                                # the tail is drawn out behind the crown
        k = (-c) ** 3 * math.sin(math.pi * (y - 0.0) / 0.12); z -= 0.010 * k
    return np.array([x, y, z])


def NRM(u, y, h=2e-3):
    y = min(max(y, Y0 + h), YT - 0.004)
    du = S(u + h, y) - S(u - h, y); dy = S(u, y + h) - S(u, y - h)
    n = np.cross(dy, du); l = np.linalg.norm(n)
    if l < 1e-12:
        return UPV.copy()
    n /= l; p = S(u, y)
    return n if n[0] * p[0] + n[2] * p[2] + 0.02 * n[1] >= 0 else -n


def wrap(u):
    return math.atan2(math.sin(u), math.cos(u))


def belt(a):
    return YP + 0.030 * ((a - UP) / (math.pi - UP)) ** 1.25


def ylo(u):
    a = abs(wrap(u))
    if a <= U: return -0.020 + 0.038 * (a / U) ** 2.4
    if a <= UP: return 0.018 + (YP - 0.018) * (a - U) / (UP - U)
    return belt(a)


def yhi(u):
    a = abs(wrap(u))
    if a <= U: return 0.076 - 0.022 * (a / U) ** 2
    if a <= UP: return 0.054 + (YP - 0.054) * (a - U) / (UP - U)
    return belt(a)


def gap(u):
    a = abs(wrap(u))
    return GAP if a <= U else (GAP * (1 - (a - U) / (UP - U)) if a < UP else 0.0)


def yrim(u):
    return -0.125 + 0.012 * (1 - math.cos(u)) / 2


def multi(name, verts, faces, mats, smooth=True, angle=38):
    """A mesh with one material name per face."""
    me = bpy.data.meshes.new(name); me.from_pydata([B(v) for v in verts], [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    order = []
    for m in mats:
        if m not in order: order.append(m)
    for m in order: me.materials.append(mat(m))
    me.polygons.foreach_set("material_index", [order.index(m) for m in mats]); me.update()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    if smooth: sharpen(ob, angle)
    return ob


def outward(ob):
    """Turn every face of a closed or open part so it faces away from the helmet's middle line (good enough for thin add-ons)."""
    return ob


def build_shell(NA, NB, NP, NBand, NV, NUp, rim_rows=2):
    us = [-math.pi + 2 * math.pi * i / NA for i in range(NA)]
    rings = []                                                  # per column: list of y
    for u in us:
        yr = yrim(u); g = gap(u); lo, hi = ylo(u), yhi(u)
        ys = [yr + 0.006 * k for k in range(rim_rows + 1)]
        a = abs(wrap(u)); ya, top = ys[-1], lo - g
        fb = 0.62 * min(1.0, max(0.0, (a - R(35)) / R(100))) ** 0.7       # the dark wedge rises towards the back
        yd = ya + fb * (top - ya)
        ybnd = top - 0.022 * min(1.0, max(0.0, (a - R(45)) / R(30)))      # the accent band grows in from the cheek
        ybnd = max(ybnd, yd)
        ys += list(np.linspace(ya, yd, NB + 1)[1:]) + list(np.linspace(yd, ybnd, NP + 1)[1:]) + list(np.linspace(ybnd, top, NBand + 1)[1:])
        ys += [lo]
        ys += list(np.linspace(lo, hi, NV + 1)[1:])
        ys += [hi + g]
        y0 = hi + g
        ys += [y0 + (YT - y0) * math.sin(0.5 * math.pi * k / NUp) for k in range(1, NUp)]
        rings.append(ys)
    NR = len(rings[0])
    verts = [tuple(S(us[i], rings[i][r])) for i in range(NA) for r in range(NR)]
    verts.append((0.0, YT, 0.0)); pole = len(verts) - 1
    NLr = NB + NP + NBand
    r_low0, r_gl, r_v0, r_v1, r_gt = rim_rows, rim_rows + NLr, rim_rows + NLr + 1, rim_rows + NLr + 1 + NV, rim_rows + NLr + 1 + NV
    faces, mats = [], []
    for i in range(NA):
        j = (i + 1) % NA; uc = wrap(us[i] + math.pi / NA); a = abs(uc); af = a if a < math.pi / 2 else math.pi - a
        for r in range(NR - 1):
            h = max(abs(rings[i][r + 1] - rings[i][r]), abs(rings[j][r + 1] - rings[j][r]))
            if h < 2e-4: continue
            if r < rim_rows: m = "pal_black_plastic"
            elif r < r_gl:
                k = r - rim_rows
                m = "pal_panel" if k < NB else ("paint1" if k < NB + NP else "paint2")
            elif r == r_gl: m = "pal_black_plastic"
            elif r < r_v1:
                if a < U: continue                               # under the visor: left open
                m = "pal_black_plastic"
            elif r == r_gt: m = "pal_black_plastic"
            else: m = "paint2" if R(11.25) <= af < R(18.75) else "paint1"
            faces.append((i * NR + r, j * NR + r, j * NR + r + 1, i * NR + r + 1)); mats.append(m)
        af_m = "paint2" if R(11.25) <= af < R(18.75) else "paint1"
        faces.append((i * NR + NR - 1, j * NR + NR - 1, pole)); mats.append(af_m)
    shell = multi("shell", verts, faces, mats, angle=50)
    # the padded edge inside the opening
    v2, f2 = [], []
    for i, u in enumerate(us):
        p = S(u, yrim(u)); q = np.array([p[0] * 0.84, p[1] + 0.016, p[2] * 0.84 - 0.004]); v2 += [tuple(p), tuple(q)]
    for i in range(NA):
        j = (i + 1) % NA; f2.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    roll = multi("roll", v2, f2, ["pal_interior_dark"] * len(f2))
    return [shell, roll]


def build_visor(NS, NVv):
    front, back = [], []
    for k in range(NS + 1):
        u = -U + 2 * U * k / NS; lo, hi = ylo(u), yhi(u)
        for q in range(NVv + 1):
            y = lo + (hi - lo) * q / NVv; p = S(u, y); n = NRM(u, y)
            front.append(tuple(p + n * 0.0032)); back.append(tuple(p - n * 0.003))
    nf = len(front); verts = front + back; faces = []
    idx = lambda k, q: k * (NVv + 1) + q
    for k in range(NS):
        for q in range(NVv):
            faces.append((idx(k, q), idx(k + 1, q), idx(k + 1, q + 1), idx(k, q + 1)))
    edge = [idx(k, 0) for k in range(NS + 1)] + [idx(NS, q) for q in range(1, NVv + 1)] + [idx(k, NVv) for k in range(NS - 1, -1, -1)] + [idx(0, q) for q in range(NVv - 1, 0, -1)]
    for a, b in zip(edge, edge[1:] + edge[:1]):
        faces.append((a, b, b + nf, a + nf))
    visor = multi("visor", verts, faces, ["visor"] * len(faces), angle=60)
    return visor


def ridge(name, path, width, height, material, sink=0.0015):
    """A raised crease along a path of (u, y) points on the shell. width and height may be numbers or functions of t."""
    n = len(path); pts = [S(u, y) for (u, y) in path]; verts, faces = [], []
    for k, (u, y) in enumerate(path):
        t = k / (n - 1); w = width(t) if callable(width) else width; h = height(t) if callable(height) else height
        T = pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]; T /= np.linalg.norm(T); N = NRM(u, y); Bv = np.cross(N, T); Bv /= np.linalg.norm(Bv)
        verts += [tuple(pts[k] + Bv * w / 2 - N * sink), tuple(pts[k] + N * h), tuple(pts[k] - Bv * w / 2 - N * sink)]
    for k in range(n - 1):
        a, b = 3 * k, 3 * k + 3
        faces += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2)]
    faces += [(0, 1, 2), (3 * n - 3, 3 * n - 1, 3 * n - 2)]
    return multi(name, verts, faces, [material] * len(faces), angle=30)


def panel(name, uc, yc, du, dy, material, lift=0.0015, taper=0.0, shear=0.0, n=(8, 4)):
    """A thin plate lying on the shell: du wide (radians) and dy tall round (uc, yc); taper narrows the top, shear slants it."""
    nu, nv = n; top, bot = [], []
    for k in range(nu + 1):
        for q in range(nv + 1):
            fv = q / nv; fu = k / nu - 0.5
            u = uc + fu * du * (1 - taper * fv) + shear * (fv - 0.5); y = yc + (fv - 0.5) * dy
            p = S(u, y); nn = NRM(u, y); top.append(tuple(p + nn * lift)); bot.append(tuple(p - nn * 0.002))
    nt = len(top); verts = top + bot; faces = []
    idx = lambda k, q: k * (nv + 1) + q
    for k in range(nu):
        for q in range(nv):
            faces.append((idx(k, q), idx(k + 1, q), idx(k + 1, q + 1), idx(k, q + 1)))
    edge = [idx(k, 0) for k in range(nu + 1)] + [idx(nu, q) for q in range(1, nv + 1)] + [idx(k, nv) for k in range(nu - 1, -1, -1)] + [idx(0, q) for q in range(nv - 1, 0, -1)]
    for a, b in zip(edge, edge[1:] + edge[:1]):
        faces.append((a, b, b + nt, a + nt))
    return multi(name, verts, faces, [material] * len(faces), angle=50)


def pod(name, u, y, r, h, material, seg=10, r_top=None):
    """A low round cap standing on the shell."""
    p = S(u, y); n = NRM(u, y); t1 = np.cross(n, UPV); t1 /= np.linalg.norm(t1); t2 = np.cross(n, t1)
    r_top = r * 0.78 if r_top is None else r_top; verts, faces = [], []
    for rr, hh in ((r, -0.002), (r, h * 0.45), (r_top, h)):
        for k in range(seg):
            a = 2 * math.pi * k / seg; verts.append(tuple(p + n * hh + t1 * rr * math.cos(a) + t2 * rr * math.sin(a)))
    verts.append(tuple(p + n * h)); c = len(verts) - 1
    for lvl in range(2):
        for k in range(seg):
            j = (k + 1) % seg; faces.append((lvl * seg + k, lvl * seg + j, (lvl + 1) * seg + j, (lvl + 1) * seg + k))
    for k in range(seg):
        faces.append((2 * seg + k, 2 * seg + (k + 1) % seg, c))
    return multi(name, verts, faces, [material] * len(faces), angle=40)


def wing(name, y_root, span, chord, thick, kick, material, n=24, lean=0.45, plates=True, plate_mat="pal_panel"):
    """A rear spoiler: stations round the back of the shell from -span to +span (radians from straight behind)."""
    verts, faces, mats = [], [], []; sec = []
    for k in range(n + 1):
        f = -1 + 2 * k / n; phi = f * span; u = math.pi + phi; yr = y_root - 0.012 * f * f
        p = S(u, yr); nn = NRM(u, yr); d = lean * nn + 0.85 * np.array([0, 0, -1.0]) + 0.12 * UPV; d /= np.linalg.norm(d)
        c = chord * (1 - 0.45 * f * f); t = thick * (1 - 0.5 * f * f)
        A = p + UPV * t / 2 - nn * 0.004; A2 = p - UPV * t / 2 - nn * 0.004
        Bt = p + d * 0.72 * c + UPV * 0.004; Bb = p + d * 0.72 * c - UPV * 0.002
        C = p + d * c + UPV * kick; Ct = C + UPV * 0.0008; Cb = C - UPV * 0.0008
        sec.append((A, Bt, Ct, Cb, Bb, A2, d, c))
        verts += [tuple(q) for q in (A, Bt, Ct, Cb, Bb, A2)]
    for k in range(n):
        a, b = 6 * k, 6 * k + 6
        for q in range(5):
            faces.append((a + q, b + q, b + q + 1, a + q + 1)); mats.append(material)
    faces += [(0, 1, 2, 3, 4, 5), tuple(6 * n + q for q in (5, 4, 3, 2, 1, 0))]; mats += [material, material]
    parts = [multi(name, verts, faces, mats, angle=35)]
    if plates:
        for k in (0, n):
            A, Bt, Ct, Cb, Bb, A2, d, c = sec[k]; side = np.cross(d, UPV); side /= np.linalg.norm(side)
            quad = [A + UPV * 0.014, Ct + UPV * 0.010, Cb - UPV * 0.012 - d * 0.004, A2 - UPV * 0.026 + d * 0.012]
            v = [tuple(q + side * 0.0012) for q in quad] + [tuple(q - side * 0.0012) for q in quad]
            f = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
            parts.append(multi(name + "_plate", v, f, [plate_mat] * 6, smooth=False))
    return parts


def build(level=0):
    """Returns (shell parts joined, visor)."""
    if level == 0:
        parts = build_shell(NA=96, NB=3, NP=5, NBand=2, NV=6, NUp=14)
        visor = build_visor(52, 8)
    else:
        parts = build_shell(NA=32, NB=1, NP=2, NBand=1, NV=2, NUp=6, rim_rows=1)
        visor = build_visor(16, 2)
    # the two-part spoiler
    parts += wing("spoiler", 0.094, R(58), 0.062, 0.008, 0.017, "pal_panel", n=24 if level == 0 else 8, plate_mat="paint2")
    parts += wing("spoiler_low", 0.066, R(40), 0.030, 0.006, 0.008, "pal_panel", n=16 if level == 0 else 6, plates=False)
    if level == 0:
        # centre fin from the brow over the crown to the spoiler
        path = [(0.0, y) for y in np.linspace(0.100, 0.1525, 9)] + [(math.pi, y) for y in np.linspace(0.1525, 0.100, 12)]
        parts.append(ridge("fin", path, 0.013, lambda t: 0.003 + 0.008 * math.sin(math.pi * min(1.0, t * 1.15)) ** 1.5, "pal_panel"))
        for sgn in (1, -1):
            # brow line over the visor
            parts.append(ridge("brow", [(sgn * a, yhi(sgn * a) + GAP + 0.004) for a in np.linspace(R(4), R(84), 22)], 0.008, 0.0035, "pal_black_plastic"))
            # jaw crease sweeping back and up from the chin
            parts.append(ridge("jaw", [(sgn * a, -0.086 + 0.050 * ((a - R(20)) / R(82)) ** 1.25) for a in np.linspace(R(20), R(102), 24)], 0.010,
                               lambda t: 0.0045 * math.sin(math.pi * (0.08 + 0.84 * t)) ** 0.6, "paint2"))
            # side fin on the chin bar
            parts.append(ridge("sidefin", [(sgn * a, -0.046 + 0.016 * ((a - R(56)) / R(42))) for a in np.linspace(R(56), R(98), 16)], 0.007,
                               lambda t: 0.002 + 0.015 * math.sin(math.pi * t) ** 0.7, "pal_panel", sink=0.002))
            # rear strakes under the spoiler
            for off in (R(12), R(30)):
                parts.append(ridge("strake", [(math.pi + sgn * off, y) for y in np.linspace(-0.098, -0.030, 10)], 0.006,
                                   lambda t: 0.002 + 0.006 * math.sin(math.pi * t) ** 0.6, "pal_black_plastic"))
            # vents: side of the chin, brow, behind the crown
            parts.append(panel("chin_side_vent", sgn * R(46), -0.070, R(17), 0.020, "pal_black_plastic", shear=sgn * R(7)))
            parts.append(ridge("chin_side_lip", [(sgn * a, -0.058 + 0.004 * (a - R(38)) / R(18)) for a in np.linspace(R(38), R(56), 8)], 0.006, 0.004, "paint1"))
            parts.append(panel("brow_vent", sgn * R(22), yhi(R(22)) + GAP + 0.021, R(20), 0.012, "pal_black_plastic", taper=0.25))
            parts.append(ridge("brow_scoop", [(sgn * a, yhi(R(22)) + GAP + 0.030) for a in np.linspace(R(11), R(33), 8)], 0.008, 0.0055, "paint1"))
            parts.append(panel("rear_vent", math.pi + sgn * R(25), 0.079, R(24), 0.011, "pal_black_plastic", taper=0.2))
            # visor pivot
            parts.append(pod("pivot", sgn * UP, YP, 0.024, 0.007, "pal_black_plastic", seg=12))
            parts.append(pod("pivot_cap", sgn * UP, YP, 0.010, 0.0095, "paint2", seg=10))
        # chin vent with three bars
        parts.append(panel("chin_vent", 0.0, -0.072, R(30), 0.040, "pal_black_plastic", taper=0.3, n=(10, 5)))
        for yb in (-0.084, -0.072, -0.060):
            wdt = R(13.5) * (1 - 0.3 * (yb + 0.092) / 0.04)
            parts.append(ridge("chin_bar", [(a, yb) for a in np.linspace(-wdt, wdt, 9)], 0.005, 0.0035, "paint1"))
        # crown vent with its slider
        parts.append(panel("top_vent", 0.0, 0.132, R(36), 0.014, "pal_black_plastic", taper=0.25))
        parts.append(pod("top_slider", 0.0, 0.132, 0.007, 0.006, "pal_hardware", seg=8))
        # visor tab and the row of small teeth along its top edge
        parts.append(panel("visor_tab", 0.0, ylo(0) - 0.0005, R(9), 0.010, "pal_black_plastic", lift=0.0075, n=(3, 2)))
        for a in np.linspace(-R(30), R(30), 9):
            parts.append(panel("tooth", a, yhi(a) - 0.004, R(2.6), 0.004, "pal_black_plastic", lift=0.0062, n=(1, 1)))
    shell = join(parts, "helmet")
    return shell, visor


def package(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    facts = {"id": "helmet_race", "lods": []}
    for level in (0, 1):
        reset()
        shell, visor = build(level)
        shell.name = shell.data.name = "_src_shell"; visor.name = visor.data.name = "_src_visor"
        add_uv_sets([shell, visor]); to_palette(shell); to_palette(visor)
        root = node("helmet"); hang(shell, root, "helmet")
        piv = (0.0, YP, float(S(UP, YP)[2]))
        nv = node("visor", piv, parent=root); hang(visor, nv, "visor")
        raw = os.path.join(out_dir, f"helmet_race_lod{level}.raw.glb"); export_glb(raw, [root])
        lo = [1e9] * 3; hi = [-1e9] * 3
        bpy.context.view_layer.update()
        for o in (shell, visor):
            for vv in o.data.vertices:
                p = unB(o.matrix_world @ vv.co)
                for i in range(3):
                    lo[i] = min(lo[i], p[i]); hi[i] = max(hi[i], p[i])
        facts["lods"].append({"level": level, "raw": raw, "triangles_blender": tri_count(shell) + tri_count(visor),
                              "bounds": {"min": [round(x, 4) for x in lo], "max": [round(x, 4) for x in hi]}})
    facts["meta"] = {"visor_pivot": [0.0, YP, round(float(S(UP, YP)[2]), 4)], "rim_y": Y0, "crown_y": YT,
                     "eye_port": {"y_low_front": round(ylo(0), 4), "y_high_front": round(yhi(0), 4)},
                     "outer_half_width": round(max(W(y) for y in np.linspace(Y0, YT, 60)), 4)}
    json.dump(facts, open(os.path.join(out_dir, "facts.json"), "w"), indent=1)
    return facts


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "look"
    if mode == "look":
        reset()
        shell, visor = build(int(os.environ.get("LEVEL", "0")))
        cols = {"lime": ((0.10, 0.42, 0.02), (0.42, 0.28, 0.05)), "blue": ((0.01, 0.05, 0.42), (0.75, 0.75, 0.73)), "white": ((0.82, 0.82, 0.80), (0.45, 0.02, 0.02)),
                "black": ((0.012, 0.012, 0.014), (0.42, 0.28, 0.05)), "red": ((0.45, 0.02, 0.02), (0.82, 0.82, 0.80))}[os.environ.get("PAINT", "lime")]
        mat("paint1").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*cols[0], 1)
        mat("paint2").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*cols[1], 1)
        print("tris", tri_count(shell) + tri_count(visor))
        views = sys.argv[2].split(",") if len(sys.argv) > 2 else ["front34", "side", "rear34"]
        for o in (shell, visor):
            o.location = Vector(B((0, 0.135, 0)))
        for vname in views:
            render(f"work/look/helmet_race_{os.environ.get('PAINT', 'lime')}_{vname}.jpg", vname, size=(720, 600), samples=24, target=(0, 0.15, 0), dist=1.05)
    else:
        print(json.dumps(package("work/dist/helmet_race"))[:600])
