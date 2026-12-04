"""Add the motorcycles built by tools/bike.py to the repository and to manifest.json (list "motorcycles").

Run from the top of the repository after tools/bike.py <id> package and tools/veh_finish.mjs for each file:
    python3 tools/assemble_bikes.py && python3 tools/pack_png.py manifest.json
The four-wheeled vehicles in the list are left exactly as they are."""
import os, sys, json, math, hashlib, shutil, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); DIST = "work/dist"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
GOLD, BLK, SILV, WHT, RED = [0.42, 0.28, 0.05], [0.012, 0.012, 0.014], [0.75, 0.75, 0.73], [0.82, 0.82, 0.80], [0.45, 0.02, 0.02]
PAINTS = [{"id": "lime_gold", "paint1": [0.10, 0.42, 0.02], "paint2": GOLD}, {"id": "blue_silver", "paint1": [0.01, 0.05, 0.42], "paint2": SILV},
          {"id": "red_white", "paint1": RED, "paint2": WHT}, {"id": "white_red", "paint1": WHT, "paint2": RED}, {"id": "black_gold", "paint1": BLK, "paint2": GOLD},
          {"id": "yellow_black", "paint1": [0.75, 0.45, 0.01], "paint2": BLK}, {"id": "orange_black", "paint1": [0.8, 0.18, 0.01], "paint2": BLK},
          {"id": "silver_blue", "paint1": [0.42, 0.44, 0.47], "paint2": [0.01, 0.05, 0.42]}]
