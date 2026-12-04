"""A supersport motorcycle made by script (Blender used as a Python library). A generic design of the class:
full fairing, clip-on bars, upside-down fork, braced swingarm. No maker's shapes, names or badges are copied.

Usage (from the top of the repository):
    python tools/bike.py <id> look [views]      -> work/look/<id>_<view>.jpg
    python tools/bike.py <id> package           -> work/dist/<id>/ (three levels, ao.png, facts.json)
Bike space: x left, y up, z forward, metres; the origin is on the ground midway between the axles."""
import sys, os, math, json
from core import *
from parts import *
from finish import *
from wheel import lathe, build_rim
from mathutils import Matrix, Vector

SPECS = {
    # litre class: longer, wider tail, bigger rear tyre
    "superbike_1000": dict(name="Supersport motorcycle, litre class, full fairing", WB=1.42, RF=0.300, RR=0.320, HWF=0.060, HWR=0.100,
                           rake=24.0, trail=0.10, scale_w=1.0, tail_up=0.0, mass=200, power_kw=150, wings=2),
    # middleweight: shorter, slimmer, higher tail
    "superbike_600": dict(name="Supersport motorcycle, middleweight class, full fairing", WB=1.375, RF=0.300, RR=0.315, HWF=0.060, HWR=0.090,
                          rake=23.5, trail=0.097, scale_w=0.94, tail_up=0.03, mass=185, power_kw=90, wings=1),
}


def seg_tube(p0, p1, r, material, seg=14, name="tube", r1=None):
    """A closed cylinder (or cone) between two points in bike space."""
    p0, p1 = Vector(p0), Vector(p1); d = (p1 - p0).normalized()
    a = d.cross(Vector((1, 0, 0)));
    if a.length < 1e-4: a = d.cross(Vector((0, 1, 0)))
    a.normalize(); b = d.cross(a)
    verts, faces = [], []
    for p, rr in ((p0, r), (p1, r if r1 is None else r1)):
        for i in range(seg):
            t = 2 * math.pi * i / seg
            verts.append(tuple(p + a * (rr * math.cos(t)) + b * (rr * math.sin(t))))
    faces.append(tuple(range(seg - 1, -1, -1))); faces.append(tuple(range(seg, 2 * seg)))
    for i in range(seg):
        k = (i + 1) % seg
        faces.append((i, k, seg + k, seg + i))
    o = new_obj(name, verts, faces, material); sharpen(o, 40)
    return o


def beam(p0, p1, wx, h0, h1, material, name="beam", x_shift1=0.0):
    """A box beam in a plane of constant x: from p0 to p1, wx wide, h0 tall at p0 and h1 at p1."""
    p0, p1 = Vector(p0), Vector(p1); d = (p1 - p0).normalized(); n = Vector((0, d.z, -d.y))
    v = []
    for p, h, xs in ((p0, h0, 0.0), (p1, h1, x_shift1)):
        for sx in (-1, 1):
            for sn in (-1, 1):
                v.append(tuple(p + Vector((sx * wx / 2 + xs, 0, 0)) + n * (sn * h / 2)))
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = new_obj(name, v, f, material, smooth=False)
    return bevel(o, 0.006, 2, 60)


def arc_shell(cy, cz, r, a0, a1, half_w, crown, material, name, n=18, thick=0.004):
    """A mudguard: a strip round an axle centre (cy, cz) from angle a0 to a1 (degrees from +z towards +y)."""
    verts, faces = [], []
    xs = [(-1.0, -crown), (-0.6, -0.25 * crown), (0.0, 0.0), (0.6, -0.25 * crown), (1.0, -crown)]
    for layer in (0.0, thick):
        for i in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            for (fx, dr) in xs:
                rr = r + dr + layer
                verts.append((fx * half_w, cy + rr * math.sin(a), cz + rr * math.cos(a)))
    m = len(xs); L = (n + 1) * m
    for i in range(n):
        for j in range(m - 1):
            a, b = i * m + j, (i + 1) * m + j
            faces.append((a, a + 1, b + 1, b)); faces.append((L + a, L + b, L + b + 1, L + a + 1))
    o = new_obj(name, verts, faces, material)
    return o


def disc(x, r_out, r_in, t, material="pal_disc", seg=28):
    v, f = lathe([(x - t / 2, r_in), (x - t / 2, r_out), (x + t / 2, r_out), (x + t / 2, r_in)], seg, closed=True)
    o = new_obj("disc", v, f, material); sharpen(o, 30)
    return o


