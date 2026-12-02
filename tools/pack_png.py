"""Wrap a binary file (a model or an animation) in a PNG picture, byte for byte.

Why: some pages are only allowed to load pictures from other sites, not data files.
A page can load this PNG as a picture, read its pixels and get the original file back exactly.

Layout: 8-bit RGB, no transparency. The bytes are laid out three per pixel, row by row.
The first 8 bytes are a header: the letters "HQB1", then the file length as a 4-byte
little-endian number. The file's bytes follow. Unused pixels at the end are zero.

Usage: python3 pack_png.py <file> [<file> ...]   ->  writes <file>.png next to each
"""
import sys, math, struct, zlib
from PIL import Image

for path in sys.argv[1:]:
    data = open(path, "rb").read()
    blob = b"HQB1" + struct.pack("<I", len(data)) + data
    pixels = math.ceil(len(blob) / 3)
    width = min(1024, max(16, math.ceil(math.sqrt(pixels))))
    height = math.ceil(pixels / width)
    blob += b"\0" * (width * height * 3 - len(blob))
    Image.frombytes("RGB", (width, height), blob).save(path + ".png", "PNG", optimize=True)
    # self-check: read it back and compare
    back = Image.open(path + ".png").convert("RGB").tobytes()
    n = struct.unpack("<I", back[4:8])[0]
    assert back[:4] == b"HQB1" and back[8:8 + n] == data, path
