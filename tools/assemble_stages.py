"""Add the build-stage models (the welded body shell of each car, built by tools/car.py <id> shell) to the repository
and to manifest.json (list "build_stages").

Run from the top of the repository after tools/car.py <id> shell and tools/veh_finish.mjs for each file:
    python3 tools/assemble_stages.py && python3 tools/pack_png.py manifest.json
Vehicles, motorcycles and helmets in the list are left exactly as they are.
Version 6: the station wagon's shell joins the sedan's and the SUV's."""
import os, sys, json, hashlib, shutil, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); DIST = "work/dist"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
USE = {0: "one body seen from a few metres (within about 8 m)", 1: "every other body on the line; draw these as instances"}
NAMES = {"sedan": "Body shell of the mid-size four-door sedan", "suv": "Body shell of the mid-size sport utility vehicle",
         "wagon": "Body shell of the mid-size station wagon"}
entries = []
for car in ("sedan", "suv", "wagon"):
    vid = car + "_shell"; src = f"{DIST}/{vid}"; out = f"vehicles/build_stages/{vid}"; os.makedirs(out, exist_ok=True)
    f = json.load(open(f"{src}/facts.json"))
    Image.open(f"{src}/ao.png").convert("L").convert("RGB").save(f"{out}/ao.webp", "WEBP", quality=84, method=6)
    lods = []
    for l in f["lods"]:
        n = l["level"]; glb = f"{src}/{vid}_lod{n}.glb"
        rep = json.loads(open(f"{src}/lod{n}.report.txt").read().strip().splitlines()[-1])
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
        wrapped = f"{out}/{vid}_lod{n}.glb.png"; shutil.move(glb + ".png", wrapped)
        lods.append({"level": n, "use": USE[n], "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped), "bytes": os.path.getsize(glb), "sha256": sha(glb),
                     "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"], "nodes": [k for k in rep["nodes"] if not k.endswith("_mesh")],
                     "materials": rep["materials"], "bounds": l["bounds"]})
    b = f["lods"][0]["bounds"]; ao = f"{out}/ao.webp"
    entries.append({
        "id": vid, "kind": "build_stage", "of_vehicle": car, "name": NAMES[car],
        "what": "the welded body with its four doors hung: no glass, no lamps, no trim, no cabin, no wheels. The same shape and the same space as the finished vehicle's body, so it can stand exactly where the finished car will stand",
        "source": "made in this repository by tools/car.py (Blender used as a Python library); a generic design, no maker's shapes or badges copied",
        "licence": "CC0-1.0", "credit": "none needed",
        "units": "metres, Y up, the body faces +Z; the origin is on the ground midway between the axles, as for the finished vehicle (the shell's lowest point is above y = 0: it has no wheels)",
        "size_m": {"length": round(b["max"][2] - b["min"][2], 3), "width": round(b["max"][0] - b["min"][0], 3), "lowest_y": round(b["min"][1], 3), "highest_y": round(b["max"][1], 3)},
        "lods": lods,
        "materials": {"paint1": {"what": "the only material; tint it by stage", "metalness": 0.6, "roughness": 0.28, "clearcoat": 1.0, "clearcoat_roughness": 0.06, "ao_map": ao,
                                 "stage_colours_linear": {"body_in_white (after welding, bare metal)": {"color": [0.42, 0.44, 0.46], "metalness": 0.9, "roughness": 0.45, "clearcoat": 0.0},
                                                          "primed (first coat, in the paint shop)": {"color": [0.30, 0.31, 0.32], "metalness": 0.0, "roughness": 0.7, "clearcoat": 0.0},
                                                          "painted": "the car's own paint1 colour with the numbers above"}}},
        "ao": {"path": ao, "bytes": os.path.getsize(ao), "sha256": sha(ao)},
        "second_uv": "present: ao.webp is baked shading for the SECOND UV set (aoMap, channel 1)",
    })
m = json.load(open("manifest.json"))
m["version"] = 6
m["build_stages_note"] = (
    "Version 5 added the list 'build_stages': the body shell of the sedan and of the SUV, for showing a car being built on a plant floor. "
    "One mesh, one material (paint1), one draw call, two levels of detail. How the stages of a build can be shown with what is here: "
    "(1) pressed panels: flat sheets, not supplied; (2) welded body = this shell tinted bare metal; (3) painted body = this shell in the car's colour; "
    "(4) trimmed body = the finished vehicle from the list 'vehicles' with its four wheel nodes hidden (glass, lamps, cabin and doors are there), held at the shell's height; "
    "(5) marriage and final assembly = the finished vehicle with its wheels shown, lowered to y = 0. "
    "Version 6 added the station wagon: 'wagon' at the end of the list 'vehicles' (same shape as the sedan's entry; it shares the sedan's floor, front and wheels) and 'wagon_shell' here. "
    "Every file that was in version 5 is unchanged, byte for byte.")
m["build_stages"] = entries
json.dump(m, open("manifest.json", "w"), indent=1)
print(json.dumps([{"id": e["id"], "size": e["size_m"], "lods": [(l["level"], l["triangles"], l["file_png_bytes"], l["sha256"][:12]) for l in e["lods"]], "ao": e["ao"]["bytes"]} for e in entries], indent=0))
