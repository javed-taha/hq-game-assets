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
    "superbike_1000": dict(name="Supersport motorcycle, litre class, full fairing", WB=1.42, RF=0.300, RR=0.320, HWF=0.060, HWR=0.095,
                           rake=24.0, trail=0.10, scale_w=1.0, tail_up=0.0, mass=200, power_kw=150),
    # middleweight: shorter, slimmer, higher tail
    "superbike_600": dict(name="Supersport motorcycle, middleweight class, full fairing", WB=1.375, RF=0.300, RR=0.315, HWF=0.060, HWR=0.090,
                          rake=23.5, trail=0.097, scale_w=0.94, tail_up=0.03, mass=185, power_kw=90),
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


def build_bike(S):
    reset()
    WB, RF, RR, HWF, HWR = S["WB"], S["RF"], S["RR"], S["HWF"], S["HWR"]
    AXF, AXR = WB / 2, -WB / 2
    rake = math.radians(S["rake"]); u = Vector((0, math.cos(rake), -math.sin(rake)))        # up the steering axis
    sw_ = S["scale_w"]; TU = S["tail_up"]
    k = WB / 1.42                                                                          # stretch along z
    Z = lambda z: z * k

    # ------------------------------------------------------------ the bodywork: fairing, tank, tail and screen
    def panel(name, z0, z1, n, yb, yt, wd, boxy, material, belly=False):
        ZS = [z0 + i * (z1 - z0) / n for i in range(n + 1)]
        rings = []
        for z in ZS:
            b, t, w = yb(z), yt(z), wd(z) * sw_
            H = max(0.01, t - b); yc = (b + t) / 2
            half = []
            for i in range(13):
                a = math.radians(-90 + 180 * i / 12)
                cx = max(0.0, math.cos(a)) ** boxy if 0 < i < 12 else 0.0
                sy = math.sin(a); yy = yc + (H / 2) * math.copysign(abs(sy) ** 0.8, sy)
                f = min(1.0, max(0.0, (yy - b) / H))
                taper = (0.58 + 0.42 * min(1.0, f / 0.5) ** 0.8) if (belly and z < Z(0.37)) else 1.0
                half.append((w * cx * taper, yy))
            rings.append(ring_from_half(half))
        v, f = loft(ZS, rings)
        o = subsurf(new_obj(name, v, f, material), 1); sharpen(o, 26)
        return o

    yb = Curve([(Z(0.77), 0.80), (Z(0.66), 0.70), (Z(0.50), 0.655), (Z(0.41), 0.63), (Z(0.365), 0.42), (Z(0.30), 0.22), (Z(0.10), 0.15), (Z(-0.10), 0.16),
                (Z(-0.20), 0.20), (Z(-0.25), 0.27)])
    ytf = Curve([(Z(0.77), 0.845), (Z(0.69), 0.925), (Z(0.60), 0.97), (Z(0.50), 0.985), (Z(0.40), 0.965), (Z(0.34), 0.88), (Z(0.20), 0.72), (Z(0.0), 0.60),
                 (Z(-0.15), 0.52), (Z(-0.25), 0.47)])
    wdf = Curve([(Z(0.77), 0.03), (Z(0.71), 0.10), (Z(0.58), 0.165), (Z(0.44), 0.205), (Z(0.32), 0.24), (Z(0.10), 0.245), (Z(-0.10), 0.22), (Z(-0.25), 0.165)])
    fairing = panel("fairing", Z(-0.25), Z(0.77), 44, yb, ytf, wdf, 0.36, "paint1", belly=True)
    ybt = Curve([(Z(-0.22), 0.71), (Z(0.0), 0.715), (Z(0.20), 0.775), (Z(0.36), 0.85)])
    yt = Curve([(Z(-0.22), 0.83), (Z(-0.17), 0.865), (Z(-0.09), 0.935), (Z(0.0), 0.978), (Z(0.14), 1.0), (Z(0.28), 0.985), (Z(0.36), 0.95)])
    wdt = Curve([(Z(-0.22), 0.13), (Z(-0.12), 0.15), (Z(-0.02), 0.19), (Z(0.10), 0.225), (Z(0.25), 0.215), (Z(0.36), 0.17)])
    tank = panel("tank", Z(-0.22), Z(0.36), 22, ybt, yt, wdt, 0.48, "paint1")
    ybl = Curve([(Z(-1.02), 0.945 + TU), (Z(-0.85), 0.875 + TU), (Z(-0.60), 0.79 + TU * 0.5), (Z(-0.40), 0.735), (Z(-0.18), 0.70)])
    ytl = Curve([(Z(-1.02), 1.0 + TU), (Z(-0.80), 0.965 + TU), (Z(-0.60), 0.89 + TU * 0.5), (Z(-0.50), 0.835), (Z(-0.34), 0.82), (Z(-0.18), 0.835)])
    wdl = Curve([(Z(-1.02), 0.035), (Z(-0.80), 0.10), (Z(-0.58), 0.135), (Z(-0.40), 0.145), (Z(-0.18), 0.13)])
    tail = panel("tail", Z(-1.02), Z(-0.18), 30, ybl, ytl, wdl, 0.45, "paint1")
    tail.data.materials.append(mat("pal_seat_main"))
    for p in tail.data.polygons:
        c = unB(p.center); nrm = unB(p.normal)
        if nrm[1] > 0.5 and (Z(-0.52) < c[2] < Z(-0.19) or (Z(-0.84) < c[2] < Z(-0.61) and abs(c[0]) < 0.07)):
            p.material_index = 1
    bub = Curve([(Z(0.40), 0.06), (Z(0.47), 0.092), (Z(0.58), 0.05), (Z(0.67), 0.004)])
    wds = Curve([(Z(0.40), 0.14), (Z(0.55), 0.115), (Z(0.67), 0.055)])
    screen = panel("screen", Z(0.40), Z(0.67), 12, lambda z: ytf(z) - 0.014, lambda z: ytf(z) + bub(z), wds, 0.75, "glass")
    shell = join([fairing, tank, tail, screen], "shell")
    bvh = bvh_of(shell)
    body_parts = [shell]
    # lamps: two slanted headlamps on the nose, a tail lamp, a dark intake between the headlamps
    hl = rounded([(0.03, 0.80), (0.150 * sw_, 0.872), (0.135 * sw_, 0.91), (0.032, 0.85)], 0.008)
    body_parts.append(raised(bvh, hl, "z", +1, 0.004, "headlight", h=0.03, name="lamp_l"))
    body_parts.append(raised(bvh, [(-x, y) for (x, y) in hl][::-1], "z", +1, 0.004, "headlight", h=0.03, name="lamp_r"))
    body_parts.append(raised(bvh, rounded([(-0.02, 0.775), (0.02, 0.775), (0.017, 0.815), (-0.017, 0.815)], 0.006), "z", +1, 0.002, "pal_frit", h=0.02, name="intake"))
    body_parts.append(raised(bvh, rounded([(-0.024, 0.955 + TU), (0.024, 0.955 + TU), (0.02, 0.99 + TU), (-0.02, 0.99 + TU)], 0.005), "z", -1, 0.004, "brakelight", h=0.02, name="tail_lamp"))
    # what shows through the gaps: engine, frame spars, under-seat, rear shock
    body_parts.append(rounded_box((-0.155 * sw_, 0.20, Z(-0.21)), (0.155 * sw_, 0.60, Z(0.30)), 0.04, "pal_mechanical", "engine", 2))
    pivot = Vector((0, 0.415, Z(-0.125)))
    head = Vector((0, 0.865, 0.81 + S["trail"] + (AXF - 0.71) - 0.865 * math.tan(rake)))            # a point on the steering axis
    for sx in (-1, 1):
        body_parts.append(beam((sx * 0.12 * sw_, head.y - 0.04, head.z - 0.06), (sx * 0.17 * sw_, pivot.y + 0.12, pivot.z + 0.03), 0.04, 0.11, 0.13, "pal_aluminium", "spar"))
        body_parts.append(beam((sx * 0.15 * sw_, pivot.y + 0.14, pivot.z + 0.01), (sx * 0.15 * sw_, pivot.y - 0.10, pivot.z - 0.01), 0.035, 0.10, 0.08, "pal_aluminium", "pivot_plate"))
        body_parts.append(tube_x(sx * 0.165, sx * 0.255, 0.425, Z(-0.30), 0.011, "pal_hardware", 10, "peg"))
        body_parts.append(beam((sx * 0.165, 0.52, Z(-0.22)), (sx * 0.165, 0.42, Z(-0.31)), 0.012, 0.05, 0.035, "pal_aluminium", "rearset"))
        body_parts.append(seg_tube((sx * 0.185 * sw_, 0.985, Z(0.50)), (sx * 0.275, 1.035, Z(0.505)), 0.008, "pal_black_plastic", 8, "mirror_stalk"))
        body_parts.append(rounded_box((sx * 0.305 - 0.055, 1.008, Z(0.492)), (sx * 0.305 + 0.055, 1.066, Z(0.52)), 0.012, "pal_black_plastic", "mirror", 2))
    body_parts.append(rounded_box((-0.07, 0.58, Z(-0.50)), (0.07, 0.74, Z(-0.22)), 0.02, "pal_black_plastic", "undertray", 2))
    for sx in (-1, 1):
        body_parts.append(beam((sx * 0.11, 0.60, Z(-0.17)), (sx * 0.085, 0.80 + TU * 0.5, Z(-0.72)), 0.022, 0.035, 0.028, "pal_aluminium", "subframe"))
    body_parts.append(seg_tube((0, 0.70, Z(-0.20)), (0, 0.44, Z(-0.30)), 0.028, "pal_hardware", 12, "shock"))
    body_parts.append(rounded_box((-0.075, 0.925, Z(0.395)), (0.075, 0.975, Z(0.455)), 0.012, "pal_black_plastic", "dash", 2))
    # number-plate hanger (blank plate) and the silencer on the right
    body_parts.append(beam((0, 0.84 + TU, Z(-0.94)), (0, 0.70 + TU * 0.5, Z(-1.07)), 0.05, 0.02, 0.02, "pal_black_plastic", "hanger"))
    body_parts.append(rounded_box((-0.09, 0.615 + TU * 0.5, Z(-1.088)), (0.09, 0.735 + TU * 0.5, Z(-1.078)), 0.004, "pal_plate", "plate", 1))
    body_parts.append(seg_tube((-0.175 * sw_, 0.30, Z(-0.22)), (-0.205, 0.47, Z(-0.64)), 0.052, "pal_steel_grey", 18, "silencer", r1=0.06))
    body_parts.append(seg_tube((-0.205, 0.47, Z(-0.64)), (-0.207, 0.478, Z(-0.665)), 0.046, "pal_black_plastic", 18, "silencer_tip", r1=0.036))
    body_parts.append(seg_tube((-0.10, 0.20, Z(0.0)), (-0.175 * sw_, 0.30, Z(-0.22)), 0.028, "pal_steel_grey", 12, "link_pipe"))
    body = join(body_parts, "body"); sharpen(body, 35)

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
        fork.append(seg_tube(axf + o + u * 0.26, axf + o + u * top_s, 0.027, "pal_hardware", 16, "fork_outer"))
        fork.append(seg_tube(axf + o + u * (top_s - 0.02), axf + o + u * (top_s + 0.012), 0.022, "pal_steel_painted", 12, "fork_cap"))
        gx = sx * 0.335
        tp = axf + o + u * (top_s - 0.035)
        fork.append(seg_tube(tp, (gx, tp.y - 0.035, tp.z - 0.085), 0.0125, "pal_steel_painted", 10, "bar"))
        d = (Vector((gx, tp.y - 0.035, tp.z - 0.085)) - tp).normalized()
        g1 = Vector((gx, tp.y - 0.035, tp.z - 0.085)); g0 = g1 - d * 0.125
        fork.append(seg_tube(g0, g1, 0.0175, "pal_black_plastic", 12, "grip"))
        fork.append(seg_tube(g0 + Vector((0, 0.012, 0.03)), g1 + Vector((0, 0.004, 0.04)), 0.005, "pal_hardware", 6, "lever"))
    for s_, th, dp in ((top_s - 0.03, 0.024, 0.085), (top_s - 0.215, 0.03, 0.075)):
        c = axf + u * s_
        cl = rounded_box((-0.135, c.y - th / 2, c.z - dp * 0.75), (0.135, c.y + th / 2, c.z + dp * 0.25), 0.01, "pal_steel_painted", "clamp", 2)
        cb = Vector(B(c)); cl.data.transform(Matrix.Translation(cb) @ Matrix.Rotation(-rake, 4, "X") @ Matrix.Translation(-cb))
        fork.append(cl)
    fork_ob = join(fork, "fork")
    # what rides on the front axle without spinning: sliders, axle clamps, mudguard, calipers
    car_f = []
    for sx in (-1, 1):
        o = Vector((sx * 0.105, 0, 0))
        car_f.append(seg_tube(axf + o + u * 0.02, axf + o + u * 0.30, 0.021, "pal_chrome", 14, "slider"))
        car_f.append(rounded_box((sx * 0.105 - 0.024, RF - 0.045, AXF - 0.035), (sx * 0.105 + 0.024, RF + 0.055, AXF + 0.035), 0.01, "pal_steel_painted", "axle_clamp", 2))
        car_f.append(rounded_box((sx * 0.082 - 0.022, RF - 0.035, AXF - 0.165), (sx * 0.082 + 0.022, RF + 0.055, AXF - 0.095), 0.008, "pal_hardware", "caliper_f", 2))
    car_f.append(arc_shell(RF, AXF, RF + 0.018, 38, 152, HWF + 0.008, 0.03, "paint1", "mudguard_f"))
    car_f.append(seg_tube((-0.13, RF, AXF), (0.13, RF, AXF), 0.011, "pal_hardware", 10, "axle_f"))
    carrier_f = join(car_f, "carrier_f")
    spin_f = join([bike_tyre(RF, HWF, 0.215), build_rim(0.215, 0.047, "alloy5", offset=0.047, finish="pal_rim_dark"),
                   disc(0.078, 0.158, 0.095, 0.005), disc(-0.078, 0.158, 0.095, 0.005)], "spin_f")
    spin_f.location = Vector(B((0, RF, AXF))); bake_transform(spin_f)

    # ------------------------------------------------------------ rear end (swings about the pivot)
    axr = Vector((0, RR, AXR))
    sa = []
    for sx in (-1, 1):
        sa.append(beam((sx * 0.125, pivot.y, pivot.z), (sx * 0.135, RR, AXR + 0.03), 0.034, 0.10, 0.065, "pal_aluminium", "arm"))
        sa.append(rounded_box((sx * 0.135 - 0.02, RR - 0.04, AXR - 0.05), (sx * 0.135 + 0.02, RR + 0.04, AXR + 0.06), 0.008, "pal_aluminium", "axle_block", 2))
    sa.append(rounded_box((-0.125, pivot.y - 0.055, pivot.z - 0.17), (0.125, pivot.y + 0.03, pivot.z - 0.07), 0.012, "pal_aluminium", "brace", 2))
    sa.append(arc_shell(RR, AXR, RR + 0.03, 70, 150, HWR + 0.012, 0.03, "pal_black_plastic", "hugger", n=10))
    sa.append(beam((0.152, pivot.y + 0.035, pivot.z + 0.07), (0.152, RR + 0.085, AXR), 0.012, 0.022, 0.022, "pal_mechanical", "chain_top"))
    sa.append(beam((0.152, pivot.y - 0.045, pivot.z + 0.07), (0.152, RR - 0.085, AXR), 0.012, 0.022, 0.022, "pal_mechanical", "chain_low"))
    sa.append(rounded_box((-0.125, RR - 0.03, AXR + 0.06), (-0.085, RR + 0.05, AXR + 0.13), 0.008, "pal_hardware", "caliper_r", 2))
    sa.append(seg_tube((-0.15, RR, AXR), (0.15, RR, AXR), 0.012, "pal_hardware", 10, "axle_r"))
    swingarm = join(sa, "swingarm")
    spin_r = join([bike_tyre(RR, HWR, 0.215), build_rim(0.215, 0.076, "alloy5", offset=0.076, finish="pal_rim_dark"),
                   disc(-0.105, 0.11, 0.06, 0.005), disc(0.152, 0.10, 0.045, 0.008, "pal_mechanical")], "spin_r")
    spin_r.location = Vector(B((0, RR, AXR))); bake_transform(spin_r)

    grip = (0.335, float((axf + u * (top_s - 0.035)).y - 0.035 + 0.0), float((axf + u * (top_s - 0.035)).z - 0.085 - 0.0))
    P = dict(body=body, stand=stand, stand_pivot=stand_pivot, fork=fork_ob, carrier_f=carrier_f, spin_f=spin_f, swingarm=swingarm, spin_r=spin_r,
             head=tuple(head), rake=rake, axf=tuple(axf), axr=tuple(axr), pivot=tuple(pivot),
             meta=dict(wheelbase_m=round(WB, 3), rake_deg=S["rake"], trail_m=S["trail"], front_wheel_radius_m=RF, rear_wheel_radius_m=RR,
                       front_tyre_width_m=2 * HWF, rear_tyre_width_m=2 * HWR,
                       seat=[0.0, round(ytl(Z(-0.34)), 3), round(Z(-0.34), 3)], pillion_seat=[0.0, round(ytl(Z(-0.70)), 3), round(Z(-0.70), 3)],
                       grip_left=[round(grip[0] - 0.06, 3), round(grip[1] + 0.012, 3), round(grip[2] + 0.03, 3)],
                       peg_left=[0.21, 0.437, round(Z(-0.30), 3)], tank_top=[0.0, round(yt(Z(0.12)), 3), round(Z(0.12), 3)],
                       screen_top=[0.0, round(ytf(Z(0.44)) + 0.09, 3), round(Z(0.44), 3)], stand_foot=[0.315, 0.056, round(Z(-0.10), 3)],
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
        print("tris", sum(tri_count(o) for o in everything(P)))
        views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["side", "front34", "rear34"]
        for vname in views:
            render(f"work/look/{vid}_{vname}.jpg", vname, size=(960, 600), samples=20, target=(0, 0.55, 0), dist=3.6)
    else:
        package_bike(vid, P, f"work/dist/{vid}")
        print("packaged", vid)