DESCR = {
    "superbike_1000": dict(name="Supersport motorcycle, litre class, full fairing", default="lime_gold", top_kmh=299, zero_100_s=3.1),
    "superbike_600": dict(name="Supersport motorcycle, middleweight class, full fairing", default="blue_silver", top_kmh=260, zero_100_s=3.5),
}
bikes = []
for vid, d in DESCR.items():
    src = f"{DIST}/{vid}"; out = f"vehicles/{vid}"; os.makedirs(out, exist_ok=True)
    f = json.load(open(f"{src}/facts.json")); m = f["meta"]; pv = f["pivots"]
    Image.open(f"{src}/ao.png").convert("L").convert("RGB").save(f"{out}/ao.webp", "WEBP", quality=84, method=6)
    lods = []
    for l in f["lods"]:
        n = l["level"]; glb = f"{src}/{vid}_lod{n}.glb"
        rep = json.loads(open(f"{src}/lod{n}.report.txt").read().strip().splitlines()[-1])
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
        wrapped = f"{out}/{vid}_lod{n}.glb.png"; shutil.move(glb + ".png", wrapped)
        lods.append({"level": n, "use": l["use"], "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped), "bytes": os.path.getsize(glb), "sha256": sha(glb),
                     "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"],
                     "nodes": [k for k in rep["nodes"] if not k.endswith("_mesh")], "materials": rep["materials"]})
    b = f["lods"][0]["bounds"]; half = pv["rake_rad"] / 2
    mir = lambda p: [round(-p[0], 3), p[1], p[2]]
    p1 = next(p["paint1"] for p in PAINTS if p["id"] == d["default"]); p2 = next(p["paint2"] for p in PAINTS if p["id"] == d["default"])
    e = {
        "id": vid, "kind": "motorcycle", "name": d["name"],
        "source": "made in this repository by tools/bike.py (Blender used as a Python library); a generic design of its class, no maker's shapes, names or badges copied",
        "licence": "CC0-1.0", "credit": "none needed",
        "units": "metres, Y up, the motorcycle faces +Z, tyres rest on y = 0, the origin is on the ground midway between the axles; +X is the rider's left",
        "size_m": {"length": round(b["max"][2] - b["min"][2], 3), "width_with_mirrors": round(b["max"][0] - b["min"][0], 3), "height": round(b["max"][1], 3),
                   "front_z": b["max"][2], "rear_z": b["min"][2]},
        "wheelbase_m": m["wheelbase_m"], "rake_deg": m["rake_deg"], "trail_m": m["trail_m"],
        "front_wheel_radius_m": m["front_wheel_radius_m"], "rear_wheel_radius_m": m["rear_wheel_radius_m"],
        "front_tyre_width_m": m["front_tyre_width_m"], "rear_tyre_width_m": m["rear_tyre_width_m"],
        "wheel_centres": {"wheel_f": [round(x, 4) for x in pv["wheel_f"]], "wheel_r": [round(x, 4) for x in pv["wheel_r"]]},
        "lods": lods,
        "nodes": {
            "how_to_lean": "Lean, pitch and move the whole motorcycle by its root: the origin is on the ground line between the tyres, so rotation.z of the root leans it about the tyres (positive = to the rider's left).",
            "body": "frame, engine, fairing, tank, seat and tail: does not move by itself",
            "stand": {"pivot": [round(x, 4) for x in pv["stand"]], "moves": "the side stand, drawn in its down position. Hide it while the motorcycle is ridden. Parked: show it and lean the root 0.19 rad (11 degrees) to the left, so its foot rests on the ground", "level": "0 only"},
            "fork": {"pivot": [round(x, 4) for x in pv["fork"]], "rotation_xyzw": [round(-math.sin(half), 5), 0, 0, round(math.cos(half), 5)],
                     "moves": "leave this node alone: it only tilts the front end back onto the steering axis (the rake)", "level": "0 and 1"},
            "fork_turn": {"moves": "steering: set rotation.y; positive turns the bars to the rider's left; full lock is about 0.47 rad (27 degrees) each way. Fork legs, clamps, bars and grips are here", "level": "0 and 1"},
            "wheel_f": {"moves": "what rides on the front axle without rolling (sliders, mudguard, calipers). For fork travel slide it along its local y: +0.11 m is fully compressed", "level": "0 only"},
            "wheel_f_spin": {"moves": "rolls: add distance / front_wheel_radius_m to rotation.x when the motorcycle moves forward (+Z). Its rest rotation is not zero (it undoes the rake); add to it, do not overwrite the other two angles", "level": "0 only"},
            "swingarm": {"pivot": [round(x, 4) for x in pv["swingarm"]], "moves": "rear suspension: set rotation.x; positive lifts the rear wheel towards the seat (compression); about 0.10 rad is full travel. Chain, mudguard and rear caliper are here", "level": "0 only"},
            "wheel_r": {"moves": "a pivot at the rear axle; leave it alone at level 0. At level 1 it carries the whole rear wheel", "level": "0 and 1"},
            "wheel_r_spin": {"moves": "rolls: add distance / rear_wheel_radius_m to rotation.x when the motorcycle moves forward", "level": "0 only"},
            "*_mesh": "every named node above carries its mesh on a child called <name>_mesh. Never move the _mesh nodes.",
            "level_1": "nodes body (with swingarm and stand), fork > fork_turn (fork and front wheel in one piece), wheel_r. Rolling is not needed at that distance.",
            "level_2": "one node: body.",
        },
        "rider": {
            "note": "Points in motorcycle space at rest. The grips turn with fork_turn about the steering axis; everything else is fixed to the body.",
            "seat": m["seat"], "pillion_seat": m["pillion_seat"],
            "grip_left": m["grip_left"], "grip_right": mir(m["grip_left"]), "peg_left": m["peg_left"], "peg_right": mir(m["peg_left"]),
            "tank_top": m["tank_top"], "screen_top": m["screen_top"], "stand_foot": m["stand_foot"],
            "left_foot_on_ground": [0.30, 0.0, round(m["peg_left"][2] + 0.12, 3)],
            "posture": {"riding": "hips on seat, both hands on the grips, balls of the feet on the pegs, knees against the tank, back leaning forward about 45 degrees, head up looking ahead",
                        "tucked": "above about 120 km/h: chest down to tank_top, helmet just below and behind screen_top, elbows in",
                        "cornering": "the rider leans with the motorcycle; the head stays level and turns into the corner; the inside knee opens a little past 25 degrees of lean",
                        "braking": "arms straighten and the body shifts a little forward; under hard acceleration it shifts back",
                        "stopped": "left foot down on the ground (left_foot_on_ground), right foot on its peg, the motorcycle upright; both hands stay on the grips"},
        },
        "physics_hints": {"note": "Starting values; tune by feel.", "mass_kg": m["mass_kg"], "rider_adds_kg": 80, "power_kw": m["power_kw"],
                          "top_speed_kmh": d["top_kmh"], "zero_to_100_s": d["zero_100_s"], "braking_g": 1.0, "max_lean_deg": 50, "steering_lock_deg": 27,
                          "centre_of_mass": [0.0, 0.55, 0.05], "collider": {"shape": "box", "half_extents": [0.20, 0.42, 0.95], "centre": [0.0, 0.60, -0.04]},
                          "balance": "a single-track vehicle: lean angle for a steady corner = atan(v^2 / (g * radius)); below walking pace keep it upright by the rider's foot"},
        "materials": {"paint1": {"color_linear": p1, "roughness": 0.28, "metalness": 0.6, "clearcoat": 1.0, "note": "bodywork colour; any paint preset"},
                      "paint2": {"color_linear": p2, "roughness": 0.3, "metalness": 0.6, "clearcoat": 1.0, "note": "accent colour: wheels, fork tubes, winglets, the fairing stripe, the seat cowl"},
                      "signallight": {"emissive_linear": [0.8, 0.35, 0.0], "note": "the four indicators"},
                      "palette": "the shared strips (palette_files), as on the other vehicles here",
                      "glass": {"color_linear": [0.05, 0.07, 0.08], "opacity": 0.4, "roughness": 0.05, "note": "the screen"},
                      "headlight": {"emissive_linear": [0.54, 0.74, 1.0]}, "brakelight": {"emissive_linear": [0.7, 0.0, 0.0], "note": "tail lamp; brighten when braking"}},
        "paint_presets": PAINTS, "default_paint": d["default"],
    }
    p = f"{out}/ao.webp"; e["ao"] = {"path": p, "bytes": os.path.getsize(p), "sha256": sha(p), "uv_set": 1}
    bikes.append(e)

man = json.load(open("manifest.json"))
man["version"] = 3
man["motorcycles_note"] = ("Version 2 added and version 3 rebuilt the list 'motorcycles': two supersport motorcycles of generic design (second pass: layered angular fairings, winglets, engine and exhaust detail, two-colour paints). Their entries differ from the four-wheeled ones: "
                           "two wheels (wheel_f, wheel_r), a fork that tilts and turns, a swingarm, a side stand and a rider block instead of a people block. "
                           "The four-wheeled entries are unchanged, byte for byte.")
man["motorcycles"] = bikes
json.dump(man, open("manifest.json", "w"), indent=1)
for v in bikes:
    print(v["id"], v["size_m"], [(l["triangles"], l["draw_calls"], l["file_png_bytes"]) for l in v["lods"]])
tot = sum(os.path.getsize(os.path.join(r, x)) for r, _, fs in os.walk("vehicles") for x in fs)
print(round(tot / 1e6, 2), "MB under vehicles/")
