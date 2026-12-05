"""Closed-bodied cars (sedan, sport utility vehicle, hatchback, van) from a specification.

Usage:  python car.py <id> look [views]     renders out/<id>_<view>.jpg
        python car.py <id> pack             writes dist/<id>/ (three levels of detail, baked shading, facts)
The specifications are in specs.py.
"""
import sys, time, json, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *
from body import *
from parts import *
from wheel import build_wheel
from mathutils import Matrix


def build_car(S, log=True, stage=None):
    T0 = time.time()
    def tick(msg, ob=None):
        if log:
            print(f"[{time.time() - T0:6.1f}s] {msg}" + (f"  tris={tri_count(ob)}" if ob else ""), flush=True)
    reset()
    AXF, AXR = S["AXF"], S["AXR"]
    BELT = S["BELT"]
    WR, WHW, WRIM, WY, TRACK = S["wheel"]
    ARCH_R, ARCH_Y = S["arch"]
    FLOOR, SEAT_Y = S["FLOOR"], S["SEAT_Y"]

    lower = build_lower(S["LOWER"]); green = build_green(S["GREEN"])
    shell = boolean(lower, green, "UNION"); shell.name = "shell"
    sharpen(shell, 30)
    skin = copy(shell, "skin"); skin.hide_render = True
    bvh = bvh_of(skin)
    tick("skin", shell)

    # glass, taken from the skin before anything is cut
    g_ws = glass_pane(bvh, S["windscreen"], "z", +1, frit=0.03)
    g_back = glass_pane(bvh, S["backlight"], "z", -1, frit=0.03)
    sides = S["side_windows"]
    g_fl = glass_pane(bvh, sides[0], "x", +1, frit=0.0)
    side_l = [glass_pane(bvh, o, "x", +1, frit=0.0) for o in sides[1:]]
    side_r = [mirror_x(o) for o in side_l]

    # cabin space
    C_ = S["cavity"]
    cg = dict(S["GREEN"]); cg.update(C_["green"])
    cav = build_green(cg); set_material(cav, "pal_headliner")
    cav_low = rounded_box(C_["low"][0], C_["low"][1], 0.05, "pal_interior_dark", "cav_low", 2)
    for (z0, z1, ytop, xin) in C_.get("guards", []):
        for sx in (1, -1):
            boolean(cav_low, box((min(sx * xin, sx * 1.2), 0.0, z0), (max(sx * xin, sx * 1.2), ytop, z1)), "DIFFERENCE")
    boolean(cav, cav_low, "UNION")
    boolean(shell, cav, "DIFFERENCE")
    for o in sides:
        boolean(shell, prism(o, "x", -1.3, 1.3, "pal_black_plastic"), "DIFFERENCE")
    boolean(shell, prism(S["windscreen"], "z", S["ws_cut"][0], S["ws_cut"][1], "pal_black_plastic"), "DIFFERENCE")
    boolean(shell, prism(S["backlight"], "z", S["back_cut"][0], S["back_cut"][1], "pal_black_plastic"), "DIFFERENCE")
    tick("cabin and windows", shell)

    for z in (AXF, AXR):
        cyl = cylinder_x(-1.3, 1.3, ARCH_Y, z, ARCH_R, 44, "pal_underbody")
        boolean(cyl, box((-S.get("well_x", 0.52), 0, z - 0.7), (S.get("well_x", 0.52), 1.3, z + 0.7)), "DIFFERENCE")
        boolean(shell, cyl, "DIFFERENCE")

    # sunk panels and shut lines
    for (outline, axis, side, depth, material, h) in S.get("pockets", []):
        shell = pocket(shell, bvh, outline, axis, side, depth, material, h=h)
    for (path, axis, side) in S.get("grooves", []):
        shell = groove(shell, bvh, path, axis, side)
    for s in (+1, -1):
        for path in S.get("side_grooves", []):
            shell = groove(shell, bvh, path, "x", s)
        for (outline, depth, material) in S.get("side_pockets", []):
            shell = pocket(shell, bvh, outline, "x", s, depth, material, h=0.15)
    for (outline, axis, side) in S.get("ring_grooves", []):
        shell = ring_groove(shell, bvh, outline, axis, side)
    tick("lines", shell)

    # front doors
    door_f = S["door_f"]
    door_l = copy(shell, "door_l")
    boolean(door_l, prism(door_f, "x", 0.45, 1.4, "pal_interior_dark"), "INTERSECT")
    boolean(shell, prism(grown(door_f, 0.004), "x", 0.45, 1.4, "pal_interior_dark"), "DIFFERENCE")
    boolean(shell, prism(grown(door_f, 0.004), "x", -1.4, -0.45, "pal_interior_dark"), "DIFFERENCE")

    # build stages for the plant floor: the bare welded shell (body in white) and the painted body.
    # Doors hung, no glass, no trim, no wheels; one material.
    if stage in ("biw", "painted"):
        door_r = mirror_x(door_l, "door_r")
        for g in [g_ws, g_back, g_fl] + side_l + side_r:
            bpy.data.objects.remove(g, do_unlink=True)
        body = join([shell, door_l, door_r], "body")
        set_material(body, "pal_aluminium" if stage == "biw" else "paint1")
        sharpen(body, 32)
        tick("stage " + stage, body)
        return dict(body=body, meta=dict(stage=stage)), skin

    # cladding that follows the skin
    extras = []
    def region(spec, sx=1):
        kind = spec[0]
        lo, hi = list(spec[1]), list(spec[2])
        if sx < 0:
            lo[0], hi[0] = -hi[0], -lo[0]
        if kind == "box":
            return box(lo, hi)
        return rounded_box(lo, hi, spec[3], None, "r", 2)
    for (d, spec, material) in S.get("clads", []):
        extras.append(clad(skin, d, region(spec), material))
    for (d, spec, material) in S.get("clads_both", []):
        for sx in (1, -1):
            extras.append(clad(skin, d, region(spec, sx), material))
    fl = S.get("flare")
    if fl:
        extra_r, proud, cut_y, material = fl
        for z in (AXF, AXR):
            ring = cylinder_x(-1.3, 1.3, ARCH_Y, z, ARCH_R + extra_r, 44)
            boolean(ring, cylinder_x(-1.4, 1.4, ARCH_Y, z, ARCH_R + 0.001, 44), "DIFFERENCE")
            boolean(ring, box((-0.6, -1, -9), (0.6, 3, 9)), "DIFFERENCE")
            boolean(ring, box((-2, -1, -9), (2, cut_y, 9)), "DIFFERENCE")
            extras.append(clad(skin, proud, ring, material, "flare"))
    for (outline, axis, side, height, material, lift) in S.get("raised", []):
        extras.append(raised(bvh, outline, axis, side, height, material, lift=lift, h=0.08))
    for (outline, axis, side, height, material, lift) in S.get("raised_both", []):
        extras.append(raised(bvh, outline, axis, side, height, material, lift=lift, h=0.1))
        extras.append(raised(bvh, flip_u(outline), axis, side, height, material, lift=lift, h=0.1))
    tick("cladding")

    hm = S.get("handle_material", "paint1")
    h_f = raised(bvh, S["handle_f"], "x", +1, 0.02, hm, h=0.05, name="handle_f")
    mx, my, mz, mreach, mh, mw, mmat = S["mirror"]
    mir = mirror_unit(mx, my, mz, reach=mreach, height=mh, width=mw, material=mmat)
    door_l = join([door_l, h_f, mir, g_fl], "door_l")
    if S.get("handle_r"):
        h_r = raised(bvh, S["handle_r"], "x", +1, 0.02, hm, h=0.05, name="handle_r")
        extras += [h_r, mirror_x(h_r)]

    # cabin fittings
    I = S["interior"]
    extras.append(rounded_box(I["dash"][0], I["dash"][1], 0.06, "pal_interior_dark", "dash", 3))
    extras.append(rounded_box(I["binnacle"][0], I["binnacle"][1], 0.03, "pal_interior_dark", "binnacle", 2))
    extras.append(rounded_box(I["console"][0], I["console"][1], 0.03, "pal_interior_dark", "console", 2))
    sm = I.get("seat_material", "pal_seat_grey")
    dx, dz = I["driver"]
    extras += [seat(dx, SEAT_Y, dz, material=sm), seat(-dx, SEAT_Y, dz, material=sm)]
    if I.get("bench"):
        bx, bz = I["bench"]
        extras.append(bench(-bx, bx, SEAT_Y, bz, material=sm))
    for (lo, hi, material) in I.get("boxes", []):
        extras.append(box(lo, hi, material))
    sw = steering_wheel(rim_r=0.185)

    # running gear
    for u in S.get("under", []):
        if u[0] == "box":
            extras.append(box(u[1], u[2], u[3]))
        elif u[0] == "tube_x":
            extras.append(tube_x(*u[1:]))
        else:
            extras.append(tube_z(*u[1:]))
    body = join([shell, g_ws, g_back] + side_l + side_r + extras, "body")
    sharpen(body, 32)
    tick("body joined", body)

    style, lugs = S.get("wheel_style", ("alloy5", False))
    spin, cal = build_wheel(R=WR, hw=WHW, Rr=WRIM, style=style, lugs=lugs)
    WHEEL_POS = {"wheel_fl": (TRACK, WY, AXF), "wheel_fr": (-TRACK, WY, AXF), "wheel_rl": (TRACK, WY, AXR), "wheel_rr": (-TRACK, WY, AXR)}
    meta = dict(S.get("meta", {})); meta.update(wheel_radius_m=WR, tyre_width_m=2 * WHW, seat_y=SEAT_Y, floor_y=FLOOR, driver_x=dx, driver_z=dz, belt=BELT)
    PK = dict(body=body, door_l=door_l, door_pivot=S["door_pivot"], sw=sw, sw_centre=I["sw"], sw_tilt=math.radians(I.get("sw_tilt_deg", 24)),
              spin=spin, cal=cal, wheel_pos=WHEEL_POS, meta=meta)
    return PK, skin


