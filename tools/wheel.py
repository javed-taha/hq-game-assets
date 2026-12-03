"""Wheels: tyre, rim, brake disc and caliper, built about the origin with the axle along x and the outer face at +x."""
import math
from core import *


def lathe(profile, seg, closed=False, radius_fn=None):
    """Spin a profile [(x, r), ...] round the x axis. radius_fn(i_profile, i_seg, r) may nudge the radius (tread blocks)."""
    n = len(profile)
    verts, faces = [], []
    for s in range(seg):
        a = 2 * math.pi * s / seg
        for i, (x, r) in enumerate(profile):
            rr = radius_fn(i, s, r) if radius_fn else r
            verts.append((x, rr * math.cos(a), rr * math.sin(a)))
    last = n if closed else n - 1
    for s in range(seg):
        t = (s + 1) % seg
        for i in range(last):
            k = (i + 1) % n
            faces.append((s * n + i, s * n + k, t * n + k, t * n + i))
    return verts, faces


def arc(cx, cy, r, a0, a1, k):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / k)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / k))) for i in range(k + 1)]


def build_tyre(R, hw, Rr, seg=54, lugs=True, tread_depth=0.009):
    """R outer radius, hw half width, Rr rim (bead) radius."""
    side_h = R - Rr
    sr = min(0.035, hw * 0.35)                                   # shoulder rounding
    # half profile from the bead (inner edge of the sidewall) to the tread centre, x >= 0 is the outer face
    half = [(hw * 0.74, Rr - 0.004), (hw * 0.80, Rr + 0.012), (hw * 0.93, Rr + side_h * 0.28), (hw, Rr + side_h * 0.55), (hw * 0.985, Rr + side_h * 0.80)]
    half += [(x, y) for (x, y) in arc(hw - sr - 0.004, R - sr, sr, 10, 86, 3)]
    tw = hw - sr - 0.004                                         # half width of the flat tread
    g = 0.011                                                    # groove half width
    xs = [tw * 0.94, tw * 0.62 + g, tw * 0.62 - g, tw * 0.22 + g, tw * 0.22 - g, 0.0]
    tread = []
    for j, x in enumerate(xs):
        tread.append((x, R))
        if j in (1, 3):                                          # drop into a groove
            tread.append((x - 0.002, R - tread_depth)); tread.append((xs[j + 1] + 0.002, R - tread_depth))
    half += tread
    full = half + [(-x, r) for (x, r) in half[-2::-1]]
    n_side = 5 + 4                                               # indices of sidewall + shoulder points on each side
    tread_lo, tread_hi = n_side, len(full) - n_side - 1

    def nudge(i, s, r):
        if not lugs:
            return r
        shoulder = (n_side - 4 <= i <= n_side + 1) or (len(full) - n_side - 2 <= i <= len(full) - n_side + 3)
        if shoulder and s % 3 == 2 and r > R - 0.03:
            return r - tread_depth * 0.9
        centre = tread_lo + 2 < i < tread_hi - 2
        if centre and (s + (1 if i > len(full) // 2 else 0)) % 4 == 3 and r > R - 0.002:
            return r - tread_depth * 0.6
        return r

    v, f = lathe(full, seg, radius_fn=nudge)
    ob = new_obj("tyre", v, f, "pal_tyre_wall")
    me = ob.data; me.materials.append(mat("pal_tyre_tread"))
    for p in me.polygons:
        c = p.center                                             # Blender coords: x axial, radius in (y, z)
        if math.hypot(c.y, c.z) > R - sr * 0.75:
            p.material_index = 1
    sharpen(ob, 28)
    return ob


def build_rim(Rr, hw, style="alloy6", seg=36, offset=0.02, finish="pal_rim_bright", dark="pal_rim_dark"):
    """The wheel: barrel, lip, spokes or a steel dish, hub and nuts. The outer face sits near x = hw - offset."""
    xo = hw * 0.74                                               # where the tyre bead sits
    face_x = xo - offset
    barrel = [(-xo, Rr - 0.004), (-xo, Rr + 0.014), (-xo + 0.012, Rr + 0.014), (-xo + 0.02, Rr - 0.012), (-xo + 0.05, Rr - 0.03),
              (xo - 0.05, Rr - 0.03), (xo - 0.02, Rr - 0.012), (xo - 0.012, Rr + 0.014), (xo, Rr + 0.014), (xo + 0.004, Rr - 0.002), (xo - 0.006, Rr - 0.02), (face_x, Rr - 0.035)]
    v, f = lathe(barrel, seg)
    parts = [new_obj("barrel", v, f, finish)]
    hub_r = 0.085 if Rr > 0.2 else 0.07
    if style.startswith("alloy"):
        n = int(style[5:])
        r0, r1 = hub_r * 0.8, Rr - 0.03
        for k in range(n):
            a = 2 * math.pi * k / n
            w0, w1, th = 0.075 if n <= 6 else 0.045, 0.05 if n <= 6 else 0.03, 0.034
            # a tapered spoke, bowed in at the hub, lying along +y before it is turned into place
            sp = []
            for (r, w, x) in ((r0, w0, face_x - 0.018), ((r0 + r1) / 2, (w0 + w1) / 2, face_x - 0.006), (r1, w1, face_x + 0.004)):
                sp += [(x, r, -w / 2), (x, r, w / 2), (x - th, r, w / 2 * 0.7), (x - th, r, -w / 2 * 0.7)]
            fc = [(0, 1, 2, 3), (11, 10, 9, 8)]
            for s in (0, 4):
                for j in range(4):
                    fc.append((s + j, s + 4 + j, s + 4 + (j + 1) % 4, s + (j + 1) % 4))
            ca, sa = math.cos(a), math.sin(a)
            sp = [(x, y * ca - z * sa, y * sa + z * ca) for (x, y, z) in sp]
            o = new_obj("spoke", sp, fc, finish)
            parts.append(bevel(o, 0.006, 2, 50))
        hub = [(face_x - 0.05, 0.001), (face_x - 0.05, hub_r), (face_x - 0.004, hub_r), (face_x + 0.004, hub_r * 0.86), (face_x + 0.008, hub_r * 0.45), (face_x + 0.008, 0.001)]
        v, f = lathe(hub, 24); parts.append(new_obj("hub", v, f, finish))
        cap = [(face_x + 0.008, hub_r * 0.45), (face_x + 0.014, hub_r * 0.4), (face_x + 0.016, 0.001)]
        v, f = lathe(cap, 16); parts.append(new_obj("cap", v, f, dark))
        nuts = n if n in (5, 6) else 5
    else:                                                        # steel dish with hand holes (work trucks)
        dish = [(face_x - 0.03, Rr - 0.035), (face_x + 0.01, Rr * 0.72), (face_x - 0.035, Rr * 0.45), (face_x - 0.02, hub_r * 1.15), (face_x - 0.02, hub_r * 0.5), (face_x + 0.03, hub_r * 0.42), (face_x + 0.035, 0.001)]
        v, f = lathe(dish, seg)
        d = new_obj("dish", v, f, finish)
        for k in range(8 if style == "steel8" else 5):
            a = 2 * math.pi * (k + 0.5) / (8 if style == "steel8" else 5)
            r = Rr * 0.60
            hole = cylinder_x(-1, 1, r * math.cos(a), r * math.sin(a), 0.026, 12, dark)
            boolean(d, hole, "DIFFERENCE")
        parts.append(d)
        nuts = 8 if style == "steel8" else 5
    for k in range(nuts):
        a = 2 * math.pi * k / nuts
        r = hub_r * 0.66
        nx = face_x + (0.004 if style.startswith("alloy") else -0.02)
        parts.append(cylinder_x(nx, nx + 0.014, r * math.cos(a), r * math.sin(a), 0.011, 6, "pal_hardware"))
    # a dark back wall so the wheel is not see-through between the spokes
    back = [(face_x - 0.075, Rr - 0.03), (face_x - 0.075, 0.001)]
    v, f = lathe(back, 24); parts.append(new_obj("back", v, f, "pal_mechanical"))
    rim = join(parts, "rim")
    sharpen(rim, 35)
    return rim


def build_brake(Rr, hw, offset=0.02):
    face_x = hw * 0.74 - offset
    rd = Rr * 0.74
    disc = [(face_x - 0.07, 0.03), (face_x - 0.07, rd), (face_x - 0.045, rd), (face_x - 0.045, 0.03)]
    v, f = lathe(disc, 24, closed=True)
    d = new_obj("disc", v, f, "pal_disc"); sharpen(d, 30)
    cal = rounded_box((face_x - 0.085, rd * 0.42, -rd * 0.42 - 0.02), (face_x - 0.03, rd * 1.06, -rd * 0.42 + 0.085), 0.008, "pal_caliper", "caliper")
    return d, cal


def build_wheel(R=0.42, hw=0.14, Rr=0.235, style="alloy6", finish="pal_rim_bright", lugs=True, offset=0.02):
    """Returns (spin, caliper): two objects about the origin, outer face at +x."""
    tyre = build_tyre(R, hw, Rr, lugs=lugs)
    rim = build_rim(Rr, hw, style, finish=finish, offset=offset)
    disc, cal = build_brake(Rr, hw, offset)
    spin = join([tyre, rim, disc], "wheel_spin")
    return spin, cal


if __name__ == "__main__":
    import sys
    reset()
    spin, cal = build_wheel()
    print("wheel tris", tri_count(spin), tri_count(cal))
    s2, c2 = build_wheel(R=0.34, hw=0.11, Rr=0.215, style="alloy5", lugs=False)
    for o in (s2, c2):
        o.location = (0, -0.95, 0)
    s3, c3 = build_wheel(R=0.44, hw=0.125, Rr=0.25, style="steel8", finish="pal_white_paint", offset=-0.03)
    for o in (s3, c3):
        o.location = (0, 0.95, 0)
    for o in (spin, s2, s3, cal, c2, c3):
        o.location.z += 0.45
    render("work/look/wheels.jpg", (1, 0.15, 0.25), size=(1000, 460), samples=24, target=(0, 0.45, 0), dist=4.2)