def bike_tyre(R, hw, Rr, seg=44):
    prof = [(-hw * 0.72, Rr), (-hw * 0.86, Rr + 0.012)]
    for i in range(13):
        t = math.radians(-78 + 156 * i / 12)
        prof.append((hw * math.sin(t) / math.sin(math.radians(78)), R - hw * 0.92 * (1 - math.cos(t))))
    prof += [(hw * 0.86, Rr + 0.012), (hw * 0.72, Rr)]
    v, f = lathe(prof, seg, closed=True)
    o = new_obj("tyre", v, f, "pal_tyre_tread")
    return o


def facet(name, z0, z1, n, keys, material, sw=1.0, sharp=18):
    """A lofted panel with a faceted section: keys = [(x_fn, y_fn), ...] from the bottom centre round to the top centre."""
    ZS = [z0 + i * (z1 - z0) / n for i in range(n + 1)]
    rings = []
    for z in ZS:
        half = [((0.0 if i in (0, len(keys) - 1) else max(0.002, kx(z) * sw)), ky(z)) for i, (kx, ky) in enumerate(keys)]
        rings.append(ring_from_half(half))
    v, f = loft(ZS, rings)
    o = new_obj(name, v, f, material); sharpen(o, sharp)
    return o


def side_panel(name, outline, xf, thick, material, h=0.03):
    """A panel with an exact side-view outline [(z, y), ...]; its outer face lies at x = xf(z, y)."""
    bm = gridded_polygon(outline, h)
    bm.verts.ensure_lookup_table(); idx = {v: i for i, v in enumerate(bm.verts)}
    pts = [(v.co.x, v.co.y) for v in bm.verts]; n = len(pts)
    verts = [(xf(z, y), y, z) for (z, y) in pts] + [(max(0.0, xf(z, y) - thick), y, z) for (z, y) in pts]
    faces = [tuple(idx[v] for v in f.verts) for f in bm.faces] + [tuple(n + idx[v] for v in reversed(f.verts)) for f in bm.faces]
    for e in bm.edges:
        if len(e.link_faces) == 1:
            a, b = idx[e.verts[0]], idx[e.verts[1]]
            faces.append((a, b, n + b, n + a))
    bm.free()
    o = new_obj(name, verts, faces, material); sharpen(o, 32)
    return o


def clamp01(t):
    return max(0.0, min(1.0, t))


