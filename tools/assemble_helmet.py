"""Add the rider's helmet built by tools/helmet.py to the repository and to manifest.json (list "helmets").

Run from the top of the repository after tools/helmet.py package and tools/veh_finish.mjs for each file:
    python3 tools/assemble_helmet.py && python3 tools/pack_png.py manifest.json
Vehicles and motorcycles in the list are left exactly as they are."""
import os, sys, json, hashlib, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__)); DIST = "work/dist"; vid = "helmet_race"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
src = f"{DIST}/{vid}"; out = f"vehicles/{vid}"; os.makedirs(out, exist_ok=True)
f = json.load(open(f"{src}/facts.json")); meta = f["meta"]
USE = {0: "the helmet on the rider being played, or seen within about 12 metres", 1: "riders further away"}
lods = []
for l in f["lods"]:
    n = l["level"]; glb = f"{src}/{vid}_lod{n}.glb"
    rep = json.loads(open(f"{src}/lod{n}.report.txt").read().strip().splitlines()[-1])
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
    wrapped = f"{out}/{vid}_lod{n}.glb.png"; shutil.move(glb + ".png", wrapped)
    lods.append({"level": n, "use": USE[n], "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped), "bytes": os.path.getsize(glb), "sha256": sha(glb),
                 "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"], "nodes": [k for k in rep["nodes"] if not k.endswith("_mesh")],
                 "materials": rep["materials"], "bounds": l["bounds"]})
b = f["lods"][0]["bounds"]
e = {
    "id": vid, "kind": "helmet", "name": "Full-face race helmet with a two-part rear spoiler",
    "source": "made in this repository by tools/helmet.py (Blender used as a Python library); an original design in the style of current track helmets, no maker's shapes, names, logos or graphics copied",
    "licence": "CC0-1.0", "credit": "none needed",
    "units": "metres, Y up, the face looks along +Z, +X is the wearer's left; the origin is the middle of the head, midway between the ear openings",
    "size_m": {"width": round(b["max"][0] - b["min"][0], 3), "length_with_spoiler": round(b["max"][2] - b["min"][2], 3), "height": round(b["max"][1] - b["min"][1], 3),
               "front_z": b["max"][2], "rear_z": b["min"][2], "rim_y": meta["rim_y"], "crown_y": meta["crown_y"], "shell_half_width": meta["outer_half_width"]},
    "lods": lods,
    "nodes": {
        "helmet": "the root. Its mesh (helmet_mesh) is the shell with vents, centre fin, jaw creases, side fins, rear strakes, both spoiler wings and the padded edge of the opening",
        "visor": {"pivot": meta["visor_pivot"], "moves": "the visor on its side pivots; drawn shut. rotation.x negative lifts it, about -0.9 rad is fully open. Keep it shut while riding"},
    },
    "eye_port": {"y_low_front": meta["eye_port"]["y_low_front"], "y_high_front": meta["eye_port"]["y_high_front"],
                 "note": "the wearer's eyes belong about 0.03 m above the origin; the visor is dark and not see-through, so the face need not be drawn behind it"},
    "fit": {
        "made_for": "a head 0.164 m wide at the ears (half-width 0.082 m), its top 0.128 m above the ear openings, its brow 0.118 m ahead of them",
        "place": "put the origin at the middle of the wearer's skull: midway between the ears at the height of the ear openings, and turn it with the head",
        "scale": "one uniform scale s = the largest of: head half-width / 0.082, head top above the origin / 0.128, brow ahead of the origin / 0.118; keep s between 0.95 and 1.15",
        "while_worn": "hide the wearer's hair and any hat; the neck stays drawn below the rim (y = -0.125 x s)",
    },
    "materials": {
        "paint1": {"color_linear": [0.10, 0.42, 0.02], "roughness": 0.28, "metalness": 0.6, "clearcoat": 1.0, "note": "the main colour: give it the motorcycle's paint1"},
        "paint2": {"color_linear": [0.42, 0.28, 0.05], "roughness": 0.3, "metalness": 0.6, "clearcoat": 1.0,
                   "note": "the accent: twin crown stripes, the band behind the visor, jaw creases, pivot caps, spoiler end plates. Give it the motorcycle's paint2"},
        "palette": "the shared strips (palette_files), as on the vehicles here: satin black lower shell, vents, fins, spoiler, edge trim, padding",
        "visor": {"color_linear": [0.012, 0.016, 0.024], "roughness": 0.06, "metalness": 0.9, "clearcoat": 1.0, "opacity": 1.0,
                  "note": "dark mirrored visor, opaque. A new material name: build it from these numbers"},
    },
    "ao": None,
    "second_uv": "present (each face has its own place) but no baked shading picture is supplied",
}
m = json.load(open("manifest.json"))
m["version"] = 4
m["helmets_note"] = ("Version 4 added the list 'helmets': one full-face race helmet for the motorcycle rider (tools/helmet.py), at two levels of detail. "
                     "It takes the motorcycle's two paint colours. Vehicles and motorcycles are unchanged, byte for byte.")
m["helmets"] = [e]
json.dump(m, open("manifest.json", "w"), indent=1)
print(json.dumps({"lods": [(l["level"], l["triangles"], l["file_png_bytes"], l["sha256"][:12]) for l in lods], "size": e["size_m"]}))
