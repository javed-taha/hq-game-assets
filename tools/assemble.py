"""Put the built vehicles into the repository and write manifest.json.

Run from the top of the repository, after the vehicles have been built into work/dist/<id>/ :
    python3 tools/assemble.py && python3 tools/pack_png.py manifest.json
For every vehicle: the three models are wrapped in PNG pictures, the baked shading becomes ao.webp,
and the list entry is written with sizes, SHA-256 sums, node names, seat positions and starting values for physics.
"""
import os, sys, json, math, hashlib, shutil, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = "work/dist"
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "core.py")).read()
ns = {}; exec(src[src.index("PALETTE = ["):src.index("PAL_INDEX")], ns); PALETTE = ns["PALETTE"]

WHITE, SILVER, GRAPHITE, BLACK = [0.82, 0.82, 0.80], [0.42, 0.44, 0.47], [0.06, 0.06, 0.065], [0.012, 0.012, 0.014]
TRIM = [0.03, 0.03, 0.033]
COMMON_PAINTS = [
    {"id": "white", "paint1": WHITE, "paint2": TRIM}, {"id": "silver", "paint1": SILVER, "paint2": TRIM},
    {"id": "graphite", "paint1": GRAPHITE, "paint2": TRIM}, {"id": "black", "paint1": BLACK, "paint2": TRIM},
    {"id": "red", "paint1": [0.45, 0.02, 0.02], "paint2": TRIM}, {"id": "blue", "paint1": [0.02, 0.07, 0.25], "paint2": TRIM},
    {"id": "forest", "paint1": [0.02, 0.09, 0.05], "paint2": TRIM}, {"id": "sand", "paint1": [0.42, 0.36, 0.26], "paint2": TRIM},
    {"id": "burgundy", "paint1": [0.16, 0.01, 0.02], "paint2": TRIM}, {"id": "ice_blue", "paint1": [0.33, 0.43, 0.52], "paint2": TRIM},
]
DESCR = {
    "pickup": dict(kind="pickup", name="Full-size crew-cab pickup truck, four doors, open bed",
                   mass=2500, chassis=([1.0, 0.48, 2.95], [0.0, 0.92, -0.10]),
                   parked=[([1.02, 0.52, 2.96], [0.0, 0.92, -0.10]), ([0.95, 0.30, 1.18], [0.0, 1.66, -0.17])], susp=(0.26, 0.18),
                   paint=COMMON_PAINTS, default_paint=([0.45, 0.02, 0.02], TRIM), rows=2,
                   extra={"bed": {"floor_y": 0.92, "front_z": -1.45, "rear_z": -3.0, "half_width": 0.80, "note": "open load bed; the wheel housings rise 0.11 m inside it"}}),
    "suv": dict(kind="suv", name="Mid-size sport utility vehicle, four doors and a tailgate",
                mass=1900, chassis=([0.95, 0.45, 2.36], [0.0, 0.72, -0.045]),
                parked=[([0.96, 0.47, 2.37], [0.0, 0.72, -0.045]), ([0.88, 0.27, 1.55], [0.0, 1.40, -0.75])], susp=(0.20, 0.14),
                paint=COMMON_PAINTS, default_paint=(SILVER, TRIM), rows=2, extra={}),
    "sedan": dict(kind="car", name="Mid-size four-door sedan",
                  mass=1550, chassis=([0.92, 0.38, 2.41], [0.0, 0.60, -0.085]),
                  parked=[([0.93, 0.40, 2.42], [0.0, 0.60, -0.085]), ([0.80, 0.22, 1.25], [0.0, 1.20, -0.42])], susp=(0.16, 0.11),
                  paint=COMMON_PAINTS, default_paint=(GRAPHITE, TRIM), rows=2, extra={}),
    "wagon": dict(kind="car", name="Mid-size station wagon, four doors and a tailgate, on the sedan's floor and front",
                  mass=1620, chassis=([0.92, 0.38, 2.41], [0.0, 0.60, -0.085]),
                  parked=[([0.93, 0.40, 2.42], [0.0, 0.60, -0.085]), ([0.80, 0.22, 1.60], [0.0, 1.20, -0.78])], susp=(0.16, 0.11),
                  paint=COMMON_PAINTS, default_paint=([0.33, 0.43, 0.52], TRIM), rows=2,
                  extra={"load_space": {"floor_y": 0.56, "front_z": -1.22, "rear_z": -2.32, "half_width": 0.83, "note": "flat load floor behind the rear seat, under the tailgate"}}),
    "tow_flatbed": dict(kind="tow_truck", name="Flatbed tow truck for roadside recovery: two-seat cab, sliding-deck style flat bed, winch, amber beacon bar, twin rear wheels",
                        mass=6500, chassis=([1.22, 0.50, 3.95], [0.0, 0.95, -0.60]),
                        parked=[([1.05, 0.84, 1.32], [0.0, 1.45, 2.0]), ([1.24, 0.10, 2.45], [0.0, 1.06, -1.88]), ([1.16, 0.66, 0.07], [0.0, 1.76, 0.55]), ([0.6, 0.30, 3.3], [0.0, 0.62, -0.6])],
                        susp=(0.25, 0.15),
                        paint=[{"id": "white_blue", "paint1": WHITE, "paint2": [0.02, 0.05, 0.2]}, {"id": "white_black", "paint1": WHITE, "paint2": BLACK},
                               {"id": "yellow_black", "paint1": [0.75, 0.45, 0.01], "paint2": BLACK}, {"id": "red_black", "paint1": [0.45, 0.02, 0.02], "paint2": BLACK},
                               {"id": "black", "paint1": BLACK, "paint2": GRAPHITE}],
                        default_paint=(WHITE, [0.02, 0.05, 0.2]), rows=1, extra={}),
}
ORDER = ["pickup", "suv", "sedan", "tow_flatbed", "wagon"]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def r3(v):
    return [round(float(x), 4) for x in v]


