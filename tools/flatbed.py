"""Flatbed tow truck for roadside recovery (generic design, no badges, no operator's markings).
Run: python flatbed.py look [views] | pack"""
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
VID = "tow_flatbed"
ZF, CAB_BACK = 3.30, 0.70
AXF, AXR = 2.40, -2.30
BELT, ROOF = 1.72, 2.27
FLOOR, SEAT_Y = 0.98, 1.30
WR, WHW, WRIM, WY = 0.40, 0.115, 0.25, 0.40
ARCH_R, ARCH_Y = 0.53, 0.44
DECK_F, DECK_R, DECK_Y, DECK_W = 0.55, -4.30, 1.11, 1.22

LOWER = dict(
    z_rear=CAB_BACK, z_front=ZF, cap_rear=(0.04, 4.0), cap_front=(0.12, 3.2), cap_mid=0.55,
    yb=[(CAB_BACK, 0.62), (1.9, 0.62), (2.9, 0.66), (ZF, 0.70)],
    ys=[(CAB_BACK, 1.72), (2.0, 1.72), (2.10, 1.66), (2.9, 1.56), (ZF, 1.50)],
    yt=[(CAB_BACK, 1.72), (2.0, 1.72), (2.10, 1.705), (2.9, 1.60), (ZF, 1.54)],
    w=[(CAB_BACK, 1.03), (2.0, 1.03), (2.6, 1.01), (ZF, 0.95)],
    wb=[(CAB_BACK, 1.0), (2.0, 1.0), (2.6, 0.98), (ZF, 0.92)],
    tuck=0.02, rt=[(CAB_BACK, 0.05), (2.07, 0.07), (ZF, 0.09)], rb=0.06, ywm=1.2,
)
WS0, WS1 = (2.07, 1.73), (1.62, 2.22)
GREEN = dict(
    y0=BELT - 0.07, ybelt=BELT, yroof=ROOF, rr=0.09, z_rear=0.74, z_front=2.09, cap_rear=(0.07, 3.0), wg=1.0, wr=0.86,
    yr=[(0.74, 2.25), (1.2, 2.27), (1.5, 2.265), WS1, WS0, (2.09, 1.71)],
    crown=[(0.74, 0.03), (1.5, 0.035), (1.62, 0.08), (2.0, 0.09), (2.09, 0.03)],
)
lower = build_lower(LOWER); green = build_green(GREEN)
shell = boolean(lower, green, "UNION"); shell.name = "shell"
sharpen(shell, 30)
skin = copy(shell, "skin"); skin.hide_render = True
bvh = bvh_of(skin)
tick("skin", shell)

def ws_z(y):
    return WS0[0] - (y - WS0[1]) * ((WS0[0] - WS1[0]) / (WS1[1] - WS0[1]))
Y0, Y1 = 1.77, 2.20
win_f = rounded([(ws_z(Y0) - 0.11, Y0), (ws_z(Y1) - 0.10, Y1), (0.92, Y1), (0.92, Y0)], 0.035)
windscreen = rounded([(-0.88, 1.80), (0.88, 1.80), (0.75, 2.235), (-0.75, 2.235)], 0.05)
backlight = rounded([(-0.70, 1.82), (0.70, 1.82), (0.66, 2.18), (-0.66, 2.18)], 0.05)
g_ws = glass_pane(bvh, windscreen, "z", +1, frit=0.03)
g_back = glass_pane(bvh, backlight, "z", -1, frit=0.025)
g_fl = glass_pane(bvh, win_f, "x", +1, frit=0.0)

cg = dict(GREEN); cg.update(y0=BELT - 0.2, wg=0.93, wr=0.80, rr=0.06, z_rear=0.81, z_front=2.0, cap_rear=(0.05, 3.0),
          yr=[(0.81, 2.205), (1.2, 2.225), (1.5, 2.22), (1.62, 2.175), (2.0, 1.76)], crown=[(0.81, 0.03), (1.5, 0.03), (1.62, 0.07), (2.0, 0.06)])
