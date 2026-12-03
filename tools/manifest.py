"""Rebuild manifest.json from the files in this repository.

Usage: python3 tools/manifest.py <info.jsonl>
  info.jsonl is the output of:  node tools/info.mjs characters/*/*.glb <folder with the converted clips>/*.glb
Run it from the top of the repository, after tools/pack_png.py has wrapped the models and clips.
Afterwards wrap the manifest itself:  python3 tools/pack_png.py manifest.json
"""
import sys, os, glob, json, hashlib

info = {}
for line in open(sys.argv[1]):
    d = json.loads(line); info[os.path.basename(d["file"])] = d
clip_dir = os.path.dirname(next(d["file"] for d in info.values() if "seconds" in d and "materials" not in d))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
SRC = {"source": "Microsoft Rocketbox Avatar Library", "licence": "MIT"}

KINDS = [  # first match wins: (text in the clip id, kind, plays in a loop)
    ("walk_", "walk", True), ("run_", "run", True),
    ("sit_down_", "sit_down", False), ("sit_stand_up_", "stand_up", False),
    ("sit_table_", "sit_table", True), ("sit_chair_", "sit", True),
    ("work_table", "work_table", True), ("work_mid", "work_stand", True),
    ("gestic_talk_", "talk", True), ("gestic_listen_", "listen", True), ("gestic_presentation_", "present", True),
    ("documents_", "read", True), ("wave_", "wave", False), ("idle_", "idle", True),
]

# Checked by eye in the viewer: the two "work" clips are STANDING (hands at a bench at waist height, or at chest height).
# Only the "sit" clips are seated; sit_down ends seated and stand_up starts seated.
POSE = {"sit": "seated", "sit_table": "seated", "sit_down": "standing to seated", "stand_up": "seated to standing"}
KIND_NOTES = {
    "sit": "seated on a chair, hands in the lap", "sit_table": "seated at a table, hands on it",
    "work_table": "STANDING, working with the hands at waist height, looking down (a bench or counter)",
    "work_stand": "standing, working with the hands at chest height",
    "listen": "standing, listening", "talk": "standing, talking with gestures", "present": "standing, presenting to one side",
    "read": "standing, looking through a document", "wave": "standing, one wave", "idle": "standing still, several variants",
}

chars = []
for d in sorted(glob.glob("characters/*/")):
    cid = os.path.basename(d.rstrip("/")); model = f"characters/{cid}/{cid}.glb"; i = info[cid + ".glb"]
    def pics(sub):
        return {os.path.basename(f)[:-5]: f.replace(os.sep, "/") for f in sorted(glob.glob(os.path.join(d, sub, "*.webp")))}
    tex = pics("")
    parts = [m.split("_")[-1] for m in i["materials"]]
    order = ["business_male_01", "business_female_01"]  # the default player and the default receptionist stay first
    chars.append({
        "id": cid, "sex": "f" if "female" in cid else "m",
        "dress": "business" if "business" in cid else "security" if "security" in cid else "everyday",
        "model_bytes": os.path.getsize(model), "model_sha256": sha(model),
        "model_png": model + ".png", "model_png_bytes": os.path.getsize(model + ".png"),
        "triangles": int(i["triangles"]), "bones": i["bones"], "materials": i["materials"], "parts": parts,
        "alpha_parts": [p for p in parts if p == "opacity" or p == "glasses"],
        "textures": tex, "textures_2k": pics("2k"), "textures_512": pics("512"),
        "texture_bytes": {k: sum(os.path.getsize(p) for p in v.values()) for k, v in (("1k", tex), ("2k", pics("2k")), ("512", pics("512")))},
        **SRC})
chars.sort(key=lambda c: (0 if c["id"] == "business_male_01" else 1 if c["id"] == "business_female_01" else 2, c["dress"] != "business", c["id"]))

anims = []
for f in sorted(glob.glob("animations/*.glb.png")):
    aid = os.path.basename(f)[:-8]; i = info[aid + ".glb"]; orig = os.path.join(clip_dir, aid + ".glb")
    kind, loop = next((k, l) for key, k, l in KINDS if key in aid)
    a = {"id": aid, "sex": aid[0], "kind": kind, "pose": POSE.get(kind, "standing"), "loop": loop, "seconds": i["seconds"],
         "file_png": f.replace(os.sep, "/"), "file_png_bytes": os.path.getsize(f),
         "bytes": os.path.getsize(orig), "sha256": sha(orig)}
    t = i.get("travel")
    if t and kind in ("walk", "run"):
        a["travel_m"] = round(t["z"], 3); a["speed_mps"] = round(t["z"] / i["seconds"], 2)
    anims.append({**a, **SRC})

manifest = {
    "version": 8, "units": "metres, Y up, characters face +Z, feet at the origin",
    "notes": (
        "Models carry no embedded pictures. The part of a mesh is the last word of its material name (body, head, opacity, "
        "and on some characters equipment or glasses). A part's pictures are <part>_color, <part>_normal and <part>_rough in "
        "textures; a part named in alpha_parts is see-through (hair cards, lashes, glasses) and its colour picture carries the "
        "transparency. Do not flip pictures vertically. Colour pictures are sRGB; normal and rough pictures are plain data. "
        "A rough picture is a roughness map (roughnessMap with roughness 1, metalness 0). textures is the 1024-pixel set; "
        "textures_2k holds full-detail versions of some of them (fall back to textures for the rest); textures_512 is colour "
        "only, for far characters and weak computers. "
        "Models exist only as model_png (since version 8 the plain .glb files are no longer stored; unwrap the PNG to get one). "
        "model_png and file_png hold the original file byte for byte inside a PNG picture, for pages that may load pictures "
        "but not data files: read the pixels as RGB, three bytes per pixel; bytes 0-3 are the letters HQB1, bytes 4-7 the "
        "file length (little-endian), and the file follows. sha256 and bytes describe the file you get back. "
        "Animation clips exist only in this wrapped form. Each holds one clip that plays on every character; use clips of the "
        "character's own sex. travel_m is how far a walk or run moves the root bone (Bip01) forward per loop and speed_mps "
        "its natural speed: remove the Bip01 position track to walk on the spot and scale playback by real speed / speed_mps."),
    "kind_notes": KIND_NOTES, "characters": chars, "animations": anims}
if os.path.exists("surfaces/surfaces.json"):
    sf = json.load(open("surfaces/surfaces.json"))
    manifest["surfaces_note"] = sf["note"]; manifest["surfaces"] = sf["surfaces"]
if os.path.exists("vehicles/vehicles.json"):
    vh = json.load(open("vehicles/vehicles.json"))
    manifest["vehicles_note"] = vh["note"]; manifest["vehicles"] = vh["vehicles"]
if os.path.exists("engine/engine.json"):
    en = json.load(open("engine/engine.json"))
    manifest["engine_note"] = en["note"]; manifest["engine"] = en["libraries"]
json.dump(manifest, open("manifest.json", "w"), indent=1)
print(len(chars), "characters,", len(anims), "animations")
