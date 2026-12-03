"""Full-size crew-cab pickup (generic design, no badges). Run: python truck.py [stage]"""
import sys, time, json, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *
from body import *
from parts import *
from wheel import build_wheel
from mathutils import Matrix

T0 = time.time()
def tick(msg, ob=None):
    print(f"[{time.time() - T0:6.1f}s] {msg}" + (f"  tris={tri_count(ob)}" if ob else ""), flush=True)

reset()
ZF, ZR = 2.86, -3.06
AXF, AXR = 1.85, -1.85
W = 1.015
BELT, ROOF = 1.40, 1.92
WR, WHW, WRIM, WY, TRACK = 0.42, 0.14, 0.262, 0.42, 0.865       # wheel radius, half width, rim radius, centre height, centre x
ARCH_R, ARCH_Y = 0.535, 0.44
FLOOR, SEAT_Y = 0.60, 0.92

LOWER = dict(
    z_rear=ZR, z_front=ZF, cap_rear=(0.07, 3.4), cap_front=(0.12, 3.2), cap_mid=0.55,
    yb=[(ZR, 0.60), (-2.5, 0.56), (-1.3, 0.42), (1.2, 0.42), (2.3, 0.47), (ZF, 0.52)],
    ys=[(ZR, 1.445), (-1.43, 1.445), (-1.35, 1.40), (1.0, 1.385), (1.7, 1.375), (2.55, 1.35), (ZF, 1.335)],
    yt=[(ZR, 1.445), (-1.43, 1.445), (-1.35, 1.40), (1.0, 1.425), (1.7, 1.42), (2.55, 1.395), (ZF, 1.375)],
    w=[(ZR, 0.99), (-2.6, 1.008), (-1.0, W), (1.6, W), (2.4, 1.0), (ZF, 0.945)],
    wb=[(ZR, 0.955), (-2.6, 0.972), (-1.0, 0.98), (1.6, 0.98), (2.4, 0.965), (ZF, 0.915)],
    tuck=[(ZR, 0.012), (-1.43, 0.012), (-1.3, 0.02), (1.0, 0.02), (ZF, 0.028)],
    rt=[(ZR, 0.03), (-1.43, 0.03), (-1.3, 0.05), (1.0, 0.065), (ZF, 0.08)],
    rb=0.07, ywm=1.02,
)
GREEN = dict(
    y0=BELT - 0.07, ybelt=BELT, yroof=ROOF, rr=0.085,
    z_rear=-1.36, z_front=1.02, cap_rear=(0.075, 3.0),
    wg=0.985, wr=0.83,
    yr=[(-1.36, 1.905), (-0.6, 1.925), (0.2, 1.92), (0.42, 1.905), (0.50, 1.87), (1.0, 1.41), (1.02, 1.39)],
    crown=[(-1.36, 0.03), (0.2, 0.035), (0.50, 0.09), (0.92, 0.10), (1.02, 0.03)],
)

lower = build_lower(LOWER)
green = build_green(GREEN)
shell = boolean(lower, green, "UNION"); shell.name = "shell"
sharpen(shell, 30)
skin = copy(shell, "skin"); skin.hide_render = True
bvh = bvh_of(skin)
tick("skin", shell)

# ---------------------------------------------------------------- glass (taken from the skin before anything is cut)
def ws_z(y):                                    # where the windscreen skin is, in side view
    return 1.0 - (y - 1.41) * (0.5 / 0.46)
WIN_Y0, WIN_Y1 = BELT + 0.05, ROOF - 0.07
win_f = rounded([(ws_z(WIN_Y0) - 0.115, WIN_Y0), (ws_z(WIN_Y1) - 0.105, WIN_Y1), (-0.14, WIN_Y1), (-0.14, WIN_Y0)], 0.035)
win_r = rounded([(-0.28, WIN_Y0), (-0.28, WIN_Y1), (-1.05, WIN_Y1), (-1.13, WIN_Y0)], 0.035)
windscreen = rounded([(-0.87, 1.475), (0.87, 1.475), (0.715, 1.895), (-0.715, 1.895)], 0.05)
backlight = rounded([(-0.74, 1.50), (0.74, 1.50), (0.70, 1.85), (-0.70, 1.85)], 0.05)

