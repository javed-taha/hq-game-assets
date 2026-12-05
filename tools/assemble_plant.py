"""Add the plant-floor pieces (built by tools/plant.py pack) to the repository and to manifest.json (list "plant_pieces").

Run from the top of the repository after tools/plant.py pack and tools/veh_finish.mjs for each file:
    python3 tools/assemble_plant.py && python3 tools/pack_png.py manifest.json
Every other list in the manifest is left exactly as it is.
Version 7: steel blanks on a pallet, a rack cart of pressed panels, a body skid."""
import os, sys, json, hashlib, shutil, subprocess
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); DIST = "work/dist"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
INFO = {
    "blank_pallet": ("Steel blanks on a pallet", "flat steel blanks, stacked and strapped on a steel pallet with four corner posts: what waits in front of the press. One pallet stands for one car's worth of steel. Pallets stack on each other's corner posts",
                     "before the press (raw material)"),
    "panel_cart": ("Rack cart of pressed panels", "a rolling rack cart with one car's pressed outer panels standing in it (two front door skins, bonnet, roof, boot lid), cut from the sedan's own body shell: what leaves the press and waits for body welding",
                   "after the press, before body welding"),
    "body_skid": ("Body skid", "the steel skid a body rides on from welding to the marriage with the chassis: two runners, cross members, four posts with pads",
                  "under every body shell and trimmed body on the line"),
}
entries = []
for vid in ("blank_pallet", "panel_cart", "body_skid"):
    src = f"{DIST}/{vid}"; out = f"vehicles/plant_pieces/{vid}"; os.makedirs(out, exist_ok=True)
    f = json.load(open(f"{src}/facts.json"))
    Image.open(f"{src}/ao.png").convert("L").convert("RGB").save(f"{out}/ao.webp", "WEBP", quality=84, method=6)
    lods = []
    for l in f["lods"]:
        n = l["level"]; glb = f"{src}/{vid}_lod{n}.glb"
        rep = json.loads(open(f"{src}/lod{n}.report.txt").read().strip().splitlines()[-1])
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "pack_png.py"), glb], check=True)
        wrapped = f"{out}/{vid}_lod{n}.glb.png"; shutil.move(glb + ".png", wrapped)
        lods.append({"level": n, "use": "near (within about 15 m)" if n == 0 else "further away; draw these as instances", "file_png": wrapped, "file_png_bytes": os.path.getsize(wrapped),
                     "bytes": os.path.getsize(glb), "sha256": sha(glb), "triangles": int(rep["triangles"]), "draw_calls": rep["draw_calls"],
                     "nodes": [k for k in rep["nodes"] if not k.endswith("_mesh")], "materials": rep["materials"], "bounds": l["bounds"]})
    b = f["lods"][0]["bounds"]; ao = f"{out}/ao.webp"; name, what, where = INFO[vid]
    e = {"id": vid, "kind": "plant_piece", "name": name, "what": what, "where_on_the_line": where,
         "source": "made in this repository by tools/plant.py (Blender used as a Python library); a generic design, no maker's shapes or badges copied",
         "licence": "CC0-1.0", "credit": "none needed",
         "units": "metres, Y up, length along Z; the origin is on the floor at the centre of the piece",
         "size_m": {"length": round(b["max"][2] - b["min"][2], 3), "width": round(b["max"][0] - b["min"][0], 3), "height": round(b["max"][1], 3)},
         "lods": lods,
         "materials": {"palette": "the one material: the shared colour strip of this branch (palette_files), as on the vehicles"},
         "ao": {"path": ao, "bytes": os.path.getsize(ao), "sha256": sha(ao)},
         "second_uv": "present: ao.webp is baked shading for the SECOND UV set (aoMap, channel 1)"}
    e.update(f.get("extra") or {})
    entries.append(e)
m = json.load(open("manifest.json"))
m["version"] = 7
m["plant_pieces_note"] = (
    "Version 7 added the list 'plant_pieces': what stands on a car plant's floor before there is a body. "
    "The stages of a build can now be shown as: (1) steel blanks on a pallet (blank_pallet) in front of the press; "
    "(2) pressed panels on a rack cart (panel_cart) between the press and body welding; "
    "(3) the welded body shell on a skid (a shell from 'build_stages' on body_skid), bare metal, then primed, then painted; "
    "(4) the trimmed body and (5) the finished car, as described in build_stages_note. "
    "Every file that was in version 6 is unchanged, byte for byte.")
m["plant_pieces"] = entries
json.dump(m, open("manifest.json", "w"), indent=1)
print(json.dumps([{"id": e["id"], "size": e["size_m"], "lods": [(l["level"], l["triangles"], l["file_png_bytes"], l["draw_calls"], l["materials"]) for l in e["lods"]], "ao": e["ao"]["bytes"]} for e in entries], indent=0))