def people(f, d):
    m = f["meta"]; sx, sy, sz = m["driver_x"], m["seat_y"], m["driver_z"]
    c = f["sw_centre"]; t = f["sw_tilt"]
    hf = m["handle_front"]; piv = f["door_pivot"]
    out = {
        "note": ("Positions in the vehicle's own space. Left-hand drive: the driver sits on the left (+X), the front passenger on the right. "
                 "These are ordinary upright seats (not the low seat of the concept car): the cushion is a chair's height above the cabin floor, so the legs hang down and the knees bend about a right angle."),
        "cabin_floor_y": m["floor_y"],
        "driver": {"seat_surface": r3([sx, sy, sz]), "backrest_touches": r3([sx, sy + 0.45, sz - 0.24]), "faces": "+Z", "head_about": r3([sx, sy + 0.78, sz - 0.22])},
        "passenger_r": {"seat_surface": r3([-sx, sy, sz]), "faces": "+Z"},
        "steering_wheel": {"centre": r3(c), "axis_towards_driver": r3([0, math.sin(t), -math.cos(t)]), "rim_radius": m.get("rim_radius", 0.185),
                           "hands": "left hand at 9 o'clock, right hand at 3 o'clock on the rim"},
        "pedals": {"accelerator": r3([sx - 0.10, m["floor_y"] + 0.10, c[2] + 0.36]), "brake": r3([sx + 0.05, m["floor_y"] + 0.12, c[2] + 0.37])},
        "door_handles": {"l": r3(hf), "r": r3([-hf[0], hf[1], hf[2]])},
        "stand_to_get_in": {"l": r3([piv[0] + 0.78, 0.0, piv[2] - 0.55]), "r": r3([-piv[0] - 0.78, 0.0, piv[2] - 0.55])},
    }
    if d["rows"] == 2:
        rz = m["rear_seat_z"]
        out["rear_seats"] = {"l": {"seat_surface": r3([0.42, sy, rz]), "faces": "+Z"}, "r": {"seat_surface": r3([-0.42, sy, rz]), "faces": "+Z"},
                             "note": "the rear doors are drawn but do not open; seat rear passengers without a door animation"}
        if "handle_rear" in m:
            out["door_handles"]["rear_l"] = r3(m["handle_rear"]); out["door_handles"]["rear_r"] = r3([-m["handle_rear"][0], m["handle_rear"][1], m["handle_rear"][2]])
    for k in ("deck", "beacon", "winch"):
        if k in m:
            out_k = m[k]
    return out


os.makedirs("vehicles/common", exist_ok=True)
subprocess.run([sys.executable, os.path.join(HERE, "palette_pics.py"), "vehicles/common"], check=True)
os.remove("vehicles/common/palette.json")
n = len(PALETTE)
palette = [{"index": i, "id": p[0], "color_linear": list(p[1]), "roughness": p[2], "metalness": p[3], "u": round((i + 0.5) / n, 5)} for i, p in enumerate(PALETTE)]

