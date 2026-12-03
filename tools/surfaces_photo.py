"""Fetch photographed, tileable surface sets (CC0) and turn them into the three pictures the game expects.

Sources: Poly Haven (polyhaven.com) and ambientCG (ambientcg.com). Both publish under CC0: no credit is required,
and CREDITS.md names them anyway. Needs network access to both sites, numpy and Pillow.

For each surface this writes, into surfaces/, the same three files tools/surfaces.py makes, under the same ids:
  <id>_color.webp   a DETAIL picture: the photograph divided by its own average colour, so it can be MULTIPLIED
                    with the colour the game already has for that surface. The game keeps its colours and gains
                    the photograph's texture. sRGB.
  <id>_normal.webp  bumps (OpenGL convention), <id>_rough.webp roughness (grey).
and surfaces/surfaces.json with tile_m (metres per repeat) and mean_linear (divide the base colour by it).

Usage: python3 tools/surfaces_photo.py <work folder for downloads>     (run from the top of the repository)
"""
import sys, os, io, json, zipfile, urllib.request
import numpy as np
from PIL import Image

UA = {"User-Agent": "hq-game-assets-builder"}          # Poly Haven asks callers of its API to name themselves
WORK = sys.argv[1]; OUT = "surfaces"; N = 1024
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)

# id in the game, source site, asset id there, metres per repeat, where the game uses it
SETS = [
    ("asphalt",  "polyhaven", "asphalt_02",                 3.0,  "roads, car park"),
    ("paving",   "polyhaven", "concrete_pavers",            1.92, "plaza paths, pavements"),
    ("concrete", "polyhaven", "brushed_concrete",           2.5,  "kerbs, steps, plain outdoor walls, factory floors"),
    ("grass",    "ambientcg", "Grass005",                   2.0,  "lawns"),
    ("plaster",  "polyhaven", "painted_plaster_wall",       2.0,  "indoor walls, ceilings"),
    ("tile",     "polyhaven", "marble_01",                  1.5,  "lobby and hallway floors"),
    ("carpet",   "ambientcg", "Carpet012",                  0.8,  "office and meeting room floors"),
    ("wood",     "polyhaven", "wood_table_001",             1.5,  "benches, desks, doors, shelves"),
    ("metal",    "ambientcg", "Metal009",                   1.0,  "railings, lamp posts, machines, frames"),
    ("panel",    "polyhaven", "exterior_wall_cladding_03",  1.96, "building fronts, factory walls"),
    ("foliage",  "ambientcg", "Moss002",                    1.0,  "hedges, bushes, tree crowns"),
    ("bark",     "polyhaven", "bark_brown_02",              1.0,  "tree trunks"),
]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def cached(name, url):
    p = os.path.join(WORK, name)
    if not os.path.exists(p):
        open(p, "wb").write(get(url))
    return p


def polyhaven(asset):
    files = json.loads(get(f"https://api.polyhaven.com/files/{asset}"))
    pick = lambda *keys: next(files[k]["1k"]["jpg"]["url"] for k in keys if k in files)
    return (Image.open(cached(f"{asset}_color.jpg", pick("Diffuse", "diff"))),
            Image.open(cached(f"{asset}_normal.jpg", pick("nor_gl"))),
            Image.open(cached(f"{asset}_rough.jpg", pick("Rough", "rough"))))


def ambientcg(asset):
    z = zipfile.ZipFile(cached(f"{asset}_1K-JPG.zip", f"https://ambientcg.com/get?file={asset}_1K-JPG.zip"))
    def member(suffix):                                   # read one named picture straight from the archive; nothing is unpacked to disk
        name = next(n for n in z.namelist() if n.endswith(suffix) and "/" not in n and "\\" not in n)
        return Image.open(io.BytesIO(z.read(name)))
    return member("_Color.jpg"), member("_NormalGL.jpg"), member("_Roughness.jpg")


lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)
out = []
for sid, site, asset, tile, use in SETS:
    color, normal, rough = (polyhaven if site == "polyhaven" else ambientcg)(asset)
    c = lin(np.asarray(color.convert("RGB").resize((N, N), Image.LANCZOS), np.float32) / 255)
    d = c / c.reshape(-1, 3).mean(0)                      # the photograph relative to its own average colour
    d = np.clip(d / np.percentile(d, 99.7), 0, 1)         # fit the bright end into the picture's range
    Image.fromarray((srgb(d) * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{sid}_color.webp", "WEBP", quality=84, method=6)
    normal.convert("RGB").resize((N, N), Image.LANCZOS).save(f"{OUT}/{sid}_normal.webp", "WEBP", quality=80, method=6)
    rough.convert("L").resize((512, 512), Image.LANCZOS).convert("RGB").save(f"{OUT}/{sid}_rough.webp", "WEBP", quality=80, method=6)
    out.append({"id": sid, "tile_m": [tile, tile], "use": use, "mean_linear": [round(float(v), 3) for v in d.reshape(-1, 3).mean(0)],
                "color": f"{OUT}/{sid}_color.webp", "normal": f"{OUT}/{sid}_normal.webp", "rough": f"{OUT}/{sid}_rough.webp",
                "source": "Poly Haven" if site == "polyhaven" else "ambientCG", "source_id": asset, "licence": "CC0"})
    print(sid, asset, out[-1]["mean_linear"])

json.dump({"note": ("Detail pictures made from photographed CC0 surface sets (Poly Haven, ambientCG) by tools/surfaces_photo.py. "
                    "Multiply <id>_color with the surface's own base colour and divide that base colour by mean_linear to keep its brightness. "
                    "tile_m is the size in metres of one repeat. Normal pictures use the ordinary OpenGL convention; load all three the default way "
                    "(flipped), unlike the character pictures."),
           "surfaces": out}, open(f"{OUT}/surfaces.json", "w"), indent=1)
