"""Rebuild manifest.json for the world branch from the lists each tool writes.

Run it from the top of the repository:  python3 tools/manifest.py && python3 tools/pack_png.py manifest.json
Every file named in the manifest gets its size in bytes and its SHA-256, so a game can check what it received.
"""
import json, os, hashlib

def stamp(path):
    b = open(path, "rb").read()
    return {"path": path, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

manifest = {
    "version": 2,
    "branch": "world",
    "units": "metres",
    "notes": ("World art for the game: surfaces for winter ground and for building fronts and roofs; a winter sky with its light measured; trees follow. "
              "This is a separate branch of the same repository as the characters, clips, engine and vehicles (branch main). "
              "Pin it by its own commit. Pictures load as ordinary pictures; anything else is wrapped in a PNG the same way as on main."),
}
if os.path.exists("surfaces/surfaces.json"):
    s = json.load(open("surfaces/surfaces.json"))
    manifest["surfaces_note"] = s["note"]
    manifest["surfaces"] = []
    for e in s["surfaces"]:
        e = dict(e)
        e["files"] = {k: stamp(e[k]) for k in ("color", "normal", "rough")}
        manifest["surfaces"].append(e)
for kind in ("trees", "sky"):
    p = f"{kind}/{kind}.json"
    if os.path.exists(p):
        d = json.load(open(p))
        manifest[f"{kind}_note"] = d.get("note", "")
        manifest[kind] = d[kind]
json.dump(manifest, open("manifest.json", "w"), indent=1)
print("manifest.json", os.path.getsize("manifest.json"), "bytes;", len(manifest.get("surfaces", [])), "surfaces")