vehicles = []
for vid in ORDER:
    d = DESCR[vid]; src_dir = f"{DIST}/{vid}"; out = f"vehicles/{vid}"; os.makedirs(out, exist_ok=True)
    f = json.load(open(f"{src_dir}/facts.json")); m = f["meta"]
    Image.open(f"{src_dir}/ao.png").convert("L").convert("RGB").save(f"{out}/ao.webp", "WEBP", quality=84, method=6)
    lods = []
    for l in f["lods"]:
        n_ = l["level"]; glb = f"{src_dir}/{vid}_lod{n_}.glb"
        rep = json.loads(open(f"{src_dir}/lod{n_}.report.txt").read().strip().splitlines()[-1])
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
        wrapped = f"{out}/{vid}_lod{n_}.glb.png"; shutil.move(glb + ".png", wrapped)
        lods.append({"level": n_, "use": l["use"], "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped), "bytes": os.path.getsize(glb), "sha256": sha(glb),
                     "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"],
                     "nodes": [k for k in rep["nodes"] if not k.endswith("_mesh")], "materials": rep["materials"]})
    b = f["lods"][0]["bounds"]; wp = f["wheel_pos"]
    has_cal = any(k.endswith("_caliper") for k in lods[0]["nodes"])
    ao = f"{out}/ao.webp"
    p1, p2 = d["default_paint"]
    mats = {
        "note": ("Models carry no pictures. Build each material by name, exactly as for the concept car on main, with two differences: the palette strips are shared by all the vehicles here "
                 "(vehicles/common/), and each vehicle has its own ao.webp. ao.webp is baked shading for the SECOND UV set (aoMap, channel 1) and suits every material of that vehicle. "
                 "Do not flip pictures vertically (flipY = false). Faces of the palette material point at the middle of their colour's square with the FIRST UV set; load both strips with nearest filtering and no mipmaps. "
                 "Colours below are linear RGB. At levels 1 and 2 the glass and the lamps are palette colours (far_glass, far_headlight and so on), so those levels need only palette, paint1 and paint2."),
        "palette": {"map": "vehicles/common/palette_color.png", "roughness_metalness_map": "vehicles/common/palette_orm.png", "roughness": 1, "metalness": 1, "ao_map": ao},
        "paint1": {"what": "main body colour", "color": p1, "metalness": 0.6, "roughness": 0.28, "clearcoat": 1.0, "clearcoat_roughness": 0.06, "ao_map": ao,
                   "note": "clearcoat needs MeshPhysicalMaterial; use it on the higher quality levels and plain MeshStandardMaterial with roughness 0.2 otherwise"},
        "paint2": {"what": "second colour (deck rails and rack on the tow truck; unused on the cars)", "color": p2, "metalness": 0.5, "roughness": 0.35, "clearcoat": 0.6, "clearcoat_roughness": 0.1, "ao_map": ao},
        "glass": {"color": [0.05, 0.07, 0.08], "opacity": 0.4, "transparent": True, "roughness": 0.05, "metalness": 0.0, "note": "draw after the opaque parts; depthWrite false"},
        "headlight": {"color": [0.72, 0.76, 0.8], "roughness": 0.12, "metalness": 0.3, "emissive": [0.54, 0.74, 1.0], "emissive_intensity_on": 8, "emissive_intensity_off": 0.05,
                      "note": "a pale lens by day; also used for the fog lamps"},
        "brakelight": {"color": [0.35, 0.0, 0.0], "roughness": 0.2, "emissive": [0.7, 0.0, 0.0], "emissive_intensity_on": 4, "emissive_intensity_off": 0.4, "note": "off = tail lamps at night level; on = braking"},
        "signallight": {"color": [0.55, 0.24, 0.0], "roughness": 0.2, "emissive": [0.8, 0.35, 0.0], "emissive_intensity_on": 3, "emissive_intensity_off": 0.0},
    }
    if "beacon" in lods[0]["materials"]:
        mats["beacon"] = {"color": [0.6, 0.26, 0.0], "roughness": 0.15, "emissive": [0.9, 0.4, 0.0], "emissive_intensity_on": 6, "emissive_intensity_off": 0.0,
                          "note": "the amber bar above the cab. When the truck is working, flash it: two short flashes and a pause, about 1.5 cycles a second"}
    nodes = {
        "body": "does not move",
        "door_l": {"pivot": r3(f["door_pivot"]), "moves": "hinged at its front edge: set rotation.y; NEGATIVE angles swing it open (outwards, towards +X); about -1.1 rad is wide open", "level": "0 only"},
        "door_r": {"pivot": r3([-f["door_pivot"][0], f["door_pivot"][1], f["door_pivot"][2]]), "moves": "hinged at its front edge: set rotation.y; POSITIVE angles swing it open (towards -X); about +1.1 rad is wide open", "level": "0 only"},
        "steering": {"pivot": r3(f["sw_centre"]), "moves": "leave this node alone: it only tilts the wheel onto its column", "level": "0 only"},
        "steering_spin": {"moves": "set rotation.z; positive turns the wheel anticlockwise as the driver sees it (steering left)", "level": "0 only"},
        "wheel_fl / wheel_fr / wheel_rl / wheel_rr": {"moves": "a pivot at the wheel's centre. Steer the two front ones with rotation.y (positive = left). Move the node up and down for suspension travel.", "level": "0 and 1"},
        "wheel_*_spin": {"moves": "rolls: add distance / wheel_radius_m to rotation.x when the vehicle moves forward (+Z)", "level": "0 only; at level 1 the wheel is one mesh under wheel_*, and rolling it is not needed at that distance"},
        "*_mesh": "every named node above carries its mesh on a child called <name>_mesh, which holds the storage scaling. Never move the _mesh nodes.",
    }
    if has_cal:
        nodes["wheel_*_caliper"] = {"moves": "brake caliper: steers with the wheel but must not roll", "level": "0 only"}
    else:
        nodes["note"] = "this vehicle has no caliper nodes; each rear wheel node carries its twin (inner) wheel in the same mesh"
    e = {
        "id": vid, "kind": d["kind"], "name": d["name"],
        "source": "made in this repository by tools/ (Blender used as a Python library); a generic design, no maker's shapes or badges copied",
        "licence": "CC0-1.0", "credit": "none needed",
        "units": "metres, Y up, the vehicle faces +Z, tyres rest on y = 0, the origin is on the ground midway between the axles",
        "drive_side": "left",
        "size_m": {"length": round(b["max"][2] - b["min"][2], 3), "width_with_mirrors": round(b["max"][0] - b["min"][0], 3), "height": round(b["max"][1], 3),
                   "front_z": round(b["max"][2], 3), "rear_z": round(b["min"][2], 3)},
        "wheelbase_m": round(wp["wheel_fl"][2] - wp["wheel_rl"][2], 3), "wheel_radius_m": m["wheel_radius_m"], "tyre_width_m": round(m["tyre_width_m"], 3),
        "wheel_centres": {k: r3(v) for k, v in wp.items()},
        "lods": lods, "nodes": nodes, "people": people(f, d),
        "physics_hints": {"note": "Starting values for a raycast-vehicle model; tune by feel.", "mass_kg": d["mass"],
                          "chassis_box_half_extents": d["chassis"][0], "chassis_box_centre": d["chassis"][1],
                          "collision_boxes_when_parked": [{"half_extents": h, "centre": c} for h, c in d["parked"]],
                          "suspension_rest_length": d["susp"][0], "suspension_travel": d["susp"][1]},
        "materials": mats, "paint_presets": d["paint"],
    }
    for k in ("deck", "beacon", "winch"):
        if k in m:
            e[k] = m[k]
    e.update(d["extra"])
    vehicles.append(e)