g_ws = glass_pane(bvh, windscreen, "z", +1, frit=0.03)
g_back = glass_pane(bvh, backlight, "z", -1, frit=0.025)
g_fl = glass_pane(bvh, win_f, "x", +1, frit=0.0)
g_rl = glass_pane(bvh, win_r, "x", +1, frit=0.0)
g_fr = mirror_x(g_fl, "glass_fr"); g_rr = mirror_x(g_rl, "glass_rr")
tick("glass")

# ---------------------------------------------------------------- cabin space
cg = dict(GREEN); cg.update(y0=BELT - 0.2, wg=0.985 - 0.07, wr=0.83 - 0.06, rr=0.06, z_rear=-1.29, z_front=0.93, cap_rear=(0.05, 3.0),
          yr=[(z, y - 0.045) for (z, y) in GREEN["yr"]])
cav = build_green(cg); set_material(cav, "pal_headliner")
cav_low = rounded_box((-0.93, FLOOR, -1.275), (0.93, BELT + 0.02, 0.915), 0.05, "pal_interior_dark", "cav_low", 2)
boolean(cav, cav_low, "UNION")
boolean(shell, cav, "DIFFERENCE")
tick("cabin", shell)

# window openings
for o, axis, a0, a1 in ((win_f, "x", -1.3, 1.3), (win_r, "x", -1.3, 1.3), (windscreen, "z", 0.42, 1.25), (backlight, "z", -1.5, -1.2)):
    boolean(shell, prism(o, axis, a0, a1, "pal_black_plastic"), "DIFFERENCE")
tick("windows", shell)

# ---------------------------------------------------------------- wheel arches and bed
for z in (AXF, AXR):
    cyl = cylinder_x(-1.3, 1.3, ARCH_Y, z, ARCH_R, 44, "pal_underbody")
    boolean(cyl, box((-0.60, 0, z - 0.7), (0.60, 1.3, z + 0.7)), "DIFFERENCE")
    boolean(shell, cyl, "DIFFERENCE")
bed = rounded_box((-0.80, 0.92, -3.0), (0.80, 1.7, -1.45), 0.03, "pal_bedliner", "bed", 2)
for sx in (1, -1):
    hump = rounded_box((min(sx * 0.56, sx * 0.9), 0.80, AXR - 0.62), (max(sx * 0.56, sx * 0.9), 1.03, AXR + 0.62), 0.05, "pal_bedliner", "hump", 2)
    boolean(bed, hump, "DIFFERENCE")
boolean(shell, bed, "DIFFERENCE")
tick("arches+bed", shell)

