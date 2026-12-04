"""Put the built animals into the repository and write manifest.json.
Run from the top of the repository after `python tools/zoo.py <id> pack` and `node tools/animal_finish.mjs` for each animal:
    python3 tools/assemble.py && python3 tools/pack_png.py manifest.json
"""
import os, sys, json, hashlib, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); DIST = "work/dist/animals"
ORDER = ["dog", "cat", "hare", "squirrel", "magpie"]
ABOUT = {
    "dog": dict(kind="pet", where="on a lead with a walker, or sitting by a door; never loose on the road",
                clips={"idle": "standing, looking about, tail wagging", "walk": "walk", "run": "trot", "sit": "sitting on its haunches, front legs straight"}),
    "cat": dict(kind="pet", where="on a window sill, a step or a wall; slips away when approached",
                clips={"idle": "standing, tail swaying", "walk": "walk", "run": "trot", "sit": "sitting upright, tail curled round"}),
    "hare": dict(kind="wild", where="on snow-covered grass and under spruces, often quite still; bolts when someone comes within a few metres",
                 clips={"idle": "crouched, ears turning", "hop": "slow hop", "run": "full bound", "alert": "upright on its hind legs, watching"}),
    "squirrel": dict(kind="wild", where="at the foot of trees and along fences; runs up the nearest trunk when approached",
                     clips={"idle": "on all fours, tail flicking", "hop": "hop", "run": "fast bound", "eat": "sitting up with something held to its mouth"}),
    "magpie": dict(kind="wild bird", where="on the ground in ones and twos, on roof edges, fences and lamp posts; flies off when approached",
                   clips={"idle": "standing, head turning sharply, tail flicking up", "walk": "strutting walk", "hop": "two-footed hop", "peck": "pecking at the ground", "fly": "flapping flight, legs tucked; move it along its path at the given speed"}),
}
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
animals = []
for a in ORDER:
    src = f"{DIST}/{a}"; out = f"animals/{a}"; os.makedirs(out, exist_ok=True)
    f = json.load(open(f"{src}/facts.json")); rep = json.loads(open(f"{src}/report.txt").read().strip().splitlines()[-1])
    glb = f"{src}/{a}.glb"
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
    wrapped = f"{out}/{a}.glb.png"; shutil.move(glb + ".png", wrapped)
    b = f["bounds"]; lo, hi = b["min"], b["max"]
    clips = []
    for c in f["clips"]:
        clips.append({"name": c["name"], "what": ABOUT[a]["clips"][c["name"]], "seconds": c["seconds"], "loop": c["loop"], "speed_m_s": c["speed_m_s"],
                      "lowest_point_m": c["lowest_point_m"]})      # as measured; tools/apply_floor_fix.py then corrects the clips and this figure
    animals.append({
        "id": a, "name": f["name"], "kind": ABOUT[a]["kind"], "where_it_belongs": ABOUT[a]["where"],
        "source": "made in this repository by tools/ (Blender used as a Python library)", "licence": "CC0-1.0",
        "units": "metres, Y up, the animal faces +Z, its feet rest on y = 0, the origin is on the ground under its hips (under its body for the bird)",
        "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped), "bytes": os.path.getsize(glb), "sha256": sha(glb),
        "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"], "bones": rep["joints"][0],
        "size_m": {"length": round(hi[2] - lo[2], 3), "width": round(hi[0] - lo[0], 3), "height": round(hi[1], 3), "front_z": hi[2], "rear_z": lo[2]},
        "collider": {"shape": "capsule along z", "radius": round(max(hi[0] - lo[0], hi[1] * 0.6) / 2, 3), "half_length": round((hi[2] - lo[2]) / 2, 3), "centre": [0, round(hi[1] * 0.55, 3), round((hi[2] + lo[2]) / 2, 3)]},
        "clips": clips,
    })
manifest = {
    "version": 1, "branch": "animals", "units": "metres",
    "notes": ("Animals for the game, made by the scripts in tools/. A separate branch of the same repository; pin it by its own commit. "
              "Each animal is ONE file: a skinned mesh with its skeleton and all of its motion clips inside, wrapped in a PNG the same way as every other model (sha256 and bytes describe the file inside the PNG). "
              "Unwrap it and give it to the glTF loader; the clips arrive as the file's animations, by name. "
              "The coat is stored as vertex colours (COLOR_0), not as a picture: build one material with vertexColors on, roughness 0.9, metalness 0 (roughness 0.55 for the magpie, whose feathers have a sheen). No pictures, no second UV set. "
              "Every clip was made with the feet placed on the ground and then checked frame by frame: lowest_point_m is the lowest any part of the body reaches in that clip, and it is never below 0. "
              "So an animal whose origin is put on the ground surface has nothing under the surface, in any clip. "
              "Clips are made on the spot: move the animal along its heading at the clip's speed_m_s and the feet will not slide. Cross-fade between clips over about 0.2 seconds."),
    "animals": animals,
}
json.dump(manifest, open("manifest.json", "w"), indent=1)
for x in animals: print(x["id"], x["size_m"], x["triangles"], x["bones"], x["file_png_bytes"], [(c["name"], c["seconds"], c["speed_m_s"], c["lowest_point_m"]) for c in x["clips"]])
