"""Fetch photographed, tileable surface sets (CC0) and turn them into the three pictures the game expects.

This is the "world" branch of the library: surfaces for winter ground and for building fronts and roofs.
It follows the same rules as tools/surfaces_photo.py on the main branch, with one addition: base_srgb.

Sources: Poly Haven (polyhaven.com) and ambientCG (ambientcg.com). Both publish under CC0: no credit is required,
and CREDITS.md names them anyway. Needs network access to both sites, numpy and Pillow.

For each surface this writes, into surfaces/:
  <id>_color.webp   a DETAIL picture: the photograph divided by its own average colour, so it can be MULTIPLIED
                    with a base colour. sRGB.
  <id>_normal.webp  bumps (OpenGL convention), <id>_rough.webp roughness (grey).
and surfaces/surfaces.json with, per surface:
  tile_m       metres per repeat, as a pair [width, height], taken from the size the source states
  mean_linear  divide the base colour by it to keep the brightness
  base_srgb    the base colour to use when the game has none of its own for this surface. It is the photograph's own
               average colour, except for snow and ice, where it is set by hand (see BASE below).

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
    ("snow",          "polyhaven", "snow_02",                 2.0,  "fresh snow: lawns, open ground, roofs, tops of hedges and cars"),
    ("snow_trodden",  "polyhaven", "snow_03",                 2.0,  "thin, worn snow with ground showing: trodden paths across lawns, under trees, around benches"),
    ("snow_tracks",   "polyhaven", "snow_05",                 3.0,  "snow with tyre tracks running along the picture: car park lanes, lay-bys, the edges of roads"),
    ("road_snow",     "polyhaven", "asphalt_snow",            2.0,  "ploughed road and car park: asphalt showing through packed snow"),
    ("gritted",       "polyhaven", "snow_floor",              2.0,  "cleared and gritted hard ground: plaza, pavements, building entrances"),
    ("asphalt",        "polyhaven", "clean_asphalt",          2.1,  "roads, lanes and car parks where the surface is clear: fine, even, dark asphalt"),
    ("asphalt_winter", "polyhaven", "asphalt_04",             4.04, "cleared winter roads and car parks: pale, dry, salt-bleached asphalt with fine cracks"),
    ("sidewalk",       "polyhaven", "concrete_pavement_02",   1.8,  "sidewalks and footpaths: concrete slabs with fine joints"),
    ("plaza_slabs",    "polyhaven", "concrete_tiles_02",      1.825,"plazas and building entrances: large concrete slabs with dark joints"),
    ("ice",           "ambientcg", "Ice003",                  2.0,  "ice patches on roads and paths (slippery)"),
    ("brick",         "polyhaven", "red_brick_03",            1.0,  "office and plant walls: brick"),
    ("cladding",      "polyhaven", "box_profile_metal_sheet", 2.0,  "plant walls and pitched roofs: box-profile steel sheet"),
    ("corrugated",    "polyhaven", "corrugated_iron",         1.12, "sheds, canopies, fences: corrugated steel"),
    ("factory_wall",  "polyhaven", "factory_wall",            3.0,  "long plant walls: ribbed steel panels"),
    ("roof_tiles",    "polyhaven", "grey_roof_01",            8.0,  "pitched office roofs: grey interlocking tiles"),
    ("bark_furrowed", "polyhaven", "bark_willow",             1.0,  "tree trunks with deep furrows: elm, old poplar"),
    ("bark_smooth",   "polyhaven", "bark_platanus",           1.0,  "smooth, patchy bark laid over a pale base colour: birch, aspen, young poplar"),
    ("bark_pine",     "polyhaven", "pine_bark",               1.0,  "scaly conifer bark: spruce, pine"),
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


# The photographs are exposed to a middle grey. Snow in daylight is far brighter than that, and road ice is pale, so these
# surfaces carry a hand-set base colour. All other surfaces use the photograph's own average.
BASE = {"snow": "#eef2f7", "snow_trodden": "#d6d8d4", "snow_tracks": "#dcdfe1", "ice": "#b7cbd2"}

lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)
out = []
for sid, site, asset, tile, use in SETS:
    color, normal, rough = (polyhaven if site == "polyhaven" else ambientcg)(asset)
    c = lin(np.asarray(color.convert("RGB").resize((N, N), Image.LANCZOS), np.float32) / 255)
    mean = c.reshape(-1, 3).mean(0)
    d = c / mean                                          # the photograph relative to its own average colour
    d = np.clip(d / np.percentile(d, 99.7), 0, 1)         # fit the bright end into the picture's range
    Image.fromarray((srgb(d) * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{sid}_color.webp", "WEBP", quality=84, method=6)
    normal.convert("RGB").resize((N, N), Image.LANCZOS).save(f"{OUT}/{sid}_normal.webp", "WEBP", quality=80, method=6)
    rough.convert("L").resize((512, 512), Image.LANCZOS).convert("RGB").save(f"{OUT}/{sid}_rough.webp", "WEBP", quality=80, method=6)
    base = BASE.get(sid) or "#%02x%02x%02x" % tuple(int(v * 255 + 0.5) for v in srgb(mean))
    out.append({"id": sid, "tile_m": [tile, tile], "use": use, "mean_linear": [round(float(v), 3) for v in d.reshape(-1, 3).mean(0)],
                "base_srgb": base,
                "color": f"{OUT}/{sid}_color.webp", "normal": f"{OUT}/{sid}_normal.webp", "rough": f"{OUT}/{sid}_rough.webp",
                "source": "Poly Haven" if site == "polyhaven" else "ambientCG", "source_id": asset, "licence": "CC0"})
    print(sid, asset, out[-1]["mean_linear"], base)

json.dump({"note": ("Detail pictures made from photographed CC0 surface sets (Poly Haven, ambientCG) by tools/surfaces_photo.py. "
                    "Multiply <id>_color with the surface's base colour and divide that base colour by mean_linear to keep its brightness. "
                    "base_srgb is the photograph's own average colour: use it as the base colour where the game has none of its own. "
                    "tile_m is the size in metres of one repeat, [width, height]. Normal pictures use the ordinary OpenGL convention; "
                    "load all three the default way (flipped)."),
           "surfaces": out}, open(f"{OUT}/surfaces.json", "w"), indent=1)
