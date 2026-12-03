"""Rebuild manifest.json for the people branch.

Usage: python3 tools/manifest.py <info.jsonl>
  info.jsonl is the output of:  node tools/info.mjs characters/*/*.glb
Run it from the top of the repository, after tools/pack_png.py has wrapped the models.
Afterwards wrap the manifest itself:  python3 tools/pack_png.py manifest.json

Each entry has the same shape as a character on the main branch, so a game reads both lists with the same code.
"""
import sys, os, glob, json, hashlib

info = {}
for line in open(sys.argv[1]):
    d = json.loads(line); info[os.path.basename(d["file"])] = d
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
SRC = {"source": "Microsoft Rocketbox Avatar Library", "licence": "MIT"}

def dress(cid):
    if cid.startswith("business"): return "business"
    if cid.startswith("security"): return "security"
    if cid.startswith(("construction", "wood", "delivery", "gardener")): return "workwear"
    if cid.startswith("sports"): return "sportswear"
    return "everyday"

chars = []
for d in sorted(glob.glob("characters/*/")):
    cid = os.path.basename(d.rstrip("/")); model = f"characters/{cid}/{cid}.glb"; i = info[cid + ".glb"]
    def pics(sub):
        return {os.path.basename(f)[:-5]: f.replace(os.sep, "/") for f in sorted(glob.glob(os.path.join(d, sub, "*.webp")))}
    tex = pics("")
    parts = [m.split("_")[-1] for m in i["materials"]]
    chars.append({
        "id": cid, "sex": "f" if "female" in cid else "m", "dress": dress(cid),
        "model_bytes": os.path.getsize(model), "model_sha256": sha(model),
        "model_png": model + ".png", "model_png_bytes": os.path.getsize(model + ".png"),
        "triangles": int(i["triangles"]), "bones": i["bones"], "materials": i["materials"], "parts": parts,
        "alpha_parts": [p for p in parts if p == "opacity" or p == "glasses"],
        "textures": tex, "textures_2k": pics("2k"), "textures_512": pics("512"),
        "texture_bytes": {k: sum(os.path.getsize(p) for p in v.values()) for k, v in (("1k", tex), ("2k", pics("2k")), ("512", pics("512")))},
        **SRC})
cast = json.load(open("tools/cast.json"))
for c in chars:
    c.update(cast["characters"][c["id"]]); c.setdefault("season", "any")
chars.sort(key=lambda c: (["office", "plant", "roadside", "security", "civilian"].index(c["role"]), c["id"]))

manifest = {
    "version": 3, "branch": "people", "units": "metres, Y up, characters face +Z, feet at the origin",
    "notes": (
        "More characters for the same game, on their own branch so that each branch stays under the 50 MB limit of the content network. "
        "Every entry has the same shape as a character on the main branch, uses the same 80-bone skeleton and plays the same motion clips "
        "(the clips are on main). Models carry no embedded pictures; the part of a mesh is the last word of its material name; do not flip "
        "pictures vertically; colour pictures are sRGB. Models exist only as model_png: the file byte for byte inside a PNG picture "
        "(read the pixels as RGB, three bytes per pixel; bytes 0-3 are the letters HQB1, bytes 4-7 the file length, little-endian, and the "
        "file follows). model_sha256 and model_bytes describe the file you get back. This branch holds the 1,024-pixel pictures and the "
        "512-pixel colour pictures; textures_2k is empty here. New in version 2: each character has role, age, outfit and season; "
        "characters_on_main gives role and outfit for the eleven characters on the main branch; face says how to move the face bones."),
    "cast_note": cast["note"], "characters": chars, "characters_on_main": cast["characters_on_main"], "face": cast["face"]}
json.dump(manifest, open("manifest.json", "w"), indent=1)
print(len(chars), "characters;", sorted({c["dress"] for c in chars}))