if __name__ == "__main__":
    import specs
    vid = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "look"
    S = specs.SPECS[vid]()
    if mode == "stage":
        st = sys.argv[3]
        PK, skin = build_car(S, stage=st)
        views = sys.argv[4].split(",") if len(sys.argv) > 4 else ["front34", "rear34"]
        for v in views:
            render(f"work/look/{vid}_{st}_{v}.jpg", v, size=(960, 600), samples=20, target=S.get("look_at", (0, 0.8, -0.05)), dist=S.get("look_dist", 9.0))
        sys.exit(0)
    if mode == "shell":
        from package import package_shell
        PK, skin = build_car(S, stage="painted")
        bpy.data.objects.remove(skin, do_unlink=True)
        f = package_shell(vid + "_shell", PK["body"], f"work/dist/{vid}_shell")
        print("packaged", vid + "_shell", [(l["level"], l["triangles_blender"]) for l in f["lods"]])
        sys.exit(0)
    PK, skin = build_car(S)
    if mode == "look":
        from package import _place_wheels
        door_r = mirror_x(PK["door_l"], "door_r")
        ws = _place_wheels(PK["spin"], PK["cal"], PK["wheel_pos"])
        PK["spin"].hide_render = True; PK["cal"].hide_render = True
        PK["sw"].rotation_euler = (Matrix.Rotation(PK["sw_tilt"], 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")).to_euler(); PK["sw"].location = Vector(B(PK["sw_centre"]))
        views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["front34", "rear34", "side"]
        for v in views:
            render(f"work/look/{vid}_{v}.jpg", v, size=(960, 600), samples=20, target=S.get("look_at", (0, 0.8, -0.05)), dist=S.get("look_dist", 9.0))
    else:
        from package import package
        bpy.data.objects.remove(skin, do_unlink=True)
        f = package(vid, PK, f"work/dist/{vid}")
        print("packaged", vid)