def build_bike(S):
    reset()
    WB, RF, RR, HWF, HWR = S["WB"], S["RF"], S["RR"], S["HWF"], S["HWR"]
    AXF, AXR = WB / 2, -WB / 2
    rake = math.radians(S["rake"]); u = Vector((0, math.cos(rake), -math.sin(rake)))        # up the steering axis
    sw_ = S["scale_w"]; TU = S["tail_up"]
    k = WB / 1.42
    Z = lambda z: z * k
    C = lambda pts: Curve([(Z(a), b) for (a, b) in pts])
    L = lambda pts: [(Z(a), b) for (a, b) in pts]
    both = lambda o: [o, mirror_x(o)]
    body_parts = []

    # ------------------------------------------------------------ side fairings: exact side outlines, layered
    XO = C([(-0.06, 0.195), (0.10, 0.238), (0.30, 0.242), (0.42, 0.215), (0.55, 0.17), (0.68, 0.105), (0.80, 0.022)])
    def xfair(z, y):
        tuck = 1.0 - 0.24 * clamp01((0.50 - y) / 0.22) ** 1.5 - 0.22 * clamp01((y - 0.80) / 0.16) ** 1.3
        return XO(z) * sw_ * tuck
    fair = L([(0.80, 0.800), (0.72, 0.895), (0.60, 0.945), (0.47, 0.955), (0.40, 0.925), (0.30, 0.800), (0.16, 0.680), (0.04, 0.600), (-0.045, 0.560),
              (0.045, 0.470), (0.005, 0.415), (0.115, 0.385), (0.26, 0.330), (0.335, 0.365), (0.375, 0.500), (0.40, 0.600), (0.47, 0.655), (0.60, 0.700), (0.72, 0.745)])
    fair_lr = both(side_panel("fairing", fair, xfair, 0.03, "paint1"))
    body_parts += fair_lr
    stripe = L([(0.565, 0.925), (0.505, 0.937), (0.205, 0.475), (0.275, 0.445)])
    body_parts += both(side_panel("stripe", stripe, lambda z, y: xfair(z, y) + 0.004, 0.007, "paint2", h=0.05))
    # an inner dark layer shows in the notch and behind the trailing edge
    inner = L([(0.33, 0.40), (0.30, 0.76), (0.10, 0.63), (-0.10, 0.52), (-0.09, 0.36), (0.10, 0.30), (0.28, 0.315)])
    body_parts += both(side_panel("inner_panel", inner, lambda z, y: (XO(z) - 0.035) * sw_, 0.02, "pal_black_plastic"))
    BT = C([(-0.38, 0.6), (-0.22, 1.0), (0.2, 1.0), (0.34, 0.78)])
    def xbelly(z, y):
        return 0.19 * sw_ * BT(z) * (0.42 + 0.58 * clamp01((y - 0.135) / 0.17) ** 0.7)
    belly = L([(0.335, 0.300), (0.305, 0.200), (0.22, 0.150), (-0.10, 0.138), (-0.27, 0.168), (-0.38, 0.275), (-0.25, 0.292), (-0.06, 0.300), (0.10, 0.325), (0.25, 0.322)])
    body_parts += both(side_panel("belly", belly, xbelly, 0.025, "paint1"))
    body_parts.append(facet("keel", Z(-0.30), Z(0.30), 16, [(lambda z: 0, C([(-0.3, 0.165), (-0.1, 0.136), (0.22, 0.148), (0.3, 0.19)])),
                                                             (lambda z: 0.085 * BT(z), C([(-0.3, 0.175), (-0.1, 0.142), (0.22, 0.155), (0.3, 0.2)])),
                                                             (lambda z: 0.085 * BT(z), lambda z: 0.215), (lambda z: 0, lambda z: 0.215)], "pal_black_plastic", sw_))
    # winglets on the nose
    for (y0, pts) in ((0.792, [(0.175, 0.615), (0.175, 0.455), (0.315, 0.482), (0.322, 0.522)]),) + (((0.732, [(0.19, 0.575), (0.19, 0.445), (0.298, 0.468), (0.304, 0.502)]),) if S.get("wings", 2) > 1 else ()):
        body_parts += both(prism([(x * sw_, Z(zz)) for (x, zz) in pts], "y", y0, y0 + 0.011, "paint2", "winglet"))

    # ------------------------------------------------------------ centre bodywork: nose core, screen, tank, tail, seat
    top = C([(0.40, 0.925), (0.47, 0.953), (0.60, 0.943), (0.72, 0.893), (0.795, 0.812)])
    low = C([(0.40, 0.600), (0.47, 0.657), (0.60, 0.702), (0.72, 0.747), (0.795, 0.790)])
    wn = lambda z: max(0.01, XO(z) - 0.014)
    nose = facet("nose", Z(0.40), Z(0.795), 16, [(lambda z: 0, lambda z: low(z) + 0.008), (wn, lambda z: low(z) + 0.02), (lambda z: wn(z) * 0.98, lambda z: low(z) + 0.6 * (top(z) - low(z))),
                                                 (lambda z: wn(z) * 0.72, lambda z: top(z) - 0.02), (lambda z: wn(z) * 0.3, lambda z: top(z) - 0.004), (lambda z: 0, lambda z: top(z) - 0.002)], "paint1", sw_)
    bub = C([(0.41, 0.075), (0.49, 0.112), (0.60, 0.065), (0.70, 0.004)]); wsc = C([(0.41, 0.15), (0.55, 0.125), (0.70, 0.05)])
    screen = facet("screen", Z(0.41), Z(0.70), 12, [(lambda z: 0, lambda z: top(z) - 0.012), (wsc, lambda z: top(z) - 0.008), (lambda z: wsc(z) * 0.82, lambda z: top(z) + 0.6 * bub(z)),
                                                    (lambda z: wsc(z) * 0.38, lambda z: top(z) + bub(z)), (lambda z: 0, lambda z: top(z) + bub(z) + 0.004)], "glass", sw_, sharp=40)
    ybt = C([(-0.22, 0.715), (0.0, 0.705), (0.20, 0.765), (0.40, 0.895)])
    ytt = C([(-0.22, 0.835), (-0.16, 0.878), (-0.08, 0.948), (0.02, 0.988), (0.15, 1.002), (0.30, 0.975), (0.40, 0.93)])
    tank = facet("tank", Z(-0.22), Z(0.40), 24, [(lambda z: 0, ybt), (C([(-0.22, 0.125), (-0.10, 0.135), (0.0, 0.17), (0.12, 0.20), (0.30, 0.19), (0.40, 0.145)]), lambda z: ybt(z) + 0.012),
                                                 (C([(-0.22, 0.11), (-0.12, 0.118), (0.0, 0.185), (0.12, 0.222), (0.30, 0.20), (0.40, 0.135)]), lambda z: ytt(z) - 0.078),
                                                 (C([(-0.22, 0.07), (0.0, 0.105), (0.15, 0.125), (0.40, 0.08)]), lambda z: ytt(z) - 0.014), (lambda z: 0, ytt)], "paint1", sw_)
    ybl = C([(-1.0, 0.985 + TU), (-0.85, 0.905 + TU), (-0.62, 0.805 + TU * 0.5), (-0.40, 0.742), (-0.18, 0.70)])
    ytl = C([(-1.0, 1.03 + TU), (-0.82, 0.985 + TU), (-0.62, 0.905 + TU * 0.5), (-0.50, 0.842), (-0.34, 0.815), (-0.18, 0.832)])
    wlo = C([(-1.0, 0.018), (-0.82, 0.075), (-0.60, 0.12), (-0.40, 0.135), (-0.18, 0.125)]); wup = C([(-1.0, 0.03), (-0.82, 0.095), (-0.60, 0.135), (-0.40, 0.15), (-0.18, 0.135)])
    tail = facet("tail", Z(-1.0), Z(-0.18), 28, [(lambda z: 0, ybl), (wlo, lambda z: ybl(z) + 0.012), (wup, lambda z: ytl(z) - 0.022), (lambda z: wup(z) * 0.5, ytl), (lambda z: 0, ytl)], "paint1", sw_)
    seat = facet("seat", Z(-0.53), Z(-0.20), 12, [(lambda z: 0, lambda z: ytl(z) - 0.006), (lambda z: wup(z) - 0.012, lambda z: ytl(z) - 0.006), (lambda z: wup(z) - 0.03, lambda z: ytl(z) + 0.022),
                                                  (lambda z: 0, lambda z: ytl(z) + 0.027)], "pal_seat_main", sw_, sharp=30)
    hump = C([(-0.83, 0.0), (-0.74, 0.036), (-0.62, 0.03), (-0.56, 0.0)])
    cowl = facet("seat_cowl", Z(-0.83), Z(-0.56), 10, [(lambda z: 0, lambda z: ytl(z) - 0.006), (lambda z: wup(z) * 0.62, lambda z: ytl(z) - 0.004), (lambda z: wup(z) * 0.45, lambda z: ytl(z) + hump(z)),
                                                       (lambda z: 0, lambda z: ytl(z) + hump(z) * 1.15)], "paint2", sw_)
    skin = join([copy(nose, "sk0"), copy(fair_lr[0], "sk1"), copy(fair_lr[1], "sk2")], "front_skin")
    bvh = bvh_of(skin)
    hl = rounded([(0.018, 0.812), (0.112 * sw_, 0.858), (0.106 * sw_, 0.878), (0.02, 0.838)], 0.005)
    body_parts.append(raised(bvh, hl, "z", +1, 0.004, "headlight", h=0.025, name="lamp_l"))
    body_parts.append(raised(bvh, [(-x, y) for (x, y) in hl][::-1], "z", +1, 0.004, "headlight", h=0.025, name="lamp_r"))
    body_parts.append(raised(bvh, rounded([(-0.024, 0.772), (0.024, 0.772), (0.02, 0.803), (-0.02, 0.803)], 0.005), "z", +1, 0.002, "pal_frit", h=0.02, name="intake"))
    bpy.data.objects.remove(skin, do_unlink=True)
    bvh_t = bvh_of(tail)
    body_parts.append(raised(bvh_t, rounded([(-0.022, 0.998 + TU), (0.022, 0.998 + TU), (0.02, 1.022 + TU), (-0.02, 1.022 + TU)], 0.004), "z", -1, 0.004, "brakelight", h=0.015, name="tail_lamp"))
    body_parts += [nose, screen, tank, tail, seat, cowl]

    # ------------------------------------------------------------ engine, frame, exhaust and fittings
    pivot = Vector((0, 0.415, Z(-0.125)))
    head = Vector((0, 0.865, 0.81 + S["trail"] + (AXF - 0.71) - 0.865 * math.tan(rake)))            # a point on the steering axis
    body_parts.append(rounded_box((-0.15 * sw_, 0.21, Z(-0.20)), (0.15 * sw_, 0.56, Z(0.24)), 0.035, "pal_mechanical", "engine", 2))
    body_parts.append(rounded_box((-0.14 * sw_, 0.50, Z(0.08)), (0.14 * sw_, 0.70, Z(0.29)), 0.03, "pal_mechanical", "cylinder_head", 2))
    body_parts.append(cylinder_x(-0.188 * sw_, -0.145, 0.36, Z(-0.06), 0.088, 24, "pal_steel_grey", "clutch_cover"))
    body_parts.append(cylinder_x(0.145, 0.182 * sw_, 0.36, Z(0.10), 0.072, 24, "pal_steel_grey", "generator_cover"))
    body_parts.append(rounded_box((-0.165 * sw_, 0.40, Z(0.322)), (0.165 * sw_, 0.69, Z(0.352)), 0.006, "pal_frit", "radiator", 1))
    for x in (-0.09, -0.03, 0.03, 0.09):
        body_parts.append(seg_tube((x, 0.56, Z(0.30)), (x, 0.37, Z(0.318)), 0.017, "pal_steel_grey", 8, "header"))
        body_parts.append(seg_tube((x, 0.37, Z(0.318)), (x * 0.45, 0.205, Z(0.19)), 0.017, "pal_steel_grey", 8, "header"))
    body_parts.append(seg_tube((0, 0.2, Z(0.19)), (-0.06, 0.2, Z(-0.10)), 0.032, "pal_steel_grey", 10, "collector"))
    body_parts.append(seg_tube((-0.06, 0.2, Z(-0.10)), (-0.205, 0.305, Z(-0.44)), 0.056, "pal_steel_grey", 18, "silencer", r1=0.064))
    body_parts.append(seg_tube((-0.205, 0.305, Z(-0.44)), (-0.212, 0.315, Z(-0.475)), 0.056, "pal_black_plastic", 18, "silencer_tip", r1=0.04))
    for sx in (-1, 1):
        body_parts.append(beam((sx * 0.11 * sw_, head.y - 0.03, head.z - 0.05), (sx * 0.168 * sw_, pivot.y + 0.10, pivot.z + 0.03), 0.04, 0.115, 0.14, "pal_aluminium", "spar"))
        body_parts.append(beam((sx * 0.168 * sw_, pivot.y + 0.16, pivot.z + 0.015), (sx * 0.168 * sw_, pivot.y - 0.11, pivot.z - 0.02), 0.035, 0.11, 0.085, "pal_aluminium", "pivot_plate"))
        body_parts.append(seg_tube((sx * 0.13, 0.63, Z(-0.16)), (sx * 0.088, 0.875 + TU * 0.6, Z(-0.72)), 0.012, "pal_aluminium", 8, "subframe_top"))
        body_parts.append(seg_tube((sx * 0.14, 0.47, Z(-0.19)), (sx * 0.088, 0.83 + TU * 0.6, Z(-0.66)), 0.011, "pal_aluminium", 8, "subframe_low"))
        body_parts.append(seg_tube((sx * 0.132, 0.61, Z(-0.20)), (sx * 0.118, 0.63, Z(-0.42)), 0.009, "pal_aluminium", 8, "subframe_tie"))
        body_parts.append(tube_x(sx * 0.165, sx * 0.262, 0.428, Z(-0.30), 0.011, "pal_hardware", 10, "peg"))
        body_parts.append(beam((sx * 0.17, 0.545, Z(-0.215)), (sx * 0.17, 0.415, Z(-0.325)), 0.012, 0.06, 0.04, "pal_aluminium", "rearset"))
        body_parts.append(seg_tube((sx * 0.168 * sw_, 0.985, Z(0.51)), (sx * 0.27, 1.045, Z(0.515)), 0.008, "pal_black_plastic", 8, "mirror_stalk"))
        body_parts.append(rounded_box((sx * 0.305 - 0.058, 1.02, Z(0.50)), (sx * 0.305 + 0.058, 1.078, Z(0.528)), 0.012, "pal_black_plastic", "mirror", 2))
        body_parts.append(rounded_box((sx * 0.362 - 0.012, 1.036, Z(0.508)), (sx * 0.362 + 0.01, 1.062, Z(0.532)), 0.004, "signallight", "indicator_f", 1))
        body_parts.append(rounded_box((sx * 0.115 - 0.02, 0.735 + TU * 0.5, Z(-1.07)), (sx * 0.115 + 0.02, 0.757 + TU * 0.5, Z(-1.045)), 0.004, "signallight", "indicator_r", 1))
    body_parts.append(seg_tube((0, 0.72, Z(-0.19)), (0, 0.44, Z(-0.30)), 0.03, "pal_hazard_yellow", 12, "shock_spring"))
    body_parts.append(rounded_box((-0.06, 0.60, Z(-0.47)), (0.06, 0.73, Z(-0.24)), 0.02, "pal_black_plastic", "undertray", 2))
    body_parts.append(rounded_box((-0.08, 0.93, Z(0.405)), (0.08, 0.985, Z(0.45)), 0.01, "pal_black_plastic", "dash", 2))
    body_parts.append(rounded_box((-0.062, 0.94, Z(0.40)), (0.062, 0.978, Z(0.406)), 0.003, "pal_far_glass", "dash_screen", 1))
    body_parts.append(beam((0, 0.90 + TU, Z(-0.93)), (0, 0.72 + TU * 0.5, Z(-1.06)), 0.045, 0.02, 0.02, "pal_black_plastic", "hanger"))
    body_parts.append(rounded_box((-0.09, 0.63 + TU * 0.5, Z(-1.082)), (0.09, 0.745 + TU * 0.5, Z(-1.072)), 0.004, "pal_plate", "plate", 1))
    body = join(body_parts, "body")

    # ------------------------------------------------------------ side stand (left), drawn down
    stand = join([seg_tube((0.14, 0.30, Z(-0.04)), (0.31, 0.062, Z(-0.10)), 0.011, "pal_steel_painted", 10, "stand_leg"),
                  rounded_box((0.285, 0.050, Z(-0.135)), (0.345, 0.062, Z(-0.065)), 0.004, "pal_steel_painted", "stand_foot", 1)], "stand")
    stand_pivot = (0.14, 0.30, Z(-0.04))

    # ------------------------------------------------------------ front end (turns about the steering axis)
    axf = Vector((0, RF, AXF))
    fork = []
    top_s = (0.955 - RF) / u.y
    for sx in (-1, 1):
        o = Vector((sx * 0.105, 0, 0))
        fork.append(seg_tube(axf + o + u * 0.26, axf + o + u * top_s, 0.027, "paint2", 16, "fork_outer"))
        fork.append(seg_tube(axf + o + u * (top_s - 0.02), axf + o + u * (top_s + 0.012), 0.022, "pal_steel_painted", 12, "fork_cap"))
        gx = sx * 0.335
        tp = axf + o + u * (top_s - 0.035)
        g1 = Vector((gx, tp.y - 0.04, tp.z - 0.09)); d = (g1 - tp).normalized(); g0 = g1 - d * 0.125
        fork.append(seg_tube(tp, g1, 0.0125, "pal_steel_painted", 10, "bar"))
        fork.append(seg_tube(g0, g1, 0.0175, "pal_black_plastic", 12, "grip"))
        fork.append(seg_tube(g1, g1 + d * 0.025, 0.02, "pal_hardware", 12, "bar_end"))
        fork.append(seg_tube(g0 + Vector((0, 0.012, 0.03)), g1 + Vector((0, 0.004, 0.04)), 0.005, "pal_hardware", 6, "lever"))
    for s_, th, dp in ((top_s - 0.03, 0.024, 0.085), (top_s - 0.215, 0.03, 0.075)):
        c = axf + u * s_
        cl = rounded_box((-0.135, c.y - th / 2, c.z - dp * 0.75), (0.135, c.y + th / 2, c.z + dp * 0.25), 0.01, "pal_steel_painted", "clamp", 2)
        cb = Vector(B(c)); cl.data.transform(Matrix.Translation(cb) @ Matrix.Rotation(-rake, 4, "X") @ Matrix.Translation(-cb))
        fork.append(cl)
    fork_ob = join(fork, "fork")
    car_f = []
    for sx in (-1, 1):
        o = Vector((sx * 0.105, 0, 0))
        car_f.append(seg_tube(axf + o + u * 0.02, axf + o + u * 0.30, 0.021, "pal_chrome", 14, "slider"))
        car_f.append(rounded_box((sx * 0.105 - 0.024, RF - 0.045, AXF - 0.035), (sx * 0.105 + 0.024, RF + 0.06, AXF + 0.035), 0.01, "pal_steel_painted", "axle_clamp", 2))
        car_f.append(rounded_box((sx * 0.082 - 0.024, RF - 0.05, AXF - 0.185), (sx * 0.082 + 0.024, RF + 0.065, AXF - 0.10), 0.01, "pal_hardware", "caliper_f", 2))
        car_f.append(beam((sx * (HWF + 0.02), RF + 0.10, AXF - 0.02), (sx * (HWF + 0.02), RF + 0.30, AXF - 0.105), 0.008, 0.07, 0.05, "paint1", "fork_guard"))
    car_f.append(arc_shell(RF, AXF, RF + 0.016, 30, 150, HWF + 0.008, 0.03, "paint1", "mudguard_f"))
    car_f.append(seg_tube((-0.13, RF, AXF), (0.13, RF, AXF), 0.011, "pal_hardware", 10, "axle_f"))
    carrier_f = join(car_f, "carrier_f")
    spin_f = join([bike_tyre(RF, HWF, 0.215), build_rim(0.215, 0.047, "alloy7", offset=0.047 * 0.74, finish="paint2"),
                   disc(0.078, 0.16, 0.1, 0.005), disc(-0.078, 0.16, 0.1, 0.005), disc(0.07, 0.1, 0.05, 0.004, "pal_rim_dark"), disc(-0.07, 0.1, 0.05, 0.004, "pal_rim_dark")], "spin_f")
    spin_f.location = Vector(B((0, RF, AXF))); bake_transform(spin_f)

    # ------------------------------------------------------------ rear end (swings about the pivot)
    axr = Vector((0, RR, AXR))
    sa = []
    for sx in (-1, 1):
        sa.append(beam((sx * 0.125, pivot.y, pivot.z), (sx * 0.14, RR, AXR + 0.03), 0.034, 0.105, 0.07, "pal_aluminium", "arm"))
        sa.append(beam((sx * 0.125, pivot.y - 0.075, pivot.z - 0.09), (sx * 0.138, RR - 0.06, AXR + 0.24), 0.024, 0.04, 0.035, "pal_aluminium", "underbrace"))
        sa.append(rounded_box((sx * 0.14 - 0.02, RR - 0.042, AXR - 0.05), (sx * 0.14 + 0.02, RR + 0.042, AXR + 0.065), 0.008, "pal_aluminium", "axle_block", 2))
    sa.append(rounded_box((-0.125, pivot.y - 0.06, pivot.z - 0.18), (0.125, pivot.y + 0.035, pivot.z - 0.07), 0.012, "pal_aluminium", "brace", 2))
    sa.append(arc_shell(RR, AXR, RR + 0.028, 75, 150, HWR + 0.012, 0.03, "pal_black_plastic", "hugger", n=10))
    sa.append(beam((0.155, pivot.y + 0.04, pivot.z + 0.07), (0.155, RR + 0.10, AXR), 0.012, 0.022, 0.022, "pal_mechanical", "chain_top"))
    sa.append(beam((0.155, pivot.y - 0.05, pivot.z + 0.07), (0.155, RR - 0.10, AXR), 0.012, 0.022, 0.022, "pal_mechanical", "chain_low"))
    sa.append(rounded_box((-0.13, RR - 0.03, AXR + 0.06), (-0.088, RR + 0.05, AXR + 0.13), 0.008, "pal_hardware", "caliper_r", 2))
    sa.append(seg_tube((-0.155, RR, AXR), (0.155, RR, AXR), 0.012, "pal_hardware", 10, "axle_r"))
    swingarm = join(sa, "swingarm")
    spin_r = join([bike_tyre(RR, HWR, 0.215), build_rim(0.215, 0.078, "alloy7", offset=0.078 * 0.74, finish="paint2"),
                   disc(-0.108, 0.11, 0.06, 0.005), disc(0.155, 0.115, 0.05, 0.008, "pal_mechanical")], "spin_r")
    spin_r.location = Vector(B((0, RR, AXR))); bake_transform(spin_r)

    tp = axf + Vector((0.105, 0, 0)) + u * (top_s - 0.035)
    grip = (0.275, round(float(tp.y) - 0.028, 3), round(float(tp.z) - 0.062, 3))
    P = dict(body=body, stand=stand, stand_pivot=stand_pivot, fork=fork_ob, carrier_f=carrier_f, spin_f=spin_f, swingarm=swingarm, spin_r=spin_r,
             head=tuple(head), rake=rake, axf=tuple(axf), axr=tuple(axr), pivot=tuple(pivot),
             meta=dict(wheelbase_m=round(WB, 3), rake_deg=S["rake"], trail_m=S["trail"], front_wheel_radius_m=RF, rear_wheel_radius_m=RR,
                       front_tyre_width_m=2 * HWF, rear_tyre_width_m=2 * HWR,
                       seat=[0.0, round(ytl(Z(-0.34)) + 0.025, 3), round(Z(-0.34), 3)], pillion_seat=[0.0, round(ytl(Z(-0.70)) + 0.035, 3), round(Z(-0.70), 3)],
                       grip_left=list(grip), peg_left=[0.215, 0.44, round(Z(-0.30), 3)], tank_top=[0.0, round(ytt(Z(0.12)), 3), round(Z(0.12), 3)],
                       screen_top=[0.0, round(top(Z(0.49)) + 0.115, 3), round(Z(0.49), 3)], stand_foot=[0.315, 0.056, round(Z(-0.10), 3)],
                       mass_kg=S["mass"], power_kw=S["power_kw"]))
    return P