cav = build_green(cg); set_material(cav, "pal_headliner")
cav_low = rounded_box((-0.94, FLOOR, 0.825), (0.94, BELT + 0.02, 1.985), 0.05, "pal_interior_dark", "cav_low", 2)
boolean(cav, cav_low, "UNION")
boolean(shell, cav, "DIFFERENCE")
for o, axis, a0, a1 in ((win_f, "x", -1.3, 1.3), (windscreen, "z", 1.55, 2.3), (backlight, "z", 0.6, 0.9)):
    boolean(shell, prism(o, axis, a0, a1, "pal_black_plastic"), "DIFFERENCE")
cyl = cylinder_x(-1.3, 1.3, ARCH_Y, AXF, ARCH_R, 44, "pal_underbody")
boolean(cyl, box((-0.62, 0, AXF - 0.7), (0.62, 1.3, AXF + 0.7)), "DIFFERENCE")
boolean(shell, cyl, "DIFFERENCE")
tick("cab cut", shell)

P = lambda outline, axis, side, depth, m, **k: pocket(shell, bvh, outline, axis, side, depth, m, **k)
P(rounded([(-0.52, 0.95), (0.52, 0.95), (0.56, 1.44), (-0.56, 1.44)], 0.04), "z", +1, 0.035, "pal_black_plastic", h=0.08)
shell = groove(shell, bvh, [(0.84, 2.11), (0.84, 2.95), (0.78, 3.12), (-0.78, 3.12), (-0.84, 2.95), (-0.84, 2.11)], "y", +1)
P([(-0.88, 2.105), (0.88, 2.105), (0.88, 2.185), (-0.88, 2.185)], "y", +1, 0.012, "pal_black_plastic", h=0.12)
door_f = [(1.98, 0.72), (1.98, 1.73), (ws_z(2.24) - 0.055, 2.24), (0.90, 2.24), (0.90, 0.72)]
door_l = copy(shell, "door_l")
boolean(door_l, prism(door_f, "x", 0.5, 1.4, "pal_interior_dark"), "INTERSECT")
boolean(shell, prism(grown(door_f, 0.004), "x", 0.5, 1.4, "pal_interior_dark"), "DIFFERENCE")
boolean(shell, prism(grown(door_f, 0.004), "x", -1.4, -0.5, "pal_interior_dark"), "DIFFERENCE")
tick("doors", shell)

extras = []
A = extras.append
for sx in (1, -1):
    lo, hi = (0.60, 1.25) if sx > 0 else (-1.25, -0.60)
    A(clad(skin, 0.006, rounded_box((lo, 1.18, 2.9), (hi, 1.42, 3.6), 0.03, None, "r", 2), "headlight", "lamp_f"))
    A(clad(skin, 0.006, rounded_box((lo, 1.07, 2.95), (hi, 1.145, 3.6), 0.015, None, "r", 2), "signallight", "signal_f"))
ring = cylinder_x(-1.3, 1.3, ARCH_Y, AXF, ARCH_R + 0.085, 44)
boolean(ring, cylinder_x(-1.4, 1.4, ARCH_Y, AXF, ARCH_R + 0.001, 44), "DIFFERENCE")
boolean(ring, box((-0.7, -1, -9), (0.7, 3, 9)), "DIFFERENCE")
boolean(ring, box((-2, -1, -9), (2, 0.60, 9)), "DIFFERENCE")
A(clad(skin, 0.022, ring, "pal_black_plastic", "flare"))
for y in (1.04, 1.14, 1.24, 1.34):
    A(raised(bvh, [(-0.53, y - 0.018), (0.53, y - 0.018), (0.53, y + 0.018), (-0.53, y + 0.018)], "z", +1, 0.026, "pal_chrome", lift=-0.035, h=0.08, name="grille_bar"))
for x in (-0.6, -0.3, 0.0, 0.3, 0.6):
    A(raised(bvh, [(x - 0.035, 1.47), (x + 0.035, 1.47), (x + 0.035, 1.51), (x - 0.035, 1.51)], "y", +1, 0.028, "pal_amber_lens", h=0.1, name="marker"))
