"""Rewrite the see-through pictures (hair, lashes, glasses) of every character on this branch from the source pictures.

Why: a see-through picture has colour and a cut-out. Where the cut-out is fully clear the colour is invisible, but it still matters:
when the picture is drawn smaller or at an angle, neighbouring pixels are averaged, and black hidden colour bleeds into the edge of
every strand as a dark fringe. The first conversion let the encoder throw the hidden colour away (it became black, in blocks).
This script spreads the visible colour outward under the clear parts and tells the encoder to keep it ("exact").
The cut-out is also made a little fuller (thin strands 10% more solid) so that fine ends do not break into dots.

Usage: python3 tools/hair_pictures.py <Rocketbox "Avatars" folder>      (run from the repository root)
Writes characters/<id>/<kind>.webp (1024 px) and characters/<id>/512/<kind>.webp for every see-through picture.
"""
import sys, os, glob
import numpy as np
from PIL import Image
import cv2

SRC = sys.argv[1]
folders = {os.path.basename(d).lower(): d for d in glob.glob(os.path.join(SRC, '*', '*')) if os.path.isdir(d)}

def split_resize(im, size):
    """Resize colour and cut-out separately. (The picture library's own resize multiplies colour by the cut-out first, which turns the hidden colour black.)"""
    if max(im.size) <= size: return im
    wh = (size, size * im.size[1] // im.size[0])
    rgb = im.convert('RGB').resize(wh, Image.LANCZOS); al = im.getchannel('A').resize(wh, Image.LANCZOS)
    return Image.merge('RGBA', (*rgb.split(), al))

def bleed(im):
    """Fill the hidden colour from the visible colour around it: average down in halves until every gap is covered, then carry the averages back up."""
    a = np.asarray(im.convert('RGBA')).astype(np.float32); rgb, al = a[..., :3], a[..., 3]
    known = (al >= 16).astype(np.float32)
    if not known.any(): return im
    levels = [(rgb * known[..., None], known)]
    while min(levels[-1][1].shape) > 1:
        c, w = levels[-1]; size = (max(1, c.shape[1] // 2), max(1, c.shape[0] // 2))
        levels.append((cv2.resize(c, size, interpolation=cv2.INTER_AREA), cv2.resize(w, size, interpolation=cv2.INTER_AREA)))
    c, w = levels[-1]; est = c / np.maximum(w, 1e-6)[..., None] if c.ndim == 3 else c
    for c, w in reversed(levels[:-1]):
        up = cv2.resize(est, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_LINEAR)
        est = np.where((w > 1e-3)[..., None], c / np.maximum(w, 1e-6)[..., None], up)
    out = np.where((al >= 16)[..., None], rgb, est)
    al2 = 255.0 * (al / 255.0) ** 0.9
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), al2]).round().astype(np.uint8), 'RGBA')

total = [0, 0]
for d in sorted(glob.glob('characters/*/')):
    cid = os.path.basename(d.rstrip('/')); src = folders.get(cid.lower())
    if not src: print('no source for', cid); continue
    for f in sorted(glob.glob(os.path.join(src, 'Textures', '*opacity_color.tga'))):
        kind = '_'.join(os.path.basename(f)[:-4].split('_')[1:])
        if kind.endswith('_opacity_color'): kind = kind[:-len('_opacity_color')] + '_color'
        im = Image.open(f)
        if im.mode != 'RGBA': continue
        out = bleed(split_resize(im, 1024))            # spread the colour at the size it is used at
        for size, sub, q in ((1024, '', 88), (512, '512', 86)):
            p = os.path.join(d, sub, kind + '.webp')
            if not os.path.exists(p): continue
            before = os.path.getsize(p)
            o = split_resize(out, size)
            o.save(p, 'WEBP', quality=q, method=int(os.environ.get('WEBP_METHOD', '4')), exact=True, alpha_quality=100)   # exact: keep the hidden colour
            total[0] += before; total[1] += os.path.getsize(p)
    print(cid, 'ok', flush=True)
print('bytes before', total[0], 'after', total[1])