# ---------------------------------------------------------------- sunk panels and shut lines
P = lambda outline, axis, side, depth, m, **k: pocket(shell, bvh, outline, axis, side, depth, m, **k)
# front face (looking from the front): grille, lamps
grille = rounded([(-0.56, 0.84), (0.56, 0.84), (0.60, 1.275), (-0.60, 1.275)], 0.04)
P(grille, "z", +1, 0.035, "pal_black_plastic", h=0.08)
shell = groove(shell, bvh, [(-0.77, 1.43), (-0.77, 0.86), (0.77, 0.86), (0.77, 1.43)], "z", -1)
P(rounded([(-0.10, 1.31), (0.10, 1.31), (0.10, 1.37), (-0.10, 1.37)], 0.015), "z", -1, 0.015, "pal_black_plastic", h=0.1)
P(rounded([(-0.13, 1.84), (0.13, 1.84), (0.13, 1.868), (-0.13, 1.868)], 0.008), "z", -1, 0.006, "brakelight", h=0.1)
tick("faces", shell)
# top: bonnet shut line and the black tray under the wipers
shell = groove(shell, bvh, [(0.83, 1.01), (0.83, 2.45), (0.77, 2.66), (-0.77, 2.66), (-0.83, 2.45), (-0.83, 1.01)], "y", +1)
P([(-0.86, 0.955), (0.86, 0.955), (0.86, 1.035), (-0.86, 1.035)], "y", +1, 0.012, "pal_black_plastic", h=0.12)
# sides: door shut lines, pillar blackout, fuel flap
door_f = [(0.945, 0.48), (0.945, 1.41), (ws_z(1.885) - 0.055, 1.885), (-0.21, 1.885), (-0.21, 0.48)]
rear_door_line = [(-0.214, 1.885), (-1.12, 1.885), (-1.19, 1.42), (-1.19, 0.48), (-0.214, 0.48)]
pillar_b = [(-0.28, WIN_Y0), (-0.14, WIN_Y0), (-0.14, WIN_Y1), (-0.28, WIN_Y1)]
for s in (+1, -1):
    shell = groove(shell, bvh, rear_door_line, "x", s)
    P(grown(pillar_b, 0.012), "x", s, 0.004, "pal_frit", h=0.15)
fuel = rounded([(-1.70, 1.08), (-1.52, 1.08), (-1.52, 1.26), (-1.70, 1.26)], 0.04)
shell = ring_groove(shell, bvh, fuel, "x", +1)
tick("lines", shell)

# ---------------------------------------------------------------- front doors
def door_cut(outline, x0, x1):
    return prism(outline, "x", x0, x1, "pal_interior_dark")
door_l = copy(shell, "door_l")
boolean(door_l, door_cut(door_f, 0.5, 1.4), "INTERSECT")
boolean(shell, door_cut(grown(door_f, 0.004), 0.5, 1.4), "DIFFERENCE")
boolean(shell, door_cut(grown(door_f, 0.004), -1.4, -0.5), "DIFFERENCE")
tick("doors", shell)

# ---------------------------------------------------------------- cladding that follows the skin
def region_box(lo, hi):
    return box(lo, hi)
extras = []
# bumpers
bf = clad(skin, 0.04, rounded_box((-1.2, 0.50, 2.36), (1.2, 0.80, 3.2), 0.03, None, "r", 2), "pal_chrome", "bumper_f")
br = clad(skin, 0.045, rounded_box((-1.2, 0.585, -3.3), (1.2, 0.83, -2.42), 0.03, None, "r", 2), "pal_chrome", "bumper_r")
# lower valance and air dam, black
val = clad(skin, 0.02, box((-1.2, 0.3, 2.36), (1.2, 0.515, 3.2)), "pal_black_plastic", "valance")
extras += [bf, br, val]
# arch flares
for z in (AXF, AXR):
    ring = cylinder_x(-1.3, 1.3, ARCH_Y, z, ARCH_R + 0.085, 44)
    boolean(ring, cylinder_x(-1.4, 1.4, ARCH_Y, z, ARCH_R + 0.001, 44), "DIFFERENCE")
    boolean(ring, box((-0.7, -1, -9), (0.7, 3, 9)), "DIFFERENCE")
    boolean(ring, box((-2, -1, -9), (2, 0.36 if z > 0 else 0.36, 9)), "DIFFERENCE")
    extras.append(clad(skin, 0.022, ring, "pal_black_plastic", "flare"))
