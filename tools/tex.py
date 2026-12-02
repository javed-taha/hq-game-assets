import sys, os, glob
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
for f in sorted(glob.glob(os.path.join(src, "*.tga"))):
    base = os.path.basename(f)[:-4]; kind = "_".join(base.split("_")[1:])
    im = Image.open(f); alpha = im.mode == "RGBA" and kind.startswith("opacity")
    im = im.convert("RGBA" if alpha else "RGB")
    size = 512 if kind.endswith("specular") else 1024
    if max(im.size) > size: im = im.resize((size, size), Image.LANCZOS)
    im.save(os.path.join(dst, kind + ".webp"), "WEBP", quality=86, method=6)