manifest = {
    "version": 1, "branch": "vehicles", "units": "metres",
    "notes": ("Everyday vehicles for the game, made by the scripts in tools/. A separate branch of the same repository as the characters, clips, engine and concept car (branch main); pin it by its own commit. "
              "Each entry has the same shape as the concept car's entry on main (levels of detail as PNG-wrapped glTF files using KHR_mesh_quantization, the same node names, a people block, physics hints, materials by name), "
              "so the code that loads and drives the concept car can load and drive these. Differences are stated in each entry: left-hand drive, upright seats, shared palette strips, a second paint colour, "
              "and on the tow truck a beacon material, twin rear wheels and no brake calipers. For a wrapped model, sha256 and bytes describe the model inside the PNG, and file_png_bytes the PNG itself."),
    "palette_note": "One strip of 8-pixel squares for all vehicles here; the first 21 colours are the concept car's.",
    "palette_files": {"color": {"path": "vehicles/common/palette_color.png", "bytes": os.path.getsize("vehicles/common/palette_color.png"), "sha256": sha("vehicles/common/palette_color.png")},
                      "roughness_metalness": {"path": "vehicles/common/palette_orm.png", "bytes": os.path.getsize("vehicles/common/palette_orm.png"), "sha256": sha("vehicles/common/palette_orm.png")}},
    "palette": palette,
    "vehicles": vehicles,
}
for v in vehicles:
    p = f"vehicles/{v['id']}/ao.webp"; v["ao"] = {"path": p, "bytes": os.path.getsize(p), "sha256": sha(p)}
json.dump(manifest, open("manifest.json", "w"), indent=1)
tot = sum(os.path.getsize(os.path.join(r, x)) for r, _, fs in os.walk("vehicles") for x in fs)
print(len(vehicles), "vehicles;", round(tot / 1e6, 2), "MB under vehicles/")
for v in vehicles:
    print(v["id"], v["size_m"], [(l["triangles"], l["draw_calls"], l["file_png_bytes"]) for l in v["lods"]])
