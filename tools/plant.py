"""Plant-floor pieces for showing how a car is built, made by script (Blender used as a Python library).

    python tools/plant.py look   -> pictures in work/look/plant_*.jpg
    python tools/plant.py pack   -> work/dist/<id>/ (raw glb files, ao.png, facts.json)

  blank_pallet  steel blanks (flat sheets cut from the coil) stacked and strapped on a steel pallet: what waits in front
                of the press. Pallets stack on each other (stack_pitch in facts.json).
  panel_cart    a rolling rack cart with one car's pressed outer panels standing in it (two front doors, bonnet, roof,
                boot lid): what leaves the press and waits for body welding. The panels are cut from the sedan's own
                body shell, so they are the shapes that the welded body is made of.
  body_skid     the steel skid a body rides on from welding to the marriage with the chassis.

Generic designs; no maker's shapes or badges. Units: metres, Y up, length along Z, origin on the floor at the centre.
"""
import sys, os, json, math, random
import bpy
from mathutils import Matrix, Vector
from core import *
from finish import add_uv_sets, bake_ao, to_palette, node, hang, export_glb, AO_SIZE
from package import _facts

STEEL, FRAME, DARK, BARE = "pal_steel_grey", "pal_hazard_yellow", "pal_black_plastic", "pal_aluminium"
G2B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))      # game (x, y up, z forward) -> Blender (x, -z, y)


def move_game(ob, rot3=None, shift=(0, 0, 0)):
    """Rotate (3x3, in game axes) and then shift (game axes) the mesh of ob."""
    if rot3 is not None:
        ob.data.transform((G2B @ rot3 @ G2B.inverted()).to_4x4())
    ob.data.transform(Matrix.Translation(Vector(B(shift))))
    ob.data.update()
    return ob


def bounds_game(ob):
    lo, hi = _facts([ob])
    return lo, hi


def tube(lo, hi, material, r=0.006):
    return rounded_box(lo, hi, r, material, "tube", 2)


def blank_pallet():
    random.seed(7)
    L, W = 1.80, 1.25
    parts = []
    for x in (-0.50, 0.0, 0.50):                                              # three runners, with fork pockets between
        parts.append(tube((x - 0.06, 0.0, -L / 2), (x + 0.06, 0.10, L / 2), STEEL, 0.01))
    for k in range(6):                                                        # deck bars across
        z = -L / 2 + 0.07 + k * (L - 0.14) / 5
        parts.append(tube((-W / 2, 0.10, z - 0.06), (W / 2, 0.13, z + 0.06), STEEL, 0.006))
    for sx in (-1, 1):                                                        # corner posts that carry the next pallet
        for sz in (-1, 1):
            x, z = sx * (W / 2 - 0.04), sz * (L / 2 - 0.04)
            parts.append(tube((x - 0.035, 0.13, z - 0.035), (x + 0.035, 0.36, z + 0.035), STEEL, 0.006))
            parts.append(tube((x - 0.05, 0.36, z - 0.05), (x + 0.05, 0.375, z + 0.05), FRAME, 0.004))
    y = 0.132
    for k in range(11):                                                       # the blanks: slightly uneven edges
        dx, dz = random.uniform(-0.006, 0.006), random.uniform(-0.008, 0.008)
        parts.append(rounded_box((-0.52 + dx, y, -0.80 + dz), (0.52 + dx, y + 0.016, 0.80 + dz), 0.004, BARE, "blank", 1))
        y += 0.0175
    top = y
    for z in (-0.45, 0.45):                                                   # two steel straps round stack and deck
        parts.append(box((-0.535, 0.128, z - 0.016), (0.535, top + 0.003, z + 0.016), DARK))
    for sx in (-1, 1):                                                        # edge protectors under the straps
        for z in (-0.45, 0.45):
            parts.append(box((sx * 0.50 - 0.045, top - 0.03, z - 0.05), (sx * 0.50 + 0.045, top + 0.006, z + 0.05), FRAME))
    ob = join(parts, "blank_pallet"); sharpen(ob, 35)
    return ob, {"stack_pitch_m": 0.375, "what_it_holds": "one car's worth of steel blanks"}