A(rounded_box((-1.10, 0.56, 3.20), (1.10, 0.86, 3.40), 0.025, "pal_chrome", "bumper_f", 2))
for sx in (1, -1):
    A(rounded_box((min(sx * 0.62, sx * 0.80), 0.63, 3.395), (max(sx * 0.62, sx * 0.80), 0.74, 3.41), 0.01, "headlight", "fog", 1))
    A(box((min(sx * 0.96, sx * 1.13), 0.66, 1.0), (max(sx * 0.96, sx * 1.13), 0.71, 1.92), "pal_black_plastic", "step"))
    A(box((min(sx * 0.96, sx * 1.13), 0.36, 1.05), (max(sx * 0.96, sx * 1.13), 0.41, 1.87), "pal_black_plastic", "step_low"))
    for z in (1.06, 1.86):
        A(box((min(sx * 1.0, sx * 1.04), 0.36, z - 0.02), (max(sx * 1.0, sx * 1.04), 0.70, z + 0.02), "pal_black_plastic", "step_hanger"))
tick("cab cladding")

handle_f = rounded([(0.96, 1.60), (1.09, 1.60), (1.09, 1.64), (0.96, 1.64)], 0.012)
h_f = raised(bvh, handle_f, "x", +1, 0.022, "pal_black_plastic", h=0.05, name="handle_f")
# tall mirror on two arms
mir = join([
    rounded_box((1.0, 1.80, 1.84), (1.32, 1.83, 1.87), 0.01, "pal_black_plastic", "arm1", 1),
    rounded_box((1.0, 2.14, 1.84), (1.32, 2.17, 1.87), 0.01, "pal_black_plastic", "arm2", 1),
    rounded_box((1.24, 1.76, 1.82), (1.42, 2.20, 1.89), 0.02, "pal_black_plastic", "mirror_house", 2),
    box((1.255, 1.78, 1.815), (1.405, 2.18, 1.823), "pal_mirror", "mirror_face"),
], "mirror")
door_l = join([door_l, h_f, mir, g_fl], "door_l")
door_r = mirror_x(door_l, "door_r")

# cab fittings
A(rounded_box((-0.94, 1.42, 1.62), (0.94, 1.72, 1.99), 0.06, "pal_interior_dark", "dash", 3))
A(rounded_box((0.28, 1.70, 1.58), (0.68, 1.765, 1.80), 0.03, "pal_interior_dark", "binnacle", 2))
A(rounded_box((-0.16, FLOOR, 0.95), (0.16, 1.36, 1.75), 0.03, "pal_interior_dark", "console", 2))
extras += [seat(0.50, SEAT_Y, 1.14, back_h=0.66), seat(-0.50, SEAT_Y, 1.14, back_h=0.66)]
sw = steering_wheel(rim_r=0.21)
SW_C = (0.50, 1.63, 1.50); SW_TILT = math.radians(32)

# ---------------------------------------------------------------- chassis, deck and recovery gear
ST, AL, BK = "pal_steel_painted", "pal_aluminium", "pal_black_plastic"
for sx in (1, -1):
    A(box((min(sx * 0.38, sx * 0.50), 0.60, -4.05), (max(sx * 0.38, sx * 0.50), 0.84, 3.0), ST, "rail"))
    A(box((min(sx * 0.38, sx * 0.50), 0.84, -4.25), (max(sx * 0.38, sx * 0.50), 1.02, 0.50), ST, "subframe"))
for z in (-3.9, -3.0, -1.5, -0.4, 0.4):
    A(box((-0.50, 0.66, z - 0.04), (0.50, 0.80, z + 0.04), ST, "cross"))
for z in (-4.1, -3.3, -2.5, -1.7, -0.9, -0.1):
    A(box((-DECK_W, 0.96, z - 0.03), (DECK_W, 1.02, z + 0.03), ST, "joist"))