# sills
sill = clad(skin, 0.018, box((-1.2, 0.30, AXR + ARCH_R + 0.085), (1.2, 0.475, AXF - ARCH_R - 0.085)), "pal_black_plastic", "sill")
extras.append(sill)
# lamps: lenses that follow the skin round the corners
for sx in (1, -1):
    lo, hi = (0.635, 1.2) if sx > 0 else (-1.2, -0.635)
    extras.append(clad(skin, 0.006, rounded_box((lo, 1.035, 2.50), (hi, 1.28, 3.3), 0.025, None, "r", 2), "headlight", "lamp_f"))
    extras.append(clad(skin, 0.006, rounded_box((lo, 0.935, 2.62), (hi, 1.005, 3.3), 0.015, None, "r", 2), "signallight", "signal_f"))
    lo, hi = (0.80, 1.2) if sx > 0 else (-1.2, -0.80)
    extras.append(clad(skin, 0.007, rounded_box((lo, 1.02, -3.4), (hi, 1.425, -2.90), 0.02, None, "r", 2), "brakelight", "lamp_r"))
    lo, hi = (0.82, 1.2) if sx > 0 else (-1.2, -0.82)
    extras.append(clad(skin, 0.009, rounded_box((lo, 1.13, -3.4), (hi, 1.20, -2.93), 0.012, None, "r", 2), "pal_clear_lens", "reverse"))
# grille bars and surround
for y in (0.92, 1.01, 1.10, 1.19):
    bar = [(-0.57, y - 0.016), (0.57, y - 0.016), (0.57, y + 0.016), (-0.57, y + 0.016)]
    extras.append(raised(bvh, bar, "z", +1, 0.026, "pal_chrome", lift=-0.035, h=0.06, name="grille_bar"))
# number plate (rear only)
extras.append(raised(bvh, [(-0.155, 0.63), (0.155, 0.63), (0.155, 0.782), (-0.155, 0.782)], "z", -1, 0.008, "pal_plate", lift=0.045, h=0.08, name="plate"))
# fog lamps
for sx in (1, -1):
    fog = [(sx * 0.62, 0.60), (sx * 0.80, 0.60), (sx * 0.80, 0.70), (sx * 0.62, 0.70)]
    extras.append(raised(bvh, rounded(fog, 0.02), "z", +1, 0.006, "headlight", lift=0.04, h=0.05, name="fog"))
# bed rail caps
for sx in (1, -1):
    cap = [(sx * 0.795, -3.02), (sx * 0.995, -3.02), (sx * 0.995, -1.47), (sx * 0.795, -1.47)]
    extras.append(raised(bvh, cap, "y", +1, 0.012, "pal_black_plastic", h=0.1, name="railcap"))
tick("cladding")

# door furniture (left, then mirrored)
handle_f = rounded([(-0.17, 1.29), (-0.035, 1.29), (-0.035, 1.33), (-0.17, 1.33)], 0.012)
handle_r = rounded([(-1.15, 1.29), (-1.015, 1.29), (-1.015, 1.33), (-1.15, 1.33)], 0.012)
h_f = raised(bvh, handle_f, "x", +1, 0.022, "pal_chrome", h=0.05, name="handle_f")
h_r = raised(bvh, handle_r, "x", +1, 0.022, "pal_chrome", h=0.05, name="handle_r")
mir = mirror_unit(0.985, 1.47, 0.80, reach=0.22, height=0.24, width=0.12)
door_l = join([door_l, h_f, mir, g_fl], "door_l")
door_r = mirror_x(door_l, "door_r")
bpy.data.objects.remove(g_fr, do_unlink=True)
extras += [h_r, mirror_x(h_r)]
tick("door furniture")

# ---------------------------------------------------------------- cabin fittings
dash = rounded_box((-0.92, 1.02, 0.50), (0.92, 1.385, 0.95), 0.06, "pal_interior_dark", "dash", 3)
binnacle = rounded_box((0.22, 1.36, 0.47), (0.62, 1.43, 0.72), 0.03, "pal_interior_dark", "binnacle", 2)
console = rounded_box((-0.14, FLOOR, -0.45), (0.14, 0.98, 0.55), 0.03, "pal_interior_dark", "console", 2)
seats = [seat(0.43, SEAT_Y, -0.08), seat(-0.43, SEAT_Y, -0.08), bench(-0.80, 0.80, SEAT_Y, -0.98)]
rvm = rounded_box((-0.11, 1.80, 0.50), (0.11, 1.86, 0.53), 0.01, "pal_black_plastic", "rvm", 1)
extras += [dash, binnacle, console, rvm] + seats
sw = steering_wheel()
SW_C = (0.43, 1.20, 0.42); SW_TILT = math.radians(24)
tick("cabin fittings")

