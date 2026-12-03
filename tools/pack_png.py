"""Wrap a binary file (a model or an animation) in a PNG picture, byte for byte.

Why: some pages are only allowed to load pictures from other sites, not data files.
A page can load this PNG as a picture, read its pixels and get the original file back exactly.

Layout: 8-bit RGB, no transparency. The bytes are laid out three per pixel, row by row.
The first 8 bytes are a header: the letters "HQB1", then the file length as a 4-byte
little-endian number. The file's bytes follow. Unused pixels at the end are zero.

Two encodings are tried and the smaller kept: the picture library's own, and one with no row filter,
which is far smaller for text (source code, JSON) because a row filter hides the repeats that compression finds.
Both are ordinary PNG files and decode to the same pixels.

Usage: python3 pack_png.py <file> [<file> ...]   ->  writes <file>.png next to each
"""
import sys, io, math, struct, zlib
from PIL import Image


def plain_png(blob, width, height):
    """An RGB PNG whose rows all use filter 0 (none), compressed as hard as zlib can."""
    row = width * 3
    raw = b"".join(b"\0" + blob[y * row:(y + 1) * row] for y in range(height))
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


for path in sys.argv[1:]:
    data = open(path, "rb").read()
    blob = b"HQB1" + struct.pack("<I", len(data)) + data
    pixels = math.ceil(len(blob) / 3)
    width = min(1024, max(16, math.ceil(math.sqrt(pixels))))
    height = math.ceil(pixels / width)
    blob += b"\0" * (width * height * 3 - len(blob))
    buf = io.BytesIO()
    Image.frombytes("RGB", (width, height), blob).save(buf, "PNG", optimize=True)
    open(path + ".png", "wb").write(min(buf.getvalue(), plain_png(blob, width, height), key=len))
    # self-check: read it back and compare
    back = Image.open(path + ".png").convert("RGB").tobytes()
    n = struct.unpack("<I", back[4:8])[0]
    assert back[:4] == b"HQB1" and back[8:8 + n] == data, path