def body_skid():
    parts = []
    for sx in (-1, 1):                                                        # two runners that ride on the conveyor
        x = sx * 0.42
        parts.append(tube((x - 0.05, 0.0, -2.05), (x + 0.05, 0.09, 2.05), STEEL, 0.012))
        for z in (-1.45, 1.25):                                               # four posts with locating pins
            parts.append(tube((x - 0.05, 0.09, z - 0.06), (x + 0.05, 0.27, z + 0.06), STEEL, 0.008))
            parts.append(tube((x - 0.07, 0.27, z - 0.08), (x + 0.07, 0.30, z + 0.08), FRAME, 0.005))
    for z in (-1.9, -1.45, -0.1, 1.25, 1.9):                                  # cross members
        parts.append(tube((-0.42, 0.015, z - 0.04), (0.42, 0.075, z + 0.04), STEEL, 0.008))
    ob = join(parts, "body_skid"); sharpen(ob, 35)
    return ob, {"body_rests_at_y": 0.30, "note": "the body shells' lowest point is 0.2 m above their own origin, so draw a shell 0.10 m above the floor to sit it on the four pads"}


def panel_cart():
    import specs
    from car import build_car
    S = specs.SPECS["sedan"]()
    PK, skin = build_car(S, log=False, stage="biw")
    body = PK["body"]; bpy.data.objects.remove(skin, do_unlink=True)

    def cut(cutter, name):
        p = copy(body, name); boolean(p, cutter, "INTERSECT"); set_material(p, BARE); return p
    df = S["door_f"]; z0, z1 = min(q[0] for q in df), max(q[0] for q in df)
    door = cut(prism([(z1, 0.27), (z1, 0.955), (z0, 0.955), (z0, 0.27)], "x", 0.45, 1.4), "door_l")   # the outer skin up to the belt line
    bonnet = cut(box((-0.80, 0.84, 1.12), (0.80, 1.20, 2.26)), "bonnet")
    roof = cut(box((-0.60, 1.31, -0.88), (0.60, 1.50, -0.02)), "roof")
    lid = cut(box((-0.74, 0.90, -2.56), (0.74, 1.20, -1.98)), "boot_lid")
    bpy.data.objects.remove(body, do_unlink=True)
    door2 = mirror_x(door, "door_r")

    CYC = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))        # new x = old y, new y = old z, new z = old x  (lies flat -> stands, width along the cart)
    RZ = Matrix(((0, -1, 0), (1, 0, 0), (0, 0, 1)))        # quarter turn about the cart's length
    DECK = 0.34
    slots = [(-0.50, door, None), (-0.26, door2, None), (-0.02, bonnet, CYC), (0.24, roof, RZ), (0.48, lid, CYC)]
    panels = []
    for x, p, rot in slots:
        move_game(p, rot)
        lo, hi = bounds_game(p)
        move_game(p, None, (x - (lo[0] + hi[0]) / 2, DECK + 0.02 - lo[1], -(lo[2] + hi[2]) / 2))
        panels.append(p)
    L, W, H = 2.0, 1.34, 1.72
    parts = []
    for sx in (-1, 1):                                                        # base frame
        parts.append(tube((sx * W / 2 - 0.03, DECK - 0.07, -L / 2), (sx * W / 2 + 0.03, DECK - 0.01, L / 2), FRAME, 0.008))
    for z in (-L / 2 + 0.03, -0.45, 0.45, L / 2 - 0.03):
        parts.append(tube((-W / 2, DECK - 0.07, z - 0.03), (W / 2, DECK - 0.01, z + 0.03), FRAME, 0.008))
    for z in (-0.72, -0.24, 0.24, 0.72):                                      # rubber-faced rests the panels stand on
        parts.append(box((-W / 2 + 0.03, DECK - 0.01, z - 0.05), (W / 2 - 0.03, DECK + 0.02, z + 0.05), DARK))
    for sz in (-1, 1):                                                        # end frames and the comb that keeps panels apart
        z = sz * (L / 2 - 0.03)
        for sx in (-1, 1):
            parts.append(tube((sx * W / 2 - 0.03, DECK - 0.01, z - 0.03), (sx * W / 2 + 0.03, H, z + 0.03), FRAME, 0.008))
        parts.append(tube((-W / 2, H - 0.06, z - 0.03), (W / 2, H, z + 0.03), FRAME, 0.008))
        for x in (-0.62, -0.38, -0.14, 0.11, 0.36, 0.60):
            parts.append(tube((x - 0.012, DECK - 0.01, z - 0.012), (x + 0.012, H - 0.06, z + 0.012), STEEL, 0.004))
    for sx in (-1, 1):                                                        # top rails along the length, push handle at one end
        parts.append(tube((sx * W / 2 - 0.02, H - 0.05, -L / 2), (sx * W / 2 + 0.02, H - 0.01, L / 2), FRAME, 0.006))
    parts.append(tube((-W / 2 + 0.1, 1.0, -L / 2 - 0.14), (W / 2 - 0.1, 1.04, -L / 2 - 0.10), STEEL, 0.008))
    for sx in (-1, 1):
        parts.append(tube((sx * (W / 2 - 0.1) - 0.02, 1.0, -L / 2 - 0.14), (sx * (W / 2 - 0.1) + 0.02, 1.04, -L / 2 + 0.0), STEEL, 0.006))
    for sx in (-1, 1):                                                        # four castors
        for sz in (-1, 1):
            x, z = sx * (W / 2 - 0.10), sz * (L / 2 - 0.16)
            parts.append(cylinder_x(x - 0.03, x + 0.03, 0.09, z, 0.09, 20, DARK, "castor"))
            parts.append(box((x - 0.045, 0.09, z - 0.02), (x - 0.035, DECK - 0.07, z + 0.02), STEEL))
            parts.append(box((x + 0.035, 0.09, z - 0.02), (x + 0.045, DECK - 0.07, z + 0.02), STEEL))
            parts.append(box((x - 0.05, DECK - 0.09, z - 0.05), (x + 0.05, DECK - 0.07, z + 0.05), STEEL))
    cart = join(parts, "cart"); sharpen(cart, 35)
    for p in panels:
        sharpen(p, 32)
    ob = join([cart] + panels, "panel_cart")
    return ob, {"what_it_holds": "one car's pressed outer panels: two front door skins, bonnet, roof, boot lid", "panels_material": "aluminium entry of the palette (bare pressed steel)"}