# ---------------------------------------------------------------- running gear
under = [
    box((-0.52, 0.50, -2.95), (-0.40, 0.60, 2.5), "pal_underbody", "rail_l"), box((0.40, 0.50, -2.95), (0.52, 0.60, 2.5), "pal_underbody", "rail_r"),
    tube_x(-TRACK + 0.1, TRACK - 0.1, WY, AXR, 0.055, "pal_mechanical"), tube_x(-TRACK + 0.1, TRACK - 0.1, WY, AXF, 0.04, "pal_mechanical"),
    tube_z(AXR, 0.3, 0.0, WY + 0.02, 0.04, "pal_mechanical"),
    rounded_box((-0.13, WY - 0.13, AXR - 0.13), (0.13, WY + 0.13, AXR + 0.13), 0.06, "pal_mechanical", "diff", 2),
    rounded_box((0.15, 0.45, -1.2), (0.50, 0.60, -0.1), 0.04, "pal_underbody", "tank", 2),
    tube_z(-2.9, 0.5, -0.33, 0.47, 0.035, "pal_steel_grey"),
    box((-0.8, 0.52, 1.35), (0.8, 0.62, 2.35), "pal_underbody", "engine_tray"),
]
extras += under

body = join([shell, g_ws, g_back, g_rl, g_rr] + extras, "body")
sharpen(body, 32)
tick("body joined", body)

# ---------------------------------------------------------------- wheels
spin, cal = build_wheel(R=WR, hw=WHW, Rr=WRIM, style="alloy6")
tick("wheel", spin)
WHEEL_POS = {"wheel_fl": (TRACK, WY, AXF), "wheel_fr": (-TRACK, WY, AXF), "wheel_rl": (TRACK, WY, AXR), "wheel_rr": (-TRACK, WY, AXR)}
P = dict(body=body, door_l=door_l, door_pivot=(0.992, 0.95, 0.945), sw=sw, sw_centre=SW_C, sw_tilt=SW_TILT, spin=spin, cal=cal, wheel_pos=WHEEL_POS,
         meta=dict(wheel_radius_m=WR, tyre_width_m=2 * WHW, seat_y=SEAT_Y, floor_y=FLOOR, driver_x=0.43, driver_z=-0.08, rear_seat_z=-0.98,
                   handle_front=(1.0, 1.31, -0.10), handle_rear=(1.0, 1.31, -1.08), belt=BELT))

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "look"
    if mode == "look":
        bpy.data.objects.remove(door_r, do_unlink=True) if False else None
        from package import _place_wheels
        ws = _place_wheels(spin, cal, WHEEL_POS)
        spin.hide_render = True; cal.hide_render = True
        sw.rotation_euler = (Matrix.Rotation(SW_TILT, 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")).to_euler(); sw.location = Vector(B(SW_C))
        views = sys.argv[2].split(",") if len(sys.argv) > 2 else ["front34", "rear34", "side"]
        for v in views:
            render(f"work/look/truck_{v}.jpg", v, size=(960, 600), samples=20, target=(0, 0.95, -0.1), dist=10.5)
        tick("rendered")
    else:
        from package import package
        bpy.data.objects.remove(door_r, do_unlink=True)
        bpy.data.objects.remove(skin, do_unlink=True)
        f = package("pickup", P, "work/dist/pickup")
        tick("packaged")
        print(json.dumps(f["lods"], indent=1))
