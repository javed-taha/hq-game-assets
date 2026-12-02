"""Convert one character's source pictures (TGA, 2048 px) to WebP in three sizes.

Usage: python3 tex.py <source Textures folder> <output character folder>

Writes, for every colour, normal and opacity picture:
  <kind>.webp        1024 px  (the default set)
  2k/<kind>.webp     2048 px  (full source detail, for the nearest characters on strong computers)
  512/<kind>.webp     512 px  (colour and opacity only, for far characters and weak computers)
and, from every "specular" (shine) picture, a roughness picture:
  <part>_rough.webp  1024 px, grey: dark = shiny (lips, eyes), light = matte (cloth, hair)

The source shine pictures are for an older lighting model. A standard renderer wants roughness
instead, so shine is turned into roughness here rather than shipped as it is.
"""
import sys, os, glob
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(dst, "2k"), exist_ok=True)
os.makedirs(os.path.join(dst, "512"), exist_ok=True)

def save(im, path, quality):
    im.save(path, "WEBP", quality=quality, method=6)

def sized(im, size):
    return im if max(im.size) <= size else im.resize((size, size), Image.LANCZOS)

for f in sorted(glob.glob(os.path.join(src, "*.tga"))):
    base = os.path.basename(f)[:-4]
    kind = "_".join(base.split("_")[1:])          # e.g. head_color, body_specular, opacity_color
    im = Image.open(f)
    if kind.endswith("specular"):
        part = kind[: -len("_specular")]
        shine = sized(im.convert("L"), 1024)
        # shine 0..255 -> roughness: skin (about 50) lands near 0.65, a forehead near 0.5, lips and eyes near 0.28, cloth and hair near 0.9
        rough = shine.point(lambda s: int(round(255 * min(0.95, max(0.28, 0.95 - 1.5 * (s / 255.0))))))
        save(rough.convert("RGB"), os.path.join(dst, part + "_rough.webp"), 84)
        continue
    alpha = im.mode == "RGBA" and kind.startswith("opacity")
    im = im.convert("RGBA" if alpha else "RGB")
    q = 90 if "normal" in kind else 86            # normal maps show compression damage sooner
    save(sized(im, 1024), os.path.join(dst, kind + ".webp"), q)
    save(sized(im, 2048), os.path.join(dst, "2k", kind + ".webp"), q)
    if "normal" not in kind:
        save(sized(im, 512), os.path.join(dst, "512", kind + ".webp"), 84)