def everything(P):
    return [P[k] for k in ("body", "stand", "fork", "carrier_f", "spin_f", "swingarm", "spin_r")]


def package_bike(vid, P, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    base = everything(P)
    for o in base:
        o.name = "_src_" + o.name; o.data.name = o.name
    add_uv_sets(base)
    img = bpy.data.images.new("ao", AO_SIZE, AO_SIZE, alpha=False, float_buffer=False); img.generated_color = (1, 1, 1, 1)
    bake_ao(base, img, samples=20)
    ao_png = os.path.join(out_dir, "ao.png"); img.filepath_raw = ao_png; img.file_format = "PNG"; img.save()
    facts = {"id": vid, "lods": []}
    tilt = (-P["rake"], 0, 0)

    def build_level(level):
        c = {k: copy(P[k], k + "_c") for k in ("body", "stand", "fork", "carrier_f", "spin_f", "swingarm", "spin_r")}
        roots = []
        if level == 0:
            for o in c.values(): to_palette(o)
            nb = node("body"); hang(c["body"], nb, "body"); roots.append(nb)
            ns = node("stand", P["stand_pivot"], parent=nb); hang(c["stand"], ns, "stand")
            nf = node("fork", P["head"], tilt); nft = node("fork_turn", P["head"], parent=nf); nft.matrix_world = nf.matrix_world.copy()
            hang(c["fork"], nft, "fork_turn")
            nwf = node("wheel_f", P["axf"], parent=nft); nwf.matrix_world = Matrix.Translation(Vector(B(P["axf"]))) @ nf.matrix_world.to_3x3().to_4x4()
            hang(c["carrier_f"], nwf, "wheel_f")
            nwfs = node("wheel_f_spin", P["axf"], parent=nwf); nwfs.matrix_world = Matrix.Translation(Vector(B(P["axf"])))
            hang(c["spin_f"], nwfs, "wheel_f_spin"); roots.append(nf)
            nsa = node("swingarm", P["pivot"]); hang(c["swingarm"], nsa, "swingarm")
            nwr = node("wheel_r", P["axr"], parent=nsa); nwrs = node("wheel_r_spin", P["axr"], parent=nwr)
            hang(c["spin_r"], nwrs, "wheel_r_spin"); roots.append(nsa)
            use = "the motorcycle being ridden, or seen from a few metres"
        elif level == 1:
            b = join([c["body"], c["stand"], c["swingarm"]], "b"); to_palette(b, far=True); decimate(b, 0.4); sharpen(b, 40)
            fr = join([c["fork"], c["carrier_f"], c["spin_f"]], "f"); to_palette(fr, far=True); decimate(fr, 0.3); sharpen(fr, 40)
            decimate(c["spin_r"], 0.3); to_palette(c["spin_r"], far=True); sharpen(c["spin_r"], 40)
            nb = node("body"); hang(b, nb, "body"); roots.append(nb)
            nf = node("fork", P["head"], tilt); nft = node("fork_turn", P["head"], parent=nf); nft.matrix_world = nf.matrix_world.copy()
            hang(fr, nft, "fork_turn"); roots.append(nf)
            nwr = node("wheel_r", P["axr"]); hang(c["spin_r"], nwr, "wheel_r"); roots.append(nwr)
            use = "parked and passing motorcycles at middle distance (about 12 to 40 metres)"
        else:
            b = join(list(c.values()), "b"); drop_materials(b, {"pal_mechanical", "pal_hardware"}); decimate(b, 0.09); to_palette(b, far=True); sharpen(b, 45)
            nb = node("body"); hang(b, nb, "body"); roots.append(nb)
            use = "far motorcycles (beyond about 40 metres)"
        raw = os.path.join(out_dir, f"{vid}_lod{level}.raw.glb")
        export_glb(raw, roots)
        meshes = []
        def walk(o):
            if o.type == "MESH": meshes.append(o)
            for ch in o.children: walk(ch)
        for r in roots: walk(r)
        lo = [1e9] * 3; hi = [-1e9] * 3
        bpy.context.view_layer.update()
        for o in meshes:
            for vv in o.data.vertices:
                p = unB(o.matrix_world @ vv.co)
                for i in range(3):
                    lo[i] = min(lo[i], p[i]); hi[i] = max(hi[i], p[i])
        facts["lods"].append({"level": level, "use": use, "raw": raw, "triangles_blender": sum(tri_count(m) for m in meshes),
                              "bounds": {"min": [round(x, 4) for x in lo], "max": [round(x, 4) for x in hi]}})
        def kill(o):
            for ch in list(o.children): kill(ch)
            bpy.data.objects.remove(o, do_unlink=True)
        for r in roots: kill(r)

    for level in (0, 1, 2):
        build_level(level)
    facts["meta"] = P["meta"]
    facts["pivots"] = {"fork": list(P["head"]), "rake_rad": P["rake"], "wheel_f": list(P["axf"]), "wheel_r": list(P["axr"]), "swingarm": list(P["pivot"]), "stand": list(P["stand_pivot"])}
    json.dump(facts, open(os.path.join(out_dir, "facts.json"), "w"), indent=1)
    return facts


if __name__ == "__main__":
    vid = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "look"
    P = build_bike(SPECS[vid])
    if mode == "look":
        col = {"superbike_1000": (0.10, 0.42, 0.02), "superbike_600": (0.01, 0.05, 0.42)}[vid]
        mat("paint1").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1)
        acc = {"superbike_1000": (0.42, 0.28, 0.05), "superbike_600": (0.75, 0.75, 0.73)}[vid]
        mat("paint2").node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*acc, 1)
        print("tris", sum(tri_count(o) for o in everything(P)))
        views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["side", "front34", "rear34"]
        for vname in views:
            render(f"work/look/{vid}_{vname}.jpg", vname, size=(960, 600), samples=20, target=(0, 0.55, 0), dist=3.6)
    else:
        package_bike(vid, P, f"work/dist/{vid}")
        print("packaged", vid)