A(box((-DECK_W, 1.02, DECK_R), (DECK_W, DECK_Y, DECK_F), AL, "deck"))
for sx in (1, -1):
    A(rounded_box((min(sx * 1.19, sx * 1.26), 1.0, DECK_R), (max(sx * 1.19, sx * 1.26), DECK_Y + 0.085, DECK_F), 0.012, "paint2", "side_rail", 1))
    A(box((min(sx * 1.05, sx * 1.15), DECK_Y, DECK_F - 0.05), (max(sx * 1.05, sx * 1.15), 2.38, DECK_F + 0.05), "paint2", "post"))
    for z in (-3.4, -1.9, -0.6):
        A(box((min(sx * 1.26, sx * 1.272), 1.07, z - 0.045), (max(sx * 1.26, sx * 1.272), 1.13, z + 0.045), "pal_amber_lens", "side_marker"))
    A(box((min(sx * 1.26, sx * 1.272), 1.07, DECK_R + 0.03), (max(sx * 1.26, sx * 1.272), 1.13, DECK_R + 0.12), "pal_red_lens", "rear_side_marker"))
    A(rounded_box((min(sx * 0.80, sx * 1.14), 0.84, DECK_R - 0.012), (max(sx * 0.80, sx * 1.14), 0.975, DECK_R + 0.05), 0.012, "brakelight", "tail_lamp", 1))
    A(box((min(sx * 0.62, sx * 0.76), 0.86, DECK_R - 0.012), (max(sx * 0.62, sx * 0.76), 0.955, DECK_R + 0.04), "pal_clear_lens", "reverse"))
    A(rounded_box((min(sx * 0.74, sx * 1.20), 0.46, -1.30), (max(sx * 0.74, sx * 1.20), 0.95, -0.20), 0.02, "paint1", "toolbox", 2))
    A(box((min(sx * 1.2, sx * 1.212), 0.80, -0.82), (max(sx * 1.2, sx * 1.212), 0.86, -0.68), "pal_chrome", "latch"))
    A(box((min(sx * 0.64, sx * 1.20), 0.16, -2.98), (max(sx * 0.64, sx * 1.20), 0.74, -2.965), BK, "mudflap"))
    A(box((min(sx * 0.66, sx * 1.20), 0.92, -3.0), (max(sx * 0.66, sx * 1.20), 0.96, -1.62), BK, "rear_fender"))
A(box((-1.15, 2.30, DECK_F - 0.05), (1.15, 2.38, DECK_F + 0.05), "paint2", "rack_top"))
A(box((-1.05, 1.72, DECK_F - 0.04), (1.05, 1.78, DECK_F + 0.04), "paint2", "rack_mid"))
A(box((-1.05, DECK_Y, DECK_F - 0.012), (1.05, 1.72, DECK_F + 0.012), ST, "rack_panel"))
for x in (-0.55, 0.0, 0.55):
    A(box((x - 0.02, 1.78, DECK_F - 0.02), (x + 0.02, 2.30, DECK_F + 0.02), "paint2", "rack_bar"))
A(box((-0.76, 2.38, DECK_F - 0.09), (0.76, 2.415, DECK_F + 0.09), BK, "beacon_base"))
A(rounded_box((-0.73, 2.415, DECK_F - 0.08), (0.73, 2.51, DECK_F + 0.08), 0.03, "beacon", "beacon", 2))
A(rounded_box((-0.24, DECK_Y, 0.14), (0.24, 1.38, 0.46), 0.03, ST, "winch", 2))
A(tube_x(-0.19, 0.19, 1.25, 0.30, 0.095, "pal_steel_grey", 14))
A(box((-0.012, DECK_Y, -3.9), (0.012, DECK_Y + 0.012, 0.14), "pal_steel_grey", "cable"))
A(box((-DECK_W, 0.985, DECK_R - 0.14), (DECK_W, 1.06, DECK_R), AL, "approach_plate"))
A(box((-1.12, 0.50, DECK_R + 0.02), (1.12, 0.60, DECK_R + 0.12), ST, "underride"))
for x in (-0.44, 0.44):
    A(box((x - 0.03, 0.55, DECK_R + 0.04), (x + 0.03, 0.86, DECK_R + 0.10), ST, "hanger"))