PIECES = {"blank_pallet": (blank_pallet, None), "body_skid": (body_skid, None), "panel_cart": (panel_cart, 0.35)}


def package_piece(vid, ob, extra, ratio, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    add_uv_sets([ob])
    img = bpy.data.images.new("ao", AO_SIZE, AO_SIZE, alpha=False, float_buffer=False); img.generated_color = (1, 1, 1, 1)
    bake_ao([ob], img, samples=20)
    img.filepath_raw = os.path.join(out_dir, "ao.png"); img.file_format = "PNG"; img.save()
    facts = {"id": vid, "extra": extra, "lods": []}
    for level, r in ((0, 1.0),) + (((1, ratio),) if ratio else ()):
        b = copy(ob, "b")
        if r < 1:
            decimate(b, r); sharpen(b, 40)
        to_palette(b)
        nb = node("body"); hang(b, nb, "body")
        raw = os.path.join(out_dir, f"{vid}_lod{level}.raw.glb")
        export_glb(raw, [nb])
        lo, hi = _facts([b])
        facts["lods"].append({"level": level, "raw": raw, "triangles_blender": tri_count(b), "bounds": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]}})
        bpy.data.objects.remove(b, do_unlink=True); bpy.data.objects.remove(nb, do_unlink=True)
    json.dump(facts, open(os.path.join(out_dir, "facts.json"), "w"), indent=1)
    return facts


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "look"
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(PIECES)
    for vid in only:
        reset()
        fn, ratio = PIECES[vid]
        ob, extra = fn()
        lo, hi = bounds_game(ob)
        print(vid, "triangles", tri_count(ob), "bounds", [round(v, 3) for v in lo], [round(v, 3) for v in hi])
        if mode == "look":
            mid = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2)
            for v in ("front34", "rear34", "side"):
                render(f"work/look/plant_{vid}_{v}.jpg", v, size=(960, 600), samples=20, target=mid, dist=max(3.2, (hi[2] - lo[2]) * 2.2))
        else:
            f = package_piece(vid, ob, extra, ratio, f"work/dist/{vid}")
            print("packaged", vid, [(l["level"], l["triangles_blender"]) for l in f["lods"]])
