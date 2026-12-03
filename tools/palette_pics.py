"""Write the palette strips for the everyday vehicles: one 8x8 square per plain colour.
palette_color.png is sRGB; palette_orm.png holds roughness in green and metalness in blue (red is 255)."""
import sys, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from PIL import Image
import importlib.util, re
src = open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "core.py")).read()
block = src[src.index("PALETTE = ["):src.index("PAL_INDEX")]
ns = {}; exec(block, ns); PALETTE = ns["PALETTE"]
out = sys.argv[1]
srgb = lambda c: round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))
S = 8
col = Image.new("RGB", (len(PALETTE) * S, S)); orm = Image.new("RGB", (len(PALETTE) * S, S))
table = []
for i, (pid, c, rough, metal) in enumerate(PALETTE):
    col.paste(tuple(srgb(v) for v in c), (i * S, 0, i * S + S, S))
    orm.paste((255, round(255 * rough), round(255 * metal)), (i * S, 0, i * S + S, S))
    table.append({"index": i, "id": pid, "color_linear": list(c), "roughness": rough, "metalness": metal, "u": round((i + 0.5) / len(PALETTE), 5)})
col.save(f"{out}/palette_color.png"); orm.save(f"{out}/palette_orm.png")
json.dump(table, open(f"{out}/palette.json", "w"), indent=1)
print(len(PALETTE), "colours")