A(box((-0.155, 0.63, DECK_R - 0.006), (0.155, 0.782, DECK_R + 0.02), "pal_plate", "plate"))
# wheel lift under the tail
A(box((-0.07, 0.38, -4.50), (0.07, 0.50, -3.2), BK, "stinger"))
A(box((-0.66, 0.38, -4.58), (0.66, 0.48, -4.48), BK, "crossbar"))
for sx in (1, -1):
    A(box((min(sx * 0.56, sx * 0.66), 0.38, -4.58), (max(sx * 0.56, sx * 0.66), 0.48, -4.25), BK, "l_arm"))
# running gear
A(tube_x(-0.93 + 0.1, 0.93 - 0.1, WY, AXF, 0.045, "pal_mechanical"))
A(tube_x(-0.80, 0.80, WY, AXR, 0.07, "pal_mechanical"))
A(rounded_box((-0.17, WY - 0.17, AXR - 0.17), (0.17, WY + 0.17, AXR + 0.17), 0.07, "pal_mechanical", "diff", 2))
A(tube_z(AXR, 1.2, 0.0, WY + 0.06, 0.045, "pal_mechanical"))
A(box((-0.8, 0.62, 2.0), (0.8, 0.72, 3.1), "pal_underbody", "engine_tray"))
A(tube_z(-0.1, 0.62, 0.78, 0.62, 0.17, "pal_aluminium", 16))            # fuel tank under the cab on the left
A(tube_z(-3.0, 1.0, -0.62, 0.52, 0.045, "pal_steel_grey"))               # exhaust

body = join([shell, g_ws, g_back] + extras, "body")
sharpen(body, 32)
tick("body joined", body)

spin, cal = build_wheel(R=WR, hw=WHW, Rr=WRIM, style="steel8", finish="pal_white_paint", offset=-0.03)
bpy.data.objects.remove(cal, do_unlink=True)
WHEEL_POS = {"wheel_fl": (0.93, WY, AXF), "wheel_fr": (-0.93, WY, AXF), "wheel_rl": (1.04, WY, AXR), "wheel_rr": (-1.04, WY, AXR)}
TWINS = {"wheel_rl_inner": (0.80, WY, AXR), "wheel_rr_inner": (-0.80, WY, AXR)}
PK = dict(body=body, door_l=door_l, door_pivot=(1.01, 1.2, 1.98), sw=sw, sw_centre=SW_C, sw_tilt=SW_TILT, spin=spin, cal=None, wheel_pos=WHEEL_POS, extra_wheels=TWINS,
          lod1_ratio=0.5, lod2_ratio=0.16,
          meta=dict(wheel_radius_m=WR, tyre_width_m=2 * WHW, seat_y=SEAT_Y, floor_y=FLOOR, driver_x=0.50, driver_z=1.14, belt=BELT, seats=2,
                    handle_front=(1.04, 1.62, 1.02), deck=dict(front_z=DECK_F, rear_z=DECK_R, top_y=DECK_Y, half_width=DECK_W - 0.04),
                    beacon=dict(centre=(0.0, 2.46, DECK_F), material="beacon"), winch=(0.0, 1.25, 0.30)))

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "look"
    if mode == "look":
        from package import _place_wheels
        ws = _place_wheels(spin, None, {**WHEEL_POS, **TWINS}, with_cal=False)
        spin.hide_render = True
        sw.rotation_euler = (Matrix.Rotation(SW_TILT, 4, "X") @ Matrix.Rotation(math.pi, 4, "Z")).to_euler(); sw.location = Vector(B(SW_C))
        views = sys.argv[2].split(",") if len(sys.argv) > 2 else ["front34", "rear34", "side"]
        for v in views:
            render(f"work/look/{VID}_{v}.jpg", v, size=(960, 600), samples=20, target=(0, 1.1, -0.5), dist=14.0)
        tick("rendered")
    else:
        from package import package
        bpy.data.objects.remove(door_r, do_unlink=True)
        bpy.data.objects.remove(skin, do_unlink=True)
        f = package(VID, PK, f"work/dist/{VID}")
        tick("packaged")
